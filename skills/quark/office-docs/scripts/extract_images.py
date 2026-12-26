#!/usr/bin/env python3
"""
Extract embedded images from Word documents (.docx)

Extracts all media files from the word/media/ directory inside the .docx archive.
Supports deduplication of fallback images by file size.

Usage:
    python extract_images.py input.docx -o output/images/
    python extract_images.py input.docx -o output/images/ --dedup
    python extract_images.py input.docx -o output/images/ --info
"""

import argparse
import hashlib
import json
import logging
import sys
import zipfile
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def extract_images(docx_path, output_dir, deduplicate=False):
    """
    从 .docx 文件中提取所有嵌入图片。

    Args:
        docx_path: Word 文档路径
        output_dir: 图片输出目录
        deduplicate: 是否按内容哈希去重（处理 mc:Fallback 重复图片）

    Returns:
        list[dict]: 提取的图片信息列表
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    extracted = []
    seen_hashes = set()

    with zipfile.ZipFile(docx_path, "r") as archive:
        media_files = sorted(
            f for f in archive.namelist() if f.startswith("word/media/")
        )

        if not media_files:
            logger.info("No embedded images found in the document")
            return extracted

        for media_file in media_files:
            data = archive.read(media_file)
            filename = Path(media_file).name
            file_hash = hashlib.md5(data).hexdigest()

            if deduplicate and file_hash in seen_hashes:
                logger.info(f"  ⊘ Skipped duplicate: {filename}")
                continue

            seen_hashes.add(file_hash)
            dest = output_path / filename

            with open(dest, "wb") as f:
                f.write(data)

            image_info = {
                "filename": filename,
                "original_path": media_file,
                "output_path": str(dest),
                "size": len(data),
                "md5": file_hash,
            }
            extracted.append(image_info)
            logger.info(f"  ✓ {filename} ({len(data):,} bytes)")

    return extracted


def main():
    parser = argparse.ArgumentParser(
        description="Extract embedded images from Word documents (.docx)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Extract all images
  python extract_images.py document.docx -o output/images/

  # Extract with deduplication (removes mc:Fallback duplicates)
  python extract_images.py document.docx -o output/images/ --dedup

  # Extract and save metadata as JSON
  python extract_images.py document.docx -o output/images/ --info
        """,
    )

    parser.add_argument("input", help="Input Word document (.docx)")
    parser.add_argument(
        "-o", "--output", required=True, help="Output directory for extracted images"
    )
    parser.add_argument(
        "--dedup",
        action="store_true",
        help="Deduplicate images by content hash (handles mc:Fallback duplicates)",
    )
    parser.add_argument(
        "--info",
        action="store_true",
        help="Save image metadata as images-info.json in the output directory",
    )

    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        logger.error(f"Input file '{args.input}' not found")
        sys.exit(1)

    if not zipfile.is_zipfile(input_path):
        logger.error(f"'{args.input}' is not a valid .docx file")
        sys.exit(1)

    logger.info(f"Extracting images from: {args.input}")
    logger.info(f"Output directory: {args.output}")
    if args.dedup:
        logger.info("Deduplication: enabled")
    logger.info("")

    images = extract_images(args.input, args.output, deduplicate=args.dedup)

    logger.info(f"\nExtracted {len(images)} image(s)")

    if args.info and images:
        info_path = Path(args.output) / "images-info.json"
        with open(info_path, "w", encoding="utf-8") as f:
            json.dump(images, f, indent=2, ensure_ascii=False)
        logger.info(f"✓ Metadata saved to {info_path}")


if __name__ == "__main__":
    main()