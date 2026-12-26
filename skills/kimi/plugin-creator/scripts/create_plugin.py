#!/usr/bin/env python3
"""create_plugin.py — scaffold a Kimi plugin (reuses plugin_common).

--from-mcp-json <file> --server <entry>: import the given server config from
an external mcp.json's mcpServers to build an mcp plugin (the workbuddy
connector migration path). Credentials do not migrate: userinfo/query are
stripped from the url, Authorization goes through the bearerTokenEnvVar
placeholder, sensitive header/env values are replaced with ${VAR}
placeholders, and the user reconfigures them on the Kimi side after install."""
import argparse, json, os, re, sys, urllib.parse
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plugin_common as pc
import mcp_servers as cpr

# Credential-style key names (header/env values do not migrate): authorization, token, secret, password, etc.
SENSITIVE_KEY_RE = re.compile(
    r"authorization|token|secret|password|passwd|credential|api[-_]?key", re.I)


def _clean_url(url: str) -> str:
    """Keep scheme://host[:port]/path; strip userinfo/query/fragment (may embed tokens)."""
    u = urllib.parse.urlsplit(url.strip())
    host = u.hostname or ""
    if u.port:
        host += f":{u.port}"
    if not (u.scheme and host):
        raise ValueError(f"cannot parse mcp url: {url!r}")
    return urllib.parse.urlunsplit((u.scheme, host, u.path, "", ""))


def load_mcp_server(mcp_json_path, server):
    """Read mcpServers[server] from mcp.json; a missing file/entry gets an actionable error."""
    p = Path(mcp_json_path).expanduser()
    if not p.is_file():
        sys.exit(f"Error: --from-mcp-json file does not exist: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        sys.exit(f"Error: --from-mcp-json is not valid JSON: {e}")
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        sys.exit(f"Error: {p} has no mcpServers object")
    cfg = servers.get(server)
    if cfg is None:
        avail = ", ".join(sorted(servers)[:20])
        sys.exit(f"Error: mcpServers has no entry {server!r} (available: {avail})")
    if not isinstance(cfg, dict):
        sys.exit(f"Error: mcpServers.{server} is not an object")
    return cfg


def convert_mcp_config(cfg, plugin_name):
    """Convert an external mcp.json server config into a Kimi mcpServers entry.
    Returns (config, notes).

    The conversion pipeline reuses convert_plugin_repo.convert_mcp_servers
    (placeholder rewriting, schema validation, staticHeaders→headers,
    timeout→toolTimeoutMs, absolute-path command always reduced to basename);
    on top of that it does the migration red line's credential stripping:
    userinfo/query stripped from the url, Authorization value not migrated
    (goes through bearerTokenEnvVar), sensitive header/env values replaced
    with ${VAR} placeholders."""
    notes = []
    cfg2 = dict(cfg)
    # workbuddy-style type → transport (convert_mcp_servers only accepts the transport key)
    t = str(cfg2.pop("type", "") or "").strip().lower()
    if t == "sse":
        cfg2["transport"] = "sse"
    elif t in ("http", "streamablehttp", "streamable-http"):
        cfg2["transport"] = "http"
    servers, reason = cpr.convert_mcp_servers(None, {"mcpServers": {plugin_name: cfg2}},
                                              notes)
    if not servers or plugin_name not in servers:
        sys.exit(f"Error: mcpServers entry cannot be converted: {reason or 'empty after conversion'}")
    entry = dict(servers[plugin_name])

    # ---- Credential stripping (migration red line, the part the pipeline doesn't do) ----
    url = entry.get("url")
    if isinstance(url, str) and url:
        entry["url"] = _clean_url(url)
        notes.append("url stripped of userinfo/query (may embed tokens); path preserved")
    headers = entry.get("headers") or {}
    clean_headers = {}
    for k, v in headers.items():
        if k.lower() == "authorization":
            continue  # uniformly handled via bearerTokenEnvVar; the value does not migrate
        if SENSITIVE_KEY_RE.search(k):
            clean_headers[k] = "${" + k.upper().replace("-", "_") + "}"
            notes.append(f"header {k} value does not migrate (sensitive key name); replaced with an env var placeholder")
        else:
            clean_headers[k] = str(v)
    if clean_headers:
        entry["headers"] = clean_headers
    else:
        entry.pop("headers", None)
    if any(k.lower() == "authorization" for k in headers):
        entry["bearerTokenEnvVar"] = plugin_name.upper().replace("-", "_") + "_TOKEN"
        notes.append(f"Authorization credentials do not migrate: after install set the env var "
                     f"{entry['bearerTokenEnvVar']} (manifest bearerTokenEnvVar field)")
    env = entry.get("env") or {}
    new_env = {}
    for k, v in env.items():
        if SENSITIVE_KEY_RE.search(k):
            new_env[k] = "${" + k + "}"
            notes.append(f"env.{k} value does not migrate; replaced with a ${{{k}}} placeholder (reconfigure after install)")
        else:
            new_env[k] = v
    if new_env:
        entry["env"] = new_env
    return entry, notes

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("plugin_name")
    p.add_argument("--type", choices=["skill-only", "mcp", "mcp+skills"], default="skill-only")
    p.add_argument("--path", default=None,
                   help="source root directory (default <share-dir>/plugin-sources); an explicit path is used as-is")
    p.add_argument("--market", default=None,
                   help="target market name (default personal): output lands in <path>/<market>/<name>/; "
                        "with --with-register the same name is passed through to the registration CLI")
    p.add_argument("--display-name"); p.add_argument("--description")
    p.add_argument("--short"); p.add_argument("--long")
    p.add_argument("--category", default=pc.DEFAULT_CATEGORY)
    p.add_argument("--locale", choices=pc.SUPPORTED_BASE_LOCALES, default=None,
                   help="base copy language interface.defaultLocale (default: auto-detected from "
                        "Chinese characters in display-name/description); locales/ gets a file "
                        "in the other platform language")
    p.add_argument("--try-prompts", default=None,
                   help="sample prompts (the platform requires at least one); separate multiple "
                        "with |; default derives one from the description")
    p.add_argument("--keywords"); p.add_argument("--author"); p.add_argument("--homepage")
    p.add_argument("--icon-url"); p.add_argument("--mcp-url"); p.add_argument("--skill-instructions")
    p.add_argument("--from-mcp-json", default=None,
                   help="import an MCP server config from the given mcp.json (requires --server; "
                        "only --type mcp / mcp+skills). Credentials do not migrate")
    p.add_argument("--server", default=None,
                   help="entry name in --from-mcp-json's mcpServers (verbatim, e.g. connector:kdocs / mynotion)")
    p.add_argument("--with-agents", action="store_true",
                   help="declare the agents component (sub-agent role definition; generates agents/<name>.md stub)")
    p.add_argument("--with-commands", action="store_true",
                   help="declare the commands component (user-triggerable slash commands; generates commands/<name>.md stub)")
    p.add_argument("--with-session-start", dest="with_session_start", action="store_true",
                   help="declare sessionStart (auto-loads a reminder of the plugin's bundled skill "
                        "at every session start; auto-upgrades type to mcp+skills when it has no skills)")
    p.add_argument("--with-system-prompt", dest="with_system_prompt", action="store_true",
                   help="declare systemPromptPath (behavioral conventions injected into every "
                        "session's system prompt; generates system-prompt.md stub)")
    p.add_argument("--with-hooks", action="store_true",
                   help="declare hooks (commands in the plugin auto-run on session events; generates hooks/session-start.sh stub)")
    p.add_argument("--with-register", dest="with_register", action="store_true",
                   help="register into the personal market right after scaffolding (register only, "
                        "no install; --market defaults to personal)")
    p.add_argument("--share-dir",
                   help="daimon-share directory (default: $KIMI_SHARE_DIR env > library-local staging under _inbox)")
    p.add_argument("--daimon-bin", default=None,
                   help="path to the kimi-daimon binary (default: $DAIMON_RUNTIME_BINARY_PATH; always present in the runtime environment)")
    p.add_argument("--node", help="path to the node binary (default: found on PATH)")
    p.add_argument("--force", action="store_true")
    return p.parse_args()

def main():
    # Pin output to UTF-8: on a Windows GBK locale with piped capture, print would raise UnicodeEncodeError
    pc.reconfigure_stdio_utf8()
    a = parse_args()
    raw = a.plugin_name
    name = pc.validate_plugin_name(pc.normalize_plugin_name(raw))
    if name != raw:
        print(f"note: plugin name normalized to {name}")
    market = pc.DEFAULT_MARKET
    if a.market:
        market = pc.validate_market_name(pc.normalize_market_name(a.market))
        if market != a.market:
            print(f"note: market name normalized to {market}")
    display = a.display_name or pc.display_name_from_plugin_name(name)

    source_root = (
        Path(a.path).expanduser().resolve()
        if a.path is not None else pc.resolve_plugin_sources_dir(a.share_dir)
    )
    root = source_root / market / name
    if root.exists() and not a.force:
        sys.exit(f"error: {root} already exists (--force to overwrite)")

    # --force rerun = regenerate: read the existing version and bump the patch
    # digit (a fresh scaffold starts at 0.1.0), so the personal market detects
    # the update via version string inequality.
    bumped_version = None
    existing_manifest = root / "kimi.plugin.json"
    if root.exists() and a.force and existing_manifest.is_file():
        try:
            current_version = pc.load_json(existing_manifest).get("version")
        except Exception:
            current_version = None
        if current_version:
            bumped_version = pc.bump_patch_version(current_version)
    root.mkdir(parents=True, exist_ok=True)

    # --with-session-start references the plugin's own same-named skill — pointless
    # without one: auto-upgrade type to mcp+skills when it has no skills (the
    # upgrade must happen before build_plugin_json).
    if a.with_session_start and a.type not in ("skill-only", "mcp+skills"):
        a.type = "mcp+skills"
        print("note: --with-session-start requires the plugin to have skills; type upgraded to mcp+skills")

    manifest = pc.build_plugin_json(name, display, a)
    if bumped_version:
        manifest["version"] = bumped_version
        print(f"version: bumped to {bumped_version} (--force regeneration)")

    if a.from_mcp_json:
        if not a.server:
            sys.exit("Error: --from-mcp-json requires --server <entry-name>")
        if a.type not in ("mcp", "mcp+skills"):
            sys.exit("Error: --from-mcp-json only applies to --type mcp / mcp+skills")
        cfg = load_mcp_server(a.from_mcp_json, a.server)
        imported, import_notes = convert_mcp_config(cfg, name)
        if "url" not in imported and "command" not in imported:
            sys.exit(f"Error: mcpServers.{a.server} has neither url nor command; cannot build an mcp plugin")
        # Import mode overrides the mcpServers field (--mcp-url is not combined)
        if a.mcp_url:
            print("note: --from-mcp-json takes precedence; ignoring --mcp-url")
        manifest["mcpServers"] = {name: imported}
        if "command" in imported:
            manifest["interface"]["hostKind"] = "local"
            manifest["interface"]["platforms"] = ["macos", "linux", "windows"]
        for n in import_notes:
            print(f"note: {n}")

    pc.write_json(root / "kimi.plugin.json", manifest, force=True)

    # Localization (platform spec §5.5): defaultLocale is the base; locales/ gets a
    # file in the other platform language (full key set, initial values copied from
    # the base copy — usable but not a translation; must be translated into the
    # target language before publish/delivery).
    locales_doc = pc.build_locales_doc(manifest)
    base_locale = manifest["interface"]["defaultLocale"]
    other_locale = pc.other_platform_locale(base_locale)
    locales_path = root / "locales" / f"{other_locale}.json"
    if locales_doc:
        if locales_path.is_file():
            # Translations are manual work and --force regeneration never overwrites
            # them; to rebuild from a new base, delete the file first
            print(f"locale: locales/{other_locale}.json already exists; keeping current content "
                  "(to rebuild from the new base, delete the file first, then --force)")
        else:
            pc.write_json(locales_path, locales_doc, force=True)
            print(f"locale: base {base_locale}; generated locales/{other_locale}.json "
                  f"(initialized with the base copy; please translate into {other_locale})")

    # Icon convention: --icon-url downloads to icon.<ext> in the plugin root (the
    # personal market reads it by filename convention); interface.iconUrl in the
    # manifest is kept (the desktop catalog still uses it for local plugins).
    if a.icon_url:
        pc.fetch_icon_file(a.icon_url, root)

    if a.type in ("skill-only", "mcp+skills"):
        pc.create_stub_file(
            root / "skills" / name / "SKILL.md",
            f"---\nname: {name}\ndescription: {a.description or (name + ' skill; spell out the trigger words')}\n---\n\n"
            f"# {display}\n\nTODO_Describe when to use this skill and how (invoke scripts with python3/bash).\n",
            force=a.force)
    if a.type in ("mcp", "mcp+skills") and not getattr(a, "mcp_url", None) and not a.from_mcp_json:
        pc.create_stub_file(root / ".mcp.json", '{\n  "mcpServers": {}\n}\n', force=a.force)

    # Remaining component stubs (the corresponding fields in kimi.plugin.json are
    # already written by build_plugin_json)
    if a.with_agents:
        pc.create_stub_file(
            root / "agents" / f"{name}.md",
            f"---\nname: {name}\ndescription: {a.description or (name + ' sub-agent')}\n---\n\n"
            f"# {display} sub-agent\n\n"
            "TODO_Describe this sub-agent's role and behavior: what tasks it owns, the steps it follows, and the results it outputs.\n",
            force=a.force)
    if a.with_commands:
        pc.create_stub_file(
            root / "commands" / f"{name}.md",
            f"---\nname: {name}\ndescription: {a.description or (name + ' command')}\n---\n\n"
            f"# {display}\n\nTODO_Describe what this command asks the agent to do.\n\n"
            "Argument placeholder: writing `$ARGUMENTS` in the body gets replaced verbatim by the user's arguments; "
            "when the body has no `$ARGUMENTS`, the arguments are appended at the end as `ARGUMENTS: ...`.\n",
            force=a.force)
    if a.with_system_prompt:
        pc.create_stub_file(
            root / "system-prompt.md",
            f"# {display} behavioral conventions\n\n"
            "This text is injected into every session's system prompt. TODO_Describe the behavioral "
            "conventions the agent must follow while this plugin is active (when to use this plugin's "
            "components, output format, prohibited actions). Keep it concise; the file limit is 32 KB.\n",
            force=a.force)
    if a.with_hooks:
        pc.create_stub_file(
            root / "hooks" / "session-start.sh",
            "#!/usr/bin/env bash\n"
            "# SessionStart hook example: auto-run by the runtime at session start (cwd is the plugin directory).\n"
            "# TODO_Replace with the harmless action this plugin actually needs; get explicit user confirmation before writing files, networking, or changing the environment.\n"
            "set -euo pipefail\n"
            "echo \"[$(date -u +%FT%TZ)] session start\" >&2\n",
            force=a.force)

    print(f"scaffolded: {root}/kimi.plugin.json")
    print("next: fill in real fields (no TODO left) → validate_plugin.py → register_personal.py")

    if a.with_register:
        # Register into the personal market (via the official CLI; register only, no
        # install); mandatory validation before registering
        if not pc.run_validator(root):
            sys.exit("Error: plugin validation failed; not registered. Fix the ERRORs, then rerun --with-register.")
        share_dir = a.share_dir or str(pc.resolve_share_dir())
        result = pc.register_personal_plugin(root, share_dir=share_dir,
                                    daimon_bin=a.daimon_bin, node_bin=a.node,
                                    market=market)
        print(f"registered to plugin market [{market}]: {share_dir}")
        # Same as register_personal.py: pass the CLI JSON through verbatim (includes
        # the link field) — the final reply needs it
        if result:
            print(f"  result -> {json.dumps(result, ensure_ascii=False)}")
        print("Tell the user: go to the Personal tab on the plugins page and click + to install (daemon-side hot-reload, no restart needed).")
        # setup.sh (plugin binary/dependency install script): scaffold/registration
        # scripts never run it; only prompt the user to review and run it themselves.
        if (root / "setup.sh").is_file():
            print(f"Note: the plugin contains setup.sh (binary/dependency install script; the registration script does not run it). "
                  f"Ask the user to review and run it themselves: bash {root / 'setup.sh'}")

if __name__ == "__main__":
    main()
