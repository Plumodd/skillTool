# -*- coding: utf-8 -*-
"""依赖守卫 —— 缺第三方库时给出可操作的指引，而不是抛裸 traceback。

背景（v1.3.0 起）：三个入口脚本都在 import 阶段就依赖第三方库，
缺包时 Python 只会打印 `ModuleNotFoundError: No module named 'requests'`，
调用方（用户 / 智能体 / 评测流程）既不知道**缺的是哪个能力**，也不知道**怎么补**。
本模块把这件事变成一句人话，并以固定退出码 3 结束。

用法（放在各入口脚本的第三方 import 之前）：

    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from _deps import require

    require("requests", "mutagen")      # 缺任一则打印指引并 raise SystemExit(3)
"""

import argparse
import json
import os
import sys

# 安装命令按发布形态拼装：下面标记块里的那项只在「完整形态」出现，
# 「纯装配形态」剥离标记块后自动变成 requests / mutagen / pyJianYingDraft。
INSTALL_PACKAGES = ["requests", "mutagen"]
INSTALL_PACKAGES.append("pyJianYingDraft")
INSTALL_COMMAND = "python -m pip install " + " ".join(INSTALL_PACKAGES)

PURPOSES = {
    "requests": "草稿组装与素材准备阶段的所有 REST 调用",
    "mutagen": "音视频时长实测（草稿组装必需）",
    "pyJianYingDraft": "本地直写剪映草稿（scripts/write_draft.py / selftest_draft.py 的骨架库）",
}

# 该依赖缺失后，本链路还能做什么
FALLBACK_NOTES = {
    "requests": "任何需要联网的步骤都无法执行；仅 `scripts/download_draft.py`（草稿下载）不受影响。",
    "mutagen": "草稿组装脚本在 import 阶段即失败，拿不到 draft_id。",
    "pyJianYingDraft": "本地直写草稿（路线 B 的第 ④ 步）不可用；MP4 渲染（第 ③ 步）不受影响。",
}

EXIT_CODE = 3

# ==================== 外部程序依赖（ffmpeg / ffprobe） ====================
# 背景（2026-10-02）：本链路的「首次使用零人工」目标要求用户装完技能即可用，
# 而 ffmpeg 是外部二进制、不在 pip 体系里，长期是唯一需要人工介入的点。
# 实测结论（详见项目记忆 2026-10-02）：
#   · PyPI 的 `imageio-ffmpeg` **自带全平台预编译 ffmpeg**（wheel≈31MB，解包≈87MB），
#     其构建含 libass / libfreetype / libfribidi / libharfbuzz / fontconfig /
#     libx264 / aac —— 本技能所需的全部能力；实烧 ASS 字幕验证通过（标题落 24.7%、
#     文案 74.9%，与目标 25%/75% 一致）。
#   · 因此「缺 ffmpeg」不再是死路：agent 可直接 pip 装上，用户无需手动配 PATH。
#   · ⚠️ 它**不含 ffprobe**。探测顺序：系统 ffprobe → 常见安装目录 → imageio 的 ffmpeg
#     （最后一级用 `ffmpeg -i` 的 stderr 解析兜底，字段与 ffprobe 逐一对齐，
#      见 ingest_media.py:_parse_ffmpeg_probe）。
FFMPEG_PACKAGE = "imageio-ffmpeg"
# pip 源：本沙箱实测走国内镜像 38.5 MB/s，境外官方源仅 0.26 MB/s（差两个数量级）。
# ffmpeg 这一项要下 ~31MB，**必须**显式指定镜像，不能赌用户机器的默认源配置。
PIP_INDEX_URL = "https://pypi.tuna.tsinghua.edu.cn/simple"


def pip_install_command(packages, index_url=PIP_INDEX_URL):
    """拼一条可直接执行的 pip 安装命令。

    默认带国内镜像与重试/超时：这条链路要下几十 MB，弱网下一次失败就放弃的体验很差，
    而换镜像的代价是零。
    """
    cmd = "python -m pip install " + " ".join(packages)
    if index_url:
        cmd += " -i " + index_url
    return cmd + " --retries 5 --timeout 60"


def imageio_ffmpeg_exe():
    """返回 `imageio-ffmpeg` 自带的 ffmpeg 可执行文件路径；未安装或不可用返回 None。

    只做只读探测：**不触发下载、不写文件**。任何异常都吞掉 —— 它是可选兜底，
    缺了不该影响主流程，更不该让调用方因为一个可选项而崩掉。
    """
    try:
        import imageio_ffmpeg  # 可选依赖，延迟导入
    except Exception:  # noqa: BLE001 - 未安装 / 装坏了都算不可用
        return None
    try:
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None
    return exe if exe and os.path.isfile(exe) else None


def is_ffprobe(tool):
    """按可执行文件名区分 ffprobe（JSON 输出）与 ffmpeg（需解析 stderr）。

    两个脚本共用：`ingest_media.py` 的探测、`render_video.py` 的测时长都靠它决定
    走哪条解析路 —— 判定逻辑放在共享层，避免两处写法漂移。
    """
    return "ffprobe" in os.path.basename(tool or "").lower()


def ffmpeg_missing_help(what="ffmpeg/ffprobe"):
    """缺 ffmpeg 系工具时的人话指引：给一条**可直接跑**的自动安装命令。

    agent 读到这段就能自行补装，用户不必知道 ffmpeg 是什么。
    """
    return (
        "未找到 %s：\n"
        "  · 推荐：让 agent 执行下面的命令自动安装（免管理员权限、不需配 PATH）\n"
        "      %s\n"
        "    装好后重跑本步骤即可，脚本会自动发现它。\n"
        "  · 也可手动安装 ffmpeg 发行版，并确保 ffmpeg / ffprobe 在 PATH 中。\n"
        "  ⚠️ 请用**运行本技能所用的同一个解释器**执行 pip。"
        % (what, pip_install_command([FFMPEG_PACKAGE]))
    )


class JsonArgumentParser(argparse.ArgumentParser):
    """参数用法错误时补打一行 JSON。

    调用契约要求「失败时 stdout 打印 {"status":"error",...}」，而 argparse 默认只写
    stderr 并以 2 退出，调用方拿不到结构化结果。这里在 super().error() 之前补上，
    退出码仍是 argparse 的 2（= 参数用法错误），与 SKILL.md 的契约一致。
    """

    def error(self, message):
        print(json.dumps({"status": "error", "error": "参数用法错误：%s" % message}, ensure_ascii=False))
        super().error(message)


def env_int(name, default):
    """读整型环境变量；值非法时告警并回退默认值。

    模块级 `int(os.environ.get(...))` 会让**任何**调用（含 `--help`）在环境变量
    被写坏时直接抛 ValueError，连帮助都看不到 —— 各脚本统一走这个安全读取函数。
    """
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        sys.stderr.write("[WARN] 环境变量 %s=%r 不是整数，已回退默认值 %r\n" % (name, raw, default))
        return default


def env_float(name, default):
    """读浮点环境变量；值非法时告警并回退默认值（理由同 env_int）"""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        sys.stderr.write("[WARN] 环境变量 %s=%r 不是数字，已回退默认值 %r\n" % (name, raw, default))
        return default


def missing(modules):
    """返回缺失的模块名列表（不抛异常，供调试/自检复用）"""
    gone = []
    for name in modules:
        try:
            __import__(name)
        except ImportError:
            gone.append(name)
        except Exception:  # noqa: BLE001 - 装坏了也算不可用
            gone.append(name)
    return gone


def require(*modules):
    """确认这些模块可导入；缺失则打印指引并 raise SystemExit(3)。

    退出码固定为 3，便于调用方把「环境没装齐」与「真的跑挂了」区分开。
    """
    gone = missing(modules)
    if not gone:
        return

    lines = [
        "",
        "[ERROR] 缺少必需的 Python 依赖：%s" % ", ".join("`%s`" % m for m in gone),
        "",
    ]
    for name in gone:
        lines.append("  · %-10s 用途：%s" % (name, PURPOSES.get(name, "第三方依赖")))
        note = FALLBACK_NOTES.get(name)
        if note:
            lines.append("              缺失影响：%s" % note)
    lines += [
        "",
        "  安装命令：%s" % INSTALL_COMMAND,
        "  ⚠️ 请用**运行本技能所用的同一个解释器**执行 pip，否则装到了别的环境里照样找不到。",
        "     若已装仍报缺失，先执行 `python -c \"import sys; print(sys.executable)\"` 确认解释器。",
        "     完全无法联网安装时：草稿下载这一步（scripts/download_draft.py，纯标准库）仍可独立完成。",
        "",
    ]
    sys.stderr.write("\n".join(lines) + "\n")
    sys.stderr.flush()
    # 契约要求「失败时 stdout 也打一行结构化 JSON」：调用方（智能体 / 评测方 / 流水线）
    # 靠这一行判断成败与原因，不能只留 stderr 的人话。
    print(json.dumps({
        "status": "error",
        "error": "缺少必需的 Python 依赖：%s" % ", ".join(gone),
        "missing_dependencies": gone,
        "exit_code": EXIT_CODE,
        "install": INSTALL_COMMAND,
    }, ensure_ascii=False))
    raise SystemExit(EXIT_CODE)
