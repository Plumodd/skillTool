#!/usr/bin/env python3
"""结构完整性校验（零写副作用）：zipfile + xml.etree 直读 OOXML，不用 openpyxl 回写。

用法:
    python verify_structure.py output.xlsx \
        [--expected-rows N[:T]] [--expected-sheets "S1,S2"] \
        [--expected-cols "c1,c2"] [--allow-empty-cols "cx,cy"] \
        [--sheet NAME] [--header-row N] [--modify-existing]

输出单行 JSON {"status": "pass|fail", "checks": [...]}；只接受 pass。
注意：错误值扫描在公式重算前只能看到已有缓存，结果标 informational，不作为通过依据。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

_ERR_LITERALS = ("#VALUE!", "#DIV/0!", "#REF!", "#NAME?", "#NULL!", "#NUM!", "#N/A")
_MERGED = "\u27e8merged\u27e9"
_FORMULA = "="


def _local(tag):
    return tag.split("}")[-1]


def _col_letter(ref):
    m = re.match(r"([A-Z]+)", ref or "")
    return m.group(1) if m else None


def _col_idx(letters):
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n


def _idx_col(n):
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _load_shared_strings(z):
    try:
        data = z.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    root = ET.fromstring(data)
    out = []
    for si in root:
        if _local(si.tag) != "si":
            continue
        text = "".join(t.text or "" for t in si.iter() if _local(t.tag) == "t")
        out.append(text)
    return out


def _sheet_paths(z):
    wb_root = ET.fromstring(z.read("xl/workbook.xml"))
    rels_root = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid2target = {}
    for rel in rels_root:
        rid2target[rel.get("Id")] = rel.get("Target")
    result = []
    for el in wb_root.iter():
        if _local(el.tag) != "sheet":
            continue
        name = el.get("name")
        rid = None
        for k, v in el.attrib.items():
            if _local(k) == "id":
                rid = v
        target = rid2target.get(rid, "")
        if target.startswith("/"):
            target = target.lstrip("/")
        elif not target.startswith("xl/"):
            target = "xl/" + target
        result.append((name, target))
    return result


def _read_sheet_cells(z, path, shared):
    rows = {}
    root = ET.fromstring(z.read(path))
    for row in root.iter():
        if _local(row.tag) != "row":
            continue
        r_idx = int(row.get("r", "0") or 0)
        cells = {}
        for c in row:
            if _local(c.tag) != "c":
                continue
            col = _col_letter(c.get("r", ""))
            ctype = c.get("t", "n")
            v_text, inline_text, has_formula = None, None, False
            for child in c:
                name = _local(child.tag)
                if name == "v":
                    v_text = child.text
                elif name == "is":
                    inline_text = "".join(
                        t.text or "" for t in child.iter() if _local(t.tag) == "t"
                    )
                elif name == "f":
                    has_formula = True
            if ctype == "s" and v_text is not None:
                try:
                    val = shared[int(v_text)]
                except (ValueError, IndexError):
                    val = v_text
            elif ctype == "inlineStr":
                val = inline_text
            else:
                val = v_text
            if val is not None and str(val).strip() != "":
                cells[col] = str(val)
            elif has_formula:
                cells[col] = _FORMULA
        if cells:
            rows[r_idx] = cells
    for mc in root.iter():
        if _local(mc.tag) != "mergeCell":
            continue
        ref = mc.get("ref", "")
        m = re.match(r"^([A-Z]+)(\d+):([A-Z]+)(\d+)$", ref)
        if not m:
            continue
        c1, r1, c2, r2 = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
        if rows.get(r1, {}).get(c1) in (None, ""):
            continue
        for r in range(r1, r2 + 1):
            for ci in range(_col_idx(c1), _col_idx(c2) + 1):
                col = _idx_col(ci)
                rows.setdefault(r, {}).setdefault(col, _MERGED)
    return rows


def _detect_header_row(rows, expected_cols):
    def real_vals(r):
        return [v for v in rows[r].values() if v not in (_MERGED, _FORMULA)]

    if expected_cols:
        best, best_hit = None, 0
        for r in sorted(rows)[:30]:
            hit = sum(1 for v in real_vals(r) if v.strip() in expected_cols)
            if hit > best_hit:
                best, best_hit = r, hit
        if best is not None and best_hit > 0:
            return best
    for r in sorted(rows)[:30]:
        if len(real_vals(r)) >= 2:
            return r
    return min(rows) if rows else None


def _parse_expected_rows(spec):
    m = re.match(r"^(\d+)(?::±?(\d+))?$", spec.strip())
    if not m:
        raise ValueError(f"--expected-rows 格式应为 N 或 N:T，收到: {spec}")
    return int(m.group(1)), int(m.group(2) or 0)


def main():
    p = argparse.ArgumentParser(description="结构完整性校验（零写副作用）")
    p.add_argument("file")
    p.add_argument("--expected-rows", default=None)
    p.add_argument("--expected-sheets", default=None)
    p.add_argument("--expected-cols", default=None)
    p.add_argument("--expected-start-cell", default=None)
    p.add_argument("--allow-empty-cols", default=None)
    p.add_argument("--sheet", default=None)
    p.add_argument("--header-row", type=int, default=None)
    p.add_argument("--modify-existing", action="store_true")
    args = p.parse_args()

    checks: list[dict] = []
    failed = False

    def add(name, status, detail):
        nonlocal failed
        checks.append({"name": name, "status": status, "detail": detail})
        if status == "fail":
            nonlocal failed
            failed = True

    if not os.path.exists(args.file) or os.path.getsize(args.file) == 0:
        add("file_exists_nonzero", "fail", f"{args.file} 不存在或为零字节")
        print(json.dumps({"status": "fail", "checks": checks}, ensure_ascii=False, separators=(",", ":")))
        return 1
    add("file_exists_nonzero", "pass", f"{os.path.getsize(args.file)} bytes")

    try:
        z = zipfile.ZipFile(args.file)
        sheets = _sheet_paths(z)
        shared = _load_shared_strings(z)
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
        add("valid_xlsx", "fail", f"文件损坏或非 xlsx: {e}")
        print(json.dumps({"status": "fail", "checks": checks}, ensure_ascii=False, separators=(",", ":")))
        return 1

    sheet_names = [s[0] for s in sheets]
    if args.expected_sheets:
        expected = [s.strip() for s in args.expected_sheets.split(",") if s.strip()]
        missing = [s for s in expected if s not in sheet_names]
        add("expected_sheets", "fail" if missing else "pass",
            f"缺失: {missing}" if missing else f"均存在: {expected}")
    else:
        add("sheets_present", "pass", f"sheets: {sheet_names}")

    target_name = args.sheet
    if not target_name and args.expected_sheets:
        target_name = args.expected_sheets.split(",")[0].strip()
    if not target_name:
        target_name = sheet_names[0] if sheet_names else None
    target_path = dict(sheets).get(target_name)
    if not target_path:
        add("target_sheet", "fail", f"目标 sheet 不存在: {target_name}")
        print(json.dumps({"status": "fail", "checks": checks}, ensure_ascii=False, separators=(",", ":")))
        z.close()
        return 1

    try:
        rows = _read_sheet_cells(z, target_path, shared)
    except (KeyError, ValueError, ET.ParseError) as exc:
        z.close()
        add("valid_sheet_xml", "fail", str(exc))
        print(json.dumps({"status": "fail", "checks": checks}, ensure_ascii=False, separators=(",", ":")))
        return 1

    expected_cols = [c.strip() for c in (args.expected_cols or "").split(",") if c.strip()]
    allow_empty = {c.strip() for c in (args.allow_empty_cols or "").split(",") if c.strip()}

    header_row = args.header_row or _detect_header_row(rows, set(expected_cols))
    header_vals = {}
    if header_row is not None and header_row in rows:
        header_vals = {col: v.strip() for col, v in rows[header_row].items()}

    if expected_cols:
        present = set(header_vals.values())
        missing_cols = [c for c in expected_cols if c not in present]
        add("expected_cols", "fail" if missing_cols else "pass",
            f"header 行 {header_row}; 缺失列: {missing_cols}" if missing_cols
            else f"header 行 {header_row}; 均存在: {expected_cols}")

    if args.expected_start_cell:
        m = re.match(r"^([A-Za-z]{1,3})(\d+)$", args.expected_start_cell.strip())
        if not m:
            add("expected_start_cell", "fail", f"格式应为单元格坐标（如 A1/B2），收到: {args.expected_start_cell}")
        elif header_row is None or not header_vals:
            add("expected_start_cell", "fail", "未探测到表头行，无法核对起点")
        else:
            exp_col, exp_row = m.group(1).upper(), int(m.group(2))
            actual_col = min(header_vals, key=lambda c: (len(c), c))
            ok = header_row == exp_row and actual_col == exp_col
            add("expected_start_cell", "pass" if ok else "fail",
                f"实际表头起点 {actual_col}{header_row} vs 预期 {exp_col}{exp_row}")

    data_rows = [r for r in rows if header_row is None or r > header_row]
    if args.expected_rows:
        try:
            n, tol = _parse_expected_rows(args.expected_rows)
        except ValueError as e:
            add("expected_rows", "fail", str(e))
            n, tol = None, 0
        if n is not None:
            actual = len(data_rows)
            ok = abs(actual - n) <= tol
            add("expected_rows", "pass" if ok else "fail",
                f"实际 {actual} vs 预期 {n}±{tol}（header 行 {header_row} 以下非空行）")
    else:
        add("row_count", "info", f"数据行 {len(data_rows)}（header 行 {header_row} 以下非空行）")

    empty_cols = []
    for col, name in header_vals.items():
        if any(col in rows[r] for r in data_rows):
            continue
        empty_cols.append((col, name))
    if empty_cols:
        hard = [f"{col}({name})" for col, name in empty_cols if name not in allow_empty]
        displayed = [f"{col}({name})" for col, name in empty_cols]
        if args.modify_existing or not hard:
            add("empty_columns", "warn", f"全空列: {displayed}")
        else:
            add("empty_columns", "fail", f"全空列: {hard}")
    else:
        add("empty_columns", "pass", "header 命名列均有数据")

    err_hits = []
    for sname, spath in sheets:
        try:
            content = z.read(spath).decode("utf-8", errors="replace")
        except KeyError:
            continue
        for lit in _ERR_LITERALS:
            cnt = content.count(">" + lit + "<")
            if cnt:
                err_hits.append(f"{sname}:{lit}x{cnt}")
    add("formula_errors_check", "info",
        ("发现错误值(重算前仅供参考): " + ", ".join(err_hits)) if err_hits
        else "pre-recalc, informational only; 未见错误值缓存")

    print(json.dumps({"status": "fail" if failed else "pass", "checks": checks},
                     ensure_ascii=False, separators=(",", ":")))
    z.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
