#!/usr/bin/env python3
"""
upload_asset.py — 把本地图片上传为公网 URL（生成前调用，URL 直接写入入口 HTML）。

用法：
    python3 upload_asset.py <文件绝对路径> [<文件绝对路径> ...]

输出：每个文件一行 `<文件路径>\t<URL>`，写到 stdout；进度与错误写 stderr。

上传经 host 的 `workspace.upload` IPC（与 pptx skill merge_slides.py 同一 uploader/auth
链路），URL 取值 resource_uri → material_cdn_url → material_url。拿到 URL 后按
远程图片规则写入 HTML（data-image 字面量 + 运行时赋值），处理方式与 ImageSearch
图完全一致。上传失败即硬失败（与 pptx 同一语义），无本地路径降级：由 agent
重试，仍失败则该槽位按图片资产降级规则承接并如实说明。

退出码：0 = 全部成功；1 = 任一文件上传失败（已成功的行仍会输出）；2 = 用法错误。
"""
import sys
from pathlib import Path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".avif", ".ico"}


def upload_to_url(local_path: str) -> str:
    from qwen_agent_skill_sdk import ctx  # 懒加载：用法错误时不引入
    res = ctx.call_tool("workspace.upload", {"file_path": local_path})
    if not isinstance(res, dict):
        raise RuntimeError(f"workspace.upload 返回非预期结构: {str(res)[:200]}")
    url = res.get("resource_uri") or res.get("material_cdn_url") or res.get("material_url")
    if not url:
        raise RuntimeError(f"workspace.upload 未返回可用 URL: {res}")
    return url


def main() -> int:
    files = sys.argv[1:]
    if not files:
        print("用法：python3 upload_asset.py <文件绝对路径> [<文件绝对路径> ...]", file=sys.stderr)
        return 2

    failed = 0
    for raw in files:
        p = Path(raw)
        if not p.is_file():
            print(f"❌ 文件不存在：{raw}", file=sys.stderr)
            failed += 1
            continue
        if p.suffix.lower() not in IMAGE_EXTS:
            print(f"❌ 非图片文件（仅支持 {'/'.join(sorted(e[1:] for e in IMAGE_EXTS))}）：{raw}",
                  file=sys.stderr)
            failed += 1
            continue
        try:
            url = upload_to_url(str(p.resolve()))
        except Exception as e:  # noqa: BLE001 —— 失败逐个报告，由 agent 决定降级
            print(f"❌ 上传失败：{raw}（{e}）", file=sys.stderr)
            failed += 1
            continue
        print(f"{raw}\t{url}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
