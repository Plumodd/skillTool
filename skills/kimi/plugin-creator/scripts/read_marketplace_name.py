#!/usr/bin/env python3
"""Print the top-level marketplace name from any marketplace.json file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from identifier_validation import validate_marketplace_name

# Library root: <lib>/skills/<vendor>/<name>/scripts/<file>.py
LIB_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_MARKETPLACE_PATH = LIB_ROOT / "_inbox" / "plugin-creator" / "marketplace.json"


def default_marketplace_path() -> Path:
    return DEFAULT_MARKETPLACE_PATH


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Print the top-level marketplace name from marketplace.json. Defaults to the "
            "library-local staging marketplace.json under _inbox."
        )
    )
    parser.add_argument(
        "--marketplace-path",
        default=str(default_marketplace_path()),
        help="Path to marketplace.json",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    marketplace_path = Path(args.marketplace_path).expanduser().resolve()
    payload = json.loads(marketplace_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{marketplace_path} must contain a JSON object.")
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{marketplace_path} must contain a non-empty string 'name'.")
    validate_marketplace_name(name)
    print(name)


if __name__ == "__main__":
    try:
        main()
    except Exception as err:  # noqa: BLE001 - CLI should surface a single clear message.
        print(str(err), file=sys.stderr)
        raise SystemExit(1) from err
