#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把分段 JSON 批量生成规范的五段式提示词、分镜表与一键复制文本。

    python prompt_pack.py segments.json --out 04_提示词
    python prompt_pack.py --example segments.json

JSON 结构见 assets/分段提示词示例.json。缺字段默认警告，--strict 直接失败。
"""

from __future__ import annotations

import argparse, json, re, sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

FIELDS = ("subject", "action", "camera", "light", "negative")
LABELS = {"subject": "主体与场景", "action": "动作与时间轴", "camera": "运镜",
          "light": "环境与光线", "negative": "剥离项"}


def compose(seg: dict) -> str:
    parts = []
    for key in FIELDS:
        val = (seg.get(key) or "").strip()
        parts.append(f"【{LABELS[key]}】{val}")
    return "\n\n".join(parts)


def safe(name: str) -> str:
    return re.sub(r"[\\/:*?\"<>|\s]+", "_", name).strip("_") or "seg"


def write_segment(out: Path, seg: dict, spec: dict) -> Path:
    sid = safe(str(seg.get("id", "S1")))
    sname = safe(str(seg.get("name", ""))) if seg.get("name") else ""
    path = out / f"提示词_{sid}{('_' + sname) if sname else ''}_v01.md"
    text = compose(seg)
    md = [
        f"# {sid} · {seg.get('name', '')}".rstrip(" ·"),
        "",
        "| 项 | 值 |",
        "|---|---|",
        f"| 时长 | {seg.get('duration', spec.get('segment_sec', ''))} s |",
        f"| 比例 / 分辨率 | {spec.get('ratio', '')} / {spec.get('resolution', '')} |",
        f"| 模型 | {spec.get('model', '')} |",
        f"| 首帧 | {seg.get('first_frame', '')} |",
        "",
        "## 五段式提示词",
        "",
        text,
        "",
        "## 一键复制",
        "",
        "```text",
        text,
        "```",
        "",
        "> 提交前核对：时长、比例、参考图张数、额度；提交后把 generationId 抄进资产台账。",
        "",
    ]
    path.write_text("\n".join(md), encoding="utf-8")
    return path


def write_storyboard(out: Path, data: dict) -> Path:
    spec = data.get("spec", {})
    rows = ["| 段 | 时长 | 画面内容 | 主体动作 | 机位·运镜 | 光线影调 | 首帧 |",
            "|---|---|---|---|---|---|---|"]
    for seg in data.get("segments", []):
        rows.append("| {id} | {dur}s | {sub} | {act} | {cam} | {light} | {ff} |".format(
            id=seg.get("id", ""), dur=seg.get("duration", spec.get("segment_sec", "")),
            sub=str(seg.get("subject", "")).replace("|", "／"),
            act=str(seg.get("action", "")).replace("|", "／"),
            cam=str(seg.get("camera", "")).replace("|", "／"),
            light=str(seg.get("light", "")).replace("|", "／"),
            ff=seg.get("first_frame", "")))
    md = [f"# 分镜表 · {data.get('project', '')}", "",
          f"- 总长：{spec.get('total_sec', '')} s ｜ 单段：{spec.get('segment_sec', '')} s ｜ "
          f"画幅：{spec.get('ratio', '')} {spec.get('resolution', '')}",
          f"- 模型：{spec.get('model', '')}", "", *rows, ""]
    p = out / "分镜表.md"
    p.write_text("\n".join(md), encoding="utf-8")
    return p


def main() -> int:
    ap = argparse.ArgumentParser(description="批量生成五段式提示词包")
    ap.add_argument("input", nargs="?", help="分段 JSON")
    ap.add_argument("--out", default="04_提示词")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--example", help="写出示例 JSON 后退出")
    a = ap.parse_args()

    if a.example:
        src = Path(__file__).resolve().parent.parent / "assets" / "分段提示词示例.json"
        Path(a.example).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"示例已写入：{a.example}")
        return 0

    if not a.input:
        ap.print_help()
        return 2

    data = json.loads(Path(a.input).read_text(encoding="utf-8"))
    segs = data.get("segments") or []
    if not segs:
        print("[错误] segments 为空", file=sys.stderr)
        return 2

    problems = []
    for seg in segs:
        for key in FIELDS:
            if not str(seg.get(key, "")).strip():
                problems.append(f"{seg.get('id', '?')}: 缺少 {key}")
    if problems:
        for item in problems:
            print(f"[{'错误' if a.strict else '警告'}] {item}", file=sys.stderr)
        if a.strict:
            return 1

    out = Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    files = [write_segment(out, seg, data.get("spec", {})) for seg in segs]
    board = write_storyboard(out, data)

    all_txt = out / "一键复制_全部.txt"
    all_txt.write_text("\n\n".join(f"### {s.get('id', '')} {s.get('name', '')}\n\n{compose(s)}"
                                   for s in segs), encoding="utf-8")

    print(f"输出目录：{out.resolve()}")
    for f in files:
        print(f"  + {f.name}")
    print(f"  + {board.name}\n  + {all_txt.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
