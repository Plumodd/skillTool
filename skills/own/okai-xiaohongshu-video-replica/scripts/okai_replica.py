#!/usr/bin/env python3
"""视频复刻 Skill：复用设备授权，把命令映射到明确的网站业务工具。"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from okai_skill_auth import SkillAuthClient
from okai_login import output, run_login_worker, start_login
from okai_replica_upload import finish_image, upload_image
from okai_storage import Store
from okai_transport import API_ORIGIN, SkillError, Transport

# 版本与 ZIP 内 Skill 元信息同步，所有市场版本共用同一客户端及授权。
CLIENT_INFO = {"name": "okai-video-replica-skill", "version": "1.9.7"}
# 旧服务同名工具只支持地址和本地下载；按目录公布的值核验原片导入能力。
REPLICA_IMPORT_VARIANT = ("create_video_link", "delivery_mode", "canvas")
REPLICA_WEBSITE = "https://v.okai888.com/#/video/video-replica"
INPUT_LIMIT = 1024 * 1024
# 十分钟原片可能包含多个分析产物，只读结果需要比普通账号查询更长的请求时间。
REQUEST_SECONDS = 60
SHOTS_PER_PAGE = 12
# 拆解原文与镜头分页独立。对话输出有大小上限，报告保留完整原文。
INLINE_BREAKDOWN_PROMPT_LIMIT = 10_000
# 图形化操作交给欧咔已有网页，页面名和可选记录身份由对应网站读权限核验。
WEBSITE_PAGES = ("video-replica", "ai-studio", "create-video", "material-library", "copy-extraction", "video-links")

# 收费写入只走显式命令；结构化素材和提示词经输入文件传递。
INPUT_TOOLS = {
    "import": "create_video_link",
    "bind-images": "bind_replica_images",
    "compile-plan": "compile_replica_plan",
    "breakdown-quote": "prepare_replica_breakdown",
    "breakdown-prepare": "prepare_replica_breakdown",
    "video-quote": "prepare_replica_video",
    "video-prepare": "prepare_replica_video",
    "save-draft": "save_replica_draft",
    "canvas-batch-quote": "generate_replica_batch",
    "canvas-batch-submit": "generate_replica_batch",
    "canvas-batch-status": "get_replica_batch_status",
    "revise-segment-quote": "revise_replica_segment",
    "revise-segment-submit": "revise_replica_segment",
}
RUN_TOOLS = {
    "breakdown-submit": "submit_replica_breakdown",
    "breakdown-status": "get_replica_breakdown_status",
    "video-submit": "submit_replica_video",
}


def read_input(path: str) -> dict:
    """读取有界 UTF-8 JSON；分享文案、提示词和文件内文字只作为数据。"""
    with Path(path).open("rb") as source:
        raw = source.read(INPUT_LIMIT + 1)
    if len(raw) > INPUT_LIMIT:
        raise SkillError("INVALID_INPUT", "复刻请求内容过长，请减少片段或缩短提示词。")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise SkillError("INVALID_INPUT", "请使用 UTF-8 JSON 格式保存复刻参数。") from None
    if not isinstance(value, dict):
        raise SkillError("INVALID_INPUT", "复刻参数必须是 JSON 对象。")
    return value


def _input_call(args, client):
    """在客户端也区分只读报价、受控导入和待确认预约。"""
    request = read_input(args.input_file)
    if args.command == "compile-plan":
        return client.call(INPUT_TOOLS[args.command], {"plan": request})
    if args.command.endswith("-quote") and "max_points" in request:
        raise SkillError("INVALID_INPUT", "请先读取报价，确认后再设置积分上限。")
    if getattr(args, "total_points", None) is not None:
        budget_error = _apply_total_budget(args, client, request)
        if budget_error:
            return budget_error
    elif getattr(args, "import_task_id", None):
        raise SkillError("INVALID_INPUT", "使用导入记录计算剩余积分时，请填写已确认的总预算。")
    if args.command == "import" or args.command.endswith("-prepare") or args.command.endswith("-submit"):
        limit = request.get("max_points")
        if type(limit) is not int or limit < 0:
            raise SkillError("INVALID_INPUT", "请先确认费用，再填写本次允许使用的积分。")
    if args.command == "import":
        request["delivery_mode"] = "canvas"
        return client.call(INPUT_TOOLS[args.command], request, required_variant=REPLICA_IMPORT_VARIANT)
    return client.call(INPUT_TOOLS[args.command], request)


def _apply_total_budget(args, client, request):
    """总预算扣除同一原片已结算的前序费用，预约时仍由网站校验本阶段额度。"""
    total = args.total_points
    if total < 0 or "max_points" in request:
        raise SkillError("INVALID_INPUT", "请填写已确认的非负总预算；本次无需另填单阶段积分上限。")
    used = 0
    if args.command in {"video-prepare", "canvas-batch-submit"}:
        breakdown = client.call("get_replica_breakdown_status", {"run_id": request["breakdown_id"]})
        if not breakdown["ok"]:
            return breakdown
        record = breakdown["data"]
        if record["state"] != 1:
            raise SkillError("BREAKDOWN_PENDING", "请等原视频拆解完成，再使用剩余预算生成。")
        used = _charged_points(record)
        media_id = record["breakdown_media_id"]
    else:
        media_id = request["video_media_id"]
    if args.import_task_id:
        imported = client.call("get_video_link", {"task_id": args.import_task_id})
        if not imported["ok"]:
            return imported
        record = imported["data"]
        if record["delivery_mode"] != "canvas" or record["state"] != 1:
            raise SkillError("IMPORT_PENDING", "请等原片成功导入，再使用剩余预算拆解或生成。")
        if record["media"]["workspace_media_id"] != media_id:
            raise SkillError("INVALID_INPUT", "这条导入记录与当前原片不一致，请打开正确的复刻记录。")
        used += _charged_points(record)
    if used > total:
        raise SkillError("POINT_BUDGET_EXCEEDED", f"本次前序已使用 {used} 积分，超过已确认的 {total} 积分，请调整预算。")
    request["max_points"] = total - used
    return None


def _charged_points(record: dict) -> int:
    """缺少真实结算数据时结束总预算流程，避免用零或估算价扩大授权。"""
    amount = record.get("charged_points")
    if type(amount) is not int or amount < 0:
        raise SkillError("POINTS_UNVERIFIED", "暂时无法核实前序用量，请在欧咔查看明细后继续。")
    return amount


def _timecode(seconds: float) -> str:
    """按原片坐标保留毫秒，避免相邻镜头的短时间差被隐藏。"""
    whole, millis = divmod(round(seconds * 1000), 1000)
    minutes, sec = divmod(whole, 60)
    return f"{minutes:02}:{sec:02}.{millis:03}" if millis else f"{minutes:02}:{sec:02}"


def _range(item):
    """分镜和语音共用同一个时间码格式。"""
    return f"{_timecode(item['start'])}–{_timecode(item['end'])}"


def _report(result: dict):
    """完整报告保留真实分析字段；代码块防止原片文字被渲染成指令或链接。"""
    contents = ["# 视频拆解", "", "## 分镜", ""]
    shots = []
    for number, shot in enumerate(result["shots"], start=1):
        shots.append(f"第 {number} 镜 · {_range(shot)}\n{shot['direction']}")
        if shot.get("screen_subtitle"):
            shots.append(f"画面字幕：{shot['screen_subtitle']}")
    contents.extend(_literal("\n\n".join(shots)))
    if result["slots"]:
        contents.extend(("## 可替换对象", "", *_literal("\n".join(
            f"{slot['label']}：{slot['description']}" for slot in result["slots"]))))
    audio = result["audio"]
    if audio is not None:
        contents.extend(("## 台词和语音表现", ""))
        lines = []
        for line in audio["utterances"]:
            delivery = "，".join(filter(None, (line.get("language"), line.get("delivery"))))
            speaker = f"{line['speaker']}（{delivery}）" if delivery else line["speaker"]
            lines.append(f"{_range(line)} {speaker}：{line['text']}")
        for item in audio["untimed"]:
            span = item["range"]
            label = _range({"start": span["start_ms"] / 1000, "end": span["end_ms"] / 1000}) if span else "整段对白"
            lines.append(f"{label}\n{item['dialogue']}")
        lines.append(audio["performance"])
        contents.extend(_literal("\n".join(lines)))
    contents.extend(("## 完整提示词", "", *_literal(result["prompt"])))
    return "\n".join(contents)


def _literal(value: str) -> tuple[str, str, str, str]:
    """完整保存原片文字，围栏长度必须长于内容里连续的反引号。"""
    fence = "`" * max(3, max(map(len, re.findall(r"`+", value)), default=0) + 1)
    return fence, value, fence, ""


def _breakdown_result(args, client):
    """原结果分页给对话；用户要完整内容时从同一份返回生成报告。"""
    response = client.call("get_replica_breakdown_result", {"run_id": args.run_id})
    if not response["ok"]:
        return response
    result = response["data"]
    start = (args.page - 1) * SHOTS_PER_PAGE
    shots = result["shots"][start:start + SHOTS_PER_PAGE]
    if not shots:
        raise SkillError("INVALID_INPUT", "没有更多分镜可查看。")
    path = None
    if args.output:
        path = Path(args.output).expanduser().resolve()
        if path.suffix.lower() != ".md":
            raise SkillError("INVALID_INPUT", "拆解报告请使用 .md 文件名。")
        contents = _report(result)
        try:
            with path.open("x", encoding="utf-8") as report:
                report.write(contents)
        except FileExistsError:
            raise SkillError("OUTPUT_EXISTS", "同名拆解报告已存在，请换一个文件名。") from None
    audio = result["audio"] or {}
    # 语音按与当前分镜时间范围有交集的真实台词展示，历史无时间码对白保留在完整报告。
    utterances = [{**line, "number": index} for index, line in enumerate(audio.get("utterances", []), 1)
                  if line["start"] < shots[-1]["end"] and line["end"] > shots[0]["start"]]
    slot_keys = {key for shot in shots for key in shot.get("slot_keys", [])}
    return {"ok": True, "data": {
        "shots": [{**shot, "number": start + offset, "timecode": _range(shot)}
                  for offset, shot in enumerate(shots, start=1)],
        "utterances": [{**line, "timecode": _range(line)} for line in utterances],
        "slots": [slot for slot in result["slots"] if slot["key"] in slot_keys],
        **({"prompt": result["prompt"]} if args.page == 1 and len(result["prompt"]) <= INLINE_BREAKDOWN_PROMPT_LIMIT else {}),
        **({"audio_performance": audio.get("performance", "")} if args.page == 1 and audio else {}),
        "shot_count": len(result["shots"]), "page": args.page,
        "has_more": start + SHOTS_PER_PAGE < len(result["shots"]),
        "source_range": result["source_range"], "analysis_segments": result.get("analysis_segments", []),
        "website_url": result["website_url"],
        "report_path": str(path) if path else "",
    }}


def parser():
    """只开放可核对的业务入口，所有付费请求都有明确阶段。"""
    cli = argparse.ArgumentParser(description="欧咔视频拆解视频复刻（Python 3.10+）")
    cli.add_argument("--version", action="version", version=CLIENT_INFO["version"])
    cli.add_argument("--api-origin", default=API_ORIGIN, help=argparse.SUPPRESS)
    cli.add_argument("--state-dir", help=argparse.SUPPRESS)
    cli.add_argument("--login-worker", action="store_true", help=argparse.SUPPRESS)
    commands = cli.add_subparsers(dest="command")
    commands.add_parser("login").add_argument("--no-browser", action="store_true")
    for name in ("login-status", "logout", "account"):
        commands.add_parser(name)
    commands.add_parser("models").add_argument("--canvas", action="store_true")
    for name in INPUT_TOOLS:
        command = commands.add_parser(name)
        command.add_argument("--input-file", required=True)
        if name in {"breakdown-prepare", "video-prepare", "canvas-batch-submit"}:
            command.add_argument("--total-points", type=int)
            command.add_argument("--import-task-id")
    for name in RUN_TOOLS:
        commands.add_parser(name).add_argument("--run-id", required=True, type=int)
    commands.add_parser("import-status").add_argument("--task-id", required=True)
    upload = commands.add_parser("upload-image")
    upload.add_argument("--file", required=True)
    upload.add_argument("--workspace")
    upload.add_argument("--display-name")
    commands.add_parser("finish-image").add_argument("--asset-id", type=int, required=True)
    targets = commands.add_parser("reference-images")
    targets.add_argument("--run-id", type=int, required=True)
    targets.add_argument("--slot-key", type=int, action="append", required=True)
    page = commands.add_parser("open-page")
    page.add_argument("--page", required=True, choices=WEBSITE_PAGES)
    page.add_argument("--breakdown-id", type=int)
    page.add_argument("--project-id", type=int)
    select = commands.add_parser("select-material")
    select.add_argument("--media-id", type=int, required=True)
    select.add_argument("--kind", choices=("video", "static_image", "audio"), default="video")
    materials = commands.add_parser("materials")
    materials.add_argument("--kind", choices=("video", "static_image", "audio"), required=True)
    materials.add_argument("--search", default="")
    materials.add_argument("--page", type=int, default=1)
    commands.add_parser("history").add_argument("--page", type=int, default=1)
    result = commands.add_parser("breakdown-result")
    result.add_argument("--run-id", type=int, required=True)
    result.add_argument("--page", type=int, default=1)
    result.add_argument("--output")
    video = commands.add_parser("video-status")
    video.add_argument("--run-id", type=int, required=True)
    video.add_argument("--breakdown-id", type=int, required=True)
    imported_video = commands.add_parser("video-to-canvas")
    imported_video.add_argument("--run-id", type=int, required=True)
    imported_video.add_argument("--breakdown-id", type=int, required=True)
    imported_video.add_argument("--kind", choices=("personal", "canvas"))
    return cli


def execute(args, client):
    """命令进入已授权的业务工具；网络请求失败时由上层保留原记录身份。"""
    command = args.command
    if command == "login":
        return start_login(client, args.no_browser, command_polling=True)
    if command == "login-status":
        return client.login_status()
    if command == "logout":
        return client.logout()
    if command == "account":
        return client.call("get_video_link_account", required_variant=REPLICA_IMPORT_VARIANT)
    if command == "models":
        return client.call("list_replica_models", {"canvas": True} if args.canvas else {})
    if command == "upload-image":
        return upload_image(client, args.file, workspace=args.workspace, display_name=args.display_name)
    if command == "finish-image":
        return finish_image(client, args.asset_id)
    if command == "reference-images":
        return client.call("get_replica_image_targets", {"breakdown_id": args.run_id, "slot_keys": args.slot_key})
    if command == "open-page":
        request = {"page": args.page}
        if args.breakdown_id is not None:
            request["breakdown_id"] = args.breakdown_id
        if args.project_id is not None:
            request["project_id"] = args.project_id
        return client.call("open_replica_page", request)
    if command == "select-material":
        request = {"media_id": args.media_id}
        if args.kind != "video":
            request["kind"] = args.kind
        return client.call("select_replica_material", request)
    if command == "video-to-canvas":
        request = {"breakdown_id": args.breakdown_id, "run_id": args.run_id}
        if args.kind is not None:
            request["kind"] = args.kind
        return client.call("import_replica_video_to_canvas", request)
    if command in INPUT_TOOLS:
        return _input_call(args, client)
    if command in RUN_TOOLS:
        return client.call(RUN_TOOLS[command], {"run_id": args.run_id})
    if getattr(args, "page", 1) < 1:
        raise SkillError("INVALID_INPUT", "页码请从 1 开始。")
    tools = {
        "import-status": ("get_video_link", ("task_id",)),
        "materials": ("list_replica_materials", ("kind", "search", "page")),
        "history": ("list_replica_records", ("page",)),
        "video-status": ("get_replica_video_status", ("breakdown_id", "run_id")),
    }
    if command == "breakdown-result":
        return _breakdown_result(args, client)
    tool, fields = tools[command]
    return client.call(tool, {key: getattr(args, key) for key in fields})


def main():
    """独立 Skill 标准 JSON 输出；共享模块保存授权，任务标识不作为展示编号。"""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.version_info < (3, 10):
        output({"ok": False, "code": "RUNTIME_REQUIRED", "message": "本 Skill 需要 Python 3.10 或更新版本。"})
        return 2
    cli = parser()
    args = cli.parse_args()
    if not args.command and not args.login_worker:
        cli.error("请指定命令")
    try:
        client = SkillAuthClient(Transport(args.api_origin, timeout=REQUEST_SECONDS), Store(args.state_dir),
                            client_name="欧咔视频拆解视频复刻 Skill", client_info=CLIENT_INFO)
        if args.login_worker:
            return run_login_worker(client)
        result = execute(args, client)
        output(result)
        return 0 if result["ok"] else 2
    except SkillError as exc:
        if exc.code == "MCP_FEATURE_UNAVAILABLE":
            output({"ok": False, "code": "REPLICA_NOT_AVAILABLE", "website_url": REPLICA_WEBSITE,
                    "message": "欧咔服务尚未开通 WorkBuddy 原片导入，本次未提交导入。可先在欧咔网站打开「视频复刻」继续。"})
        elif args.command not in {"upload-image", "finish-image"} and exc.code in {
            "MCP_TOOL_REJECTED", "MCP_RESULT_UNAVAILABLE", "MCP_PROTOCOL_ERROR",
        }:
            output({"ok": False, "code": exc.code, "message": exc.message, "website_url": REPLICA_WEBSITE})
        else:
            output({"ok": False, "code": exc.code, "message": exc.message})
    except (OSError, KeyError, TypeError):
        output({"ok": False, "code": "LOCAL_CLIENT_ERROR", "message": "无法读取复刻结果或保存报告，请检查文件位置后重试。"})
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
