#!/usr/bin/env python3
"""
Extract tables from Word documents (.docx)
Supports multiple output formats: JSON, Markdown, CSV
"""

import argparse
import json
import logging
import sys
from pathlib import Path
from docx import Document

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

def extract_tables_from_docx(docx_path):
    """从Word文档中提取所有表格，每个表格作为独立的二维数组"""
    doc = Document(docx_path)
    all_tables = []
    for table in doc.tables:
        table_data = [
            [cell.text.strip() for cell in row.cells]
            for row in table.rows
        ]
        all_tables.append(table_data)
    return all_tables

def save_tables_to_json(tables_data, output_path):
    """将表格数据保存为JSON文件"""
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(tables_data, f, ensure_ascii=False, indent=2)

def save_tables_to_markdown(tables_data, output_path):
    """将表格数据保存为Markdown格式"""
    with open(output_path, 'w', encoding='utf-8') as f:
        for table_idx, table in enumerate(tables_data):
            f.write(f"## Table {table_idx + 1}\n\n")
            if not table:
                f.write("(Empty table)\n")
                continue
            
            # Write table with header separator
            for row_idx, row in enumerate(table):
                f.write(f"| {' | '.join(row)} |\n")
                if row_idx == 0:
                    f.write(f"| {' | '.join(['---'] * len(row))} |\n")
            f.write("\n")

def save_tables_to_csv(tables_data, output_dir):
    """将每个表格保存为单独的CSV文件"""
    import csv
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    for table_idx, table in enumerate(tables_data):
        csv_path = output_path / f"table_{table_idx + 1}.csv"
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerows(table)
    
    return len(tables_data)

def main():
    parser = argparse.ArgumentParser(
        description='Extract tables from Word documents (.docx)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Extract tables to JSON and Markdown
  python extract_tables.py document.docx -o output
  
  # Extract tables to CSV files
  python extract_tables.py document.docx -o output --format csv
  
  # Extract specific table only
  python extract_tables.py document.docx -o output --table 1
        """
    )
    
    parser.add_argument('input', help='Input Word document (.docx)')
    parser.add_argument('-o', '--output', required=True, help='Output directory or file path')
    parser.add_argument('-f', '--format', choices=['json', 'markdown', 'csv', 'all'], 
                        default='all', help='Output format (default: all)')
    parser.add_argument('-t', '--table', type=int, help='Extract specific table by index (1-based)')
    
    args = parser.parse_args()
    
    # Validate input file
    if not Path(args.input).exists():
        logger.error(f"Input file '{args.input}' not found")
        sys.exit(1)
    
    # Create output directory and determine output paths
    output_path = Path(args.output)
    output_dir = output_path.parent if output_path.suffix else output_path
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Extract tables
    logger.info(f"Extracting tables from {args.input}...")
    tables_data = extract_tables_from_docx(args.input)
    
    if not tables_data:
        logger.info("No tables found in the document")
        sys.exit(0)
    
    # Filter specific table if requested
    if args.table:
        if args.table < 1 or args.table > len(tables_data):
            logger.error(f"Table index {args.table} out of range (1-{len(tables_data)})")
            sys.exit(1)
        tables_data = [tables_data[args.table - 1]]
        logger.info(f"Extracting table {args.table} only")
    
    logger.info(f"Found {len(tables_data)} table(s)")
    
    # Save based on format
    if args.format in ['json', 'all']:
        json_output = output_dir / f"{output_path.stem}-tables.json" if output_path.suffix else output_dir / "tables.json"
        save_tables_to_json(tables_data, json_output)
        logger.info(f"✓ JSON saved to {json_output}")
    
    if args.format in ['markdown', 'all']:
        md_output = output_dir / f"{output_path.stem}-tables.md" if output_path.suffix else output_dir / "tables.md"
        save_tables_to_markdown(tables_data, md_output)
        logger.info(f"✓ Markdown saved to {md_output}")
    
    if args.format in ['csv', 'all']:
        csv_dir = output_dir / "csv" if args.format == 'all' else output_dir
        count = save_tables_to_csv(tables_data, csv_dir)
        logger.info(f"✓ CSV files saved to {csv_dir}/ ({count} files)")

if __name__ == "__main__":
    main()