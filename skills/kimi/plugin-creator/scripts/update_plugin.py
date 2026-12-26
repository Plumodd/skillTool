#!/usr/bin/env python3
"""update_plugin.py — update an existing plugin's manifest metadata and re-register it.

Use cases: changing entry metadata such as displayName / description / icon / keywords / MCP URL.
One command does it all: rewrite only the fields passed as flags (fields not passed keep their
manifest values) -> bump the version to +local.<timestamp> (same as cachebuster; does not pollute
the official semver) -> re-run registration (same id overwrites the market entry metadata;
--no-register skips it; --market selects the re-registration market, default personal —
non-personal plugins must pass the same market name again).

Note: when the user says "rename the plugin", they mean the display name displayName (use
--display-name). The manifest name is the plugin id (market entries are stored as <id>.json),
not the display name, and this script does not change it — changing the id makes it a new
plugin, so use create_plugin.py to create one.
Do not use this script for a full rebuild: that is the semantics of create_plugin.py --force
(rebuilds the manifest per the flags, overwrites the SKILL.md stub, and resets fields without
flags to their defaults). Editing only the SKILL.md body or script sources does not need this
script either: edit the files directly and run cachebuster.py to bump the version."""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plugin_common as pc


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("plugin_dir")
    # Metadata fields: only the explicitly passed ones are changed; the rest keep their manifest values
    p.add_argument("--display-name",
                   help="plugin display name (interface.displayName). This is what \"rename the plugin\" "
                        "refers to; the manifest name is the plugin id and cannot be changed")
    p.add_argument("--description")
    p.add_argument("--short"); p.add_argument("--long")
    p.add_argument("--category", choices=sorted(pc.CATEGORIES))
    p.add_argument("--keywords"); p.add_argument("--author"); p.add_argument("--homepage")
    p.add_argument("--icon-url"); p.add_argument("--mcp-url"); p.add_argument("--skill-instructions")
    p.add_argument("--no-register", dest="no_register", action="store_true",
                   help="only update the manifest and bump the version without re-registering "
                        "(by default, re-registering happens automatically and overwrites the market entry metadata)")
    p.add_argument("--market", default=None,
                   help="target market for re-registration (default: inferred from the plugin-sources/<market>/<name>/ "
                        "or legacy plugins/ path, falling back to personal — non-personal plugins not under an "
                        "artifact path must still pass it explicitly)")
    p.add_argument("--share-dir",
                   help="daimon-share directory (default: $KIMI_SHARE_DIR env > library-local staging under _inbox)")
    p.add_argument("--daimon-bin", default=None,
                   help="path to the kimi-daimon binary (default: $DAIMON_RUNTIME_BINARY_PATH, which always exists in the runtime environment)")
    p.add_argument("--node", help="path to the node binary (default: found on PATH)")
    p.add_argument("--skip-validate", action="store_true",
                   help="skip the mandatory pre-registration validation (by default, registration is refused when validation fails)")
    return p.parse_args()


def apply_field_updates(m, a):
    """Write the fields passed as flags into the manifest (nested interface subfields are
    created via setdefault as needed). Returns the list of change descriptions; returns an
    empty list when no field was passed, and the caller reports the error and exits."""
    changed = []
    ui = m.setdefault("interface", {})
    if a.display_name is not None:
        ui["displayName"] = a.display_name
        changed.append(f"displayName -> {a.display_name}")
    if a.description is not None:
        m["description"] = a.description
        changed.append("description updated")
    if a.short is not None:
        ui["shortDescription"] = a.short
        changed.append("shortDescription updated")
    if a.long is not None:
        ui["longDescription"] = a.long
        changed.append("longDescription updated")
    if a.category is not None:
        ui["category"] = a.category
        changed.append(f"category -> {a.category}")
    if a.keywords is not None:
        m["keywords"] = [k.strip() for k in a.keywords.split(",") if k.strip()]
        changed.append(f"keywords -> {m['keywords']}")
    if a.author is not None:
        m["author"] = a.author
        ui["developerName"] = a.author
        changed.append(f"author/developerName -> {a.author}")
    if a.homepage is not None:
        ui["websiteURL"] = a.homepage
        changed.append(f"websiteURL -> {a.homepage}")
    if a.icon_url is not None:
        ui["iconUrl"] = a.icon_url
        changed.append(f"iconUrl -> {a.icon_url}")
    if a.mcp_url is not None:
        # Overwrite style: hosted MCP only records the url; do not write enabledTools
        # (an empty array is an empty allowlist, while absent means all tools)
        m["mcpServers"] = {m.get("name", "plugin"): {"url": a.mcp_url}}
        changed.append(f"mcpServers -> {a.mcp_url}")
    if a.skill_instructions is not None:
        m["skillInstructions"] = a.skill_instructions
        changed.append("skillInstructions updated")
    return changed


def main():
    # Pin output to UTF-8: on a Windows GBK locale with piped capture, print would raise UnicodeEncodeError
    pc.reconfigure_stdio_utf8()
    a = parse_args()
    src = Path(a.plugin_dir).expanduser().resolve()
    mf = src / "kimi.plugin.json"
    if not mf.is_file():
        sys.exit(f"error: {mf} does not exist — this script only updates existing plugins; use create_plugin.py to create a new one.")
    m = pc.load_json(mf)

    changed = apply_field_updates(m, a)
    if not changed:
        sys.exit("error: no field to update was passed (e.g. --display-name/--description/--icon-url); "
                 "use cachebuster.py to only bump the version.")
    for line in changed:
        print(line)

    if a.icon_url:
        pc.fetch_icon_file(a.icon_url, src)

    m["version"] = pc.bump_local_version(m.get("version", "0.1.0"))
    pc.write_json(mf, m, force=True)
    print(f"version -> {m['version']} (+local timestamp; the market detects updates by version-number inequality)")

    if a.no_register:
        print("Re-registration skipped (--no-register). Note: entry metadata overwrites the market entry only after re-registering; "
              "run register_personal.sh/py later to catch up.")
        return

    # Same mandatory gate as register_personal.py: validation must pass (0 errors) before registering
    if not a.skip_validate and not pc.run_validator(src):
        sys.exit("error: plugin validation failed; not re-registered. The manifest and version were already updated; fix the ERRORs, then re-run registration.")
    share_dir = a.share_dir or str(pc.resolve_share_dir())
    market = pc.resolve_register_market(src, a.market)
    if a.market and market != a.market:
        print(f"note: market name normalized to {market}")
    result = pc.register_personal_plugin(src, share_dir=share_dir,
                                         daimon_bin=a.daimon_bin, node_bin=a.node,
                                         market=market)
    print(f"re-registered to plugin market [{market}]: {m.get('name')} @ {m['version']}")
    print(f"  share -> {share_dir}")
    if result:
        print(f"  result -> {json.dumps(result, ensure_ascii=False)}")
    # setup.sh (binary/dependency install script): the register script never executes it; it only
    # tells the user to review and run it themselves.
    if (src / "setup.sh").is_file():
        print(f"note: the plugin contains setup.sh (a binary/dependency install script; the register script does not run it). "
              f"Ask the user to review it and run it themselves: bash {src / 'setup.sh'}")
    print("Remind the user: for installed plugins, go to the \"Personal\" tab on the plugin page and click \"Update\" to finish upgrading (daemon-side hot-reload, no restart needed).")


if __name__ == "__main__":
    main()
