#!/usr/bin/env python3
"""Unpack and format XML contents of Office files (.docx, .pptx, .xlsx)"""

import argparse
import secrets
import sys
import defusedxml.minidom
import zipfile
from pathlib import Path

from helpers.merge_runs import merge_runs


def extract_archive(input_file, output_path):
    """Extract Office archive to output directory."""
    output_path.mkdir(parents=True, exist_ok=True)
    zipfile.ZipFile(input_file).extractall(output_path)


def format_xml_files(output_path, encoding="utf-8"):
    """Pretty print all XML files in the extracted directory."""
    xml_files = list(output_path.rglob("*.xml")) + list(output_path.rglob("*.rels"))
    for xml_file in xml_files:
        content = xml_file.read_bytes()
        dom = defusedxml.minidom.parseString(content)
        xml_file.write_bytes(dom.toprettyxml(indent="  ", encoding=encoding))


def generate_rsid():
    """Generate a random RSID for tracked changes."""
    return secrets.token_hex(4)


def main():
    parser = argparse.ArgumentParser(description="Unpack and format Office document XML files")
    parser.add_argument("office_file", help="Path to Office file (.docx/.pptx/.xlsx)")
    parser.add_argument("output_dir", help="Output directory for unpacked files")
    parser.add_argument("--merge-runs", default="true", choices=["true", "false"],
                        help="Merge adjacent runs with identical formatting (docx only, default: true)")
    parser.add_argument("--encoding", default="utf-8",
                        help="XML output encoding (default: utf-8)")
    args = parser.parse_args()

    input_file = Path(args.office_file)
    output_path = Path(args.output_dir)

    extract_archive(input_file, output_path)
    format_xml_files(output_path, encoding=args.encoding)

    if input_file.suffix == ".docx":
        if args.merge_runs == "true":
            merged, msg = merge_runs(str(output_path))
            print(msg)
        suggested_rsid = generate_rsid()
        print(f"Suggested RSID for edit session: {suggested_rsid}")


if __name__ == "__main__":
    main()
