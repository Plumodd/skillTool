# -*- coding: utf-8 -*-
"""Figma 标准流程清单 — 交付前逐项勾选"""
CHECKS = [
  "Frame 尺寸与断点已定",
  "文字/颜色走样式或变量, 无硬编码",
  "组件已命名并入库",
  "Auto Layout 结构清晰",
  "原型交互已连流程",
  "交付物导出/交接稿齐备"
]
def main():
    print(f"{'='*46}\n  Figma 交付前自检清单\n{'='*46}")
    ok = True
    for i, c in enumerate(CHECKS, 1):
        print(f"  [ ] {i}. {c}")
    print("\n逐项完成后，按 references/qa-checklist.md 归档成功案例与踩雷记录。")
if __name__ == "__main__":
    main()
