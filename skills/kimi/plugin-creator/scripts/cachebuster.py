#!/usr/bin/env python3
"""cachebuster.py — bump +local.<timestamp> after source changes.
The personal market detects updates by version-string inequality: after bumping the version,
go to the "Personal" tab on the plugin page and click "Update" (reinstall semantics; the
daemon hot-reloads, no restart needed). This script only changes the version number and does
not trigger any install action.
Note: when what changed is manifest metadata (displayName/description/icon etc.), use
update_plugin.py instead — it updates fields, bumps the version, and re-registers in one step."""
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plugin_common as pc

def main():
    # Pin output to UTF-8: on a Windows GBK locale with piped capture, print would raise UnicodeEncodeError
    pc.reconfigure_stdio_utf8()
    if len(sys.argv) < 2:
        sys.exit("usage: python3 cachebuster.py <plugin-dir>")
    src = Path(sys.argv[1]).expanduser().resolve()
    mf = src / "kimi.plugin.json"
    m = pc.load_json(mf)

    m["version"] = pc.bump_local_version(m.get("version", "0.1.0"))
    pc.write_json(mf, m, force=True)
    print(f"version -> {m['version']}")
    # This path does not go through the register CLI, so print the plugin link separately
    # (same format as the link field in register output); the final reply needs it
    link = pc.plugin_link(m.get("name", ""))
    if link:
        print(f"plugin link -> {link}")

    print("Version updated. Go to the \"Personal\" tab on the plugin page and click \"Update\" to finish upgrading (no restart needed).")
    print("note: if entry metadata changed (displayName/description/icon/skill or MCP list), "
          "use update_plugin.py to update the fields (it also bumps the version and re-registers), or edit the manifest manually, "
          "run this script, and then re-run register_personal to overwrite the registration "
          "(same id overwrites the metadata; re-registering with an unchanged version only gets a \"version unchanged\" notice).")

if __name__ == "__main__":
    main()
