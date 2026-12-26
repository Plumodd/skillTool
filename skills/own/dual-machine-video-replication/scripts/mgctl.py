#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mgctl.py — <PROJECT> 双机拆解/复刻协作工具（仅标准库，跨平台）。

命令：
  doctor                         环境与仓库自检
  status [--video ID] [--json]    两台机器各自该做什么
  new-spec --video ID [...]       生成 spec 骨架（拆解端）
  new-review --video ID [...]     按 spec 逐镜头生成 review 骨架（复刻端）
  validate [文件...] [--all]      校验 spec / review / manifest / meta
  pull                            拉取远端更新（rebase）
  submit -m "消息"                校验 → pull → add → commit → push
  push                            仅推送已提交的本地提交
  add-video ...                   登记一个新参考视频（复用本协议时用）
"""
from __future__ import annotations

import argparse
import copy
import datetime as _dt
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCHEMA_VERSION = "1.0"
MAX_FILE_MB = 20
DEFAULT_REPO_CANDIDATES = ["<PROJECT_ROOT>"]
SECRET_RE = re.compile(r"(^|/)(\.env(\..+)?|[^/]+\.(pem|key|pfx|p12)|auth\.json|[^/]*credential[^/]*)$", re.I)

REQUIRED_LAYOUT = [
    "AGENTS.md",
    "protocol/PROTOCOL.md",
    "protocol/PROMPTS.md",
    "ROUND.md",
    "schema/spec.schema.json",
    "schema/review.schema.json",
    "schema/manifest.schema.json",
    "tools/mgctl.py",
]


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------

def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def find_repo(explicit=None):
    cands = []
    if explicit:
        cands.append(Path(explicit))
    env = os.environ.get("MG_REPLICA_REPO")
    if env:
        cands.append(Path(env))
    here = Path(__file__).resolve()
    cwd = Path.cwd().resolve()
    for base in [cwd, *cwd.parents]:
        if (base / "protocol" / "PROTOCOL.md").exists() and (base / "videos").is_dir():
            cands.append(base)
            break
    for base in [here.parent.parent, here.parent.parent.parent]:
        if (base / "protocol" / "PROTOCOL.md").exists() and (base / "videos").is_dir():
            cands.append(base)
    for c in DEFAULT_REPO_CANDIDATES:
        cands.append(Path(c).expanduser())
    cands.append(Path.home() / "<PROJECT>")
    seen = set()
    for c in cands:
        try:
            key = str(c.resolve()).lower()
        except Exception:
            key = str(c).lower()
        if key in seen:
            continue
        seen.add(key)
        if (c / "protocol" / "PROTOCOL.md").exists() and (c / "schema" / "spec.schema.json").exists():
            return c.resolve()
    return None


def git(repo: Path, *args: str, check: bool = False, input_text: str | None = None):
    p = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败: {(p.stderr or p.stdout).strip()}")
    return p


def rel(repo: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except Exception:
        return str(path)


def print_issues(path_label: str, errors, warnings) -> None:
    if errors or warnings:
        print(f"{'FAIL' if errors else 'WARN'} {path_label}")
        for e in errors:
            print(f"  - 错误: {e}")
        for w in warnings:
            print(f"  - 提示: {w}")
    else:
        print(f"PASS {path_label}")


# --------------------------------------------------------------------------
# 迷你 JSON Schema 校验器（覆盖本项目 schema 用到的关键字）
# --------------------------------------------------------------------------

def _jtype(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return "unknown"


def _type_ok(v, t) -> bool:
    if isinstance(t, list):
        return any(_type_ok(v, x) for x in t)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    return _jtype(v) == t


def _resolve_pointer(root, ref: str):
    if not ref.startswith("#/"):
        raise ValueError(f"仅支持本地 $ref: {ref}")
    cur = root
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        cur = cur[part]
    return cur


def _fmt_path(path: str) -> str:
    return path or "$"


def validate_schema(value, schema, root=None, path="$", errors=None):
    if errors is None:
        errors = []
    if root is None:
        root = schema

    if "$ref" in schema:
        target = _resolve_pointer(root, schema["$ref"])
        validate_schema(value, target, root, path, errors)
        return errors

    if "anyOf" in schema:
        branch_errs = []
        for sub in schema["anyOf"]:
            e = []
            validate_schema(value, sub, root, path, e)
            branch_errs.append(e)
            if not e:
                return errors
        errors.append(f"{_fmt_path(path)}: 不满足 anyOf 任一分支")
        return errors

    if "const" in schema and value != schema["const"]:
        errors.append(f"{_fmt_path(path)}: 必须等于 {schema['const']!r}，实际为 {value!r}")
        return errors

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{_fmt_path(path)}: 取值 {value!r} 不在允许列表 {schema['enum']}")
        return errors

    if "type" in schema:
        t = schema["type"]
        if not _type_ok(value, t):
            names = "/".join(t) if isinstance(t, list) else t
            errors.append(f"{_fmt_path(path)}: 类型应为 {names}，实际为 {_jtype(value)}")
            return errors

    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errors.append(f"{_fmt_path(path)}: 缺少必填字段 {req!r}")
        props = schema.get("properties", {})
        ap = schema.get("additionalProperties", True)
        for k, v in value.items():
            child_path = f"{path}.{k}"
            if k in props:
                validate_schema(v, props[k], root, child_path, errors)
            elif ap is False:
                errors.append(f"{_fmt_path(child_path)}: 未定义字段（该对象禁止额外字段）")
            elif isinstance(ap, dict):
                validate_schema(v, ap, root, child_path, errors)

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{_fmt_path(path)}: 数组至少 {schema['minItems']} 项，实际 {len(value)} 项")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{_fmt_path(path)}: 数组最多 {schema['maxItems']} 项，实际 {len(value)} 项")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for i, item in enumerate(value):
                validate_schema(item, item_schema, root, f"{path}[{i}]", errors)

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{_fmt_path(path)}: 字符串长度至少 {schema['minLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{_fmt_path(path)}: 字符串 {value!r} 不符合正则 {schema['pattern']}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{_fmt_path(path)}: 数值 {value} 小于最小值 {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{_fmt_path(path)}: 数值 {value} 大于最大值 {schema['maximum']}")

    return errors


def load_schema(repo: Path, name: str):
    return read_json(repo / "schema" / f"{name}.schema.json")


# --------------------------------------------------------------------------
# 语义校验
# --------------------------------------------------------------------------

def find_placeholders(value, path="$"):
    found = []
    if isinstance(value, str):
        if "TODO" in value or "待补充" in value or "待填写" in value:
            found.append(path)
    elif isinstance(value, dict):
        for k, v in value.items():
            found += find_placeholders(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            found += find_placeholders(v, f"{path}[{i}]")
    return found


def _video_dirs(repo: Path):
    vroot = repo / "videos"
    if not vroot.is_dir():
        return []
    return sorted([d for d in vroot.iterdir() if d.is_dir() and (d / "meta.json").exists()], key=lambda p: p.name.lower())


def validate_meta(repo: Path, path: Path, errors, warnings):
    try:
        meta = read_json(path)
    except Exception as exc:
        errors.append(f"meta.json 解析失败: {exc}")
        return
    vid = path.parent.name
    for key in ["schema_version", "video_id", "title", "source_file", "sha256", "duration_s", "fps", "width", "height"]:
        if key not in meta:
            errors.append(f"meta.json 缺少字段 {key!r}")
    if meta.get("video_id") != vid:
        errors.append(f"meta.video_id={meta.get('video_id')!r} 与目录名 {vid!r} 不一致")
    src = path.parent / str(meta.get("source_file", ""))
    if not src.exists():
        errors.append(f"原片不存在: {meta.get('source_file')}")
    elif meta.get("sha256") and sha256_file(src) != meta["sha256"]:
        errors.append(f"原片 sha256 与 meta 不一致: {meta.get('source_file')}")


def validate_spec_file(repo: Path, path: Path, errors, warnings):
    try:
        data = read_json(path)
    except Exception as exc:
        errors.append(f"JSON 解析失败: {exc}")
        return None
    schema_errors = validate_schema(data, load_schema(repo, "spec"))
    if schema_errors:
        errors.extend(schema_errors)
        return None

    base = path.parent.parent  # videos/<vid>
    vid = base.name
    m = re.match(r"^spec_v(\d{2,3})\.json$", path.name)
    if m and int(m.group(1)) != data["version"]:
        errors.append(f"文件名版本 v{m.group(1)} 与 version={data['version']} 不一致")
    if data["video_id"] != vid:
        errors.append(f"video_id={data['video_id']!r} 与目录 {vid!r} 不一致")

    meta = None
    meta_path = base / "meta.json"
    if meta_path.exists():
        try:
            meta = read_json(meta_path)
        except Exception:
            errors.append("meta.json 无法解析")
    else:
        errors.append("缺少同级 meta.json")
    dur = float(meta.get("duration_s")) if meta and meta.get("duration_s") is not None else None

    shots = data["shots"]
    seen_ids = set()
    prev_end = None
    total_elements = 0
    total_motions = 0
    for si, sh in enumerate(shots):
        sid = sh["shot_id"]
        sp = f"shots[{si}]({sid})"
        if sid in seen_ids:
            errors.append(f"{sp}: shot_id 重复")
        seen_ids.add(sid)
        st, en = float(sh["start_s"]), float(sh["end_s"])
        if en <= st:
            errors.append(f"{sp}: end_s({en}) 必须大于 start_s({st})")
            continue
        if prev_end is not None:
            if st < prev_end - 0.02:
                errors.append(f"{sp}: 与上一镜重叠（start_s={st}, 上一镜 end_s={prev_end}）")
            elif st > prev_end + 0.12:
                errors.append(f"{sp}: 与上一镜间存在 {st - prev_end:.3f}s 空档（>0.12s）")
            elif st > prev_end + 0.03:
                warnings.append(f"{sp}: 与上一镜间存在 {st - prev_end:.3f}s 空档")
        prev_end = en
        if dur is not None and en > dur + 0.10:
            errors.append(f"{sp}: end_s={en} 超出视频时长 {dur}s")
        shot_len = en - st
        eids = set()
        for ei, el in enumerate(sh.get("elements", [])):
            eid = el["element_id"]
            ep = f"{sp}.elements[{ei}]({eid})"
            if eid in eids:
                errors.append(f"{ep}: element_id 在本镜内重复")
            eids.add(eid)
            total_elements += 1
            for mx, mo in enumerate(el.get("motion", [])):
                total_motions += 1
                mp = f"{ep}.motion[{mx}]"
                mstart, mend = float(mo["start_s"]), float(mo["start_s"]) + float(mo["duration_s"])
                if mstart > shot_len + 0.05:
                    errors.append(f"{mp}: start_s={mstart} 超出镜头时长 {shot_len:.3f}s")
                elif mend > shot_len + 0.15:
                    errors.append(f"{mp}: 结束于 {mend:.3f}s，超出镜头时长 {shot_len:.3f}s")
                elif mend > shot_len + 0.02:
                    warnings.append(f"{mp}: 结束于 {mend:.3f}s，略超镜头时长 {shot_len:.3f}s")
            aref = el.get("asset_ref")
            if aref and not (base / aref).exists():
                errors.append(f"{ep}: asset_ref 指向的文件不存在: {aref}")
        for ei, el in enumerate(sh.get("elements", [])):
            pid = el.get("parent_id")
            if pid and pid not in eids:
                warnings.append(f"{sp}.elements[{ei}]({el['element_id']}): parent_id={pid!r} 不在本镜元素列表中")
        for ki, kf in enumerate(sh.get("keyframes", [])):
            aref = kf["asset_ref"]
            if not (base / aref).exists():
                msg = f"{sp}.keyframes[{ki}]: 参考帧不存在: {aref}"
                (errors if data["status"] == "locked" else warnings).append(msg)
        for ci, cue in enumerate(sh.get("audio_cues", [])):
            ct = float(cue["t_s"])
            if ct < st - 0.05 or ct > en + 0.05:
                warnings.append(f"{sp}.audio_cues[{ci}]: t_s={ct} 不在镜头时间范围 [{st}, {en}] 内")

    if shots:
        first, last = shots[0], shots[-1]
        if float(first["start_s"]) > 0.08:
            errors.append(f"首镜 start_s={first['start_s']} > 0，未从 0s 开始覆盖")
        if dur is not None and float(last["end_s"]) < dur - 0.15:
            errors.append(f"末镜 end_s={last['end_s']} < 视频时长 {dur}s - 0.15，尾部未覆盖")

    ph = find_placeholders(data)
    if ph:
        msg = "存在未替换的占位符（TODO/待补充）: " + ", ".join(ph[:8]) + (" ..." if len(ph) > 8 else "")
        (errors if data["status"] == "locked" else warnings).append(msg)
    if data["status"] == "locked":
        if total_elements == 0:
            errors.append("locked 状态的 spec 不允许 elements 全为空")
        if not any(sh.get("keyframes") for sh in shots):
            warnings.append("locked spec 未引用任何参考帧（keyframes 为空）")
    return data


def validate_manifest_file(repo: Path, path: Path, errors, warnings):
    try:
        data = read_json(path)
    except Exception as exc:
        errors.append(f"JSON 解析失败: {exc}")
        return None
    schema_errors = validate_schema(data, load_schema(repo, "manifest"))
    if schema_errors:
        errors.extend(schema_errors)
        return None
    base = path.parent.parent  # videos/<vid>
    vid = base.name
    if data["video_id"] != vid:
        errors.append(f"video_id={data['video_id']!r} 与目录 {vid!r} 不一致")
    spec_path = base / data["spec_file"]
    if not spec_path.exists():
        errors.append(f"spec_file 不存在: {data['spec_file']}")
    else:
        m = re.match(r"^spec/spec_v(\d{2,3})\.json$", data["spec_file"])
        if m:
            try:
                spec = read_json(spec_path)
                if spec.get("version") != int(m.group(1)):
                    errors.append("spec_file 文件名与 version 不一致")
            except Exception:
                pass
        actual = sha256_file(spec_path)
        if actual != data["spec_sha256"]:
            errors.append(
                f"spec_sha256 与当前 {data['spec_file']} 不一致（manifest={data['spec_sha256'][:12]}…, actual={actual[:12]}…）；spec 变更后需重新实现并更新 manifest"
            )
    if not (base / data["entry_html"]).exists():
        errors.append(f"entry_html 不存在: {data['entry_html']}")
    if not (base / data["rendered_video"]).exists():
        errors.append(f"rendered_video 不存在: {data['rendered_video']}")
    for key in ("entry_html", "rendered_video", "rendered_poster"):
        v = data.get(key)
        if v and ".." in v:
            errors.append(f"{key} 不允许包含 '..'")
    ph = find_placeholders(data)
    if ph:
        errors.append("manifest 存在未替换占位符: " + ", ".join(ph[:5]))
    return data


def validate_review_file(repo: Path, path: Path, errors, warnings):
    try:
        data = read_json(path)
    except Exception as exc:
        errors.append(f"JSON 解析失败: {exc}")
        return None
    schema_errors = validate_schema(data, load_schema(repo, "review"))
    if schema_errors:
        errors.extend(schema_errors)
        return None

    base = path.parent.parent  # videos/<vid>
    vid = base.name
    m = re.match(r"^review_s(\d{2,3})_i(\d{2,3})\.json$", path.name)
    if not m:
        errors.append("review 文件名必须为 review_sNN_iNN.json")
    else:
        if int(m.group(1)) != data["spec_version"]:
            errors.append(f"文件名 spec 版本 s{m.group(1)} 与 spec_version={data['spec_version']} 不一致")
        if int(m.group(2)) != data["impl_version"]:
            errors.append(f"文件名 impl 版本 i{m.group(2)} 与 impl_version={data['impl_version']} 不一致")
    if data["video_id"] != vid:
        errors.append(f"video_id={data['video_id']!r} 与目录 {vid!r} 不一致")
    expected_id = f"review_s{data['spec_version']:02d}_i{data['impl_version']:02d}"
    if data["review_id"] != expected_id:
        errors.append(f"review_id 应为 {expected_id!r}，实际为 {data['review_id']!r}")

    spec_path = base / data["spec_file"]
    spec = None
    if not spec_path.exists():
        errors.append(f"spec_file 不存在: {data['spec_file']}")
    else:
        if data["spec_file"] != f"spec/spec_v{data['spec_version']:02d}.json":
            errors.append("spec_file 与 spec_version 不对应")
        try:
            spec = read_json(spec_path)
            if spec.get("version") != data["spec_version"]:
                errors.append("spec_file 的 version 与 review.spec_version 不一致")
        except Exception:
            errors.append("spec_file 无法解析")
        actual_sha = sha256_file(spec_path)
        if data.get("reviewed_spec_sha256") and data["reviewed_spec_sha256"] != actual_sha:
            errors.append("reviewed_spec_sha256 与当前 spec 文件不一致")
        if spec is not None and data["spec_file"] == f"spec/spec_v{data['spec_version']:02d}.json":
            spec_ids = [s["shot_id"] for s in spec.get("shots", [])]
            review_ids = [s["shot_id"] for s in data["shots"]]
            dups = sorted({x for x in review_ids if review_ids.count(x) > 1})
            if dups:
                errors.append(f"review.shots 中 shot_id 重复: {dups}")
            missing = [x for x in spec_ids if x not in review_ids]
            extra = [x for x in review_ids if x not in spec_ids]
            if missing:
                errors.append(f"review 缺少镜头: {missing}")
            if extra:
                errors.append(f"review 多出 spec 中不存在的镜头: {extra}")

    manifest_path = base / data["impl_manifest"]
    manifest = None
    if not manifest_path.exists():
        errors.append(f"impl_manifest 不存在: {data['impl_manifest']}")
    else:
        merr, mwarn = [], []
        manifest = validate_manifest_file(repo, manifest_path, merr, mwarn)
        errors.extend([f"[manifest] {x}" for x in merr])
        if manifest:
            if manifest.get("impl_version") != data["impl_version"]:
                errors.append(f"manifest.impl_version={manifest.get('impl_version')} 与 review.impl_version={data['impl_version']} 不一致")
            if manifest.get("spec_file") != data["spec_file"]:
                errors.append("manifest.spec_file 与 review.spec_file 不一致")
            if manifest.get("video_id") != vid:
                errors.append("manifest.video_id 与 review 目录不一致")

    if not (base / data["render_file"]).exists():
        errors.append(f"render_file 不存在: {data['render_file']}")

    for si, sh in enumerate(data["shots"]):
        sp = f"shots[{si}]({sh['shot_id']})"
        dids = set()
        for di, dv in enumerate(sh["deviations"]):
            did = dv["deviation_id"]
            if did in dids:
                errors.append(f"{sp}.deviations[{di}]: deviation_id {did} 重复")
            dids.add(did)
            if dv["severity"] == "blocker" and data["overall"] == "accepted":
                errors.append(f"{sp}.deviations[{di}]: 存在 blocker 偏差但 overall=accepted")
        if data["overall"] == "accepted":
            if sh["verdict"] in ("major", "fail", "not_tested"):
                errors.append(f"{sp}: verdict={sh['verdict']} 与 overall=accepted 矛盾")
            if not sh["deviations"] and sh["verdict"] != "match":
                warnings.append(f"{sp}: verdict={sh['verdict']} 但没有任何 deviation 记录")
        for ei, ev in enumerate(sh.get("evidence", [])):
            for key in ("ref_frame", "impl_frame"):
                ref = ev.get(key)
                if ref and not (base / ref).exists():
                    warnings.append(f"{sp}.evidence[{ei}].{key} 文件不存在: {ref}")
    if data["overall"] in ("needs_revision", "blocked"):
        all_clean = all(s["verdict"] == "match" for s in data["shots"])
        if all_clean and not any(s["deviations"] for s in data["shots"]):
            warnings.append("overall 非 accepted 但所有镜头均为 match 且无偏差记录")
    ph = find_placeholders(data)
    if ph:
        errors.append("review 存在未替换占位符: " + ", ".join(ph[:6]))
    return data


def validate_any_file(repo: Path, path: Path):
    errors, warnings = [], []
    relp = rel(repo, path)
    name = path.name
    parent_name = path.parent.name
    if name == "meta.json" and path.parent.parent.name == "videos":
        validate_meta(repo, path, errors, warnings)
    elif parent_name == "spec" and re.match(r"^spec_v\d{2,3}\.json$", name):
        validate_spec_file(repo, path, errors, warnings)
    elif parent_name == "impl" and name == "build_manifest.json":
        validate_manifest_file(repo, path, errors, warnings)
    elif parent_name == "reviews" and re.match(r"^review_s\d{2,3}_i\d{2,3}\.json$", name):
        validate_review_file(repo, path, errors, warnings)
    elif parent_name == "templates" and name.endswith(".example.json"):
        try:
            data = read_json(path)
            kind = "spec" if name.startswith("spec") else "review" if name.startswith("review") else "manifest"
            errors.extend(validate_schema(data, load_schema(repo, kind)))
        except Exception as exc:
            errors.append(f"示例解析失败: {exc}")
    else:
        return None
    return relp, errors, warnings


def collect_repo_files(repo: Path):
    files = []
    vroot = repo / "videos"
    if vroot.is_dir():
        for vd in sorted([d for d in vroot.iterdir() if d.is_dir()], key=lambda p: p.name.lower()):
            files.append(vd / "meta.json")
            if (vd / "spec").is_dir():
                files += sorted((vd / "spec").glob("spec_v*.json"))
            if (vd / "impl" / "build_manifest.json").exists():
                files.append(vd / "impl" / "build_manifest.json")
            if (vd / "reviews").is_dir():
                files += sorted((vd / "reviews").glob("review_s*_i*.json"))
    tdir = repo / "templates"
    if tdir.is_dir():
        files += sorted(tdir.glob("*.example.json"))
    return [f for f in files if f.exists()]


def run_validation(repo: Path, include_examples=True):
    results = []
    files = collect_repo_files(repo)
    if not include_examples:
        files = [f for f in files if f.parent.name != "templates"]
    for f in files:
        r = validate_any_file(repo, f)
        if r:
            results.append(r)
    return results


# --------------------------------------------------------------------------
# 状态推导
# --------------------------------------------------------------------------

def _spec_versions(vdir: Path):
    items = []
    for p in sorted((vdir / "spec").glob("spec_v*.json")):
        m = re.match(r"^spec_v(\d{2,3})\.json$", p.name)
        if not m:
            continue
        try:
            data = read_json(p)
        except Exception:
            data = None
        items.append((int(m.group(1)), p, data))
    items.sort(key=lambda x: x[0])
    return items


def _reviews(vdir: Path):
    items = []
    rdir = vdir / "reviews"
    if rdir.is_dir():
        for p in sorted(rdir.glob("review_s*_i*.json")):
            m = re.match(r"^review_s(\d{2,3})_i(\d{2,3})\.json$", p.name)
            if not m:
                continue
            try:
                data = read_json(p)
            except Exception:
                data = None
            items.append((int(m.group(1)), int(m.group(2)), p, data))
    items.sort(key=lambda x: (x[0], x[1]))
    return items


def video_status(repo: Path, vdir: Path):
    meta = {}
    try:
        meta = read_json(vdir / "meta.json")
    except Exception:
        pass
    info = {
        "video_id": vdir.name,
        "title": meta.get("title", ""),
        "duration_s": meta.get("duration_s"),
        "fps": meta.get("fps"),
        "width": meta.get("width"),
        "height": meta.get("height"),
        "spec": None,
        "build": None,
        "review": None,
        "frames": 0,
        "renders": 0,
        "next": "",
    }
    fdir = vdir / "frames"
    if fdir.is_dir():
        info["frames"] = len([p for p in fdir.rglob("*") if p.is_file() and p.name != ".gitkeep"])
    rdir = vdir / "renders"
    if rdir.is_dir():
        info["renders"] = len([p for p in rdir.glob("*.mp4") if p.is_file()])

    specs = _spec_versions(vdir)
    latest = None
    if specs:
        ver, spath, sdata = specs[-1]
        if sdata is not None:
            latest = {
                "version": ver,
                "path": rel(repo, spath),
                "status": sdata.get("status"),
                "shots": len(sdata.get("shots", [])),
                "sha256": sha256_file(spath),
                "title": sdata.get("summary", "")[:60],
            }
        else:
            latest = {"version": ver, "path": rel(repo, spath), "status": "invalid", "shots": 0, "sha256": ""}
    info["spec"] = latest

    manifest_path = vdir / "impl" / "build_manifest.json"
    manifest = None
    if manifest_path.exists():
        try:
            manifest = read_json(manifest_path)
        except Exception:
            manifest = None
    if manifest:
        info["build"] = {
            "impl_version": manifest.get("impl_version"),
            "spec_file": manifest.get("spec_file"),
            "spec_sha256_ok": bool(latest and manifest.get("spec_sha256") == latest["sha256"]),
            "rendered_video": manifest.get("rendered_video"),
            "rendered_at": manifest.get("rendered_at"),
        }

    reviews = _reviews(vdir)
    matched_review = None
    if latest and manifest and manifest.get("spec_sha256") == latest["sha256"]:
        for sv, iv, rpath, rdata in reviews:
            if rdata and sv == latest["version"] and iv == manifest.get("impl_version"):
                matched_review = {
                    "id": rdata.get("review_id"),
                    "overall": rdata.get("overall"),
                    "path": rel(repo, rpath),
                    "impl_version": iv,
                    "open_deviations": sum(
                        1 for sh in rdata.get("shots", []) for dv in sh.get("deviations", [])
                    ),
                }
        # 同一 spec + impl 若有多份，取最后一份
    if matched_review:
        info["review"] = matched_review
    elif reviews:
        sv, iv, rpath, rdata = reviews[-1]
        if rdata:
            info["review"] = {
                "id": rdata.get("review_id"),
                "overall": rdata.get("overall"),
                "path": rel(repo, rpath),
                "impl_version": iv,
                "open_deviations": sum(1 for sh in rdata.get("shots", []) for dv in sh.get("deviations", [])),
                "stale": True,
            }

    # 下一步动作推导（角色 → 动作）
    if latest is None:
        info["next"] = f"analyst → 执行 new-spec --video {vdir.name}，产出 spec_v01 并锁定"
    elif latest["status"] == "draft":
        info["next"] = f"analyst → 补全 spec_v{latest['version']:02d}，将 status 设为 locked，validate 后 submit"
    elif latest["status"] in ("locked", "superseded"):
        built_for_latest = bool(manifest and manifest.get("spec_sha256") == latest["sha256"] and (vdir / str(manifest.get("rendered_video", ""))).exists())
        if not built_for_latest:
            if manifest:
                info["next"] = f"builder → spec 已更新为 v{latest['version']:02d}（或产物缺失），按新版本实现/重渲染并更新 impl/build_manifest.json"
            else:
                info["next"] = f"builder → 按 {latest['path']} 实现并渲染，写入 impl/build_manifest.json"
        elif not matched_review:
            info["next"] = f"builder → 对 spec v{latest['version']:02d} / impl v{manifest['impl_version']:02d} 做逐镜对照，生成 review 并 submit"
        elif matched_review["overall"] == "accepted":
            info["next"] = f"done → {matched_review['id']} 已验收，可归档本轮"
        else:
            info["next"] = f"analyst → 读取 {matched_review['path']}，按偏差清单修订 spec_v{latest['version'] + 1:02d}（addresses_review={matched_review['id']}）并 submit"
    return info


def cmd_status(repo: Path, args):
    vdirs = _video_dirs(repo)
    infos = [video_status(repo, d) for d in vdirs]
    if args.video:
        infos = [i for i in infos if i["video_id"] == args.video]
        if not infos:
            print(f"未找到视频目录: {args.video}")
            return 1
    if args.json:
        print(json.dumps(infos, ensure_ascii=False, indent=2))
        return 0
    if not infos:
        print("videos/ 下没有登记的视频。用 add-video 登记，或检查是否在正确仓库。")
        return 1
    for i in infos:
        spec = i["spec"]
        print(f"\n[{i['video_id']}] {i['title']}  |  {i['duration_s']}s · {i['fps']}fps · {i['width']}x{i['height']}")
        if spec:
            print(f"  spec   : v{spec['version']:02d} {spec['status']} · {spec['shots']} 镜 · sha {spec['sha256'][:8]}  ({spec['path']})")
        else:
            print("  spec   : 无")
        print(f"  frames : {i['frames']} 张  |  renders: {i['renders']} 个 mp4")
        if i["build"]:
            b = i["build"]
            flag = "匹配当前 spec" if b["spec_sha256_ok"] else "与当前 spec 不一致"
            print(f"  build  : impl v{b['impl_version']:02d} · {b['spec_file']} · {flag} · 视频 {b['rendered_video']}")
        else:
            print("  build  : 无")
        if i["review"]:
            r = i["review"]
            extra = "（旧版/过期）" if r.get("stale") else ""
            print(f"  review : {r['id']} · overall={r['overall']} · 偏差条目 {r['open_deviations']} {extra}  ({r['path']})")
        else:
            print("  review : 无")
        print(f"  next   : {i['next']}")
    return 0


# --------------------------------------------------------------------------
# 脚手架命令
# --------------------------------------------------------------------------

def _agent_name(args):
    return getattr(args, "agent", None) or os.environ.get("MG_AGENT") or "analyst-agent"


def cmd_new_spec(repo: Path, args):
    vdir = repo / "videos" / args.video
    if not (vdir / "meta.json").exists():
        print(f"错误: 找不到 videos/{args.video}/meta.json")
        return 1
    meta = read_json(vdir / "meta.json")
    specs = _spec_versions(vdir)
    latest = specs[-1] if specs else None
    version = args.version if args.version else (latest[0] + 1 if latest else 1)
    if version < 1:
        print("错误: --version 必须 >= 1")
        return 1
    out = vdir / "spec" / f"spec_v{version:02d}.json"
    if out.exists():
        print(f"错误: {rel(repo, out)} 已存在。协议规定旧版本只读不可覆盖，请递增版本。")
        return 1
    now = now_iso()
    agent = _agent_name(args)
    machine = args.machine or platform.node()
    if latest and latest[2] is not None:
        data = copy.deepcopy(latest[2])
        data["version"] = version
        data["status"] = "draft"
        data["created_at"] = now
        data["updated_at"] = now
        data["revision_notes"] = "TODO: 写明相对上一版的修改点"
        data["author"] = {"role": "analyst", "agent": agent, "machine": machine, "updated_at": now}
        reviews = _reviews(vdir)
        if reviews:
            data["addresses_review"] = f"review_s{reviews[-1][0]:02d}_i{reviews[-1][1]:02d}"
        else:
            data.pop("addresses_review", None)
    else:
        dur = float(meta.get("duration_s", 1.0))
        data = {
            "schema_version": SCHEMA_VERSION,
            "spec_id": f"{args.video}-spec",
            "video_id": args.video,
            "version": version,
            "status": "draft",
            "author": {"role": "analyst", "agent": agent, "machine": machine, "updated_at": now},
            "created_at": now,
            "updated_at": now,
            "summary": "TODO: 一句话概括本片结构、节奏与收尾",
            "global": {
                "concept": "TODO: 创意概念与叙事主线",
                "narrative_arc": "TODO: 起承转合",
                "visual_style": "TODO: 美术风格、线条/描边/阴影/质感",
                "palette": [{"name": "primary", "hex": "#FFFFFF", "usage": "TODO: 主色用途"}],
                "typography": [],
                "color_script": "TODO: 色彩随叙事的变化",
                "audio_notes": "TODO: 音乐节拍/音效/人声卡点（可选）",
                "replication_target": "HTML + CSS + GSAP",
                "must_have": [],
                "out_of_scope": []
            },
            "shots": [
                {
                    "shot_id": "S01",
                    "title": "TODO: 镜头标题",
                    "start_s": 0,
                    "end_s": round(dur, 3),
                    "scene": {"description": "TODO: 画面描述", "background_colors": []},
                    "transition_in": {"type": "cut", "duration_s": 0},
                    "focus": "TODO",
                    "elements": [],
                    "motion_summary": "TODO: 什么在动、何时动、怎么停",
                    "keyframes": [],
                    "acceptance": [],
                    "open_questions": []
                }
            ],
            "extensions": {}
        }
    write_json(out, data)
    print(f"已生成骨架: {rel(repo, out)}")
    print(f"下一步：补全内容 → python tools/mgctl.py validate {rel(repo, out)} → 锁定(status=locked) → submit")
    return 0


def cmd_new_review(repo: Path, args):
    vdir = repo / "videos" / args.video
    if not (vdir / "meta.json").exists():
        print(f"错误: 找不到 videos/{args.video}/meta.json")
        return 1
    specs = _spec_versions(vdir)
    if not specs:
        print(f"错误: videos/{args.video}/spec/ 下没有 spec，无法生成 review")
        return 1
    sv = args.spec_version or specs[-1][0]
    spec_path = vdir / "spec" / f"spec_v{sv:02d}.json"
    if not spec_path.exists():
        print(f"错误: {rel(repo, spec_path)} 不存在")
        return 1
    try:
        spec = read_json(spec_path)
    except Exception as exc:
        print(f"错误: spec 解析失败: {exc}")
        return 1
    manifest_path = vdir / "impl" / "build_manifest.json"
    iv = args.impl_version
    if not iv:
        if manifest_path.exists():
            try:
                iv = int(read_json(manifest_path).get("impl_version", 1))
            except Exception:
                iv = 1
        else:
            iv = 1
    out = vdir / "reviews" / f"review_s{sv:02d}_i{iv:02d}.json"
    if out.exists():
        print(f"错误: {rel(repo, out)} 已存在；review 只增不改，请提升 impl_version 或保留即可")
        return 1
    now = now_iso()
    agent = getattr(args, "agent", None) or os.environ.get("MG_AGENT") or "builder-agent"
    data = {
        "schema_version": SCHEMA_VERSION,
        "review_id": f"review_s{sv:02d}_i{iv:02d}",
        "video_id": args.video,
        "spec_version": sv,
        "impl_version": iv,
        "spec_file": f"spec/spec_v{sv:02d}.json",
        "reviewed_spec_sha256": sha256_file(spec_path),
        "impl_manifest": "impl/build_manifest.json",
        "render_file": f"renders/{args.video}_impl_v{iv:02d}.mp4",
        "reviewer": {"role": "builder", "agent": agent, "machine": platform.node(), "created_at": now},
        "created_at": now,
        "overall": "needs_revision",
        "summary": "TODO: 一句话总体结论",
        "top_priorities": [],
        "metrics": {"method": "TODO: 对照方法（抽帧/像素差/能量包络等）", "notes": ""},
        "shots": [{"shot_id": s["shot_id"], "verdict": "not_tested", "deviations": []} for s in spec.get("shots", [])],
        "open_questions": []
    }
    write_json(out, data)
    print(f"已生成骨架: {rel(repo, out)}（{len(data['shots'])} 镜）")
    print(f"下一步：补齐逐镜 verdict 与 deviations → validate → submit")
    return 0


def cmd_add_video(repo: Path, args):
    vid = args.id
    if not re.match(r"^[a-z0-9][a-z0-9-]{1,39}$", vid):
        print("错误: --id 只能用小写字母/数字/连字符，2-40 字符")
        return 1
    src = Path(args.source).expanduser()
    if not src.is_file():
        print(f"错误: 源视频不存在: {src}")
        return 1
    vdir = repo / "videos" / vid
    if (vdir / "meta.json").exists():
        print(f"错误: videos/{vid} 已存在")
        return 1
    for sub in ["source", "spec", "frames", "prompts", "impl", "renders", "reviews"]:
        (vdir / sub).mkdir(parents=True, exist_ok=True)
        (vdir / sub / ".gitkeep").write_text("", encoding="utf-8")
    dest_name = args.name or re.sub(r"[^A-Za-z0-9._-]+", "_", src.name)
    dest = vdir / "source" / dest_name
    shutil.copy2(src, dest)
    duration = args.duration
    fps = args.fps
    width = args.width
    height = args.height
    frames = None
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        p = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,r_frame_rate,nb_frames,duration:format=duration", "-of", "json", str(dest)],
            capture_output=True, text=True, timeout=60
        )
        if p.returncode == 0:
            try:
                j = json.loads(p.stdout)
                st = (j.get("streams") or [{}])[0]
                fmt = j.get("format") or {}
                width = width or st.get("width")
                height = height or st.get("height")
                if fps is None and st.get("r_frame_rate"):
                    num, _, den = st["r_frame_rate"].partition("/")
                    fps = round(float(num) / float(den or 1), 3)
                if duration is None:
                    dv = st.get("duration") or fmt.get("duration")
                    if dv is not None:
                        duration = round(float(dv), 3)
                if st.get("nb_frames") and str(st["nb_frames"]).isdigit():
                    frames = int(st["nb_frames"])
            except Exception:
                pass
    missing = [k for k, v in {"duration": duration, "fps": fps, "width": width, "height": height}.items() if v is None]
    if missing:
        print(f"错误: 无法探测 {missing}（缺少 ffprobe 或探测失败），请显式传 --duration/--fps/--width/--height")
        return 1
    meta = {
        "schema_version": SCHEMA_VERSION,
        "video_id": vid,
        "title": args.title,
        "slug": vid,
        "source_file": f"source/{dest_name}",
        "source_original_name": src.name,
        "sha256": sha256_file(dest),
        "duration_s": float(duration),
        "fps": fps,
        "frame_count": frames,
        "width": int(width),
        "height": int(height),
        "usage": "reference-only",
        "notes": args.notes or ""
    }
    write_json(vdir / "meta.json", meta)
    print(f"已登记视频 {vid}: {rel(repo, vdir)}")
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


# --------------------------------------------------------------------------
# Git 同步
# --------------------------------------------------------------------------

def _git_has_origin(repo: Path) -> bool:
    return git(repo, "remote", "get-url", "origin").returncode == 0


def _rebase_in_progress(repo: Path) -> bool:
    gitdir = git(repo, "rev-parse", "--git-dir")
    if gitdir.returncode != 0:
        return False
    gd = Path(gitdir.stdout.strip())
    if not gd.is_absolute():
        gd = repo / gd
    return (gd / "rebase-merge").exists() or (gd / "rebase-apply").exists()


def _abort_rebase_if_needed(repo: Path):
    if _rebase_in_progress(repo):
        git(repo, "rebase", "--abort")


def _unmerged_files(repo: Path):
    p = git(repo, "diff", "--name-only", "--diff-filter=U")
    return [x for x in p.stdout.splitlines() if x.strip()]


def _pull_rebase(repo: Path) -> bool:
    if not _git_has_origin(repo):
        print("提示: 未配置 origin，跳过拉取（仅本地模式）。")
        return True
    p = git(repo, "pull", "--rebase", "--autostash")
    if p.returncode == 0:
        out = (p.stdout or "").strip()
        if out and out != "Already up to date.":
            print("pull:", out.splitlines()[-1])
        return True
    print("pull 失败：")
    print((p.stderr or p.stdout).strip()[:1200])
    conflicts = _unmerged_files(repo)
    if conflicts:
        print("冲突文件：")
        for f in conflicts:
            print("  -", f)
    if _rebase_in_progress(repo):
        _abort_rebase_if_needed(repo)
        remaining = _unmerged_files(repo)
        if remaining:
            print("rebase 已回滚，但本地未提交改动与远端更新在同处冲突，工作区保留了冲突标记：")
            for f in remaining:
                print("  -", f)
            print("请手动编辑解决冲突（删除 <<<<<<< / ======= / >>>>>>> 标记并保留所需内容），再 validate / submit。")
        else:
            print("rebase 已自动回滚，工作区改动已恢复，未产生提交。请先手动同步/解决后再提交。")
    else:
        print("未进入 rebase（可能是网络或凭据问题），工作区保持原状，请稍后重试。")
    return False


def _commit_identity(repo: Path):
    name = git(repo, "config", "user.name").stdout.strip()
    email = git(repo, "config", "user.email").stdout.strip()
    return name, email


CONFLICT_MARKER_RE = re.compile(r"^(<{7}|={7}|>{7})(\s|$)", re.M)
TEXT_GUARD_SUFFIXES = {".md", ".json", ".py", ".html", ".htm", ".css", ".js", ".mjs", ".txt", ".yml", ".yaml"}


def _cached_guard(repo: Path) -> bool:
    raw = git(repo, "diff", "--cached", "--name-only", "-z")
    names = [n for n in raw.stdout.split("\0") if n]
    problems = []
    for n in names:
        p = repo / n
        if p.is_file():
            size_mb = p.stat().st_size / (1024 * 1024)
            if size_mb > MAX_FILE_MB:
                problems.append(f"{n} 体积 {size_mb:.1f} MB 超过 {MAX_FILE_MB} MB 上限（请转存外部并把链接写入 notes，或压缩/降码率）")
            if p.suffix.lower() in TEXT_GUARD_SUFFIXES and size_mb < 2:
                try:
                    text = p.read_text(encoding="utf-8", errors="replace")
                    if CONFLICT_MARKER_RE.search(text):
                        problems.append(f"{n} 含未解决的 Git 冲突标记（<<<<<<< / ======= / >>>>>>>），请先手动解决")
                except Exception:
                    pass
        if SECRET_RE.search(n):
            problems.append(f"{n} 疑似凭据文件，禁止入库")
    if not names:
        print("没有需要提交的变更。")
        return "empty"
    if problems:
        git(repo, "reset")
        print("提交中止，发现不合规文件：")
        for x in problems:
            print("  -", x)
        return "fail"
    return "ok"


def cmd_pull(repo: Path, args):
    if getattr(args, "abort", False):
        _abort_rebase_if_needed(repo)
        print("已尝试回滚未完成的 rebase。")
        return 0
    return 0 if _pull_rebase(repo) else 1


def cmd_push(repo: Path, args):
    if not _git_has_origin(repo):
        print("错误: 未配置 origin 远端，无法 push。")
        return 1
    p = git(repo, "push", "-u", "origin", "HEAD")
    if p.returncode != 0:
        print("push 失败：")
        print((p.stderr or p.stdout).strip()[:1500])
        return 1
    print((p.stderr or p.stdout).strip().splitlines()[-1] if (p.stdout or p.stderr).strip() else "pushed")
    return 0


def cmd_submit(repo: Path, args):
    if not _pull_rebase(repo):
        return 1
    results = run_validation(repo)
    blocking = [(p, e, w) for p, e, w in results if e]
    for p, e, w in results:
        if e or w:
            print_issues(p, e, w)
    if blocking:
        print(f"\n提交中止：{len(blocking)} 个文件校验未通过，请先修复。")
        return 1
    git(repo, "add", "-A")
    guard = _cached_guard(repo)
    if guard == "empty":
        return 0
    if guard == "fail":
        return 1
    msg = args.message.strip()
    if not msg:
        print("错误: -m 提交说明不能为空")
        return 1
    name, email = _commit_identity(repo)
    commit_args = ["commit", "-m", msg]
    if not name or not email:
        commit_args = [
            "-c", f"user.name={name or 'mg-agent'}",
            "-c", f"user.email={email or 'mg-agent@mg-replica.local'}",
            *commit_args,
        ]
    c = git(repo, *commit_args)
    if c.returncode != 0:
        print("commit 失败：")
        print((c.stderr or c.stdout).strip()[:1200])
        return 1
    print("commit:", (c.stdout or c.stderr).strip().splitlines()[0] if (c.stdout or c.stderr).strip() else "ok")
    return cmd_push(repo, args)


# --------------------------------------------------------------------------
# doctor / validate
# --------------------------------------------------------------------------

def cmd_doctor(repo, args):
    repo = repo or find_repo(args.repo)
    print("== <PROJECT> doctor ==")
    if not repo:
        print("FAIL: 未找到协作仓库（需要含 protocol/PROTOCOL.md 与 schema/）。可用 --repo 或环境变量 MG_REPLICA_REPO 指定。")
        return 1
    print("repo   :", repo)
    print("python :", sys.version.split()[0], "|", platform.system(), platform.node())
    ok = True
    for relp in REQUIRED_LAYOUT:
        exists = (repo / relp).exists()
        if relp != "ROUND.md" and not exists:
            ok = False
        print(f"  [{'OK' if exists else 'MISSING'}] {relp}")
    if git(repo, "rev-parse", "--is-inside-work-tree").returncode == 0:
        branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        remote = git(repo, "remote", "get-url", "origin").stdout.strip()
        dirty = len([x for x in git(repo, "status", "--porcelain").stdout.splitlines() if x.strip()])
        name, email = _commit_identity(repo)
        print(f"git    : branch={branch or '?'} | origin={remote or '(未配置)'} | 工作区变更 {dirty} 项")
        print(f"         identity={name or '(未设置，提交时将回退 mg-agent)'} <{email or 'mg-agent@mg-replica.local'}>")
        if not remote:
            print("         提示: 配置远端：git remote add origin <url> && git push -u origin HEAD")
    else:
        print("git    : 尚未初始化（可用 git init -b main && git add -A && git commit）")
    for tool in ("ffmpeg", "ffprobe"):
        p = shutil.which(tool)
        print(f"  [{'OK' if p else 'OPTIONAL-MISSING'}] {tool}: {p or '未在 PATH 中找到（仅影响抽帧/转码，不影响校验）'}")
    results = run_validation(repo)
    errs = sum(len(e) for _, e, _ in results)
    warns = sum(len(w) for _, _, w in results)
    print(f"validate: {len(results)} 个文件 | 错误 {errs} | 提示 {warns}")
    for p, e, w in results:
        if e:
            ok = False
            print_issues(p, e, w)
    return 0 if ok else 1


def cmd_validate(repo: Path, args):
    if args.paths:
        targets = []
        for raw in args.paths:
            p = Path(raw)
            if not p.is_absolute():
                p = (Path.cwd() / p).resolve() if (Path.cwd() / p).exists() else (repo / raw).resolve()
            if not p.exists():
                print(f"FAIL {raw}: 文件不存在")
                continue
            if p.is_dir():
                targets += collect_repo_files(p)
            else:
                targets.append(p)
        results = []
        file_errors = 0
        for p in targets:
            r = validate_any_file(repo, p)
            if r is None:
                print(f"SKIP {p}: 不是受支持的文件类型（需位于 spec/、impl/、reviews/ 或为 meta.json / *.example.json）")
                file_errors += 1
                continue
            results.append(r)
        for p, e, w in results:
            print_issues(p, e, w)
        errs = sum(len(e) for _, e, _ in results)
        warns = sum(len(w) for _, _, w in results)
        print(f"\n校验完成：{len(results)} 个文件，错误 {errs}，提示 {warns}")
        return 1 if (errs or file_errors) else 0
    results = run_validation(repo, include_examples=not args.no_examples)
    for p, e, w in results:
        print_issues(p, e, w)
    errs = sum(len(e) for _, e, _ in results)
    warns = sum(len(w) for _, _, w in results)
    print(f"\n校验完成：{len(results)} 个文件，错误 {errs}，提示 {warns}")
    return 1 if errs else 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(prog="mgctl.py", description="<PROJECT> 双机拆解/复刻协作工具")
    p.add_argument("--repo", help="协作仓库根目录（默认自动探测：当前目录向上 / <PROJECT_ROOT> / MG_REPLICA_REPO）")
    sub = p.add_subparsers(dest="cmd")

    sp = sub.add_parser("doctor", help="环境与仓库自检")
    sp.set_defaults(func=cmd_doctor)

    sp = sub.add_parser("status", help="查看每个视频的协作状态与下一步动作")
    sp.add_argument("--video", help="只看某个 video_id")
    sp.add_argument("--json", action="store_true", help="输出 JSON")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("new-spec", help="生成 spec 骨架（拆解端）")
    sp.add_argument("--video", required=True)
    sp.add_argument("--version", type=int, help="默认最新版 + 1")
    sp.add_argument("--agent", help="执行 Agent 名称，默认取 MG_AGENT 环境变量")
    sp.add_argument("--machine", help="机器标识，默认主机名")
    sp.set_defaults(func=cmd_new_spec)

    sp = sub.add_parser("new-review", help="生成 review 骨架（复刻端）")
    sp.add_argument("--video", required=True)
    sp.add_argument("--spec-version", type=int)
    sp.add_argument("--impl-version", type=int)
    sp.add_argument("--agent", help="执行 Agent 名称")
    sp.set_defaults(func=cmd_new_review)

    sp = sub.add_parser("add-video", help="登记新参考视频")
    sp.add_argument("--id", required=True)
    sp.add_argument("--title", required=True)
    sp.add_argument("--source", required=True)
    sp.add_argument("--name", help="仓库内文件名（默认安全化的原文件名）")
    sp.add_argument("--fps", type=float)
    sp.add_argument("--duration", type=float)
    sp.add_argument("--width", type=int)
    sp.add_argument("--height", type=int)
    sp.add_argument("--notes", default="")
    sp.set_defaults(func=cmd_add_video)

    sp = sub.add_parser("validate", help="校验 spec / review / manifest / meta")
    sp.add_argument("paths", nargs="*", help="要校验的文件或目录；省略则校验全仓库")
    sp.add_argument("--no-examples", action="store_true", help="全量校验时跳过 templates/ 示例")
    sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("pull", help="拉取远端（rebase）")
    sp.add_argument("--abort", action="store_true", help="回滚未完成的 rebase")
    sp.set_defaults(func=cmd_pull)

    sp = sub.add_parser("submit", help="校验 → pull → add → commit → push")
    sp.add_argument("-m", "--message", required=True, help="提交说明，如 'spec(<PROJECT>): v01 初版拆解'")
    sp.set_defaults(func=cmd_submit)

    sp = sub.add_parser("push", help="仅 push 已提交内容")
    sp.set_defaults(func=cmd_push)

    return p


def main(argv=None):
    _utf8_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_help()
        return 0
    repo = find_repo(args.repo)
    if args.cmd == "doctor":
        return cmd_doctor(repo, args)
    if repo is None:
        print("错误: 未找到 <PROJECT> 仓库。请在仓库内运行，或设置环境变量 MG_REPLICA_REPO / 传 --repo。")
        return 2
    try:
        return args.func(repo, args)
    except KeyboardInterrupt:
        print("\n已中断")
        return 130


if __name__ == "__main__":
    sys.exit(main())
