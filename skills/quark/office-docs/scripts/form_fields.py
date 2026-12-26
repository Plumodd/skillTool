#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF 可填充表单字段处理模块

提供三个子命令：
  detect  - 检测 PDF 是否包含可填充表单
  inspect - 提取表单字段详情并输出 JSON
  populate - 根据 JSON 数据填充表单字段
"""

import argparse
import json
import sys
from typing import Optional

from pypdf import PdfReader, PdfWriter


class FormFieldProcessor:
    """PDF 可填充表单字段的检测、提取和填充处理器"""

    FIELD_TYPE_MAP = {
        "/Tx": "text",
        "/Ch": "choice",
        "/Btn": "checkbox",
    }

    def __init__(self, pdf_path: str):
        self._pdf_path = pdf_path
        self._reader = PdfReader(pdf_path)

    @property
    def has_form_fields(self) -> bool:
        """判断 PDF 是否包含可填充的表单字段"""
        raw_fields = self._reader.get_fields()
        return raw_fields is not None and len(raw_fields) > 0

    def extract_fields(self) -> list[dict]:
        """提取所有可填充表单字段的详细信息，按页码和位置排序返回"""
        raw_fields = self._reader.get_fields()
        if not raw_fields:
            return []

        simple_fields = {}
        radio_parent_ids = set()

        for fid, fobj in raw_fields.items():
            has_children = fobj.get("/Kids") is not None
            if has_children:
                # 带子节点的按钮类型可能是单选按钮组
                if fobj.get("/FT") == "/Btn":
                    radio_parent_ids.add(fid)
            else:
                simple_fields[fid] = self._classify_field(fid, fobj)

        # 遍历每页注解，关联字段到页码和位置
        radio_groups = {}
        for pg_idx, pg in enumerate(self._reader.pages):
            for annot in pg.get("/Annots", []):
                resolved_id = self._resolve_annotation_id(annot)
                if resolved_id is None:
                    continue

                if resolved_id in simple_fields:
                    simple_fields[resolved_id]["page"] = pg_idx + 1
                    simple_fields[resolved_id]["rect"] = annot.get("/Rect")

                elif resolved_id in radio_parent_ids:
                    option_value = self._extract_radio_option_value(annot)
                    if option_value is None:
                        continue
                    if resolved_id not in radio_groups:
                        radio_groups[resolved_id] = {
                            "field_id": resolved_id,
                            "type": "radio_group",
                            "page": pg_idx + 1,
                            "radio_options": [],
                        }
                    radio_groups[resolved_id]["radio_options"].append({
                        "value": option_value,
                        "rect": annot.get("/Rect"),
                    })

        # 过滤掉无法定位的字段
        result = []
        for info in simple_fields.values():
            if "page" not in info:
                print(f"跳过无法定位的字段: {info['field_id']}")
                continue
            result.append(info)
        result.extend(radio_groups.values())

        # 按 (页码, -y坐标, x坐标) 排序，模拟从上到下、从左到右的阅读顺序
        result.sort(key=lambda f: self._position_sort_key(f))
        return result

    def populate(self, values_json_path: str, output_path: str):
        """根据 JSON 文件中的值填充表单字段并保存"""
        with open(values_json_path, "r", encoding="utf-8") as fp:
            entries = json.load(fp)

        known_fields = {f["field_id"]: f for f in self.extract_fields()}
        page_values = {}
        errors = []

        for entry in entries:
            fid = entry["field_id"]
            known = known_fields.get(fid)

            if known is None:
                errors.append(f"`{fid}` 不是有效的字段 ID")
                continue
            if entry.get("page") != known["page"]:
                errors.append(f"`{fid}` 页码错误: 传入 {entry.get('page')}, 实际 {known['page']}")
                continue

            if "value" not in entry:
                continue

            val = entry["value"]
            val_err = self._check_value_validity(known, val)
            if val_err:
                errors.append(val_err)
                continue

            pg = entry["page"]
            page_values.setdefault(pg, {})[fid] = val

        if errors:
            for e in errors:
                print(f"ERROR: {e}")
            sys.exit(1)

        self._patch_pypdf_choice_bug()

        writer = PdfWriter(clone_from=self._reader)
        for pg_num, field_vals in page_values.items():
            writer.update_page_form_field_values(
                writer.pages[pg_num - 1], field_vals, auto_regenerate=False
            )
        writer.set_need_appearances_writer(True)

        from ai_label import add_ai_generated_label
        add_ai_generated_label(writer)

        with open(output_path, "wb") as out:
            writer.write(out)
        print(f"已填充 {sum(len(v) for v in page_values.values())} 个字段，保存到 {output_path}")

    # ---- 内部方法 ----

    def _classify_field(self, fid: str, fobj) -> dict:
        """将原始 PDF 字段对象转换为标准化字典"""
        ft = fobj.get("/FT")
        info = {"field_id": fid, "type": self.FIELD_TYPE_MAP.get(ft, f"unknown({ft})")}

        if ft == "/Btn":
            states = fobj.get("/_States_", [])
            if len(states) == 2:
                off_idx = next((i for i, s in enumerate(states) if s == "/Off"), None)
                if off_idx is not None:
                    info["checked_value"] = states[1 - off_idx]
                    info["unchecked_value"] = "/Off"
                else:
                    print(f"注意: 字段 `{fid}` 无 /Off 状态，请手动确认选中值")
                    info["checked_value"] = states[0]
                    info["unchecked_value"] = states[1]

        elif ft == "/Ch":
            states = fobj.get("/_States_", [])
            info["choice_options"] = [{"value": s[0], "text": s[1]} for s in states]

        return info

    @staticmethod
    def _resolve_annotation_id(annot) -> Optional[str]:
        """沿注解的父级链向上遍历，拼接出完整的字段 ID"""
        segments = []
        node = annot
        while node is not None:
            name = node.get("/T")
            if name:
                segments.append(name)
            node = node.get("/Parent")
        if not segments:
            return None
        segments.reverse()
        return ".".join(segments)

    @staticmethod
    def _extract_radio_option_value(annot) -> Optional[str]:
        """从单选按钮注解中提取选中时的值"""
        try:
            normal_appearances = annot["/AP"]["/N"]
        except (KeyError, TypeError):
            return None
        active = [k for k in normal_appearances if k != "/Off"]
        return active[0] if len(active) == 1 else None

    @staticmethod
    def _position_sort_key(field: dict) -> tuple:
        """生成排序键：(页码, 负y坐标, x坐标)"""
        if "radio_options" in field:
            r = field["radio_options"][0].get("rect") or [0, 0, 0, 0]
        else:
            r = field.get("rect") or [0, 0, 0, 0]
        return (field.get("page", 0), -r[1], r[0])

    @staticmethod
    def _check_value_validity(field_info: dict, value: str) -> Optional[str]:
        """校验填入值是否符合字段类型约束，返回错误描述或 None"""
        ftype = field_info["type"]
        fid = field_info["field_id"]

        if ftype == "checkbox":
            ok_vals = {field_info["checked_value"], field_info["unchecked_value"]}
            if value not in ok_vals:
                return f'复选框 "{fid}" 的值 "{value}" 无效，可选: {ok_vals}'

        elif ftype == "radio_group":
            ok_vals = [o["value"] for o in field_info["radio_options"]]
            if value not in ok_vals:
                return f'单选组 "{fid}" 的值 "{value}" 无效，可选: {ok_vals}'

        elif ftype == "choice":
            ok_vals = [o["value"] for o in field_info["choice_options"]]
            if value not in ok_vals:
                return f'选择框 "{fid}" 的值 "{value}" 无效，可选: {ok_vals}'

        return None

    @staticmethod
    def _patch_pypdf_choice_bug():
        """
        pypdf <= 5.7 在写入选择列表时，get_inherited 返回嵌套列表导致 join 报错。
        此处对 DictionaryObject.get_inherited 做运行时补丁。
        """
        from pypdf.generic import DictionaryObject
        from pypdf.constants import FieldDictionaryAttributes as FA

        _orig = DictionaryObject.get_inherited

        def _fixed(self, key, default=None):
            val = _orig(self, key, default)
            if key == FA.Opt and isinstance(val, list):
                if all(isinstance(v, list) and len(v) == 2 for v in val):
                    val = [v[0] for v in val]
            return val

        DictionaryObject.get_inherited = _fixed


def _build_parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description="PDF 可填充表单处理工具")
    sub = top.add_subparsers(dest="command", required=True)

    p_detect = sub.add_parser("detect", help="检测 PDF 是否包含可填充表单")
    p_detect.add_argument("pdf", help="PDF 文件路径")

    p_inspect = sub.add_parser("inspect", help="提取表单字段信息")
    p_inspect.add_argument("pdf", help="PDF 文件路径")
    p_inspect.add_argument("output_json", help="输出 JSON 路径")

    p_populate = sub.add_parser("populate", help="填充表单字段")
    p_populate.add_argument("pdf", help="输入 PDF 路径")
    p_populate.add_argument("values_json", help="字段值 JSON 路径")
    p_populate.add_argument("output_pdf", help="输出 PDF 路径")

    return top


if __name__ == "__main__":
    args = _build_parser().parse_args()
    proc = FormFieldProcessor(args.pdf)

    if args.command == "detect":
        if proc.has_form_fields:
            print("This PDF has fillable form fields")
        else:
            print("This PDF does not have fillable form fields; you will need to visually determine where to enter data")

    elif args.command == "inspect":
        fields = proc.extract_fields()
        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump(fields, f, indent=2, ensure_ascii=False)
        print(f"已导出 {len(fields)} 个字段到 {args.output_json}")

    elif args.command == "populate":
        proc.populate(args.values_json, args.output_pdf)
