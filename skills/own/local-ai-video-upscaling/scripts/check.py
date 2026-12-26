#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""环境自检：不改动任何文件，输出机器可读结果。用法: python check.py --json"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import upscale  # noqa: E402


def main():
    as_json = "--json" in sys.argv
    r = {"status": "ok", "checks": {}}
    try:
        cfg = upscale.load_config()
        root = cfg["comfy"]["root"]
        r["checks"]["config"] = {"ok": True, "comfy_root": root}
    except Exception as e:
        r["status"] = "error"
        r["checks"]["config"] = {"ok": False, "detail": str(e)}
        cfg = None

    if cfg:
        py = upscale.p(root, cfg["comfy"]["python"])
        main_py = upscale.p(root, cfg["comfy"]["main"])
        r["checks"]["comfy_files"] = {
            "ok": os.path.isfile(py) and os.path.isfile(main_py),
            "python": py, "main": main_py,
        }
        mdir = upscale.p(root, cfg["comfy"]["models_dir"])
        for key, sub, name in (
            ("unet_7b", "diffusion_models", cfg["models"]["unet"]),
            ("unet_3b_fallback", "diffusion_models", cfg["models"].get("fallback_unet", "")),
            ("vae", "vae", cfg["models"]["vae"]),
        ):
            f = os.path.join(mdir, sub, name)
            r["checks"][key] = {"ok": os.path.isfile(f), "path": f,
                                "size_mb": round(os.path.getsize(f) / 1048576, 1) if os.path.isfile(f) else 0}
        r["checks"]["server"] = {"ok": upscale.server_alive(cfg),
                                 "url": cfg["comfy"]["server"],
                                 "note": "未在线时 upscale.py 会自动拉起"}
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used",
                                  "--format=csv,noheader"], capture_output=True, text=True, timeout=15)
            r["checks"]["gpu"] = {"ok": out.returncode == 0, "info": out.stdout.strip()}
        except Exception as e:
            r["checks"]["gpu"] = {"ok": False, "detail": str(e)}
        try:
            subprocess.run(["ffprobe", "-version"], capture_output=True, timeout=10)
            r["checks"]["ffprobe"] = {"ok": True}
        except Exception:
            r["checks"]["ffprobe"] = {"ok": False, "note": "仅影响结果元数据"}

    all_ok = all(v.get("ok", False) for k, v in r["checks"].items()
                 if k in ("config", "comfy_files", "unet_7b", "vae"))
    r["ready"] = all_ok
    if not all_ok:
        r["status"] = "error"
    if as_json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        for k, v in r["checks"].items():
            print(f"[{'OK' if v.get('ok') else '--'}] {k}: {v}")
        print("READY" if r["ready"] else "NOT READY")
    sys.exit(0 if r["ready"] else 1)


if __name__ == "__main__":
    main()
