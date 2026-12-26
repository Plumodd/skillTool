#!/usr/bin/env python3
"""工作簿结构体检：Sheet 清单、尺寸、表头猜测、合并区、日期/金额格式、公式分布。

只读，不回写。用法：
    python inspect_workbook.py book.xlsx [--sheet 明细] [--rows 6]

输出 JSON 到 stdout；用于动手计算前的结构核对（见 references/read-and-clean.md）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter
except ImportError as exc:
    sys.exit(f"缺少 openpyxl：pip install openpyxl。原始错误：{exc}")

DATE_LIKE = ("yyyy", "mm", "dd", "h:", "m:", "ss")


def _guess_header(ws, preview_rows: int = 10) -> int | None:
    """取前若干行里非空单元格最多的一行作为表头候选。"""
    best_row, best_count = None, 0
    for r in range(1, min(ws.max_row, preview_rows) + 1):
        count = sum(1 for c in ws[r] if c.value not in (None, ""))
        if count > best_count:
            best_row, best_count = r, count
    return best_row


def inspect(path: Path, sheet_name: str | None, preview_rows: int) -> dict:
    wb = load_workbook(path, data_only=False)
    report: dict = {"file": str(path), "sheets": []}

    names = [sheet_name] if sheet_name else wb.sheetnames
    for name in names:
        if name not in wb.sheetnames:
            report["sheets"].append({"name": name, "error": "不存在"})
            continue
        ws = wb[name]
        merged = [str(rng) for rng in ws.merged_cells.ranges]
        header_row = _guess_header(ws, preview_rows)

        formulas, date_cols, money_cols, sample = 0, [], [], []
        formats: dict[str, int] = {}
        for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, preview_rows + 2)):
            for cell in row:
                if cell.value is None:
                    continue
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    formulas += 1
                fmt = cell.number_format or ""
                formats[fmt] = formats.get(fmt, 0) + 1
                if any(token in fmt.lower() for token in DATE_LIKE):
                    date_cols.append(get_column_letter(cell.column))
                if any(token in fmt for token in ("¥", "$", "0.00", "#,##0")):
                    money_cols.append(get_column_letter(cell.column))

        header_values = []
        if header_row:
            header_values = [
                str(c.value) for c in ws[header_row] if c.value not in (None, "")
            ]
        sample = []
        for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, preview_rows), values_only=True):
            sample.append([v for v in row])

        report["sheets"].append({
            "name": name,
            "dimensions": ws.dimensions,
            "max_row": ws.max_row,
            "max_col": ws.max_column,
            "header_row_guess": header_row,
            "header_values": header_values,
            "merged_ranges": merged,
            "formula_cells_in_preview": formulas,
            "date_format_cols": sorted(set(date_cols)),
            "money_format_cols": sorted(set(money_cols)),
            "number_formats": formats,
            "preview": sample,
        })
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="工作簿结构体检（只读）")
    ap.add_argument("file")
    ap.add_argument("--sheet", default=None)
    ap.add_argument("--rows", type=int, default=6, help="预览行数（默认 6）")
    args = ap.parse_args()

    path = Path(args.file)
    if not path.exists() or path.stat().st_size == 0:
        sys.exit(f"文件不存在或为零字节：{path}")
    report = inspect(path, args.sheet, args.rows)
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
