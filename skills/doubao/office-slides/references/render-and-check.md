# 抽取、渲染预览与逐页校验

> 读它之前：deck 已生成或改版完成，准备校验交付。脚本在 `scripts/`，输入文件由用户当场提供。

## 1. 文本抽取

```bash
python scripts/extract_text.py deck.pptx            # stdout，Markdown 形态
python scripts/extract_text.py deck.pptx out.md     # 落文件
```

- 输出按页标注 `Slide number`，含标题、正文、表格、图表数据与备注。
- 用它核对：内容是否齐全、有无占位空框、标题与正文是否对应、备注是否可读。

## 2. 渲染预览

```bash
python scripts/render_preview.py deck.pptx ./preview --dpi 100 --cols 3
```

- 链路：PPTX → PDF（PowerPoint COM / WPS / LibreOffice 自动降级）→ 逐页 JPG → 带页码网格图。
- 输出：`pages/page-NN.jpg` 逐页全图 + `contact_sheet.jpg` 网格图；stdout 打印全部页面路径。
- 两份 deck 对比时给同一 `--page-width`，保证两侧像素尺度一致，差异判断才可信。
- 渲染引擎不可用时退回文本级校验（抽文本 + 结构核对），如实说明未做视觉预览。

## 3. 逐页校验清单

每页过一遍，问题定位到页码：

- [ ] 页数与大纲/预期一致；无空白页、无隐藏页被遗漏。
- [ ] 标题是核心结论，与正文对应；无折行压到正文区。
- [ ] 正文层级清晰，无溢出文本框、无被裁切文字。
- [ ] 图片清晰、比例正常、不溢出画布；附件图未被裁剪。
- [ ] 配色不超过三类，强调色只用于关键处；全 deck 字体统一。
- [ ] 中文无缺字、方框、乱码；标点不在行首。
- [ ] 表格列宽可读，图表数值与材料一致、图例齐全。
- [ ] 备注讲稿（如有）可读。

## 4. 结构校验（手术链路必跑）

```bash
python scripts/surgical/verify.py --self deck.pptx
python scripts/surgical/verify.py --before old.pptx --after new.pptx
```

- 检查 zip 完整性、XML 可解析、内容类型齐全、内部关系不断链、页列表与页部件一一对应。
- 对照模式：部件类别无减少、页数不变、未点名条目字节全等。

## 5. 失败排障

- **渲染失败**：先看是哪个引擎报错；LibreOffice 有字体替换失真，预览仅供版式核对。不自行杀 Office 进程、不手造 profile；只重试一次。
- **页数不符**：核对隐藏页与 `p:sldIdLst`；渲染缺页时用 `--allow-mismatch` 仅用于排查，不作为通过依据。
- **文本抽取缺内容**：检查是否在组合形状/表格单元格内；脚本递归处理组合，仍缺失则回读原文件 XML 定位。
- **交付**：校验通过后交付最终 `.pptx`；编辑场景保留备份，核对通过再覆盖原件。
