#!/usr/bin/env python3
"""plugin_common.py — shared helpers for the plugin scaffold.

The personal market registry lives under the daimon-share directory
(daimon/plugin-market/<market>/<id>.json, default market personal), and the
register action is always delegated to the client's official CLI
kimi-daimon kimi-plugin register-personal (register only, no install; the
user installs from the "Personal" tab on the plugins page by clicking +,
and the daemon hot-reloads with no restart).

Default staging locations anchor to this skill library root; an explicit
share directory or the KIMI_SHARE_DIR environment variable overrides them.
Reused by create_plugin.py / register_personal.py / cachebuster.py /
validate_plugin.py."""
import json, os, re, shutil, subprocess, sys, time
from pathlib import Path

# Library root: <lib>/skills/<vendor>/<name>/scripts/plugin_common.py
LIB_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_STAGING_DIR = LIB_ROOT / "_inbox" / "plugin-creator"

# ---- constants ----
MAX_PLUGIN_NAME_LENGTH = 64
DEFAULT_CATEGORY = "PRODUCTIVITY"
CATEGORIES = {"PRODUCTIVITY", "DEVELOPER", "FINANCE", "LIFESTYLE_HEALTH", "SYSTEM"}
SCHEMA = "https://catalog.msh.team/misc/kimi.plugin.schema.json"

# ---- Codex 方言插件包布局 ----
# 清单子目录名遵循目标运行时约定；目录名可经环境变量覆盖，技能不在源码里写死
# 其他运行时的配置目录名。这里只维护裸目录名（不含前导点），前导点在拼路径时统一加。
CODEX_MANIFEST_DIRNAME = os.environ.get("CODEX_PLUGIN_MANIFEST_DIRNAME", "codex-plugin")


def codex_manifest_dir(plugin_root: Path) -> Path:
    """插件包内 Codex 方言清单目录（前导点由本函数统一加上）。"""
    return plugin_root / ("." + CODEX_MANIFEST_DIRNAME)


def codex_manifest_rel() -> str:
    """清单文件相对插件根的展示路径（用于错误信息与文档说明）。"""
    return f".{CODEX_MANIFEST_DIRNAME}/plugin.json"


def reconfigure_stdio_utf8():
    """Pin this process's stdout/stderr to UTF-8 (error-tolerant).

    Scaffold output may contain non-ASCII text (plugin names, paths); with
    the Windows default locale (e.g. GBK) and stdout captured through a pipe
    (the standard shape of an Agent invocation), print would raise
    UnicodeEncodeError outright; callers uniformly read as UTF-8.
    PYTHONIOENCODING achieves the same effect but cannot be required of the
    caller, so pinning it at the script entry is the reliable option. Only
    takes effect on Python versions that support reconfigure (3.7+)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass

# Personal market registry (the runtime's own plugins directory; this skill
# never reads or writes it directly):
#   <share>/daimon/plugin-market/<market>/<id>.json — one entry file per plugin
# Entries are validated and written by the client's official CLI
# `kimi-daimon kimi-plugin register-personal`; the installed fact is still
# owned by installed.json of the Kimi Code runtime (maintained by the
# client's install action).


def resolve_daimon_bin(env=None):
    """kimi-daimon binary path = the DAIMON_RUNTIME_BINARY_PATH environment
    variable (the real running path injected by the client when starting the
    daemon, cross-platform; points to kimi-daimon.cmd on Windows). This
    variable always exists in the runtime environment, so there is no
    fallback; a missing value means the script is running outside a daemon
    session and is reported as an error outright."""
    env = os.environ if env is None else env
    value = (env.get("DAIMON_RUNTIME_BINARY_PATH") or "").strip()
    if not value:
        raise RuntimeError(
            "DAIMON_RUNTIME_BINARY_PATH is not set (the client injects it when starting the daemon); "
            "run inside a Kimi session environment, or specify it explicitly with --daimon-bin.")
    return value

# Personal market icon convention: the first matching file under the plugin
# root (<= 256 KiB); the client falls back to a default icon when absent.
ICON_FILE_CANDIDATES = ("icon.png", "icon.jpg", "icon.jpeg", "icon.svg", "icon.webp")
MAX_ICON_BYTES = 256 * 1024

# ---- names ----
def normalize_plugin_name(name: str) -> str:
    n = re.sub(r"[^0-9a-zA-Z]+", "-", name.strip().lower()).strip("-")
    return re.sub(r"-{2,}", "-", n)

def validate_plugin_name(name: str) -> str:
    if not name:
        raise ValueError("plugin name is empty after normalization")
    if len(name) > MAX_PLUGIN_NAME_LENGTH:
        raise ValueError(f"plugin name exceeds {MAX_PLUGIN_NAME_LENGTH} characters: {name}")
    return name

# ---- market names (the plugins/<market>/ directory and the register
# --market flag share the same rules) ----
# Kept consistent with the daimon-side PLUGIN_MARKET_NAME_PATTERN (lowercase
# directory-safe segments).
DEFAULT_MARKET = "personal"
MARKET_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

def normalize_market_name(name: str) -> str:
    """Market name normalization: lowercase, non-lowercase-alphanumerics to hyphens, dedup hyphens and strip leading/trailing hyphens."""
    n = re.sub(r"[^0-9a-z]+", "-", str(name).strip().lower()).strip("-")
    return re.sub(r"-{2,}", "-", n)

def validate_market_name(name: str) -> str:
    if not MARKET_NAME_RE.match(name or ""):
        raise ValueError(
            f"invalid market name (must match {MARKET_NAME_RE.pattern}): {name}")
    return name

def infer_market_from_plugin_path(plugin_dir) -> str | None:
    """Infer the market name from the artifact path of the plugin source
    directory: for `.../plugin-sources/<market>/<name>/` or the legacy
    `.../plugins/<market>/<name>/` shape, take `<market>` (the artifact
    convention of create/convert); otherwise return None. Used as the default
    source of the market name at registration: explicit --market > this
    inference > personal."""
    parts = Path(plugin_dir).resolve().parts
    if len(parts) >= 3 and parts[-3] in ("plugin-sources", "plugins") and MARKET_NAME_RE.match(parts[-2]):
        return parts[-2]
    return None

def resolve_register_market(plugin_dir, market=None) -> str:
    """Full resolution of the registration market: explicit market argument (normalized + validated) > artifact-path inference > personal."""
    if market:
        return validate_market_name(normalize_market_name(str(market)))
    inferred = infer_market_from_plugin_path(plugin_dir)
    return inferred if inferred else DEFAULT_MARKET

def display_name_from_plugin_name(name: str) -> str:
    return " ".join(p.capitalize() for p in re.split(r"[-_]+", name) if p) or name

def plugin_link(plugin_name: str) -> str | None:
    """Plugin detail link (kimi-work://plugin?id=<id>, where id = manifest
    name lowercased, or <id>@<market> for non-personal markets).
    The format authority is personal-plugin-link.ts in daimon-shared; kept
    consistent here. The register CLI's JSON output also carries a link field
    in the same format — prefer that one. Returns None when id does not
    satisfy the plugin id rules (never happens for registered plugins;
    defensive)."""
    pid = str(plugin_name).strip().lower()
    if not re.match(r"^[a-z0-9_-]+(?:\.[a-z0-9_-]+)*(?:@[a-z0-9][a-z0-9_-]{0,63})?$", pid):
        return None
    return f"kimi-work://plugin?id={pid}"

# ---- share dir resolution: KIMI_SHARE_DIR env > explicit argument > library staging ----
def resolve_share_dir(env=None, platform=None):
    """Resolve the daimon-share directory: the KIMI_SHARE_DIR environment
    variable wins; otherwise fall back to the library-local staging directory
    under _inbox (used when scaffolding outside a real client session). The
    host client's real share directory is supplied at runtime via env or an
    explicit --share-dir argument; this skill never hardcodes a per-machine
    home location."""
    env = os.environ if env is None else env
    override = (env.get("KIMI_SHARE_DIR") or "").strip()
    if override:
        return Path(override).expanduser()
    return DEFAULT_STAGING_DIR / "share"

def resolve_plugin_sources_dir(share_dir=None):
    """Builder default source root; explicit share and registration use the same location, independent of the session cwd."""
    share = Path(share_dir).expanduser() if share_dir else resolve_share_dir()
    return share.resolve() / "plugin-sources"


# ---- register into the personal market (via the client's official CLI; register only, no install) ----
def register_personal_plugin(plugin_dir, share_dir=None,
                             daimon_bin=None, node_bin=None, market=None):
    """Register a local plugin directory into the personal market (no install).

    Calls the official
    `kimi-daimon kimi-plugin register-personal <dir> --share-dir <share> [--market <name>] --json`;
    the CLI performs realpath/tree-scan/manifest validation and writes
    <share>/daimon/plugin-market/<market>/<id>.json (registeredBy "cli").
    market resolution order: explicit market argument > market segment of the
    artifact path (plugin-sources/ or legacy plugins/ root) > personal. After
    install, a plugin from a non-personal market uses <id>@<market> as its
    plugin id, and a read-only derived listing marketplace.orig is generated
    in the market directory. Once registered, the plugin appears on the
    client's plugins page under the "Personal" tab (not installed); the user
    clicks + to install, and the daemon hot-reloads active sessions with no
    restart. Re-registering the same id overwrites the entry metadata;
    re-registering the same version prints an "unchanged version" notice.
    Returns the CLI's JSON output ({"raw_output": ...} when unparseable)."""
    plugin_dir = str(Path(plugin_dir).expanduser().resolve())
    share_dir = str(Path(share_dir).expanduser()) if share_dir else str(resolve_share_dir())
    if daimon_bin is None:
        daimon_bin = resolve_daimon_bin()
    if not os.path.exists(daimon_bin):
        raise FileNotFoundError(f"kimi-daimon does not exist: {daimon_bin} (DAIMON_RUNTIME_BINARY_PATH points to an invalid path, or specify with --daimon-bin)")
    if not node_bin:
        # The managed Node sits next to kimi-daimon (daemon-managed layout
        # tools/node/<ver>/bin/), cross-platform (node.exe on Windows); next
        # try node on PATH.
        sibling = os.path.join(os.path.dirname(daimon_bin),
                               "node.exe" if sys.platform == "win32" else "node")
        if os.path.exists(sibling):
            node_bin = sibling
        else:
            node_bin = shutil.which("node")
    if not node_bin:
        raise FileNotFoundError("No usable Node found (no managed node next to kimi-daimon, and none on PATH either; specify with --node)")
    cmd = [daimon_bin, "--node", node_bin, "kimi-plugin", "register-personal", plugin_dir,
           "--share-dir", share_dir, "--json"]
    resolved_market = resolve_register_market(plugin_dir, market)
    if resolved_market != DEFAULT_MARKET or market:
        cmd += ["--market", resolved_market]
    # kimi-daimon on Windows is a .cmd shim and CreateProcess cannot execute
    # batch files directly (WinError 193), so it goes through cmd.exe:
    # /d disables AutoRun, /s /c preserves argument quoting semantics
    if os.name == "nt" and daimon_bin.lower().endswith((".cmd", ".bat")):
        cmd = [os.environ.get("COMSPEC") or "cmd.exe", "/d", "/s", "/c"] + cmd
    # stdout and stderr are captured separately: stdout carries only the
    # CLI's JSON, keeping json.loads reliably parseable (when merged, the
    # CLI's stderr logs can land in the middle of the JSON and batch parsing
    # always breaks); on failure both streams go into the exception so no
    # diagnostics are lost.
    # kimi-daimon CLI output is always UTF-8 (node writing to a pipe stdout
    # is unaffected by the Windows code page); the parent decodes explicitly
    # as utf-8 with error tolerance, so a GBK locale cannot raise
    # UnicodeDecodeError and mask the real result
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          encoding="utf-8", errors="replace")
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    if proc.returncode != 0:
        detail = "\n".join(x for x in (out, err) if x)
        raise RuntimeError(f"kimi-plugin register-personal failed (exit {proc.returncode}):\n{detail}")
    try:
        result = json.loads(out) if out else {}
    except ValueError:
        result = {"raw_output": out}
    if err:
        result["cli_stderr"] = err
    return result

def readback_market_entry(pid, share_dir, market=DEFAULT_MARKET,
                          expected_version="", expected_dir=None):
    """After registration, read back the personal market listing and verify
    that the entry truly exists and that id/pluginVersion/source path match.

    Pure verification: only reads the registry file (entries are always
    written by the official CLI; this function never writes). Returns
    (verified: bool, detail: dict). The version field is whatever the daemon
    actually wrote as pluginVersion (the plugin-market service is the sole
    write point); when expected_version is passed but the entry lacks the
    field, the verification fails — an unreadable version cannot count as a
    version match. The source path field name varies across CLI versions, so
    each candidate is tried in turn; when the entry has none of them, that
    check is skipped."""
    f = Path(share_dir) / "daimon" / "plugin-market" / market / f"{pid}.json"
    if not f.is_file():
        return False, {"error": f"entry file does not exist in the personal market listing: {f}"}
    try:
        entry = json.loads(f.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        return False, {"error": f"listing entry is unreadable or not valid JSON: {e}", "file": str(f)}
    if not isinstance(entry, dict):
        return False, {"error": "listing entry top level is not a JSON object", "file": str(f)}
    name = entry.get("name") or entry.get("id")
    if name != pid:
        return False, {"error": f"listing entry name/id mismatch: {name!r} != {pid!r}",
                       "file": str(f)}
    detail = {"file": str(f), "name": name, "checks": ["id"]}
    entry_version = entry.get("pluginVersion")
    detail["version"] = entry_version
    if expected_version:
        if not entry_version:
            return False, {**detail,
                           "error": "listing entry lacks the pluginVersion field; cannot check the version"}
        if entry_version != expected_version:
            return False, {**detail,
                           "error": f"version mismatch: listing {entry_version!r} != this registration {expected_version!r}"}
        detail["checks"].append("version")
    for key in ("source", "sourcePath", "source_path", "path", "dir", "pluginDir"):
        if isinstance(entry.get(key), str) and entry[key]:
            detail["sourcePath"] = entry[key]
            if expected_dir is not None:
                try:
                    same = (Path(entry[key]).expanduser().resolve()
                            == Path(expected_dir).resolve())
                except OSError:
                    same = entry[key] == str(expected_dir)
                if not same:
                    return False, {**detail,
                                   "error": f"source path mismatch: listing {entry[key]!r} != this registration {expected_dir!s}"}
                detail["checks"].append("sourcePath")
            break
    return True, detail

# ---- icon: --icon-url downloaded as icon.<ext> under the plugin root ----
def fetch_icon_file(icon_url, plugin_root, max_bytes=MAX_ICON_BYTES):
    """Download iconUrl as icon.<ext> under the plugin root (personal market
    icon convention).

    content-type must be image/* (missing or wrong means no file is
    generated; the extension only decides the on-disk suffix and cannot serve
    as a pass criterion); extensions are limited to png/jpg/jpeg/svg/webp;
    size must not exceed max_bytes (the personal market per-icon limit).
    Calling this function means "replace the icon", so candidate icon files
    in the directory are cleaned up at entry, preventing a stale icon from
    being silently kept when the download/validation fails. On success
    returns the written Path; on failure prints a warning and returns None
    (does not block the scaffold; the iconUrl in the manifest is still kept,
    and the client plugins page still uses it for local plugins)."""
    import urllib.request
    ext_map = {
        "image/png": ".png", "image/jpeg": ".jpg",
        "image/svg+xml": ".svg", "image/webp": ".webp",
    }
    url_ext = os.path.splitext(str(icon_url).split("?")[0])[1].lower()
    # Calling this function means "replace the icon": clean up candidate icon
    # files in the directory first, otherwise a stale icon would be silently
    # kept under the personal market's "first match" semantics when the
    # download/validation fails.
    cleaned_stale = False
    for candidate in ICON_FILE_CANDIDATES:
        stale = Path(plugin_root) / candidate
        if stale.is_file():
            stale.unlink()
            cleaned_stale = True
    stale_note = " (stale icon candidate files cleaned up)" if cleaned_stale else ""
    try:
        with urllib.request.urlopen(str(icon_url), timeout=15) as resp:
            content_type = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            data = resp.read(max_bytes + 1)
    except Exception as e:  # noqa: BLE001 — any download failure degrades to a warning
        print(f"warning: icon download failed (iconUrl kept, no icon file generated){stale_note}: {e}")
        return None
    if not content_type.startswith("image/"):
        print(f"warning: icon content-type is not an image ({content_type or 'unknown'}); no icon file generated.{stale_note}")
        return None
    ext = ext_map.get(content_type) or (
        url_ext if url_ext in (".png", ".jpg", ".jpeg", ".svg", ".webp") else "")
    if not ext:
        print(f"warning: cannot determine the icon extension (content-type {content_type}); no icon file generated.")
        return None
    if len(data) > max_bytes:
        print(f"warning: icon exceeds {max_bytes // 1024} KiB; no icon file generated (the personal market omits oversized icons).")
        return None
    if len(data) == 0:
        print("warning: icon response body is empty; no icon file generated.")
        return None
    dest = Path(plugin_root) / f"icon{ext}"
    dest.write_bytes(data)
    print(f"icon -> {dest.name} ({len(data)} bytes)")
    return dest

# ---- mandatory validation before registration ----
def run_validator(plugin_dir, validator=None):
    """Run validate_plugin.py before registration: return True on 0 errors;
    return False on validation failure or validator crash. Does not block
    when the validator does not exist (returns True)."""
    validator = validator or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                          "validate_plugin.py")
    if not os.path.exists(validator):
        return True
    return subprocess.call([sys.executable, validator, str(plugin_dir)]) == 0

# ---- file IO ----
def winlong(path):
    """On Windows, prefix absolute paths with \\\\?\\ to bypass MAX_PATH=260:
    with the system default LongPathsEnabled=0, Python file APIs fail on deep
    paths with WinError 3/206; the prefix skips that check. Pure path
    operations like os.path.join/relpath/basename are unaffected by the
    prefix. Returned unchanged on macOS/Linux."""
    if os.name != "nt":
        return path
    path = os.path.abspath(path)
    return path if path.startswith("\\\\?\\") else "\\\\?\\" + path

def load_json(path):
    with open(winlong(path), encoding="utf-8") as f:
        return json.load(f)

def write_json(path, data, force=False):
    path = Path(winlong(path))
    if path.exists() and not force:
        raise FileExistsError(f"{path} already exists (use force to overwrite)")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return path

def create_stub_file(path, content, force=False):
    """Silently skip (no error) when the file exists and force is not set."""
    path = Path(path)
    if path.exists() and not force:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return True

def bump_patch_version(version):
    """Increment the patch digit: strip build metadata and prerelease
    (+local.x / -beta.1 etc.), X.Y.Z -> X.Y.(Z+1). Falls back to 0.1.0 when
    the value cannot be parsed as X.Y.Z. Used for version management on
    create_plugin.py --force reruns."""
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", str(version or "").strip())
    if not m:
        return "0.1.0"
    return f"{m.group(1)}.{m.group(2)}.{int(m.group(3)) + 1}"


def bump_local_version(version):
    """Development iteration version: strip any existing +local.* and append
    +local.<timestamp> to the base version. The personal market detects
    updates by version-string inequality, so the formal semver stays
    unpolluted. Used by cachebuster.py and update_plugin.py."""
    base = re.sub(r"\+local\..*$", "", str(version or "0.1.0"))
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime())
    return f"{base}+local.{stamp}"


# ---- mcp.json reading ----
def read_mcp_servers(path):
    """Read mcpServers from mcp.json (bad files/missing fields treated as empty). Small read-only file."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    if not isinstance(d, dict):
        return {}
    servers = d.get("mcpServers")
    return servers if isinstance(servers, dict) else {}


# ---- manifest (kimi.plugin.json) ----
# Localization (platform spec §5.5): interface.defaultLocale declares the
# base copy language (zh-CN/en-US only); interface.locales points to the
# locales/<BCP-47>.json override file directory; the platform requires the
# two together to cover at least zh-CN and en-US (when the base is zh-CN,
# locales/ must contain en-US.json, and vice versa).
SUPPORTED_BASE_LOCALES = ("zh-CN", "en-US")

# Scaffold fallback copy for generated manifests, keyed by base locale. These
# strings ship in kimi.plugin.json when the user provides no description, so
# they follow the base locale instead of defaulting to English.
FALLBACK_COPY = {
    "zh-CN": {
        "short": "在 Kimi 里使用 {display_name}",
        "long": "{display_name} 的 Kimi 本地插件。",
        "try_prompt": "用 {display_name} 帮我完成一个任务",
        "description": "{display_name} 插件",
    },
    "en-US": {
        "short": "Use {display_name} in Kimi",
        "long": "Kimi local plugin for {display_name}.",
        "try_prompt": "Ask {display_name} to help me with a task",
        "description": "{display_name} plugin",
    },
}

def detect_base_locale(*texts):
    """Base language: any text containing CJK characters -> zh-CN, otherwise en-US."""
    for text in texts:
        if isinstance(text, str) and re.search(r"[一-鿿]", text):
            return "zh-CN"
    return "en-US"

def other_platform_locale(base):
    """The other platform language paired with the base (base zh-CN -> en-US, anything else -> zh-CN)."""
    return "en-US" if base == "zh-CN" else "zh-CN"

def build_locales_doc(manifest):
    """Extract localizable keys from the manifest (platform spec §5.5) and
    generate the content of locales/<lang>.json (full key set, values taken
    from the base copy; translate into the target language before publishing —
    the host falls back to the base for missing keys, but platform validation
    does not accept missing keys). Localizable keys:
    displayName/shortDescription/longDescription/developerName/tryPrompts,
    plus displayName/description of each key under
    mcpOverrides/skillOverrides (iconUrl is not in the localization set)."""
    itf = manifest.get("interface") or {}
    doc = {}
    for key in ("displayName", "shortDescription", "longDescription", "developerName"):
        value = itf.get(key)
        if isinstance(value, str) and value.strip():
            doc[key] = value
    prompts = itf.get("tryPrompts")
    if isinstance(prompts, list):
        prompts = [p for p in prompts if isinstance(p, str) and p.strip()]
        if prompts:
            doc["tryPrompts"] = prompts
    for field in ("mcpOverrides", "skillOverrides"):
        overrides = itf.get(field)
        if not isinstance(overrides, dict):
            continue
        cleaned = {}
        for key, entry in overrides.items():
            if not isinstance(entry, dict):
                continue
            item = {k: v for k, v in entry.items()
                    if k in ("displayName", "description") and isinstance(v, str) and v.strip()}
            if item:
                cleaned[key] = item
        if cleaned:
            doc[field] = cleaned
    return doc

def build_plugin_json(name, display_name, a):
    base_locale = getattr(a, "locale", None) or detect_base_locale(
        display_name, a.description, a.short, a.long)
    copy = FALLBACK_COPY.get(base_locale, FALLBACK_COPY["en-US"])
    short = a.short or copy["short"].format(display_name=display_name)
    long_desc = a.long or a.description or copy["long"].format(display_name=display_name)
    # tryPrompts: required by the platform (at least one); --try-prompts
    # separates multiple entries with |; by default one is derived from the
    # description
    try_prompts = [p.strip() for p in (getattr(a, "try_prompts", None) or "").split("|") if p.strip()]
    if not try_prompts:
        try_prompts = [a.description] if a.description else [copy["try_prompt"].format(display_name=display_name)]
    m = {
        "$schema": SCHEMA, "name": name, "version": "0.1.0",
        "description": a.description or copy["description"].format(display_name=display_name),
        "keywords": [k.strip() for k in (a.keywords or "").split(",") if k.strip()],
        "author": a.author or "Local developer", "license": "MIT",
        "skillInstructions": a.skill_instructions or "",
        "interface": {
            "displayName": display_name,
            "shortDescription": short,
            "longDescription": long_desc,
            "developerName": a.author or "Local developer",
            "websiteURL": a.homepage or "",
            "iconUrl": a.icon_url or "",
            "category": a.category or DEFAULT_CATEGORY,
            "defaultLocale": base_locale,
            "locales": "./locales/",
            "tryPrompts": try_prompts,
        },
    }
    # The platform requires every root Skill / MCP server to have displayName
    # and description (provided by overrides)
    if a.type in ("skill-only", "mcp+skills"):
        m["skills"] = "./skills/"
        m["interface"]["skillOverrides"] = {
            name: {"displayName": display_name, "description": short}}
    if a.type in ("mcp", "mcp+skills"):
        if getattr(a, "mcp_url", None):
            m["mcpServers"] = {name: {"url": a.mcp_url}}  # do not write enabledTools: an empty array is a blank whitelist (no tools registered at all); omitting it means the full set
        else:
            m["mcpServers"] = {name: {"command": "TODO_CMD", "args": []}}
            m["interface"]["hostKind"] = "local"
            m["interface"]["platforms"] = ["macos", "linux", "windows"]
        m["interface"]["mcpOverrides"] = {
            name: {"displayName": display_name, "description": short}}
    # The remaining components of the Kimi Code v1 manifest (the raw JSON
    # format follows the manifest.ts parser):
    # agents/commands are "./"-prefixed directory paths (string or string
    # array); sessionStart references a skill shipped with the plugin;
    # systemPromptPath is a "./"-prefixed file path; hooks is an array of
    # {event, command, timeout?} objects (HookDefSchema, strict).
    if getattr(a, "with_agents", False):
        m["agents"] = ["./agents/"]
    if getattr(a, "with_commands", False):
        m["commands"] = "./commands/"
    if getattr(a, "with_session_start", False):
        m["sessionStart"] = {"skill": name}
    if getattr(a, "with_system_prompt", False):
        m["systemPromptPath"] = "./system-prompt.md"
    if getattr(a, "with_hooks", False):
        m["hooks"] = [{"event": "SessionStart", "command": "bash ./hooks/session-start.sh"}]
    return m
