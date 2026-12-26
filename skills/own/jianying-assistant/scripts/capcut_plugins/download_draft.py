# -*- coding: utf-8 -*-
"""download_draft 插件 —— 把云端草稿下载到本机剪映草稿目录

这是 desktop-client `nodeapi/download.js` 的 Python 移植版，**剥离全部 Electron 依赖**
（app.getPath / dialog / shell / parentWindow 日志通道），改为可在任意 Python 3 环境运行。

链路（与 node 版逐步对齐）：
    get_draft 取文件列表
      → 逐文件下载（非 json 流式落盘 / json 解析并改写素材路径）
      → 素材本地化（URL 素材下载 / **本地占位素材直接复制**，均落 <草稿目录>/assets/videos|audios|images）
      → Windows 去掉只读属性
      → 触发剪映目录扫描（Windows robocopy / macOS rsync，剪映无需重启即可看到草稿）

本地占位素材（免上传方案，2026-09-15 实测确立）：
    本地素材（本机图片 / 视频 / 音频 / BGM）本就在本机硬盘上，
    而云端组装服务端**既不校验素材 URL 可达性、也不 probe 素材元数据**
    （实测：用必然不可达的假 URL 走完 create_draft→video_infos→imgs_infos→audio_infos
    →add_videos/add_images/add_audios，全部返回成功，且假 URL 与客户端传入的
    duration/width/height 被原样写进 draft_content.json）。
    ⇒ **不需要上传公网换取 URL**。约定把字段值写成占位 URL：

        http://local.asset.invalid/__LOCAL__/<URL 编码后的本地绝对路径>

    本模块在本地化阶段识别该标记，把本机原件**复制**进草稿 assets/ 目录并回写本地路径，
    全程零网络传输（20MB 素材从"上传+下载各数分钟"变为 0 秒）。
    找不到本机原件时（跨机场景）保留占位并记 error 日志——该场景需改用真实公网 URL。

与上游 node 版的**有意差异**（是刻意偏离，不是 bug）：
  1. **只用标准库**（urllib / json / shutil / subprocess），不依赖 requests。
     本模块是整条链路的最后一步，少一个依赖就少一个失败点；其余脚本仍按 SKILL.md
     的声明使用 requests。
  2. **get_draft 超时放宽**：上游为每次 800ms、总 3s（面向桌面端"点了就有反应"的体感），
     这里改为每次 5s、总 15s，适配家用网络。重试次数（3 次）与退避结构保持一致。
  3. **无 GUI**：不做目录选择弹窗。草稿根目录按
     `target_dir` > 环境变量 `CAPCUT_MATE_DRAFT_DIR` > 自动探测 的顺序确定；
     其中「自动探测」**优先采用剪映设置里的自定义草稿位置**
     （Windows：`%LOCALAPPDATA%\\<JianyingPro|CapCut>\\User Data\\Config\\globalSetting`
     的 `[General] currentCustomDraftPath`；macOS：`<用户目录>/Movies/<JianyingPro|CapCut>/User Data/Config/globalSetting`），
     该目录存在且可写就直接用、不参与择优；**且只认当前登录账户的设置文件**
     （其他 Windows 账户的配置不是当前用户配置的位置，无条件采用会把草稿写进别人的目录）。
     只有它缺失或不可写时才回退到默认路径并按草稿数择优（防空壳目录）。
     三者都拿不到时**降级导出**（见第 4 条），而不是挂住等一个永远点不到的按钮。
  4. **无剪映时降级导出，不中断流程**（v1.3.0 起）：本模块是整条链路的交付环节，
     若因本机没装剪映就直接失败退出，前面所有步骤都白跑（沙箱 / CI 里更是必然失败）。
     因此探测不到剪映草稿目录时，改为落到 `<当前工作目录>/capcut_draft_output/`，
     返回 `degraded: True`、`success: True` —— 草稿内容完整可用，只是剪映看不到它，
     用户装好剪映后用 `--target_dir` 重跑一次即可。显式传入的 `target_dir` /
     环境变量 `CAPCUT_MATE_DRAFT_DIR` 始终优先且永不视作 degraded。

入参（`handler(inputs)`，兼容 dict 与 object 两种形态，与 capcut_plugins 其余模块一致）：
    draft_id    必填，纯草稿 ID（不含路径分隔符）
    target_dir  选填，草稿根目录绝对路径；最终草稿落在 `<target_dir>/<draft_id>/`

返回 dict：
    成功 {"success": True, "error": None, "draft_id", "draft_root",
          "draft_root_source", "degraded", "total", "success_count",
          "failure_count", "logs", "message"}
         （`degraded=True` 表示降级导出到 capcut_draft_output/）
         ⚠️ **`success=True` 的前提是 `failure_count == 0`** —— 只要有文件没下下来
            就返回 `success=False`（草稿会缺素材，不算交付成功）。
    失败 {"success": False, "error": "...", "message": "", "draft_id",
          "total", "success_count", "failure_count", "logs"}
"""

import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request
import uuid

# 与其他 capcut_plugins 模块一致：base url 统一读环境变量，默认云端服务
BASE_URL = os.environ.get(
    "CAPCUT_BASE_URL", "https://capcut-mate.jcaigc.cn/openapi/capcut-mate/v1"
).rstrip("/")

# 草稿文件列表接口（上游 node 版同址）
GET_DRAFT_ENDPOINT = f"{BASE_URL}/get_draft"

# 与 nodeapi/download.js 的 axiosConfig 保持一致的浏览器 UA
HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    )
}

# ---- 重试与超时（见模块头「有意差异」第 2 条）----
GET_DRAFT_ATTEMPTS = 3
GET_DRAFT_TIMEOUT = 5.0          # 单次请求读超时（秒）
GET_DRAFT_TOTAL_TIMEOUT = 15.0   # 自开始起的硬截止（秒）
GET_DRAFT_BACKOFF = (0.12, 0.2)  # 与上游一致

MAX_FILE_ATTEMPTS = 6            # 上游 MAX_DOWNLOAD_ATTEMPTS，首轮 + 最多 5 次重试
FILE_RETRY_DELAY = 1.0           # 上游 retryDelayMs = 1000
STREAM_CHUNK = 64 * 1024
MAX_LOGS = 400                   # 日志条数上限，避免长任务把返回值撑爆

# ---- 本地占位素材（免上传方案，见模块头说明）----
LOCAL_PLACEHOLDER_HOST = "local.asset.invalid"

# ---- 兜底导出目录（未检测到剪映时的降级落点，见模块头「降级行为」）----
# 设计意图：本技能第 5 步是"交付"环节。如果因为本机没装剪映就直接失败退出，
# 整个流程会在最后一步前功尽弃（沙箱/CI 里更是必然失败）。
# 因此探测不到剪映草稿目录时，改为落到 `<当前工作目录>/capcut_draft_output/`，
# 草稿内容完整可用，只是剪映看不到；用户装好剪映后用 --target_dir 重跑即可。
FALLBACK_DRAFT_DIRNAME = "capcut_draft_output"

LOCAL_PLACEHOLDER_MARKER = "__LOCAL__"

# 剪映草稿目录的探测候选（与 desktop-client/nodeapi/draftPathDetect.js 对齐）
DRAFT_REL_WIN = os.path.join(
    "AppData", "Local", "JianyingPro", "User Data", "Projects", "com.lveditor.draft"
)
DRAFT_REL_MAC = (
    os.path.join("Movies", "CapCut", "User Data", "Projects", "com.lveditor.draft"),
    os.path.join("Movies", "JianyingPro", "User Data", "Projects", "com.lveditor.draft"),
)

# 剪映「草稿位置」设置文件（INI）：Config/globalSetting 的 [General] currentCustomDraftPath
# 用户若在剪映里改过草稿存储位置（自定义草稿目录），只有这里能读到——按默认路径
# 猜会猜错（默认候选往往是个空壳目录）。实测 2026-09-15。
JIANYING_APP_DIRS = ("JianyingPro", "CapCut")
JIANYING_SETTING_REL = os.path.join("User Data", "Config", "globalSetting")

# 剪映用户数据根目录：Windows = 各账户的 %LOCALAPPDATA%；macOS = 家目录下的 Movies。
# 其下结构两平台统一为 `<app>/User Data/{Projects/<草稿根>, Config/globalSetting}`，
# 所以探测代码只需换根目录、后缀不变。
MAC_USER_DATA_PARENT = "Movies"

IS_WINDOWS = platform.system() == "Windows"
IS_MACOS = platform.system() == "Darwin"


# ======================================================================
# 日志（无 GUI 环境：只收集到内存，随返回值交给 agent 展示）
# ======================================================================

def _append_log(logs, level, message):
    if logs is None:
        return
    logs.append({"level": level, "message": message})
    if len(logs) > MAX_LOGS:
        del logs[0]


def _stderr(message):
    print(message, file=sys.stderr)


# ======================================================================
# 基础工具
# ======================================================================

def _is_http_url(value):
    if not isinstance(value, str) or not value:
        return False
    parsed = urllib.parse.urlparse(value)
    return parsed.scheme in ("http", "https")


def _ext_from_url(url, fallback=".bin"):
    try:
        pathname = urllib.parse.urlparse(url).path or ""
    except Exception:
        return fallback
    ext = os.path.splitext(pathname)[1]
    return ext or fallback


def build_local_placeholder(abs_path):
    """把本地绝对路径编码成占位 URL（产出方使用：agent 写 materials.json / TTS 脚本返回）

    形如 http://local.asset.invalid/__LOCAL__/D%3A/dir/shot1.mp4
    路径分隔符保留为 "/"（便于肉眼辨认），其余字符一律百分号编码，保证可逆。
    """
    normalized = os.path.abspath(abs_path).replace(os.sep, "/")
    return (
        f"http://{LOCAL_PLACEHOLDER_HOST}/{LOCAL_PLACEHOLDER_MARKER}/"
        f"{urllib.parse.quote(normalized, safe='/')}"
    )


def _is_local_placeholder(value):
    """是否为本地占位素材 URL（而非真实可下载的公网 URL）"""
    return (
        isinstance(value, str)
        and value.startswith(f"http://{LOCAL_PLACEHOLDER_HOST}/")
        and LOCAL_PLACEHOLDER_MARKER in value
    )


def _local_path_from_placeholder(url):
    """从占位 URL 还原本地绝对路径；无法解析时返回空串"""
    marker = f"{LOCAL_PLACEHOLDER_MARKER}/"
    index = url.find(marker)
    if index == -1:
        return ""
    tail = url[index + len(marker):]
    tail = tail.split("?", 1)[0].split("#", 1)[0]
    if not tail:
        return ""
    path = urllib.parse.unquote(tail)
    return path.replace("/", os.sep) if os.sep != "/" else path


def _sanitize_filename(value):
    if not isinstance(value, str) or not value:
        return ""
    for ch in '\\/:*?"<>|':
        value = value.replace(ch, "_")
    return value.strip()


def _infer_material_subdir(material_type, material):
    if material_type == "audios":
        return "audios"
    if material_type == "videos":
        return "images" if material.get("type") == "photo" else "videos"
    return "misc"


def _parse_param(param_obj, key):
    if isinstance(param_obj, dict):
        value = param_obj.get(key)
    else:
        value = getattr(param_obj, key, None)
    return value


# ======================================================================
# HTTP（纯标准库）
# ======================================================================

class _HttpStatusError(Exception):
    def __init__(self, status):
        super().__init__(f"HTTP {status}")
        self.status = status


def _open(url, timeout):
    request = urllib.request.Request(url, headers=HTTP_HEADERS, method="GET")
    return urllib.request.urlopen(request, timeout=timeout)


def _is_retryable(exc):
    """对齐上游 isRetryableGetDraftError：域名不存在 / 连接被拒 不重试，其余重试"""
    if isinstance(exc, _HttpStatusError):
        return exc.status in (408, 429) or exc.status >= 500
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in (408, 429) or exc.code >= 500
    if isinstance(exc, urllib.error.URLError):
        reason = exc.reason
        if isinstance(reason, (socket.gaierror, ConnectionRefusedError)):
            return False
        return True
    return True


def _fetch_draft_json(url):
    """拉取草稿文件列表：最多 3 次尝试 + 硬截止，结构对齐上游 fetchGetDraftWithRetry"""
    deadline = time.monotonic() + GET_DRAFT_TOTAL_TIMEOUT
    last_error = None

    for attempt in range(1, GET_DRAFT_ATTEMPTS + 1):
        left = deadline - time.monotonic()
        if left <= 0:
            break

        if attempt > 1:
            planned = GET_DRAFT_BACKOFF[min(attempt - 2, len(GET_DRAFT_BACKOFF) - 1)]
            wait = min(planned, max(0.0, left - 0.001))
            if wait > 0:
                time.sleep(wait)
            if deadline - time.monotonic() <= 0:
                break

        per_attempt = max(1.0, min(GET_DRAFT_TIMEOUT, deadline - time.monotonic()))
        try:
            with _open(url, per_attempt) as response:
                status = response.getcode()
                if status != 200:
                    raise _HttpStatusError(status)
                raw = response.read()
            return json.loads(raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - 需按可重试性分流
            last_error = exc
            will_retry = (
                attempt < GET_DRAFT_ATTEMPTS
                and deadline - time.monotonic() > 0
                and _is_retryable(exc)
            )
            if will_retry:
                _stderr(f"[WARN] get draft url attempt {attempt}/{GET_DRAFT_ATTEMPTS} failed: {exc}")
                continue
            raise

    if last_error is not None:
        raise last_error
    raise RuntimeError("获取草稿文件列表超时（未能在截止时间内完成任何一次请求）")


def _download_to_file(url, local_path):
    """流式下载单个文件；失败时清理不完整的文件（对齐 downloadRemoteMaterialFile）"""
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    try:
        with _open(url, GET_DRAFT_TIMEOUT) as response:
            status = response.getcode()
            if status != 200:
                raise _HttpStatusError(status)
            with open(local_path, "wb") as writer:
                shutil.copyfileobj(response, writer, STREAM_CHUNK)
    except Exception:
        try:
            if os.path.exists(local_path):
                os.remove(local_path)
        except OSError:
            pass
        raise


def _retry(task, *, label, logs, attempts=MAX_FILE_ATTEMPTS, on_exhausted=None):
    """通用重试：首轮 + 最多 attempts-1 次重试，间隔 FILE_RETRY_DELAY"""
    last_error = None
    for attempt in range(1, attempts + 1):
        if attempt == 1:
            _append_log(logs, "loading", f"{label}")
        else:
            _append_log(logs, "loading", f"{label}（第{attempt - 1}次重试）")
        try:
            return task()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt < attempts:
                _stderr(f"[WARN] {label} 失败，准备重试({attempt}/{attempts}): {exc}")
                if FILE_RETRY_DELAY > 0:
                    time.sleep(FILE_RETRY_DELAY)
                continue
            if on_exhausted is not None:
                on_exhausted(exc)
    raise last_error if last_error is not None else RuntimeError(f"{label} 失败（无具体异常）")


# ======================================================================
# 草稿根目录：target_dir > 环境变量 > 自动探测
# ======================================================================

def _is_confirmed_draft_dir(path):
    """目录下有 root_meta_info.json 或 .recycle_bin 才算剪映草稿根目录

    注意：这只是"疑似"判据——剪映长期不用时会在默认路径留下同结构的空壳目录
    （实测：C 盘默认路径与 D 盘真实草稿库都通过该判据）。要区分真假请配合
    `_count_real_drafts()`：真实草稿根下至少有 1 个子目录含 draft_content.json。
    """
    if not path or not os.path.isdir(path):
        return False
    if not os.access(path, os.R_OK | os.W_OK):
        return False
    if os.path.isfile(os.path.join(path, "root_meta_info.json")):
        return True
    return os.path.isdir(os.path.join(path, ".recycle_bin"))


def _count_real_drafts(path):
    """统计目录下"像草稿"的子目录数（子目录里含 draft_content.json）

    用于在多个候选根目录之间择优：真草稿库的计数 > 0，空壳目录为 0。
    """
    if not path or not os.path.isdir(path):
        return 0
    try:
        return sum(
            1
            for name in os.listdir(path)
            if os.path.isfile(os.path.join(path, name, "draft_content.json"))
        )
    except OSError:
        return 0


def _current_user_appdata_root():
    """当前登录用户的剪映用户数据父目录

    Windows: `%LOCALAPPDATA%`（读不到则回落 `<用户目录>/AppData/Local`）
    macOS:   `<用户目录>/Movies`
    """
    if IS_MACOS:
        return os.path.join(str(Path.home()), MAC_USER_DATA_PARENT)
    return os.environ.get("LOCALAPPDATA") or os.path.join(
        str(Path.home()), "AppData", "Local"
    )


def _has_jianying_install(appdata_root):
    """该 `AppData/Local`（或 mac 的 `<用户目录>/Movies`）下是否存在剪映的用户数据目录

    用于把 Windows 内置的模板/系统账户（`Default`、`Default User`、`Public`、
    `All Users` 等）排除在扫描之外：它们同样有 `AppData/Local`，但里面只有
    Microsoft/Temp/History 等预置项，**永远不会有剪映目录**（2026-09-15 实测：
    Default 的 AppData/Local = ['Application Data','History','Microsoft','Temp',
    'Temporary Internet Files']）。用"有剪映痕迹"这个语义条件比枚举账户黑名单稳，
    将来 Windows 新增系统账户也自动免疫。
    """
    return any(os.path.isdir(os.path.join(appdata_root, app)) for app in JIANYING_APP_DIRS)


def _current_user_settings_files():
    """**当前登录账户**的剪映「草稿位置」设置文件候选

    Windows: `%LOCALAPPDATA%\\<JianyingPro|CapCut>\\User Data\\Config\\globalSetting`
    macOS:   `<用户目录>/Movies/<JianyingPro|CapCut>/User Data/Config/globalSetting`

    只有这一组来源允许「命中即用」（见 `_detect_windows_draft_path` 的说明）。
    macOS 侧该文件位置**未实机验证**（开发机为 Windows）：文件不存在时
    `_read_custom_draft_path` 返回 None，探测自动回落默认路径，不会误判。
    """
    root = _current_user_appdata_root()
    return [os.path.join(root, app, JIANYING_SETTING_REL) for app in JIANYING_APP_DIRS]


def _other_account_settings_files():
    """**其他 Windows 账户**的剪映设置文件；macOS 不适用（返回空）

    ⚠️ 这组来源**不参与「命中即用」**：别的账户的草稿位置不是当前用户配置的位置，
    共享电脑（多个 Windows 账户都装过剪映）上无条件采用会把草稿写进别人的目录。
    它们只作为**默认路径候选**之一参与「真实草稿数」择优（保留上游"剪映可能装在其他
    账户"的兜底意图，但不再是第一优先）。

    注意跳过当前账户自己的 `%LOCALAPPDATA%`：其他账户 Users 目录扫描天然会扫到自己，
    若不去重，当前账户的设置文件会同时出现在「当前账户」与「其他账户」两组里。

    只纳入**确实装过剪映**的账户（该账户的 `AppData/Local` 下必须真实存在
    `JianyingPro` 或 `CapCut` 目录，判据同 `_has_jianying_install`）：Windows 内置的
    模板/系统账户（`Default`、`Default User`、`Public`、`All Users` 等）同样有
    `AppData/Local`，但里面只有 Microsoft/Temp/History 等预置项，永远不会有剪映目录
    （2026-09-15 实测）。用这个语义条件比枚举黑名单稳，将来新增系统账户也自动免疫。
    """
    if not IS_WINDOWS:
        return []

    own_root = os.path.normcase(os.path.normpath(_current_user_appdata_root()))
    system_drive = os.environ.get("SystemDrive", "C:")
    users_dir = os.path.join(system_drive + os.sep, "Users")
    try:
        names = os.listdir(users_dir)
    except OSError as exc:
        _stderr(f"[WARN] 扫描 Users 目录失败: {exc}")
        return []

    files = []
    for name in names:
        appdata = os.path.join(users_dir, name, "AppData", "Local")
        if os.path.normcase(os.path.normpath(appdata)) == own_root:
            continue
        for app in JIANYING_APP_DIRS:
            if os.path.isdir(os.path.join(appdata, app)):
                files.append(os.path.join(appdata, app, JIANYING_SETTING_REL))
    return files


def _settings_file_candidates():
    """全部账户的剪映设置文件候选（当前用户优先）——诊断/兼容用

    注意：`_detect_windows_draft_path` **不**直接遍历本函数的返回值做「命中即用」，
    而是先只看 `_current_user_settings_files()`；本函数保留为两组来源的合集，
    便于日志排查与外部脚本一次性查看所有候选。
    """
    return _current_user_settings_files() + _other_account_settings_files()


def _read_custom_draft_path(setting_file):
    """从剪映 globalSetting(INI) 解析 currentCustomDraftPath；没有则返回 None"""
    try:
        with open(setting_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith(("#", ";", "[")) or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                if key.strip().lower() != "currentcustomdraftpath":
                    continue
                # INI 里反斜杠被转义（草稿路径）→ 还原为单反斜杠
                value = value.strip().strip('"').replace("\\\\", "\\")
                if value:
                    return value
    except OSError:
        pass
    return None


def _pick_best_draft_root(candidates):
    """在候选里挑出真正的草稿根；都没有则返回 None

    择优规则：疑似草稿根（`_is_confirmed_draft_dir`）中取"真实草稿数"最多的那个。
    之所以不取第一个：剪映长期不用会在默认路径留下同结构空壳目录，先命中会把草稿写进
    用户根本看不到的地方（2026-09-15 实测）。全部疑似根都不含草稿（首次安装/空草稿库）时
    退回第一个疑似根，保持与旧版一致的行为。

    ⚠️ 本函数**只用于"候选池"这一类**：**当前账户**在剪映里显式配置的自定义草稿位置
    （`globalSetting` 的 `currentCustomDraftPath`）由 `_detect_windows_draft_path` /
    `_detect_mac_draft_path` 命中即用、**不进这里参与择优**——否则默认路径攒下的旧草稿
    更多时会把用户真正配置的位置盖掉（2026-09-15 复现：custom 2 个 vs default 5 个 →
    选中 default，草稿落进用户看不到的地方）。
    进入本函数的只有：默认路径、以及其他账户设置里记录的位置（见
    `_other_account_settings_files`）。
    """
    confirmed = [c for c in candidates if _is_confirmed_draft_dir(c)]
    if not confirmed:
        return None
    best = max(confirmed, key=_count_real_drafts)
    best_count = _count_real_drafts(best)
    if best_count > 0:
        for candidate in confirmed:
            _stderr(f"[INFO] 草稿根候选 {candidate} → 真实草稿 {_count_real_drafts(candidate)} 个")
        return best
    return confirmed[0]


def _is_usable_dir(path):
    """目录存在且可读写——自定义草稿位置只需满足这一条即可直接采用

    刻意不要求 `_is_confirmed_draft_dir`：用户既然在剪映里显式配置了草稿位置，
    即使该目录还没被剪映初始化（没有 root_meta_info.json / .recycle_bin），
    也应写到用户指定的地方，而不是悄悄回落到默认路径。
    """
    return bool(path) and os.path.isdir(path) and os.access(path, os.R_OK | os.W_OK)


def _detect_windows_draft_path():
    # ① 当前账户剪映「全局设置 → 草稿位置」记录的自定义根目录：第一权威依据，命中即用。
    #    刻意不参与草稿数择优（理由见 _pick_best_draft_root 的说明）；
    #    也刻意只看当前账户的设置文件——其他账户的配置降级为候选（见 ②）。
    for setting_file in _current_user_settings_files():
        custom = _read_custom_draft_path(setting_file)
        if _is_usable_dir(custom):
            normalized = os.path.normpath(custom)
            _stderr(f"[INFO] 采用剪映设置里的自定义草稿位置（{setting_file}）: {normalized}")
            return normalized

    # ② 设置里没有、或该目录不可用 → 在候选池里按草稿数择优（防空壳，见上）
    candidates = []
    seen = set()

    def push(candidate):
        if not candidate:
            return
        normalized = os.path.normpath(candidate)
        if normalized not in seen:
            seen.add(normalized)
            candidates.append(normalized)

    # 各 Windows 账户下的默认位置（对齐上游；剪映可能装在其他账户）
    home = str(Path.home())
    push(os.path.join(home, DRAFT_REL_WIN))

    users_dir = os.path.join(os.environ.get("SystemDrive", "C:") + os.sep, "Users")
    try:
        for name in os.listdir(users_dir):
            appdata = os.path.join(users_dir, name, "AppData", "Local")
            # 跳过 Windows 内置的模板/系统账户（Default、Default User、Public…）：
            # 它们也有 AppData/Local，但里面没有剪映目录（判据见 _has_jianying_install）
            if not _has_jianying_install(appdata):
                continue
            push(os.path.join(appdata, DRAFT_REL_WIN))
    except OSError as exc:
        _stderr(f"[WARN] 扫描 Users 目录失败: {exc}")

    # 其他账户设置里记录的草稿位置：只作候选之一，仍按真实草稿数择优
    for setting_file in _other_account_settings_files():
        push(_read_custom_draft_path(setting_file))

    return _pick_best_draft_root(candidates)


def _detect_mac_draft_path():
    # ① 剪映设置里的自定义草稿位置：与 Windows 同一套规则，命中即用。
    #    mac 侧配置文件位置未实机验证（开发机为 Windows）：探测不到该文件时读到 None，
    #    自动回落到 ② 的默认路径，行为与旧版完全一致，不存在误判风险。
    for setting_file in _current_user_settings_files():
        custom = _read_custom_draft_path(setting_file)
        if _is_usable_dir(custom):
            normalized = os.path.normpath(custom)
            _stderr(f"[INFO] 采用剪映设置里的自定义草稿位置（{setting_file}）: {normalized}")
            return normalized

    # ② 默认路径择优（与上游 detectMacDraftPath 的两个候选一致）
    home = str(Path.home())
    candidates = [os.path.join(home, rel) for rel in DRAFT_REL_MAC]
    return _pick_best_draft_root(candidates)


def detect_jianying_draft_root():
    """按平台自动探测剪映草稿根目录；探测不到返回 None"""
    if IS_WINDOWS:
        return _detect_windows_draft_path()
    if IS_MACOS:
        return _detect_mac_draft_path()
    return None


def resolve_target_directory(target_dir, allow_fallback=True):
    """确定草稿根目录。返回 (绝对路径, 来源描述, degraded)

    degraded=True 表示未检测到剪映草稿目录、落到了兜底导出目录
    （草稿内容完整，但剪映看不到它，需要用户之后用 --target_dir 重新落盘）。

    allow_fallback=False 时保持旧行为：都取不到则抛 ValueError。
    显式传入的 target_dir / 环境变量始终优先，且永不视作 degraded。
    """
    explicit = (target_dir or "").strip()
    if explicit:
        if not os.path.isabs(explicit):
            raise ValueError(
                f"target_dir 必须是绝对路径（例如 <剪映草稿目录>），收到：{explicit}"
            )
        if os.path.exists(explicit) and not os.path.isdir(explicit):
            raise ValueError(f"target_dir 指向的是已存在的文件而不是目录：{explicit}")
        os.makedirs(explicit, exist_ok=True)
        if not os.access(explicit, os.R_OK | os.W_OK):
            raise ValueError(f"target_dir 没有读写权限：{explicit}")
        return os.path.abspath(explicit), "target_dir 参数", False

    from_env = (os.environ.get("CAPCUT_MATE_DRAFT_DIR") or "").strip()
    if from_env:
        if not os.path.isabs(from_env):
            raise ValueError(f"环境变量 CAPCUT_MATE_DRAFT_DIR 必须是绝对路径，收到：{from_env}")
        os.makedirs(from_env, exist_ok=True)
        if not os.access(from_env, os.R_OK | os.W_OK):
            raise ValueError(f"环境变量 CAPCUT_MATE_DRAFT_DIR 指向的目录没有读写权限：{from_env}")
        return os.path.abspath(from_env), "环境变量 CAPCUT_MATE_DRAFT_DIR", False

    detected = detect_jianying_draft_root()
    if detected:
        return detected, "自动探测到的剪映草稿目录", False

    if not allow_fallback:
        raise ValueError(_no_draft_root_message())

    fallback = os.path.abspath(os.path.join(os.getcwd(), FALLBACK_DRAFT_DIRNAME))
    try:
        os.makedirs(fallback, exist_ok=True)
    except OSError as exc:
        raise ValueError(
            _no_draft_root_message() + f"（兜底导出目录 {fallback} 也无法创建：{exc}）"
        )
    if not os.access(fallback, os.R_OK | os.W_OK):
        raise ValueError(
            _no_draft_root_message() + f"（兜底导出目录 {fallback} 没有读写权限）"
        )
    return fallback, f"兜底导出目录（本机未检测到剪映）：{fallback}", True


def _no_draft_root_message():
    return (
        "没有找到本机剪映草稿目录。请确认已安装剪映专业版并至少启动过一次"
        "（默认根目录为 <用户目录>/AppData/Local/JianyingPro/User Data/Projects/com.lveditor.draft；"
        "若在剪映里改过草稿位置，请以「全局设置 → 草稿位置」显示的路径为准）；"
        "也可以显式传 target_dir（绝对路径）或设置环境变量 CAPCUT_MATE_DRAFT_DIR。"
    )


# ======================================================================
# 素材路径改写（对齐 updateValue / recursivelyUpdatePaths）
# ======================================================================

def _update_value(obj, key, target_dir, target_id):
    old_value = obj.get(key)
    if not isinstance(old_value, str) or not old_value:
        return
    index = old_value.find(target_id)
    if index == -1:
        return
    relative = old_value[index:].replace("/", os.sep)
    prefix = target_id + os.sep
    if relative.startswith(prefix):
        relative = relative.replace(prefix, "", 1)  # 只去掉首个，对齐 JS 的 replace
    obj[key] = os.path.join(target_dir, relative)


def _recursively_update_paths(node, target_dir, target_id):
    if isinstance(node, list):
        for item in node:
            _recursively_update_paths(item, target_dir, target_id)
        return
    if isinstance(node, dict):
        if isinstance(node.get("path"), str):
            _update_value(node, "path", target_dir, target_id)
        for value in node.values():
            _recursively_update_paths(value, target_dir, target_id)


def _resolve_material_local_name(item, ext):
    """按与 URL 素材一致的口径推导落盘文件名"""
    base_name = _sanitize_filename(
        item.get("material_name") or item.get("name") or item.get("id") or ""
    ) or str(uuid.uuid4())
    return base_name if base_name.lower().endswith(ext.lower()) else f"{base_name}{ext}"


def _localize_placeholder_material(item, url, draft_root_dir, logs, cache, material_type):
    """本地占位素材本地化：把本机原件复制进草稿 assets/，零网络

    原件缺失（典型场景：草稿在 A 机组装、却在本机下载）时保留占位并记 error 日志——
    占位 URL 没有真实地址，无法回退网络下载，该场景需由产出方改写为真实公网 URL。
    """
    src_path = _local_path_from_placeholder(url)
    if not src_path or not os.path.isfile(src_path):
        _stderr(f"[ERROR] 占位素材在本机找不到原件，保留占位路径: {src_path or url}")
        _append_log(logs, "error", f"占位素材本地原件缺失（草稿该素材将缺失）：{src_path or url}")
        return

    ext = os.path.splitext(src_path)[1] or (".mp3" if material_type == "audios" else ".mp4")
    file_name = _resolve_material_local_name(item, ext)
    sub_dir = _infer_material_subdir(material_type, item)
    local_path = os.path.join(draft_root_dir, "assets", sub_dir, file_name)

    cache_key = f"{LOCAL_PLACEHOLDER_MARKER}:{src_path}"
    if cache_key not in cache:
        try:
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            shutil.copy2(src_path, local_path)
            cache[cache_key] = local_path
            _stderr(f"[INFO] 本地占位素材已复制（零网络）: {src_path} -> {local_path}")
            _append_log(logs, "success", f"本地占位素材复制完成（零网络）：{file_name}")
        except Exception as exc:  # noqa: BLE001 - 单个素材失败不影响其他文件
            _stderr(f"[ERROR] 本地占位素材复制失败（保留占位）: {src_path} — {exc}")
            _append_log(logs, "error", f"本地占位素材复制失败（保留占位）：{file_name}")
            return
    item["path"] = cache[cache_key]


def _localize_remote_materials(materials, draft_root_dir, logs, cache):
    """把 materials 里的素材落到本地 assets/ 并回写本地路径

    - 本地占位素材（`__LOCAL__` 标记）：复制本机原件，零网络
    - 其余 http URL 素材：下载到本地；失败时保留原 URL
    """
    if not isinstance(materials, dict):
        return
    for material_type in ("videos", "audios"):
        items = materials.get(material_type)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            url = item.get("path")
            if not isinstance(url, str) or not url:
                continue

            if _is_local_placeholder(url):
                _localize_placeholder_material(
                    item, url, draft_root_dir, logs, cache, material_type
                )
                continue

            if not _is_http_url(url):
                continue

            sub_dir = _infer_material_subdir(material_type, item)
            fallback_ext = ".mp3" if material_type == "audios" else ".mp4"
            ext = _ext_from_url(url, fallback_ext)
            base_name = _sanitize_filename(
                item.get("material_name") or item.get("name") or item.get("id") or ""
            ) or str(uuid.uuid4())
            file_name = base_name if base_name.lower().endswith(ext.lower()) else f"{base_name}{ext}"
            local_path = os.path.join(draft_root_dir, "assets", sub_dir, file_name)

            if url not in cache:
                try:
                    _retry(
                        lambda: _download_to_file(url, local_path),
                        label=f"正在下载 URL 素材到本地：{file_name}",
                        logs=logs,
                        on_exhausted=lambda err: _append_log(
                            logs,
                            "error",
                            f"URL 素材下载失败（已重试{MAX_FILE_ATTEMPTS - 1}次，"
                            f"共尝试{MAX_FILE_ATTEMPTS}次）：{file_name}",
                        ),
                    )
                    cache[url] = local_path
                except Exception as exc:  # noqa: BLE001
                    # URL 素材失败不影响同草稿其他文件，保留原 URL
                    _stderr(f"[ERROR] URL 素材下载失败，已达重试上限: {url} — {exc}")
                    _append_log(logs, "error", f"URL 素材下载失败（保留原链接）：{file_name}")
                    continue
            item["path"] = cache[url]


# ======================================================================
# 单文件下载
# ======================================================================

def _get_target_file_path(file_url, base_target_dir, target_id):
    """从 URL 中截取 draft_id 起的相对路径，拼出本地落盘路径并建目录"""
    pathname = urllib.parse.urlparse(file_url).path or ""
    index = pathname.find(target_id)
    if index == -1:
        return None
    relative = pathname[index:].replace("/", os.sep)
    full_path = os.path.join(base_target_dir, relative)
    target_dir = os.path.dirname(full_path)
    os.makedirs(target_dir, exist_ok=True)
    _stderr(f"[INFO] fullTargetPath: {full_path}")
    return full_path, target_dir


def _js_style_numbers(node):
    """把「整数值的浮点」转成 int，使 json.dump 输出与 JS JSON.stringify 一致。

    Python 会把 1.0 写成 "1.0"，JS 写成 "1" —— 同一份草稿因此比上游 node 版多出上百字节。
    虽然两者在 JSON 语义上等价（任何解析器都得到同一个数），但为了与已验证过的
    node 下载结果**逐字节一致**，这里做等价转换。整数值的巨大浮点（如 1e300）不转，
    避免输出成 300 位整数（JS 会写 1e+300）。
    """
    if isinstance(node, bool):
        return node
    if isinstance(node, float):
        if node.is_integer() and abs(node) < 1e16:
            return int(node)
        return node
    if isinstance(node, list):
        return [_js_style_numbers(item) for item in node]
    if isinstance(node, dict):
        return {key: _js_style_numbers(value) for key, value in node.items()}
    return node


def _download_json_file(file_url, file_path, target_dir, target_id, logs, cache):
    with _open(file_url, GET_DRAFT_TIMEOUT) as response:
        if response.getcode() != 200:
            raise _HttpStatusError(response.getcode())
        raw = response.read()
    data = json.loads(raw.decode("utf-8"))

    if isinstance(data, dict) and isinstance(data.get("materials"), dict):
        _append_log(logs, "loading", "[log] start modifyJsonValue: materials")
        _recursively_update_paths(data["materials"], target_dir, target_id)
        _localize_remote_materials(data["materials"], target_dir, logs, cache)

    _append_log(logs, "loading", f"正在将草稿内容文件写入本地草稿目录 {target_dir}")
    # newline="\n" 必须显式指定：Windows 下文本模式默认把 \n 翻译成 \r\n，
    # 会让草稿文件比上游 node 版每行多 1 字节（几千行就是几千字节的差异）。
    with open(file_path, "w", encoding="utf-8", newline="\n") as writer:
        json.dump(_js_style_numbers(data), writer, ensure_ascii=False, indent=2)


def _download_single_file(file_url, file_path, target_dir, target_id, logs, cache):
    file_name = os.path.basename(file_path)

    # draft_info.json 与 draft_content.json 内容一致时直接复用，避免重复下载 URL 素材
    if file_name == "draft_info.json":
        content_path = os.path.join(os.path.dirname(file_path), "draft_content.json")
        if os.path.isfile(content_path):
            shutil.copyfile(content_path, file_path)
            _append_log(logs, "loading", f"[log] draft_info.json 直接复用 draft_content.json：{file_path}")
            return

    if file_url.endswith(".json"):
        _download_json_file(file_url, file_path, target_dir, target_id, logs, cache)
    else:
        _download_to_file(file_url, file_path)


def _ensure_files_writable(root_dir):
    """Windows 下去掉只读位：node 版 fs.chmod(0o666) 的等价物"""
    if not IS_WINDOWS or not root_dir or not os.path.isdir(root_dir):
        return
    for dirpath, _dirnames, filenames in os.walk(root_dir):
        for name in filenames:
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                continue
            try:
                os.chmod(full, 0o666)
            except OSError as exc:
                _stderr(f"[WARN] 无法调整文件权限（已跳过）: {full} — {exc}")


def _trigger_directory_scan(target_dir):
    """把草稿目录复制到临时目录，触发文件系统变更通知，让剪映无需重启即感知新草稿"""
    if not target_dir or not os.path.isdir(target_dir):
        return
    tmp_dir = target_dir + ".tmp"
    try:
        if IS_WINDOWS:
            # 不捕获输出：robocopy 在中文 Windows 上输出 GBK（cp936），按 UTF-8 解码会抛
            # UnicodeDecodeError（读取线程崩溃）。这里只关心返回码。
            result = subprocess.run(
                [
                    "robocopy", target_dir, tmp_dir,
                    "/E", "/COPY:DAT", "/R:1", "/W:1", "/NP", "/NJH", "/NJS",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                # robocopy 返回码 0-7 均为成功，8+ 才是错误
            )
            if result.returncode >= 8:
                _stderr(f"[WARN] 触发目录扫描失败，robocopy 返回码: {result.returncode}")
            else:
                _stderr(f"[INFO] 触发目录扫描完成，robocopy 返回码: {result.returncode}")
        elif IS_MACOS:
            result = subprocess.run(
                ["rsync", "-a", target_dir + "/", tmp_dir],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if result.returncode != 0:
                _stderr(f"[WARN] 触发目录扫描失败: {(result.stderr or '').strip()}")
            else:
                _stderr("[INFO] 触发目录扫描完成")
        else:
            _stderr(f"[INFO] 当前平台 {platform.system()} 不支持触发目录扫描，跳过")
            return
    except FileNotFoundError:
        _stderr("[WARN] 未找到扫描工具（robocopy / rsync），跳过目录扫描触发")
    except Exception as exc:  # noqa: BLE001
        _stderr(f"[WARN] 触发目录扫描异常（已忽略）: {exc}")

    try:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    except OSError as exc:
        _stderr(f"[WARN] 清理临时目录失败 {tmp_dir}: {exc}")


# ======================================================================
# 主流程
# ======================================================================

def download_draft(draft_id, target_dir=None):
    """下载指定 draft_id 的草稿到本机剪映草稿目录，返回结果 dict"""
    logs = []
    draft_id = (draft_id or "").strip()
    if not draft_id:
        return {"success": False, "error": "缺少 draft_id 参数", "message": "", "draft_id": "", "logs": logs}
    if "/" in draft_id or "\\" in draft_id:
        return {
            "success": False,
            "error": f"draft_id 不能包含路径分隔符：{draft_id}",
            "message": "",
            "draft_id": draft_id,
            "logs": logs,
        }

    try:
        base_target_dir, source, degraded = resolve_target_directory(target_dir)
    except ValueError as exc:
        return {"success": False, "error": str(exc), "message": "", "draft_id": draft_id, "logs": logs}

    _stderr(f"[INFO] 草稿根目录（{source}）: {base_target_dir}")
    if degraded:
        _stderr(
            "[WARN] 本机未检测到剪映草稿目录，已降级导出到 %s —— 草稿内容完整，"
            "但剪映看不到它。装好剪映后用 --target_dir 重新落盘即可。" % base_target_dir
        )
        # 把全部候选设置文件打出来，便于用户自查「剪映的草稿位置到底配在哪」
        try:
            candidates = _settings_file_candidates()
        except Exception:  # noqa: BLE001 - 诊断信息，失败不影响主流程
            candidates = []
        if candidates:
            _stderr("[INFO] 已检查的剪映设置文件候选: %s" % "; ".join(str(c) for c in candidates))
        _append_log(logs, "warn", f"降级导出（本机未检测到剪映）：{base_target_dir}")

    file_list_url = f"{GET_DRAFT_ENDPOINT}?draft_id={urllib.parse.quote(draft_id)}"
    try:
        data = _fetch_draft_json(file_list_url)
    except Exception as exc:  # noqa: BLE001
        return {
            "success": False,
            "error": f"获取草稿文件列表失败：{exc}（接口：{file_list_url}）",
            "message": "",
            "draft_id": draft_id,
            "logs": logs,
        }

    if not isinstance(data, dict) or data.get("code") != 0 or not isinstance(data.get("files"), list):
        return {
            "success": False,
            "error": "获取草稿文件列表失败：接口未返回有效数据（code 非 0 或缺少 files 字段）",
            "message": "",
            "draft_id": draft_id,
            "logs": logs,
        }

    matched = [u for u in data["files"] if isinstance(u, str) and draft_id in u]
    if not matched:
        return {
            "success": False,
            "error": f"接口返回的文件列表里没有包含 draft_id（{draft_id}）的文件",
            "message": "",
            "draft_id": draft_id,
            "logs": logs,
        }

    _append_log(logs, "info", f"创建剪映草稿目录：{draft_id}")
    _stderr(f"[INFO] 待下载文件数: {len(matched)}")

    success_count = 0
    failure_count = 0
    cache = {}

    for index, file_url in enumerate(matched, start=1):
        try:
            target_paths = _get_target_file_path(file_url, base_target_dir, draft_id)
            if target_paths is None:
                _append_log(logs, "error", f"第 {index} 个草稿信息文件路径解析失败")
                failure_count += 1
                continue
            full_target_path, target_dir_of_file = target_paths

            file_name = os.path.basename(full_target_path)
            try:
                _retry(
                    lambda: _download_single_file(
                        file_url, full_target_path, target_dir_of_file, draft_id, logs, cache
                    ),
                    label=f"正在下载草稿内容文件: {file_name} (第{index}个文件)",
                    logs=logs,
                    on_exhausted=lambda err: _append_log(
                        logs,
                        "error",
                        f"第 {index} 个草稿信息文件下载失败"
                        f"（已重试{MAX_FILE_ATTEMPTS - 1}次，共尝试{MAX_FILE_ATTEMPTS}次）",
                    ),
                )
                _append_log(logs, "success", f"第 {index} 个草稿信息文件保存成功")
                success_count += 1
            except Exception as exc:  # noqa: BLE001
                _stderr(f"[ERROR] 第 {index} 个文件下载失败: {file_url} — {exc}")
                failure_count += 1
        except Exception as exc:  # noqa: BLE001
            _stderr(f"[ERROR] 处理第 {index} 个文件时发生错误: {exc}")
            _append_log(logs, "error", f"第 {index} 个草稿信息文件处理失败")
            failure_count += 1

    _append_log(
        logs,
        "all",
        f"下载完成：共 {len(matched)} 个文件，成功 {success_count} 个，失败 {failure_count} 个",
    )

    draft_root = os.path.join(base_target_dir, draft_id)
    _stderr(f"[INFO] [finish] all download: {draft_root}")

    _ensure_files_writable(draft_root)
    _trigger_directory_scan(draft_root)

    # success 只在「全部文件下载成功」时成立 —— failure_count == 0。
    # 历史缺陷：这里无条件 success=True，于是"一个文件都没下下来"也会返回
    # success + exit 0，调用方（SKILL.md 验收项）直接放行一份残缺草稿。
    if failure_count:
        if success_count == 0:
            reason = f"草稿文件全部下载失败（draft_id={draft_id}，共 {len(matched)} 个文件）"
        else:
            reason = (f"草稿下载不完整：共 {len(matched)} 个文件，成功 {success_count} 个、"
                      f"失败 {failure_count} 个；缺失文件会让草稿打开后素材丢失")
        _append_log(logs, "error", reason)
        _stderr(f"[ERROR] {reason}")
        return {
            "success": False,
            "error": reason,
            "message": "",
            "draft_id": draft_id,
            "draft_root": draft_root,
            "draft_root_source": source,
            "degraded": degraded,
            "total": len(matched),
            "success_count": success_count,
            "failure_count": failure_count,
            "logs": logs,
        }

    return {
        "success": True,
        "error": None,
        "draft_id": draft_id,
        "draft_root": draft_root,
        "draft_root_source": source,
        "degraded": degraded,
        "total": len(matched),
        "success_count": success_count,
        "failure_count": failure_count,
        "logs": logs,
        "message": (
            (
                f"本机未检测到剪映，草稿已降级导出至 {draft_root}，共 {len(matched)} 个文件，"
                f"成功 {success_count} 个，失败 {failure_count} 个；"
                "草稿内容完整，装好剪映后用 --target_dir 重新落盘即可"
            )
            if degraded
            else (
                f"草稿已保存至 {draft_root}，共 {len(matched)} 个文件，"
                f"成功 {success_count} 个，失败 {failure_count} 个"
            )
        ),
    }


def handler(inputs):
    """capcut_plugins 统一入口：handler(inputs) -> dict"""
    param_obj = getattr(inputs, "input", inputs)
    draft_id = _parse_param(param_obj, "draft_id")
    target_dir = _parse_param(param_obj, "target_dir")
    result = download_draft(draft_id, target_dir)
    # 与其余插件保持一致的返回契约：error 字段用字符串
    if result.get("success"):
        result["error"] = None
    return result
