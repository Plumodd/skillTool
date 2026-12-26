#!/bin/bash
# register_personal.sh — generic: register any local plugin directory into the personal market (register only, no install)
#
# Usage:
#   bash register_personal.sh [--skip-validate] [--confirm-rights] [--market <name>] <plugin-dir> [share-dir]
#
# Two pre-registration gates: the rights scan (rights_scan.py aborts with exit 7
# when license phrases or vendor signals hit; rerun with --confirm-rights after
# explicit user confirmation) and mandatory validation (validate_plugin.py with
# 0 errors; --skip-validate skips it). After successful registration, reads the
# registry entry back to verify id/version/sourcePath; verification failures are
# reported honestly (notes go to stderr; never disguised as success).
#
# Generic parts (do not change): kimi-daimon lookup, share dir resolution,
# registration command.
# Non-generic parts (the agent fills in per the user's situation): <plugin-dir> —
# must contain kimi.plugin.json (relative/absolute paths both work; the script
# converts to absolute itself); the optional second argument share-dir overrides
# the default resolution (must be a directory path; put option values before the
# plugin directory, otherwise they are rejected rather than silently swallowed).
# Exception: --json is accepted and ignored in any position — the script always
# calls the CLI with --json and stdout is already JSON; the skill docs show the
# internal CLI call with --json, so the agent passing it through to this script
# must not be an error.
#
# Share dir resolution order: second argument > $KIMI_SHARE_DIR env >
# library-local staging under the skill's _inbox directory. The host client's
# real share directory is supplied at runtime; no per-machine home path is baked in.
#
# Registration goes through the client's official CLI
# `kimi-daimon kimi-plugin register-personal` (validates + writes
# <share>/daimon/plugin-market/<market>/<id>.json with registeredBy "cli"); it
# does not install.
# Market name resolution: explicit --market > market segment of the output path
# (plugin-sources/ or legacy plugins/ root) > personal; plugins from a
# non-personal market get <id>@<market> as their plugin id after install, and a
# read-only derived list marketplace.orig is generated in the market directory.
# After registration the plugin appears on the Personal tab of the client's
# plugins page (not installed); the user clicks + to install and the daemon
# hot-reloads active sessions — no client restart needed.

set -euo pipefail

# Filter out --json first (accepted and ignored in any position): the script
# always calls the CLI with --json and stdout is already JSON, so this flag must
# not cause an error.
ARGS=()
for arg in "$@"; do
    if [ "$arg" = "--json" ]; then
        continue
    fi
    ARGS+=("$arg")
done
set -- ${ARGS[@]+"${ARGS[@]}"}

SKIP_VALIDATE=0
CONFIRM_RIGHTS=0
MARKET=""
while [ $# -gt 0 ]; do
    case "${1:-}" in
        --skip-validate) SKIP_VALIDATE=1; shift ;;
        --confirm-rights) CONFIRM_RIGHTS=1; shift ;;
        --market) MARKET="${2:?--market requires a market name}"; shift 2 ;;
        --market=*) MARKET="${1#--market=}"; shift ;;
        --*) echo "Error: unknown option '$1' (supported: --skip-validate / --confirm-rights / --market; output is already JSON, --json may be omitted)." >&2; exit 1 ;;
        *) break ;;
    esac
done

if [ $# -lt 1 ]; then
    echo "Usage: bash register_personal.sh [--skip-validate] [--confirm-rights] [--market <name>] <plugin-dir (containing kimi.plugin.json)> [share-dir]" >&2
    exit 1
fi
if [ $# -gt 2 ]; then
    echo "Error: too many positional arguments (at most <plugin-dir> [share-dir])." >&2
    exit 1
fi
PLUGIN_SOURCE="$1"
if [ $# -ge 2 ] && [[ "$2" == -* ]]; then
    echo "Error: the second argument should be a share directory; option '$2' is not accepted. Put options before the plugin directory" >&2
    echo "      (supported: --skip-validate / --confirm-rights / --market; output is already JSON, --json may be omitted);" >&2
    echo "      the share directory can also be set via the KIMI_SHARE_DIR environment variable." >&2
    exit 1
fi

# Convert the plugin directory to an absolute path (the CLI requires
# pluginRootAbsolute): error out if it does not exist or is not a directory.
if [ ! -d "$PLUGIN_SOURCE" ]; then
    echo "Error: plugin directory does not exist or is not a directory: $PLUGIN_SOURCE" >&2
    exit 1
fi
PLUGIN_SOURCE="$(cd "$PLUGIN_SOURCE" && pwd -P)"

# Market name resolution: explicit --market > market segment of the output path
# (plugin-sources/ or legacy plugins/ root) > personal. Output layout convention:
# see create_plugin.py.
if [ -z "$MARKET" ]; then
    PARENT_DIR="$(basename "$(dirname "$PLUGIN_SOURCE")")"
    GRANDPARENT_DIR="$(basename "$(dirname "$(dirname "$PLUGIN_SOURCE")")")"
    if { [ "$GRANDPARENT_DIR" = "plugin-sources" ] || [ "$GRANDPARENT_DIR" = "plugins" ]; } && [[ "$PARENT_DIR" =~ ^[a-z0-9][a-z0-9_-]{0,63}$ ]]; then
        MARKET="$PARENT_DIR"
    fi
fi

# Share dir resolution: second argument > KIMI_SHARE_DIR env > library staging
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
if [ $# -ge 2 ] && [ -n "${2:-}" ]; then
    SHARE_DIR="$2"
elif [ -n "${KIMI_SHARE_DIR:-}" ]; then
    SHARE_DIR="$KIMI_SHARE_DIR"
else
    SHARE_DIR="$LIB_ROOT/_inbox/plugin-creator/share"
fi
# Convert the share dir to an absolute path (matches the CLI's resolve behavior;
# entry path output is unaffected by cwd)
if [ -d "$SHARE_DIR" ]; then
    SHARE_DIR="$(cd "$SHARE_DIR" && pwd -P)"
fi

# kimi-daimon executable = $DAIMON_RUNTIME_BINARY_PATH (the real running path
# injected by the client when starting the daemon, cross-platform; always
# present in the runtime environment, no fallback)
if [ -z "${DAIMON_RUNTIME_BINARY_PATH:-}" ]; then
    echo "Error: DAIMON_RUNTIME_BINARY_PATH is not set (the client injects it when starting the daemon); run inside a Kimi session environment." >&2
    exit 1
fi
if [ ! -x "$DAIMON_RUNTIME_BINARY_PATH" ]; then
    echo "Error: the kimi-daimon at DAIMON_RUNTIME_BINARY_PATH is not executable: $DAIMON_RUNTIME_BINARY_PATH" >&2
    exit 1
fi
KIMI_DAEMON="$DAIMON_RUNTIME_BINARY_PATH"

# Check that the plugin directory is valid
if [ ! -f "$PLUGIN_SOURCE/kimi.plugin.json" ]; then
    echo "Error: plugin directory is missing kimi.plugin.json: $PLUGIN_SOURCE" >&2
    exit 1
fi

# Rights scan (pre-registration): aborts (exit 7) on license phrase hits
# (severity=high) or vendor/platform signals (severity=notice); rerun after
# explicit user confirmation (--confirm-rights).
if [ -f "$SCRIPT_DIR/rights_scan.py" ]; then
    RIGHTS_ARGS=()
    if [ "$CONFIRM_RIGHTS" = "1" ]; then
        RIGHTS_ARGS=(--confirm-rights)
    fi
    # Only exit 7 is a rights hit (the scan's own output already points at
    # --confirm-rights); any other non-zero exit is the scan itself failing
    # (crash = 1, source not a directory = 2) — report it as-is and abort
    # fail-closed, without suggesting --confirm-rights, which cannot fix a
    # broken scan.
    RIGHTS_STATUS=0
    python3 "$SCRIPT_DIR/rights_scan.py" "$PLUGIN_SOURCE" ${RIGHTS_ARGS[@]+"${RIGHTS_ARGS[@]}"} || RIGHTS_STATUS=$?
    if [ "$RIGHTS_STATUS" -eq 7 ]; then
        exit 7
    elif [ "$RIGHTS_STATUS" -ne 0 ]; then
        echo "Error: the rights scan itself failed (exit $RIGHTS_STATUS); registration aborted. This is not a rights hit — fix the scan error above and rerun." >&2
        exit 1
    fi
fi

# Mandatory validation: must pass validate_plugin.py (0 errors) before
# registration; a validate-side error also counts as failure.
if [ "$SKIP_VALIDATE" != "1" ] && [ -f "$SCRIPT_DIR/validate_plugin.py" ]; then
    if ! python3 "$SCRIPT_DIR/validate_plugin.py" "$PLUGIN_SOURCE"; then
        echo "Error: plugin validation failed; registration refused. Fix the ERRORs first; use --skip-validate only when validation is truly unnecessary." >&2
        exit 3
    fi
fi

# Plugin id (lowercase manifest name), used to print the entry's on-disk path.
# The path goes via argv, never interpolated into the python code (a single
# quote or backslash in the path would silently break the read — same rule as
# the read-back block below).
PLUGIN_ID="$(python3 -c "
import json, sys
print(json.load(open(sys.argv[1] + '/kimi.plugin.json', encoding='utf-8'))['name'].strip().lower())
" "$PLUGIN_SOURCE" 2>/dev/null || echo "")"

# hooks count (for the notice only; does not block registration — see the
# "do not register yet" rules in SKILL.md)
HOOKS_COUNT="$(python3 -c "
import json, sys
m = json.load(open(sys.argv[1] + '/kimi.plugin.json', encoding='utf-8'))
h = m.get('hooks')
print(len(h) if isinstance(h, (list, dict)) else 0)
" "$PLUGIN_SOURCE" 2>/dev/null || echo 0)"

# kimi-daimon needs Node (>= 24): prefer the managed Node next to it (daemon
# managed layout tools/node/<ver>/bin/, version exactly matching daimon's
# requirement), then node on PATH.
SIBLING_NODE="$(dirname "$KIMI_DAEMON")/node"
NODE_BIN=""
if [ -x "$SIBLING_NODE" ]; then
    NODE_BIN="$SIBLING_NODE"
elif command -v node >/dev/null 2>&1; then
    NODE_BIN="$(command -v node)"
else
    echo "Error: no usable Node found (no managed node next to kimi-daimon, and no node on PATH)." >&2
    exit 1
fi

MARKET_ARGS=()
if [ -n "$MARKET" ]; then
    MARKET_ARGS=(--market "$MARKET")
fi

# Note: ${MARKET_ARGS[@]+"${MARKET_ARGS[@]}"} is the bash 3.2 compatible form
# (under set -u an empty array expands to no arguments; a plain
# "${MARKET_ARGS[@]}" on an empty array errors with unbound variable on bash 3.2).
# stderr is not merged into stdout: stdout stays pure JSON (with ok/link fields)
# so batch loops can parse it directly; the CLI's diagnostic logs go to stderr
# and are equally visible in the Bash tool.
"$KIMI_DAEMON" --node "$NODE_BIN" kimi-plugin register-personal \
    "$PLUGIN_SOURCE" \
    --share-dir "$SHARE_DIR" \
    ${MARKET_ARGS[@]+"${MARKET_ARGS[@]}"} \
    --json

ENTRY_PATH="$SHARE_DIR/daimon/plugin-market/${MARKET:-personal}/${PLUGIN_ID:-<id>}.json"

# Read-back verification of the registry entry (id/version/sourcePath): the
# registration command has already run; verification failures are reported
# honestly, never disguised as success. Verification result and notes go to
# stderr; stdout stays pure JSON.
# Paths are always passed via argv (no string interpolation): when
# KIMI_SHARE_DIR is backslash-form on Windows, interpolating it into python code
# breaks on escape characters (e.g. \U).
python3 -c "
import sys; sys.path.insert(0, sys.argv[1])
import json
import plugin_common as pc
plugin_src, share_dir, market = sys.argv[2], sys.argv[3], sys.argv[4]
m = json.load(open(plugin_src + '/kimi.plugin.json', encoding='utf-8'))
ok, detail = pc.readback_market_entry(str(m['name']).strip().lower(), share_dir, market, expected_version=str(m.get('version') or ''), expected_dir=plugin_src)
print('Read-back verification passed (checks: %s)' % ','.join(detail.get('checks') or []) if ok else 'Warning: the registration command ran, but read-back verification failed: %s — check whether the entry exists on the Personal tab of the plugins page.' % detail.get('error'))
" "$SCRIPT_DIR" "$PLUGIN_SOURCE" "$SHARE_DIR" "${MARKET:-personal}" >&2 || echo "Warning: read-back verification raised an exception (registration already completed); check whether the entry exists on the Personal tab of the plugins page." >&2

echo "Registered to the personal market (not installed; market: ${MARKET:-personal}; entry: ${ENTRY_PATH}). Ask the user to go to the Personal tab of the plugins page and click + to install — daemon-side hot-reload, no restart needed." >&2

# setup.sh (plugin binary/dependency install script): the registration script
# never runs it; only prompt the user to review and run it themselves.
if [ -f "$PLUGIN_SOURCE/setup.sh" ]; then
    echo "Note: the plugin contains setup.sh (binary/dependency install script; the registration script does not run it). Ask the user to review and run it themselves: bash $PLUGIN_SOURCE/setup.sh" >&2
fi

# hooks notice (non-blocking): per SKILL.md rules, plugins with hooks should be
# reviewed by the user before registration.
if [ "$HOOKS_COUNT" -gt 0 ]; then
    echo "Note: the plugin manifest declares $HOOKS_COUNT hooks (commands auto-run on session events). Per the rules, such plugins should be reviewed by the user before registration; inspect the hooks section of the plugin manifest for events and command details." >&2
fi
