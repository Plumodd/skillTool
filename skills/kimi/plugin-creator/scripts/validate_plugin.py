#!/usr/bin/env python3
"""validate_plugin.py — Validate a Kimi plugin locally.
Checks kimi.plugin.json for required fields/format/component paths/icon/TODO.
No network, no token. Exit code is non-zero when there is any ERROR."""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plugin_common as pc

def load(path):
    mf = os.path.join(path, "kimi.plugin.json")
    if not os.path.isfile(mf):
        print(f"[ERROR] cannot find {mf}"); sys.exit(1)
    try:
        return json.load(open(mf, encoding="utf-8")), mf
    except Exception as e:
        print(f"[ERROR] kimi.plugin.json is not valid JSON: {e}"); sys.exit(1)

def walk_todo(o, path=""):
    hits = []
    if isinstance(o, str):
        if "TODO" in o: hits.append(path)
    elif isinstance(o, dict):
        for k, v in o.items(): hits += walk_todo(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o): hits += walk_todo(v, f"{path}[{i}]")
    return hits

def frontmatter_name(body):
    """The name scalar inside a frontmatter block: accepts all three YAML styles
    (double-quoted, single-quoted, bare); returns the bare name (quotes stripped
    from quoted scalars); returns None when not found."""
    m = re.search(r"^name:\s*(?:\"([^\"]+)\"|'([^']+)'|(\S+))", body, re.M)
    if not m:
        return None
    return next((g for g in m.groups() if g), None)

def read_text_head(path, errs, limit=65536):
    """Read up to `limit` characters of a UTF-8 text file for frontmatter checks.
    A non-UTF-8 file (e.g. one saved as GBK) becomes a readable [ERROR] entry
    instead of crashing the whole run with a UnicodeDecodeError traceback;
    returns None in that case so the caller skips the content checks."""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read(limit)
    except UnicodeDecodeError as e:
        errs.append(f"{path} is not UTF-8 encoded ({e}); save the file as UTF-8")
        return None

def main():
    # Pin output to UTF-8: on a Windows GBK locale, piped print() raises UnicodeEncodeError
    pc.reconfigure_stdio_utf8()
    if len(sys.argv) < 2:
        sys.exit("usage: python3 validate_plugin.py <plugin-dir>")
    root = sys.argv[1]
    m, mf = load(root)
    errs, warns = [], []
    root_skill_names = set()  # frontmatter name set of the root Skills (for overrides key matching)

    name = m.get("name", "")
    if not name: errs.append("missing name")
    elif not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name): errs.append(f"name is not kebab-case: {name}")

    ver = m.get("version", "")
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?(\+[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?", ver):
        errs.append(f"version must be standard semver x.y.z (may carry -prerelease or +local.timestamp): {ver!r}")

    itf = m.get("interface", {})
    if not isinstance(itf, dict):
        errs.append("interface must be an object"); itf = {}
    if not itf.get("displayName"): warns.append("interface.displayName is empty")
    if not itf.get("category"): errs.append("interface.category is missing (without it the plugin may be invisible in the market)")
    icon = itf.get("iconUrl", "")
    if icon and not re.match(r"https?://.+\.(png|jpg|jpeg|svg|webp|ico)(\?.*)?$", icon, re.I):
        warns.append(f"iconUrl format looks suspicious (a direct image link is recommended): {icon}")
    # hostKind/platforms/out-of-spec fields: aligned with the online schema and runtime
    SPEC_INTERFACE_FIELDS = ("displayName", "shortDescription", "longDescription", "developerName",
                             "websiteURL", "iconUrl", "category", "hostKind", "platforms",
                             "defaultLocale", "locales", "tryPrompts", "brandColor",
                             "mcpOverrides", "skillOverrides", "showcase")
    for f in itf:
        if f not in SPEC_INTERFACE_FIELDS:
            warns.append(f"interface.{f} is not in the field spec (unknown to the runtime/market; recommend deleting)")
    host_kind = itf.get("hostKind")
    if host_kind is not None and host_kind not in ("hosted", "local"):
        errs.append(f"interface.hostKind is invalid (limited to hosted/local): {host_kind!r}")
    platforms = itf.get("platforms")
    if platforms is not None:
        VALID_PLATFORMS = ("macos", "windows", "linux", "ios", "android", "harmonyos")
        if not isinstance(platforms, list) or any(p not in VALID_PLATFORMS for p in platforms):
            errs.append(f"interface.platforms contains an invalid platform (limited to {'/'.join(VALID_PLATFORMS)}): {platforms!r}")

    # Personal market icon convention: icon.png|jpg|jpeg|svg|webp at the plugin root
    # (first match, <= 256 KiB). May coexist with iconUrl or replace it; when both
    # are missing no error is reported (the client falls back to a default icon).
    for icon_file in ("icon.png", "icon.jpg", "icon.jpeg", "icon.svg", "icon.webp"):
        icon_path = os.path.join(root, icon_file)
        if os.path.isfile(icon_path):
            size = os.path.getsize(icon_path)
            if size > 256 * 1024:
                warns.append(f"{icon_file} exceeds 256 KiB ({size} bytes); the personal market will omit this icon")
            break

    for f in ("id", "entryPoints", "permissions", "tools", "apps", "inject", "configFile"):
        if f in m: warns.append(f"unsupported top-level field (the client ignores it; recommend deleting): {f}")
    for f in ("displayName", "category", "iconUrl"):
        if f in m: warns.append(f"{f} belongs under interface, not as a top-level field")

    if "skills" in m:
        # skills officially supports a single "./" path or an array of paths; any
        # other type is an ERROR rather than a crash
        raw = m["skills"]
        paths = raw if isinstance(raw, list) else [raw]
        if not all(isinstance(p, str) for p in paths):
            errs.append(f"skills must be a path string or an array of strings: {raw!r}")
        else:
            for p in paths:
                # normpath normalizes trailing slashes and forward slashes:
                # \\?\-prefixed paths (Windows long paths) skip slash conversion,
                # and joining a field value containing "/" directly would misjudge
                # existence
                sd = os.path.normpath(os.path.join(root, p[2:] if p.startswith("./") else p))
                if not os.path.isdir(sd): errs.append(f"skills path does not exist: {sd}")
                else:
                    skill_mds = [os.path.join(sd, d, "SKILL.md") for d in os.listdir(sd)
                                 if os.path.isdir(os.path.join(sd, d))
                                 and os.path.isfile(os.path.join(sd, d, "SKILL.md"))]
                    if not skill_mds:
                        warns.append(f"no <name>/SKILL.md found under skills/: {sd}")
                    for smd in skill_mds:
                        # A directory-form SKILL.md must have frontmatter name +
                        # description, otherwise the skill will not be loaded
                        head = read_text_head(smd, errs)
                        if head is None:
                            continue
                        fm = re.match(r"^---\s*\n(.*?)\n---", head, re.S)
                        if not fm:
                            errs.append(f"{smd} is missing frontmatter (--- name/description ---); the skill will not be triggered automatically")
                        else:
                            body = fm.group(1)
                            fm_name = frontmatter_name(body)
                            if fm_name:
                                root_skill_names.add(fm_name)
                            else:
                                errs.append(f"{smd} frontmatter is missing name")
                            if not re.search(r"^description:\s*\S+", body, re.M):
                                errs.append(f"{smd} frontmatter is missing description (the agent relies on it to decide when to load the skill)")
    mcp = m.get("mcpServers")
    if mcp is not None and not isinstance(mcp, dict):
        errs.append("mcpServers must be an object ({name: {url|command}})")
    MCP_ALLOWED_KEYS = {"command", "args", "env", "cwd", "executor", "url", "headers", "auth",
                        "bearerTokenEnvVar", "transport", "enabledTools", "disabledTools",
                        "enabled", "startupTimeoutMs", "toolTimeoutMs"}
    for k, s in ((mcp or {}) if isinstance(mcp, dict) else {}).items():
        if not isinstance(s, dict):
            errs.append(f"mcpServers.{k} must be an object")
        else:
            extra = [sk for sk in s if sk not in MCP_ALLOWED_KEYS]
            if extra:
                warns.append(f"mcpServers.{k} contains out-of-spec keys (the runtime strips them): {', '.join(extra)}")
            if not (s.get("url") or s.get("command")):
                errs.append(f"mcpServers.{k} has neither url nor command")

    # ---- Path helper: agents/commands/systemPromptPath in the raw JSON must all
    # start with "./" and must not resolve outside the plugin directory ----
    abs_root = os.path.realpath(root)
    def resolve_in_root(p):
        dest = os.path.realpath(os.path.join(abs_root, p))
        if dest != abs_root and not dest.startswith(abs_root + os.sep):
            return None
        return dest

    # ---- agents: a string or an array of strings; each is a "./"-prefixed
    # directory containing at least one .md, and each .md must have frontmatter
    # name + description (without them the agent is not recognized; ERROR) ----
    if "agents" in m:
        raw = m["agents"]
        paths = raw if isinstance(raw, list) else [raw]
        if not all(isinstance(p, str) for p in paths):
            errs.append(f"agents must be a path string or an array of strings: {raw!r}")
        else:
            for p in paths:
                if not p.startswith("./"):
                    errs.append(f"agents path must start with ./: {p!r}"); continue
                ad = resolve_in_root(p)
                if ad is None:
                    errs.append(f"agents path escapes the plugin directory: {p!r}"); continue
                if not os.path.isdir(ad):
                    errs.append(f"agents path does not exist or is not a directory: {ad}"); continue
                agent_mds = [os.path.join(ad, f) for f in os.listdir(ad)
                             if f.endswith(".md") and os.path.isfile(os.path.join(ad, f))]
                if not agent_mds:
                    errs.append(f"no .md file found under agents/: {ad}")
                for amd in agent_mds:
                    head = read_text_head(amd, errs)
                    if head is None:
                        continue
                    fm = re.match(r"^---\s*\n(.*?)\n---", head, re.S)
                    if not fm:
                        errs.append(f"{amd} is missing frontmatter (--- name/description ---); the agent will not be recognized")
                    else:
                        body = fm.group(1)
                        if not re.search(r"^name:\s*\S+", body, re.M):
                            errs.append(f"{amd} frontmatter is missing name")
                        if not re.search(r"^description:\s*\S+", body, re.M):
                            errs.append(f"{amd} frontmatter is missing description")

    # ---- commands: a string or an array of strings; each is a "./"-prefixed .md
    # file or directory (directories are walked recursively for .md, at least
    # one); frontmatter name/description is optional, the path name is used when
    # missing ----
    if "commands" in m:
        raw = m["commands"]
        paths = raw if isinstance(raw, list) else [raw]
        if not all(isinstance(p, str) for p in paths):
            errs.append(f"commands must be a path string or an array of strings: {raw!r}")
        else:
            for p in paths:
                if not p.startswith("./"):
                    errs.append(f"commands path must start with ./: {p!r}"); continue
                cd = resolve_in_root(p)
                if cd is None:
                    errs.append(f"commands path escapes the plugin directory: {p!r}"); continue
                cmd_mds = []
                if os.path.isfile(cd) and cd.endswith(".md"):
                    cmd_mds = [cd]
                elif os.path.isdir(cd):
                    for dirpath, _dirnames, filenames in os.walk(cd):
                        cmd_mds += [os.path.join(dirpath, f) for f in filenames if f.endswith(".md")]
                    if not cmd_mds:
                        errs.append(f"no .md file found under the commands directory: {cd}")
                else:
                    errs.append(f"commands path does not exist, or is not a .md file/directory: {cd}")
                for cmd_md in cmd_mds:
                    head = read_text_head(cmd_md, errs)
                    if head is None:
                        continue
                    fm = re.match(r"^---\s*\n(.*?)\n---", head, re.S)
                    body = fm.group(1) if fm else ""
                    if not fm or not (re.search(r"^name:\s*\S+", body, re.M)
                                      and re.search(r"^description:\s*\S+", body, re.M)):
                        warns.append(f"{cmd_md} frontmatter is missing name/description (the path name will be used as the command name)")

    # ---- hooks: an array of {event, command, timeout?} objects; event is limited
    # to the 16-value enum, command must be a non-empty string, and timeout, when
    # present, must be a number between 1 and 600 (HookDefSchema) ----
    HOOK_EVENTS = ("PreToolUse", "PostToolUse", "PostToolUseFailure", "PermissionRequest",
                   "PermissionResult", "UserPromptSubmit", "Stop", "StopFailure", "Interrupt",
                   "SessionStart", "SessionEnd", "SubagentStart", "SubagentStop",
                   "PreCompact", "PostCompact", "Notification")
    if "hooks" in m:
        raw = m["hooks"]
        if not isinstance(raw, list):
            errs.append(f"hooks must be an array: {raw!r}")
        else:
            for i, h in enumerate(raw):
                if not isinstance(h, dict):
                    errs.append(f"hooks[{i}] must be an object: {h!r}"); continue
                if h.get("event") not in HOOK_EVENTS:
                    errs.append(f"hooks[{i}].event is invalid (limited to {'/'.join(HOOK_EVENTS)}): {h.get('event')!r}")
                extra = [k for k in h if k not in ("event", "command", "matcher", "timeout")]
                if extra:
                    warns.append(f"hooks[{i}] contains out-of-spec keys (the runtime strict schema will void the whole entry; recommend deleting): {', '.join(extra)}")
                if not (isinstance(h.get("command"), str) and h["command"].strip()):
                    errs.append(f"hooks[{i}].command must be a non-empty string")
                if "timeout" in h and not (isinstance(h["timeout"], (int, float))
                                           and not isinstance(h["timeout"], bool)
                                           and 1 <= h["timeout"] <= 600):
                    errs.append(f"hooks[{i}].timeout must be a number between 1 and 600: {h.get('timeout')!r}")
            if isinstance(raw, list) and raw:
                warns.append("hooks automatically execute in-plugin commands on session events; show them to the user and get confirmation before registering")

    # ---- sessionStart: {skill: <name>}; the skill name must be found in the
    # plugin's skills ----
    if "sessionStart" in m:
        raw = m["sessionStart"]
        if not isinstance(raw, dict):
            errs.append(f"sessionStart must be an object: {raw!r}")
        else:
            skill = raw.get("skill")
            if not (isinstance(skill, str) and skill.strip()):
                errs.append("sessionStart.skill must be a non-empty string")
            else:
                skill = skill.strip()
                found = False
                raw_skills = m.get("skills")
                skill_dirs = raw_skills if isinstance(raw_skills, list) else [raw_skills]
                for sd in (d for d in skill_dirs if isinstance(d, str)):
                    sd_abs = resolve_in_root(sd) if sd.startswith("./") else None
                    if sd_abs and os.path.isfile(os.path.join(sd_abs, skill, "SKILL.md")):
                        found = True; break
                if not found:
                    # Root SKILL.md fallback (when skills is undeclared or declares
                    # "./", the skill name may also come from the root SKILL.md)
                    root_skill_md = os.path.join(abs_root, "SKILL.md")
                    if os.path.isfile(root_skill_md):
                        head = read_text_head(root_skill_md, errs)
                        if head is not None:
                            fm = re.match(r"^---\s*\n(.*?)\n---", head, re.S)
                            if fm and frontmatter_name(fm.group(1)) == skill:
                                found = True
                if not found:
                    errs.append(f"sessionStart.skill was not found in the plugin's skills: {skill}")

    # ---- systemPrompt / systemPromptPath: text injected into the system prompt,
    # capped at 32 KB ----
    if "systemPrompt" in m:
        sp = m["systemPrompt"]
        if not isinstance(sp, str):
            errs.append("systemPrompt must be a string")
        elif len(sp.encode("utf-8")) > 32 * 1024:
            errs.append(f"systemPrompt exceeds 32 KB ({len(sp.encode('utf-8'))} bytes) and will be ignored")
    if "systemPromptPath" in m:
        spp = m["systemPromptPath"]
        if not (isinstance(spp, str) and spp.strip()):
            errs.append("systemPromptPath must be a non-empty string")
        elif not spp.startswith("./"):
            errs.append(f"systemPromptPath must start with ./: {spp!r}")
        else:
            sp_file = resolve_in_root(spp)
            if sp_file is None:
                errs.append(f"systemPromptPath escapes the plugin directory: {spp!r}")
            elif not os.path.isfile(sp_file):
                errs.append(f"systemPromptPath points to a file that does not exist: {sp_file}")
            elif os.path.getsize(sp_file) > 32 * 1024:
                errs.append(f"systemPromptPath exceeds 32 KB ({os.path.getsize(sp_file)} bytes) and will be ignored: {sp_file}")

    # ---- Localization and display overrides (platform spec §5.3/§5.5; optional
    # for the personal market, required for platform publishing; always WARN) ----
    brand = itf.get("brandColor")
    if brand is not None and not isinstance(brand, (str, dict)):
        warns.append(f"interface.brandColor must be a string or a {{light, dark}} object: {type(brand).__name__}")
    base_locale = itf.get("defaultLocale")
    if base_locale is None:
        warns.append("interface.defaultLocale is missing (required by the platform, limited to zh-CN/en-US; may be left empty for the personal market)")
    elif base_locale not in ("zh-CN", "en-US"):
        warns.append(f"interface.defaultLocale: the platform only accepts zh-CN/en-US: {base_locale!r}")
    prompts = itf.get("tryPrompts")
    if not (isinstance(prompts, list)
            and any(isinstance(p, str) and p.strip() for p in prompts)):
        warns.append("interface.tryPrompts is missing or empty (required by the platform; at least one sample prompt)")

    # Without a skills declaration, the root SKILL.md is also a source of skill
    # names (kernel root fallback)
    if "skills" not in m:
        root_skill_md = os.path.join(abs_root, "SKILL.md")
        if os.path.isfile(root_skill_md):
            head = read_text_head(root_skill_md, errs)
            if head is not None:
                fm = re.match(r"^---\s*\n(.*?)\n---", head, re.S)
                if fm:
                    fm_name = frontmatter_name(fm.group(1))
                    if fm_name:
                        root_skill_names.add(fm_name)

    def check_display_overrides(overrides, field, valid_keys, where):
        """Every overrides key must exist in the mcpServers/root Skill set, each
        entry must have displayName and description (required by the platform),
        and every key must be covered; when valid_keys is empty, field presence
        is not enforced. where is the display prefix ("interface." or
        "locales/<f>: ")."""
        label = "mcpServers" if field == "mcpOverrides" else "plugin skill"
        if overrides is None:
            if valid_keys:
                warns.append(f"{where}{field} is missing (the platform requires every {label} entry to have displayName and description)")
            return
        if not isinstance(overrides, dict):
            warns.append(f"{where}{field} must be an object")
            return
        # iconUrl is only legal in the base interface.mcpOverrides; the
        # localizable keys of locale files do not include it (§5.5)
        allowed_entry_keys = (("displayName", "description", "iconUrl")
                              if field == "mcpOverrides" and where == "interface."
                              else ("displayName", "description"))
        for key, entry in overrides.items():
            if key not in valid_keys:
                warns.append(f"{where}{field}.{key} does not exist in {label}: {key}")
                continue
            if not isinstance(entry, dict):
                warns.append(f"{where}{field}.{key} must be an object")
                continue
            for req in ("displayName", "description"):
                if not (isinstance(entry.get(req), str) and entry[req].strip()):
                    warns.append(f"{where}{field}.{key} is missing {req} (required by the platform)")
            extra = [k for k in entry if k not in allowed_entry_keys]
            if extra:
                warns.append(f"{where}{field}.{key} contains out-of-spec keys: {', '.join(extra)}")
        missing = [k for k in sorted(valid_keys) if k not in overrides]
        if missing:
            warns.append(f"{where}{field} does not cover: {', '.join(missing)}"
                         " (the platform requires every key to have displayName and description)")

    mcp_keys = set(mcp) if isinstance(mcp, dict) else set()
    check_display_overrides(itf.get("mcpOverrides"), "mcpOverrides", mcp_keys, "interface.")
    check_display_overrides(itf.get("skillOverrides"), "skillOverrides", root_skill_names, "interface.")

    locales_dir = itf.get("locales")
    if locales_dir is None:
        warns.append("interface.locales is missing (required by the platform; locales/ together with defaultLocale must cover both zh-CN and en-US)")
    elif not (isinstance(locales_dir, str) and locales_dir.strip().startswith("./")):
        warns.append(f"interface.locales must start with ./: {locales_dir!r}")
    else:
        ld = resolve_in_root(locales_dir.strip())
        if ld is None:
            warns.append(f"interface.locales escapes the plugin directory: {locales_dir!r}")
        elif not os.path.isdir(ld):
            warns.append(f"interface.locales directory does not exist: {ld}")
        else:
            locale_files = sorted(f for f in os.listdir(ld) if f.endswith(".json"))
            for f in locale_files:
                if not re.fullmatch(r"[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})*", f[:-len(".json")]):
                    warns.append(f"locales/{f} file name is not in BCP-47 form (e.g. zh-CN.json / en-US.json)")
            if base_locale in ("zh-CN", "en-US"):
                other = "en-US" if base_locale == "zh-CN" else "zh-CN"
                if f"{other}.json" not in locale_files:
                    warns.append(f"locales/ is missing {other}.json"
                                 " (the platform requires it to cover zh-CN and en-US together with defaultLocale)")
            LOCALIZABLE_DOC_KEYS = {"displayName", "shortDescription", "longDescription",
                                    "developerName", "tryPrompts", "mcpOverrides", "skillOverrides"}
            for f in locale_files:
                try:
                    doc = json.load(open(os.path.join(ld, f), encoding="utf-8"))
                except Exception as e:  # noqa: BLE001
                    warns.append(f"locales/{f} is not valid JSON: {e}")
                    continue
                if not isinstance(doc, dict):
                    warns.append(f"locales/{f} content must be a JSON object")
                    continue
                extra = [k for k in doc if k not in LOCALIZABLE_DOC_KEYS]
                if extra:
                    warns.append(f"locales/{f} contains non-localizable keys (the host ignores them): {', '.join(extra)}")
                missing_doc = [k for k in ("displayName", "shortDescription", "longDescription", "developerName")
                               if not (isinstance(doc.get(k), str) and doc[k].strip())]
                if missing_doc:
                    warns.append(f"locales/{f} is missing localizable keys: {', '.join(missing_doc)}")
                doc_prompts = doc.get("tryPrompts")
                if not (isinstance(doc_prompts, list)
                        and any(isinstance(p, str) and p.strip() for p in doc_prompts)):
                    warns.append(f"locales/{f} is missing tryPrompts (at least one)")
                check_display_overrides(doc.get("mcpOverrides"), "mcpOverrides",
                                        mcp_keys, f"locales/{f}: ")
                check_display_overrides(doc.get("skillOverrides"), "skillOverrides",
                                        root_skill_names, f"locales/{f}: ")

    todos = walk_todo(m)
    if todos: errs.append("manifest contains TODO placeholders: " + ", ".join(todos))

    for e in errs: print(f"[ERROR] {e}")
    for w in warns: print(f"[WARN]  {w}")
    if not errs and not warns: print("OK: no issues")
    print(f"=> {'FAIL' if errs else 'OK'}  ({len(errs)} error, {len(warns)} warning)")
    sys.exit(1 if errs else 0)

if __name__ == "__main__":
    main()
