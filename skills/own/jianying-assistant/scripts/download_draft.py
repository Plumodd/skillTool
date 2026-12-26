#!/usr/bin/env python3
r"""剪映草稿下载脚本 - 把云端草稿同步到本机剪映草稿目录 (平台通用)

链路:
    get_draft 取文件列表 → 逐文件下载 → URL 素材本地化 → 触发剪映目录扫描

前置条件:
    1. 能访问 capcut-mate 服务(默认云端, 可用 CAPCUT_BASE_URL 覆盖)
    2. 本机已安装剪映专业版, 且至少启动过一次(草稿根目录由剪映创建)
       —— **非硬前置**: 未安装时不报错, 走降级导出(见下方「降级行为」)

草稿根目录的确定顺序(取到即止):
    --target_dir 参数 > 环境变量 CAPCUT_MATE_DRAFT_DIR > 自动探测剪映草稿目录
    其中"自动探测"优先采用**当前账户**在剪映「全局设置 → 草稿位置」记录的自定义路径
    (Windows: %LOCALAPPDATA%\JianyingPro\User Data\Config\globalSetting
     macOS  : <用户目录>/Movies/JianyingPro/User Data/Config/globalSetting 的 currentCustomDraftPath);
    该目录存在且可写就直接用, 不参与择优。只有它缺失或不可写时才回退到候选池
    (<用户目录>/AppData/Local/JianyingPro/User Data/Projects/com.lveditor.draft
     + 其他 Windows 账户的默认路径与设置里记录的位置)
    并按"真实草稿数"择优(避免剪映留下的空壳目录)。

降级行为(v1.3.0 起, 不会中断流程):
    三者都取不到剪映草稿目录时, **不报错退出**, 而是把草稿导出到
    `<当前工作目录>/capcut_draft_output/`, 返回 status="success_degraded" 且**退出码 0**。
    草稿内容完整; 用户装好剪映后用 --target_dir 重新执行本步骤即可让剪映看到它。

用法:
    python download_draft.py --draft_id 202503201148126f69a0a6
    python download_draft.py --draft_id xxx --target_dir "<剪映草稿目录>"
    python download_draft.py --draft_id xxx --output result.json

输出:
    stdout 打印单行 JSON 结果; 过程日志走 stderr。
    status 取值: success / success_degraded (均 exit 0) 或 error (exit 1)。
    ⚠️ 只要有文件下载失败即判 error —— 残缺草稿会让剪映打开后素材丢失，
       不能当成功交付（success_count / failure_count 会一并输出）。
"""

import argparse
import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _deps import JsonArgumentParser  # noqa: E402

# 注意: 这里【不】用 `from capcut_plugins.download_draft import ...`。
# capcut_plugins/__init__.py 会无条件 import 全部兄弟模块, 其中多个依赖第三方库 requests;
# 而本模块是纯标准库实现, 目的是"哪怕 requests 没装也能跑完最后一步"。
# 因此直接按文件路径加载, 绕开包 __init__ 的连带导入。
_HERE = os.path.dirname(os.path.abspath(__file__))
_MODULE_PATH = os.path.join(_HERE, "capcut_plugins", "download_draft.py")

_spec = importlib.util.spec_from_file_location("capcut_download_draft_plugin", _MODULE_PATH)
_plugin = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_plugin)
download_draft_handler = _plugin.handler


def main():
    parser = JsonArgumentParser(description="下载剪映草稿到本机剪映草稿目录")
    parser.add_argument("--draft_id", required=True, help="剪映草稿 ID(纯字符串, 不要填 URL)")
    parser.add_argument("--target_dir", default=None,
                        help="草稿根目录绝对路径; 不传则用 CAPCUT_MATE_DRAFT_DIR 或自动探测剪映目录")
    parser.add_argument("--output", default=None, help="可选: 把结果 JSON 同时写入该文件")
    args = parser.parse_args()

    print(f"[INFO] 开始下载草稿: {args.draft_id}", file=sys.stderr)
    result = download_draft_handler({"draft_id": args.draft_id, "target_dir": args.target_dir})

    logs = result.get("logs") or []
    if logs:
        print("[INFO] 下载日志:", file=sys.stderr)
        for entry in logs:
            level = str(entry.get("level", "log")).upper()
            print(f"  [{level}] {entry.get('message', '')}", file=sys.stderr)

    if result.get("success"):
        degraded = bool(result.get("degraded"))
        payload = {
            "status": "success_degraded" if degraded else "success",
            "draft_id": result.get("draft_id"),
            "draft_root": result.get("draft_root"),
            "draft_root_source": result.get("draft_root_source"),
            "degraded": degraded,
            "total": result.get("total"),
            "success_count": result.get("success_count"),
            "failure_count": result.get("failure_count"),
            "message": result.get("message"),
        }
        if degraded:
            print(
                "[WARN] 本机未检测到剪映草稿目录，草稿已降级导出到 "
                f"{result.get('draft_root')}（退出码仍为 0，不算失败）。\n"
                "       草稿内容完整；装好剪映专业版后，用 "
                "--target_dir \"<剪映草稿目录>\" 重新执行本步骤即可让剪映看到它。",
                file=sys.stderr,
            )
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="\n") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            payload["output_file"] = args.output
        print(json.dumps(payload, ensure_ascii=False))
        sys.exit(0)

    payload = {
        "status": "error",
        "draft_id": result.get("draft_id"),
        "error": result.get("error"),
        # 部分失败时带上计数与落点，便于判断是"全没下下来"还是"缺了几个文件"
        "draft_root": result.get("draft_root"),
        "total": result.get("total"),
        "success_count": result.get("success_count"),
        "failure_count": result.get("failure_count"),
    }
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        payload["output_file"] = args.output
    print(json.dumps(payload, ensure_ascii=False))
    sys.exit(1)


def cli():
    """命令行入口：统一退出码与错误输出契约。

    - success / success_degraded：stdout 打印单行 JSON，退出码 0
    - error：stdout 打印 {"status":"error",...}，stderr 打印原因，退出码 1
    """
    try:
        main()
    except SystemExit:
        raise
    except KeyboardInterrupt:
        print(json.dumps({"status": "error", "error": "用户中断"}, ensure_ascii=False))
        print("[ERROR] 已中断", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        print(f"[ERROR] 草稿下载失败：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(cli())
