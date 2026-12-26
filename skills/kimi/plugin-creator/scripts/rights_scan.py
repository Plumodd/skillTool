#!/usr/bin/env python3
"""rights_scan.py — Rights-restriction scan of an external plugin source directory
(pre-convert / pre-registration).

Scans two kinds of signals (ported from the logic of the same name in the
agent-plugin-manager distribution's kimi_install.py):
- Rights-restriction phrases (severity: high): only triggered in license
  contexts — LICENSE*/COPYING*/NOTICE* files, the license field of manifests,
  the license field of SKILL.md frontmatter, and license values of source-dialect
  manifests (passed in as extra_license). Hits phrases such as proprietary
  licenses, All Rights Reserved, Confidential, EULA, no-redistribution,
  platform-restricted use, non-commercial/trial, internal use, and trade secrets.
  LICENSE files containing known open-source license markers (MIT/Apache/GPL/BSD/
  ISC/MPL etc.) skip the phrase scan, avoiding false positives from BSD's own
  "All rights reserved."; hits in README bodies are downgraded to warnings.
- Vendor/platform signals (severity: notice): the manifest's author/publisher
  contains a well-known vendor name or official org prefix, the repository/
  homepage/git remote URL points to a vendor's official org, or the source path
  contains components such as marketplace/official/bundled. The code-signing
  certificate organization field is a checkpoint that may run empty (a local
  directory tree carries no signing material; it always returns None).

Hits do not block conversion: convert writes them into conversion-report.json
and diverts the plugin into the hold_rights_review hold bucket of
registration_plan; after the user reviews plugin-builder-report.md they release
it with register_converted.py --only. Single registration (register_personal) is
gated by this module's CLI form, and a hit requires explicit --confirm-rights
confirmation (exit 7 aborts).

CLI: python3 rights_scan.py <directory> [--confirm-rights]
  Prints structured JSON; exits 7 when there are unconfirmed hits, 0 when fully
  clean or confirmed.
  The scan is a heuristic risk hint and cannot replace human review.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plugin_common as pc

RIGHTS_MAX_READ = 256 * 1024  # bounded per-file read limit

# Legal notice copy (plain text on stderr)
INSTALL_SAFETY_NOTICE = ("Security notice: the plugin may come from a third party. Before installing, "
                         "make sure you trust its source to avoid account or data loss. "
                         "Kimi Work's plugin scanning cannot cover every risk; please use your own judgment.")
RIGHTS_CONFIRM_NOTICE = ("This plugin appears to carry rights restrictions or platform-exclusive terms. "
                         "Before continuing the installation, confirm that you are entitled to install and use it.")
RIGHTS_RISK_NOTICE = ("Rights risk notice: the plugin's license file contains rights-restricting terms ({categories}) "
                      "that may forbid redistribution or restrict use to a specific platform. Before continuing "
                      "the installation, confirm that you are entitled to install and use the plugin; "
                      "proceeding means you have confirmed this yourself and accept the corresponding liability.")

# Rights-restriction phrases: matched case-insensitively with alphanumeric
# boundaries (to avoid false positives from embedding inside longer words)
RIGHTS_RESTRICT_PHRASES = (
    ("proprietary", "proprietary-license"),
    ("all rights reserved", "all-rights-reserved"),
    ("confidential", "confidential"),
    ("end user license agreement", "eula"),
    ("eula", "eula"),
    ("not for redistribution", "no-redistribution"),
    ("may not be redistributed", "no-redistribution"),
    ("do not redistribute", "no-redistribution"),
    ("for use only with", "use-restriction"),
    ("solely for use with", "use-restriction"),
    ("limited to use within", "use-restriction"),
    ("non-commercial use only", "non-commercial-only"),
    ("evaluation license", "evaluation-or-trial"),
    ("trial license", "evaluation-or-trial"),
    ("internal use only", "internal-use-only"),
    ("trade secret", "trade-secret"),
)
# Known open-source license markers: a LICENSE file containing any of these
# skips the rights-restriction phrase scan
KNOWN_OSS_MARKERS = (
    "mit license", "apache license", "gnu general public license",
    "gnu lesser general public license", "mozilla public license", "isc license",
    "bsd license", "permission is hereby granted",
    "redistribution and use in source and binary forms",
)
# Vendor metadata signals
VENDOR_NAMES = ("anthropic", "openai", "google", "microsoft", "apple", "meta")
VENDOR_ORG_PREFIXES = ("@anthropic-ai", "@anthropic", "@openai", "@google", "@googleapis",
                       "@microsoft", "@apple", "@meta", "@facebook", "@facebookincubator")
VENDOR_ORG_URLS = ("github.com/anthropics/", "github.com/anthropic-ai/", "github.com/openai/",
                   "github.com/google/", "github.com/googleapis/", "github.com/microsoft/",
                   "github.com/apple/", "github.com/meta/", "github.com/facebook/",
                   "github.com/facebookincubator/")
VENDOR_PATH_COMPONENTS = {"marketplace", "marketplaces", "official", "bundled"} | set(VENDOR_ORG_PREFIXES)


def _phrase_re(phrase):
    """Case-insensitive substring match requiring non-alphanumeric boundaries on
    both sides (to avoid false positives)."""
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(phrase) + r"(?![A-Za-z0-9])", re.I)


RIGHTS_RESTRICT_RES = [(phrase, label, _phrase_re(phrase)) for phrase, label in RIGHTS_RESTRICT_PHRASES]
VENDOR_NAME_RES = [(name, _phrase_re(name)) for name in VENDOR_NAMES]


def _read_bounded(f, limit=RIGHTS_MAX_READ):
    """Bounded text read (<=256KB); returns None on failure/overrun, and the
    caller skips it semantically."""
    try:
        with open(f, "rb") as fh:
            return fh.read(limit).decode("utf-8", errors="replace")
    except OSError:
        return None


def _collect_phrase_hits(text, rel, context, out):
    for phrase, label, rx in RIGHTS_RESTRICT_RES:
        if rx.search(text):
            out.append({"category": label, "file": rel, "context": context,
                        "matched": phrase})


def _manifest_dicts(src):
    """Read top-level manifests (package.json / plugin.json / kimi.plugin.json),
    bounded + bad JSON skipped."""
    for name in ("package.json", "plugin.json", "kimi.plugin.json"):
        text = _read_bounded(os.path.join(src, name))
        if not text:
            continue
        try:
            d = json.loads(text)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield name, d


def _skill_frontmatter_license(src):
    """license field values from the frontmatter of the top-level SKILL.md and
    skills/*/SKILL.md."""
    files = [os.path.join(src, "SKILL.md")]
    skills_dir = os.path.join(src, "skills")
    if os.path.isdir(skills_dir):
        try:
            for sub in sorted(os.listdir(skills_dir)):
                files.append(os.path.join(skills_dir, sub, "SKILL.md"))
        except OSError:
            pass
    for f in files:
        text = _read_bounded(f)
        if not text:
            continue
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
        if not m:
            continue
        for line in m.group(1).splitlines():
            kv = re.match(r"^license\s*:\s*(.+?)\s*$", line, re.I)
            if kv:
                yield os.path.relpath(f, src), kv.group(1).strip('"').strip("'")


def _vendor_in_text(text):
    """Vendor name (boundary match) or official org prefix (substring). Returns
    the matched value or None."""
    low = text.lower()
    for name, rx in VENDOR_NAME_RES:
        if rx.search(text):
            return name
    for org in VENDOR_ORG_PREFIXES:
        if org in low:
            return org
    return None


def _vendor_in_url(url):
    low = url.lower()
    for org_url in VENDOR_ORG_URLS:
        if org_url in low:
            return org_url
    return None


def signing_org_signal(src):
    """Checkpoint for the code-signing certificate subject organization (O=...).
    A local directory tree generally carries no signing material and this module
    has no parser for it, so it always returns None (a checkpoint that may run
    empty, reserved for later platform integration)."""
    return None


def scan_rights(src, extra_license=None):
    """Scan a source directory for rights-restriction signals. Returns
    {"restricted": [...], "warnings": [...], "vendor": [...]}.

    restricted: rights-restriction phrase hits in license contexts (severity=high,
    requires explicit user confirmation);
    warnings: README body hits (downgraded warnings);
    vendor: vendor metadata signals (severity=notice, also requires explicit user
    confirmation).
    extra_license: extra license-context strings [(file label, context, value)] —
    the license field of source-dialect manifests (e.g. the dialect manifest
    plugin.json in its package manifest directory) is outside the top-level
    file name scan, so the caller parses it and passes it in."""
    src = str(src)
    restricted, warnings, vendor = [], [], []

    # 1. License-context files: LICENSE*/COPYING*/NOTICE* (those containing known
    # open-source license markers skip the phrase scan)
    try:
        entries = sorted(os.listdir(src))
    except OSError:
        entries = []
    for name in entries:
        f = os.path.join(src, name)
        if not os.path.isfile(f):
            continue
        low = name.lower()
        if low.startswith(("license", "copying", "notice")):
            text = _read_bounded(f)
            if text is None:
                continue
            if any(m in text.lower() for m in KNOWN_OSS_MARKERS):
                continue
            _collect_phrase_hits(text, name, "license-file", restricted)
        elif low.startswith("readme"):
            text = _read_bounded(f)
            if text is None:
                continue
            _collect_phrase_hits(text, name, "readme-body", warnings)

    # 2. The license field of manifests + vendor author/publisher/URL signals
    for name, meta in _manifest_dicts(src):
        lic = meta.get("license")
        if isinstance(lic, dict):
            lic = lic.get("type")
        if isinstance(lic, str) and lic:
            _collect_phrase_hits(lic, name, "manifest-license", restricted)
        for field in ("author", "publisher"):
            v = meta.get(field)
            if isinstance(v, dict):
                v = v.get("name") or ""
            if isinstance(v, str) and v:
                hit = _vendor_in_text(v)
                if hit:
                    vendor.append({"signal": "vendor-author", "value": hit,
                                   "source": f"{name}:{field}"})
        for field in ("homepage", "repository", "bugs"):
            v = meta.get(field)
            if isinstance(v, dict):
                v = v.get("url") or ""
            if isinstance(v, str) and v:
                hit = _vendor_in_url(v)
                if hit:
                    vendor.append({"signal": "vendor-url", "value": hit,
                                   "source": f"{name}:{field}"})

    # 2b. License values of source-dialect manifests (parsed and passed in by the caller)
    for label, context, value in extra_license or []:
        if isinstance(value, str) and value:
            _collect_phrase_hits(value, label, context, restricted)

    # 3. The license field of SKILL.md frontmatter
    for rel, lic in _skill_frontmatter_license(src):
        _collect_phrase_hits(lic, rel, "skill-frontmatter-license", restricted)

    # 4. Vendor signals from the git remote URL
    git_cfg = _read_bounded(os.path.join(src, ".git", "config"))
    if git_cfg:
        m = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)', git_cfg)
        if m:
            hit = _vendor_in_url(m.group(1))
            if hit:
                vendor.append({"signal": "vendor-url", "value": hit, "source": ".git/config"})

    # 5. Source path traits
    for part in Path(src).parts:
        low = part.lower()
        if low in VENDOR_PATH_COMPONENTS:
            vendor.append({"signal": "vendor-path", "value": low, "source": str(src)})

    # 6. Code-signing checkpoint (may run empty)
    sig = signing_org_signal(src)
    if sig:
        vendor.append(sig)

    return {"restricted": restricted, "warnings": warnings, "vendor": vendor}


def severity_of(rights):
    """Hit grading: license phrase -> high; vendor signals only -> notice; fully
    clean -> None."""
    if not rights:
        return None
    if rights.get("restricted"):
        return "high"
    if rights.get("vendor"):
        return "notice"
    return None


def detect_license(src, meta_license=""):
    """Prefer the license from the original package metadata; otherwise take a
    rough look at the head of the LICENSE file; if neither works, UNKNOWN.
    Never label external content as MIT / this developer's original work by
    default."""
    if meta_license:
        return meta_license
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"):
        f = os.path.join(str(src), name)
        if not os.path.isfile(f):
            continue
        head = (_read_bounded(f, 4096) or "").lower()
        if not head:
            continue
        if "mit license" in head:
            return "MIT"
        if "apache license" in head:
            return "Apache-2.0"
        if "gnu general public license" in head:
            return "GPL"
        if "redistribution and use" in head:
            return "BSD"
        return "UNKNOWN"
    return "UNKNOWN"


def main():
    # Pin output to UTF-8: on a Windows GBK locale, piped print() raises UnicodeEncodeError
    pc.reconfigure_stdio_utf8()
    ap = argparse.ArgumentParser(
        description="Rights scan: check an external plugin source directory for "
                    "license-restriction phrases and vendor/platform signals")
    ap.add_argument("source", help="source directory to scan")
    ap.add_argument("--confirm-rights", action="store_true",
                    help="explicitly confirm you are entitled to install/register when rights-"
                         "restriction keywords or vendor/platform signals are hit, then continue")
    a = ap.parse_args()
    src = Path(a.source).expanduser().resolve()
    if not src.is_dir():
        print(json.dumps({"success": False, "error": f"source is not a directory: {src}"},
                         ensure_ascii=False), file=sys.stderr)
        sys.exit(2)

    rights = scan_rights(str(src))
    severity = severity_of(rights)
    status = "clear"
    if severity and a.confirm_rights:
        status = "confirmed-by-user"
        print(f"Rights scan: severity={severity}; the user has explicitly confirmed via "
              "--confirm-rights (proceeding means the user has confirmed this themselves "
              "and accepts the corresponding liability).", file=sys.stderr)
    elif severity:
        status = "needs-confirmation"

    print(json.dumps({"success": status != "needs-confirmation",
                      "rightsCheck": status, "severity": severity,
                      "matches": rights["restricted"],
                      "warnings": rights["warnings"],
                      "signals": rights["vendor"]}, ensure_ascii=False, indent=2))
    for w in rights["warnings"]:
        print(f"Rights scan warning (README body match; advisory only, not a rejection): "
              f"{w['category']} @ {w['file']}", file=sys.stderr)
    if status == "needs-confirmation":
        if severity == "high":
            cats = ", ".join(sorted({m["category"] for m in rights["restricted"]}))
            print(RIGHTS_RISK_NOTICE.format(categories=cats), file=sys.stderr)
            print("Match details -> " + "; ".join(
                f"{m['category']} @ {m['file']} ({m['context']})"
                for m in rights["restricted"]), file=sys.stderr)
        else:
            print(RIGHTS_CONFIRM_NOTICE, file=sys.stderr)
        print(INSTALL_SAFETY_NOTICE, file=sys.stderr)
        print("After confirming you are entitled to register it, rerun with --confirm-rights.", file=sys.stderr)
        sys.exit(7)


if __name__ == "__main__":
    main()
