#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
VideoUpscaler-720to1080 —— 供其他 Agent 调用的 720p -> 1080p 视频超分工具。

设计约束：
  * 仅使用 Python 标准库，无需 pip 安装任何依赖
  * 自动探测并拉起 ComfyUI 服务，调用方不必关心服务状态
  * --json 输出机器可读结果，进度信息走 stderr
  * 所有参数集中在 config.json，CLI 可逐项覆盖
  * 显存不足(OOM)时自动降级到 3B 模型重试一次

最简单的调用：
    python upscale.py "<输入视频路径>"

Agent 友好调用（推荐）：
    python upscale.py "<输入视频路径>" --json
    -> stdout 为单行 JSON，含 output_path / width / height / status

Python 内调用：
    import upscale
    result = upscale.run("<输入视频路径>")
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.environ.get("VIDEO_UPSCALER_CONFIG", os.path.join(HERE, "config.json"))

ERR = {
    "VIDEO_NOT_FOUND": "输入视频文件不存在",
    "CONFIG_INVALID": "config.json 缺失或格式错误",
    "SERVER_UNREACHABLE": "ComfyUI 服务无法启动或连接",
    "MODEL_MISSING": "所需模型文件缺失",
    "PROMPT_REJECTED": "ComfyUI 拒绝了工作流",
    "EXECUTION_FAILED": "ComfyUI 执行失败（含显存不足且降级后仍失败）",
    "TIMEOUT": "等待执行超时",
    "FFPROBE_FAILED": "无法读取视频规格（不影响执行，仅影响结果元数据）",
}


# ---------------------------------------------------------------- config ----
def load_config(path=CONFIG_PATH):
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    # ComfyUI 根目录优先取环境变量 VIDEO_UPSCALER_HOME，其次 config.json；均为空时由调用方补齐
    root = os.environ.get("VIDEO_UPSCALER_HOME") or cfg["comfy"].get("root") or ""
    if root and not os.path.isabs(root):
        root = os.path.normpath(os.path.join(HERE, root))
    cfg["comfy"]["root"] = root
    return cfg


def p(root, rel):
    return rel if os.path.isabs(rel) else os.path.normpath(os.path.join(root, rel))


# ----------------------------------------------------------------- io/util ---
def log(msg):
    print(msg, file=sys.stderr, flush=True)


def api(cfg, method, path, payload=None, timeout=30):
    url = cfg["comfy"]["server"].rstrip("/") + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode()
    return json.loads(body) if body.strip() else {}


def server_alive(cfg):
    try:
        api(cfg, "GET", "/system_stats", timeout=5)
        return True
    except Exception:
        return False


def ensure_server(cfg):
    if server_alive(cfg):
        log("[i] ComfyUI 服务已在线")
        return True
    if not cfg["comfy"].get("auto_start", True):
        log("[x] 服务未启动且 auto_start=false")
        return False
    root = cfg["comfy"]["root"]
    py = p(root, cfg["comfy"]["python"])
    main = p(root, cfg["comfy"]["main"])
    logfile = p(root, cfg["comfy"]["log_file"])
    if not os.path.isfile(py) or not os.path.isfile(main):
        log(f"[x] 找不到 ComfyUI 可执行文件: {py} / {main}")
        return False
    args = [py, "-s", main] + [str(a) for a in cfg["comfy"]["launch_args"]]
    log("[i] 正在启动 ComfyUI: " + " ".join(args))
    with open(logfile, "ab") as lf:
        creation = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
        subprocess.Popen(args, cwd=root, stdout=lf, stderr=subprocess.STDOUT,
                         creationflags=creation)
    deadline = time.time() + cfg["comfy"].get("ready_timeout_sec", 150)
    while time.time() < deadline:
        time.sleep(4)
        if server_alive(cfg):
            log("[i] ComfyUI 服务就绪")
            return True
    log("[x] ComfyUI 启动超时")
    return False


def check_models(cfg, unet_name):
    """校验模型文件存在且大小完整（防止下载中的残缺文件被误用）。"""
    m = cfg["models"]
    mdir = p(cfg["comfy"]["root"], cfg["comfy"]["models_dir"])
    unet = os.path.join(mdir, "diffusion_models", unet_name)
    vae = os.path.join(mdir, "vae", m["vae"])
    size_map = {
        m["unet"]: m.get("unet_size_bytes"),
        m.get("fallback_unet"): m.get("fallback_unet_size_bytes"),
    }
    expected = {unet: size_map.get(unet_name), vae: m.get("vae_size_bytes")}
    for f, size in expected.items():
        if not os.path.isfile(f):
            log(f"[x] 缺失模型: {f}")
            return False
        if size and os.path.getsize(f) != size:
            log(f"[x] 模型不完整（下载中或损坏）: {f} "
                f"实际 {os.path.getsize(f)} / 期望 {size}")
            return False
    return True


def probe(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
             "-show_entries", "format=duration", "-of", "json", path],
            capture_output=True, text=True, timeout=60,
        )
        d = json.loads(out.stdout)
        s = d["streams"][0]
        return {
            "width": int(s["width"]),
            "height": int(s["height"]),
            "fps": s.get("r_frame_rate", "?"),
            "nb_frames": s.get("nb_frames", "?"),
            "duration": float(d["format"]["duration"]),
        }
    except Exception as e:
        log(f"[!] ffprobe 读取失败: {e}")
        return None


# ------------------------------------------------------------- workflow ----
def build_prompt(cfg, filename, scale, unet_name):
    q = cfg["quality"]
    o = cfg["output"]
    m = cfg["models"]
    return {
        "1": {"class_type": "LoadVideo", "inputs": {"file": filename}},
        "2": {"class_type": "GetVideoComponents", "inputs": {"video": ["1", 0]}},
        "3": {"class_type": "ImageScaleBy", "inputs": {
            "image": ["2", 0], "upscale_method": q["pre_upscale_method"],
            "scale_by": float(scale)}},
        "4": {"class_type": "SeedVR2Preprocess", "inputs": {"resized_images": ["3", 0]}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": m["vae"]}},
        "6": {"class_type": "UNETLoader", "inputs": {
            "unet_name": unet_name, "weight_dtype": "default"}},
        "7": {"class_type": "VAEEncodeTiled", "inputs": {
            "pixels": ["4", 0], "vae": ["5", 0],
            "tile_size": q["tile_size"], "overlap": q["tile_overlap"],
            "temporal_size": q["temporal_size"], "temporal_overlap": q["temporal_overlap"]}},
        "8": {"class_type": "SeedVR2TemporalChunk", "inputs": {
            "latent": ["7", 0], "temporal_overlap": q["chunk_overlap"],
            "chunking_mode": "auto"}},
        "9": {"class_type": "SeedVR2Conditioning", "inputs": {
            "model": ["6", 0], "vae_conditioning": ["8", 0]}},
        "10": {"class_type": "KSampler", "inputs": {
            "model": ["6", 0], "seed": 42, "steps": q["steps"], "cfg": q["cfg"],
            "sampler_name": q["sampler"], "scheduler": q["scheduler"],
            "positive": ["9", 0], "negative": ["9", 1],
            "latent_image": ["8", 0], "denoise": q["denoise"]}},
        "11": {"class_type": "SeedVR2TemporalMerge", "inputs": {
            "latents": ["10", 0], "temporal_overlap": ["8", 1]}},
        "12": {"class_type": "VAEDecodeTiled", "inputs": {
            "samples": ["11", 0], "vae": ["5", 0],
            "tile_size": q["tile_size"], "overlap": q["tile_overlap"],
            "temporal_size": q["temporal_size"], "temporal_overlap": q["temporal_overlap"]}},
        "13": {"class_type": "SeedVR2PostProcessing", "inputs": {
            "images": ["12", 0], "original_resized_images": ["3", 0],
            "color_correction_method": q["color_correction"]}},
        "14": {"class_type": "CreateVideo", "inputs": {
            "images": ["13", 0], "fps": ["2", 2], "audio": ["2", 1],
            "bit_depth": ["2", 3], "color_space": ["2", 4]}},
        "15": {"class_type": "SaveVideo", "inputs": {
            "video": ["14", 0], "filename_prefix": o["prefix"],
            "format": o["container"],
            "codec": {"codec": o["codec"],
                      "encoding": {"encoding": "re-encode", "crf": o["crf"]}}}},
    }


def stage_input(cfg, src):
    indir = p(cfg["comfy"]["root"], cfg["comfy"]["input_dir"])
    os.makedirs(indir, exist_ok=True)
    st = os.stat(src)
    key = f"{os.path.basename(src)}|{st.st_size}|{int(st.st_mtime)}"
    tag = hashlib.md5(key.encode()).hexdigest()[:8]
    name = f"up_{tag}_{os.path.basename(src)}"
    dst = os.path.join(indir, name)
    if not os.path.isfile(dst):
        shutil.copy2(src, dst)
        log(f"[i] 已暂存到 input: {name}")
    return name


def submit(cfg, prompt):
    r = api(cfg, "POST", "/prompt",
            {"prompt": prompt, "client_id": str(uuid.uuid4())})
    if r.get("node_errors"):
        raise RuntimeError("PROMPT_REJECTED: " + json.dumps(r["node_errors"], ensure_ascii=False))
    return r["prompt_id"]


def wait_result(cfg, pid):
    rt = cfg["runtime"]
    t0 = time.time()
    while time.time() - t0 < rt["timeout_sec"]:
        time.sleep(rt["poll_interval_sec"])
        try:
            h = api(cfg, "GET", f"/history/{pid}")
        except Exception:
            continue
        if pid not in h:
            continue
        v = h[pid]
        st = v.get("status", {}).get("status_str")
        if st == "success":
            paths = []
            outdir = p(cfg["comfy"]["root"], cfg["comfy"]["output_dir"])
            for node_out in (v.get("outputs") or {}).values():
                for item in node_out.get("images", []):
                    if item.get("type") == "output":
                        paths.append(os.path.join(outdir, item.get("subfolder", ""), item["filename"]))
            return True, paths
        if st == "error":
            msgs = json.dumps(v.get("status", {}).get("messages", []), ensure_ascii=False)
            return False, msgs
    return False, "TIMEOUT"


# ------------------------------------------------------------------- run ----
def run(video, cfg=None, overrides=None, wait=True, emit_log=True):
    """供其他 Python Agent 直接调用的主函数，返回 dict。"""
    t0 = time.time()
    cfg = cfg or load_config()
    ov = overrides or {}
    q = cfg["quality"]
    q = dict(q)
    for k, v in (ov.get("quality") or {}).items():
        q[k] = v
    cfg = dict(cfg)
    cfg["quality"] = q
    if ov.get("prefix"):
        cfg["output"] = dict(cfg["output"], prefix=ov["prefix"])

    src = os.path.abspath(video)
    if not os.path.isfile(src):
        return {"status": "error", "error_code": "VIDEO_NOT_FOUND", "message": ERR["VIDEO_NOT_FOUND"], "input": src}

    info = probe(src)
    if ov.get("scale") is not None:
        scale = ov["scale"]
    elif q.get("target_height") and info:
        scale = q["target_height"] / info["height"]
    else:
        scale = 1.5

    if not ensure_server(cfg):
        return {"status": "error", "error_code": "SERVER_UNREACHABLE", "message": ERR["SERVER_UNREACHABLE"]}

    unet = ov.get("unet") or cfg["models"]["unet"]
    if not check_models(cfg, unet):
        fb = cfg["models"].get("fallback_unet")
        if fb and check_models(cfg, fb):
            log(f"[!] 主模型不可用，降级为 {fb}")
            unet = fb
        else:
            return {"status": "error", "error_code": "MODEL_MISSING", "message": ERR["MODEL_MISSING"],
                    "hint": cfg["models"].get("download_url")}

    filename = stage_input(cfg, src)
    prompt = build_prompt(cfg, filename, scale, unet)
    try:
        pid = submit(cfg, prompt)
    except Exception as e:
        return {"status": "error", "error_code": "PROMPT_REJECTED", "message": str(e)}
    log(f"[i] 已提交: {pid}  模型={unet}  倍数={scale:.4f}")
    if not wait:
        return {"status": "queued", "prompt_id": pid, "model": unet, "scale": round(scale, 4)}

    ok, detail = wait_result(cfg, pid)
    retry_keys = ("out of memory", "CUDA out of memory", "corrupt", "incomplete",
                  "extends past", "UNETLoader", "allocation", "not enough memory")
    if not ok and any(k.lower() in str(detail).lower() for k in retry_keys):
        fb = cfg["models"].get("fallback_unet")
        if fb and fb != unet and check_models(cfg, fb):
            log(f"[!] 主模型执行失败（显存或加载问题），自动降级到 {fb} 重试")
            unet = fb
            prompt = build_prompt(cfg, filename, scale, unet)
            pid = submit(cfg, prompt)
            ok, detail = wait_result(cfg, pid)
    if not ok:
        code = "TIMEOUT" if detail == "TIMEOUT" else "EXECUTION_FAILED"
        return {"status": "error", "error_code": code, "message": ERR[code],
                "detail": str(detail)[:800], "prompt_id": pid}

    out = detail[0] if detail else None
    meta = probe(out) if out and os.path.isfile(out) else None
    res = {
        "status": "ok",
        "output_path": out,
        "model": unet,
        "scale": round(scale, 4),
        "input": src,
        "elapsed_sec": round(time.time() - t0, 1),
        "prompt_id": pid,
    }
    if meta:
        res.update({"width": meta["width"], "height": meta["height"],
                    "duration": meta["duration"], "fps": meta["fps"], "nb_frames": meta["nb_frames"]})
    return res


def main():
    ap = argparse.ArgumentParser(
        description="720p -> 1080p 视频超分（SeedVR2 / ComfyUI）。零第三方依赖，自动拉起服务。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""示例:
  python upscale.py "<输入视频路径>"                    # 直接出片，阻塞等待
  python upscale.py "<输入视频路径>" --json              # 机器可读单行 JSON（推荐给 Agent）
  python upscale.py "a.mp4" --no-wait                    # 只排队，返回 prompt_id
  python upscale.py "a.mp4" --scale 2                    # 改为 2 倍（720p -> 1440p）
  python upscale.py "a.mp4" --color lab                  # 换色彩校正方式
  python upscale.py "a.mp4" --unet seedvr2_3b_int8_convrot.safetensors   # 指定模型

输出 JSON 字段: status, output_path, width, height, duration, fps, nb_frames,
              model, scale, elapsed_sec, prompt_id；失败时含 error_code 与 message。
""")
    ap.add_argument("video", help="输入视频路径（任意 720p/其他分辨率视频）")
    ap.add_argument("--config", default=CONFIG_PATH, help="配置文件路径，默认同目录 config.json")
    ap.add_argument("--json", action="store_true", help="stdout 只输出单行 JSON（进度走 stderr）")
    ap.add_argument("--no-wait", action="store_true", help="只提交任务，不等待完成")
    ap.add_argument("--scale", type=float, default=None, help="放大倍数；默认按 config.target_height 自动计算（720p->1080p 为 1.5）")
    ap.add_argument("--target-height", type=int, default=None, help="目标高度，覆盖 config")
    ap.add_argument("--color", default=None, choices=["lab", "wavelet", "adain", "none"], help="色彩校正方式")
    ap.add_argument("--tile", type=int, default=None, help="VAE 分块尺寸（默认 768）")
    ap.add_argument("--overlap", type=int, default=None, help="VAE 分块重叠（默认 192）")
    ap.add_argument("--crf", type=float, default=None, help="输出 H.264 CRF，越小画质越高（默认 16）")
    ap.add_argument("--prefix", default=None, help="输出文件名前缀（相对 output 目录）")
    ap.add_argument("--unet", default=None, help="指定 SeedVR2 扩散模型文件名")
    ap.add_argument("--timeout", type=int, default=None, help="等待超时秒数")
    args = ap.parse_args()

    try:
        cfg = load_config(args.config)
    except Exception as e:
        r = {"status": "error", "error_code": "CONFIG_INVALID", "message": ERR["CONFIG_INVALID"], "detail": str(e)}
        print(json.dumps(r, ensure_ascii=False) if args.json else r)
        sys.exit(2)

    qov = {}
    if args.target_height is not None:
        qov["target_height"] = args.target_height
    if args.color:
        qov["color_correction"] = args.color
    if args.tile:
        qov["tile_size"] = args.tile
    if args.overlap:
        qov["tile_overlap"] = args.overlap
    if args.crf is not None:
        cfg["output"] = dict(cfg["output"], crf=args.crf)
    if args.timeout:
        cfg["runtime"] = dict(cfg["runtime"], timeout_sec=args.timeout)

    r = run(args.video, cfg=cfg,
            overrides={"scale": args.scale, "quality": qov,
                       "prefix": args.prefix, "unet": args.unet},
            wait=not args.no_wait)
    if args.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        if r["status"] == "ok":
            log(f"[√] 完成 {r['elapsed_sec']}s -> {r['output_path']}")
            print(r["output_path"])
        elif r["status"] == "queued":
            log(f"[i] 已入队: {r['prompt_id']}")
            print(r["prompt_id"])
        else:
            log(f"[x] {r['error_code']}: {r.get('message')}")
            print(json.dumps(r, ensure_ascii=False))
    sys.exit(0 if r["status"] in ("ok", "queued") else 1)


if __name__ == "__main__":
    main()
