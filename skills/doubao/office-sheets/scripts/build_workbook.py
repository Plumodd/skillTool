#!/usr/bin/env python3
"""生成一份带公式列与可选柱状图的示例 .xlsx，用于最小任务验证。

用法：
    python build_workbook.py --out ./report.xlsx
    python build_workbook.py --out ./report.xlsx --months 6 --chart

公式列「同比增长率」写的是公式（=B3/B2-1），不是静态值。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Font
except ImportError as exc:
    sys.exit(f"缺少 openpyxl：pip install openpyxl。原始错误：{exc}")


def build(out_path: Path, months: int, with_chart: bool) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "销售明细"
    ws.append(["月份", "销售额（元）", "环比增长率"])

    base = 120000
    for i in range(months):
        row = i + 2
        ws.append([f"{i + 1}月", base + i * 15000, None])
        if i >= 1:
            ws[f"C{row}"] = f"=B{row}/B{row - 1}-1"
            ws[f"C{row}"].number_format = "0.0%"

    ws["A1"].font = Font(bold=True)
    ws["B1"].font = Font(bold=True)
    ws["C1"].font = Font(bold=True)
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 12

    if with_chart:
        chart = BarChart()
        chart.title = "各月销售额"
        chart.y_axis.title = "销售额（元）"
        data = Reference(ws, min_col=2, min_row=1, max_row=months + 1)
        cats = Reference(ws, min_col=1, min_row=2, max_row=months + 1)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        ws.add_chart(chart, "E2")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out_path))
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description="生成带公式的示例工作簿")
    ap.add_argument("--out", required=True)
    ap.add_argument("--months", type=int, default=4)
    ap.add_argument("--chart", action="store_true", help="附带原生柱状图")
    args = ap.parse_args()

    if args.months < 2:
        sys.exit("months 必须 ≥ 2（环比公式需要上一行）")
    out = build(Path(args.out), args.months, args.chart)
    print(f"OK: 已生成 -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
