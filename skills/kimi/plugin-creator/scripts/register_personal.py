#!/usr/bin/env python3
"""register_personal.py — register a plugin into the personal market (register only, no install).

The registry lives under daimon-share at daimon/plugin-market/<market>/<id>.json. Market name
resolution order: explicit --market > the market segment of the artifact path (plugin-sources/
or the legacy plugins/ root) > personal. Plugins from non-personal markets get <id>@<market>
as their id after install, and a read-only derived listing marketplace.orig is generated in
the market directory. The register action is delegated to the official client CLI
kimi-daimon kimi-plugin register-personal.
Two gates run before registering: a rights scan (rights_scan.py; license-phrase or vendor
signal hits require explicit confirmation via --confirm-rights, aborting with exit 7) and
mandatory validation (validate_plugin.py with 0 errors; --skip-validate skips it). After
registering, the registry entry is read back to verify id/version/sourcePath, and any
verification failure is reported as-is.
After registering, the plugin appears on the "Personal" tab of the client's plugin page
(not installed). The user clicks + to install; the daemon hot-reloads active sessions with
no client restart needed."""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plugin_common as pc
import rights_scan as rs


def main():
    # Pin output to UTF-8: on a Windows GBK locale with piped capture, print would raise UnicodeEncodeError
    pc.reconfigure_stdio_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("plugin_dir")
    ap.add_argument("--share-dir",
                    help="daimon-share directory (default: $KIMI_SHARE_DIR env > library-local staging under _inbox)")
    ap.add_argument("--market", default=None,
                    help="target market name (default: inferred from the artifact path "
                         "plugin-sources/<market>/<name>/ of the plugin directory (the legacy plugins/ root "
                         "is also supported); falls back to personal when inference fails)")
    ap.add_argument("--daimon-bin", default=None,
                    help="path to the kimi-daimon binary (default: $DAIMON_RUNTIME_BINARY_PATH, which always exists in the runtime environment)")
    ap.add_argument("--node", help="path to the node binary (default: found on PATH)")
    ap.add_argument("--skip-validate", action="store_true",
                    help="skip the mandatory pre-registration validation (by default, registration is refused when validation fails)")
    ap.add_argument("--confirm-rights", action="store_true",
                    help="explicitly confirm you have the right to register and continue when the rights scan "
                         "hits rights-restricted keywords or vendor/platform signals")
    ap.add_argument("--json", action="store_true",
                    help="compatibility flag: CLI output is already JSON, so passing this is ignored (accepted in any position)")
    a = ap.parse_args()

    src = Path(a.plugin_dir).expanduser().resolve()
    share_dir = a.share_dir or str(pc.resolve_share_dir())

    # Rights scan (pre-registration gate): license-phrase hits have severity=high, vendor/platform
    # signals severity=notice; both abort (exit 7) until the user explicitly confirms
    # (--confirm-rights). Failures of the scan itself do not block; they are logged as-is.
    try:
        rights = rs.scan_rights(str(src))
        severity = rs.severity_of(rights)
    except Exception as e:  # noqa: BLE001
        rights, severity = None, None
        print(f"rights scan raised an exception (continuing as no match): {type(e).__name__}: {e}", file=sys.stderr)
    if severity and not a.confirm_rights:
        print(json.dumps({"success": False, "rightsCheck": "needs-confirmation",
                          "severity": severity,
                          "matches": (rights or {}).get("restricted") or [],
                          "signals": (rights or {}).get("vendor") or [],
                          "reason": ("rights-restricted keywords matched" if severity == "high"
                                     else "platform-plugin/vendor metadata signals detected")
                          + "; add --confirm-rights and retry after confirming you have the right to register"},
                         ensure_ascii=False, indent=2))
        if severity == "high":
            cats = ", ".join(sorted({m["category"]
                                     for m in (rights or {}).get("restricted") or []}))
            print(rs.RIGHTS_RISK_NOTICE.format(categories=cats), file=sys.stderr)
        else:
            print(rs.RIGHTS_CONFIRM_NOTICE, file=sys.stderr)
        print(rs.INSTALL_SAFETY_NOTICE, file=sys.stderr)
        print("Add --confirm-rights when re-running after confirming you have the right to register.", file=sys.stderr)
        sys.exit(7)
    if severity:
        print(f"rights scan: severity={severity}; the user has explicitly confirmed via --confirm-rights "
              "(continuing means the user has confirmed on their own and bears the responsibility).", file=sys.stderr)

    # Mandatory validation: validate_plugin.py must pass (0 errors) before registering;
    # validator errors also count as failure
    if not a.skip_validate and not pc.run_validator(src):
        sys.exit("error: plugin validation failed; not registered. Fix the ERRORs first; use --skip-validate to skip validation if you are sure it is not needed.")

    m = pc.load_json(src / "kimi.plugin.json")
    name, ver = m["name"], m.get("version", "0.1.0")

    result = pc.register_personal_plugin(src, share_dir=share_dir,
                                         daimon_bin=a.daimon_bin, node_bin=a.node,
                                         market=a.market)

    market_label = pc.resolve_register_market(src, a.market)
    entry_path = Path(share_dir) / "daimon" / "plugin-market" / market_label / f"{name.lower()}.json"
    print(f"registered to plugin market [{market_label}]: {name} @ {ver}")
    print(f"  entry -> {entry_path}")
    if result:
        print(f"  result -> {json.dumps(result, ensure_ascii=False)}")

    # Read back the registry entry to verify (id/version/sourcePath): the register command
    # already ran; if verification fails, warn honestly (do not fake success) and ask the
    # user to check the "Personal" tab
    verified, vdetail = pc.readback_market_entry(name.lower(), share_dir, market_label,
                                                 expected_version=ver, expected_dir=src)
    if verified:
        print(f"  verified -> registry entry confirmed by read-back (checks: {', '.join(vdetail.get('checks') or [])})")
    else:
        print(f"warning: the register command ran, but read-back verification of the personal market entry failed: {vdetail.get('error')}"
              " - please confirm the entry exists on the \"Personal\" tab of the plugin page.", file=sys.stderr)

    # setup.sh (binary/dependency install script): the register script never executes it; it only
    # tells the user to review and run it themselves.
    if (src / "setup.sh").is_file():
        print(f"note: the plugin contains setup.sh (a binary/dependency install script; the register script does not run it). "
              f"Ask the user to review it and run it themselves: bash {src / 'setup.sh'}")

    # hooks notice (non-blocking): per SKILL.md rules, plugins with hooks should be reviewed by the user before registering.
    hooks = m.get("hooks")
    hooks_count = len(hooks) if isinstance(hooks, (list, dict)) else 0
    if hooks_count > 0:
        print(f"note: the plugin manifest declares {hooks_count} hooks (commands that run automatically on session events). "
              "Per the rules, such plugins should be reviewed by the user before registering; inspect the hooks section of the plugin manifest for events and command details.")

    print("Remind the user: go to the \"Personal\" tab on the plugin page and click + to install and start using the plugin (daemon-side hot-reload, no restart needed).")


if __name__ == "__main__":
    main()
