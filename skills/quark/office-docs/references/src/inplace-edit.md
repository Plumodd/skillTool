# PDF 原位编辑参考（PyMuPDF）

**动手前先通读本文件**。核心认知：PDF 不是可编辑文档，是绘制指令的集合——任何内容编辑都是「擦除原文 + 同位置重画」。严禁「file-read 解析成 md → 重新生成」（丢版式：页数/表格样式/引用位置全变）。

## 1. 原语清单

| 原语 | API | 要点 |
| ---- | --- | ---- |
| 抹除原文 | `page.add_redact_annot(rect, fill=None)` → `page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)` | 一切文字修改的前提；常量没有 `LINE_ART_UNTOUCHED` 这个选项；`fill=None` 避免留下色块；只删文字、保护图片与表格线画 |
| 重画文字 | `fitz.TextWriter(page.rect)` + `tw.append((x, baseline), ch, font, fontsize)` + `tw.write_text(page, color=rgb)`；单点可用 `page.insert_text` | 基线估算见 §3.4；颜色是 0~1 浮点三元组 |
| 加链接 | `page.insert_link({"kind": fitz.LINK_URI, "from": rect, "uri": url})` | rect 取重画后字符坐标或原 span bbox |
| 加元素 | `insert_text` / `insert_image` | 水印、logo、AI 标识 |
| 页面操作 | pypdf | 合并/拆分/旋转/裁剪/表单（不动内容，无需本文件其余规则） |

## 2. 结构勘察

```python
d = page.get_text("dict")          # spans：bbox/字体/字号/颜色/color/flags
vlines = page.get_drawings()       # 表格竖线（items 是元组 ("l", p0, p1)，不是对象）
links = page.get_links()           # 现有链接，为空说明"来源"本是纯文本
```

用证据定策略：先渲染预览目视，再决定动哪些 span。

## 3. 重画实现模式

### 3.1 视觉行重组

`page.get_text("dict")` 里 span/line 顺序 ≠ 视觉顺序，同一视觉行常被拆成多个 line。先排序再按 y 合并：

```python
raw_lines.sort(key=lambda l: (round(l["bbox"][1]), l["bbox"][0]))
rows = []
for l in raw_lines:
    if rows and abs(l["bbox"][1] - rows[-1][0]) < 2:
        rows[-1][1].extend(l["spans"])
    else:
        rows.append((l["bbox"][1], list(l["spans"])))
```

### 3.2 表格单元格切分

表格竖线：`get_drawings()` 中 `abs(p0.x - p1.x) < 0.5` 且垂直跨度 >3pt 的线段。同一视觉行内 span 被竖线隔开就分组独立排版，防止列被拼成一串（串列）。

表格保护是双向的：redaction 保护线画（否则框线被抹）+ 行合并识别竖线（否则单元格串列）。

### 3.3 三档对齐

| 判定 | 模式 |
| ---- | ---- |
| 行内单个大空白（span 间 gap > 15pt） | 左对齐（这是修「两端对齐大空格」的核心） |
| 行尾顶到右边距（`x1 > margin_r - 3`） | justify：逐字符重算 x，字符间均摊 `(avail - W) / (len-1)` |
| 段首顶到左边距（`x0 <= margin_l + 3`） | 左对齐（段末半行） |
| 其余 | 居中 |

justify 兜底：新字体量宽 `W` 超出行宽 → 缩字号（下限约 9pt）；仍超 → 改左对齐。单字符额外间距 > 2pt（被大幅拉伸的短行）→ 左对齐兜底。**阈值按文档实际调，不照抄。**

### 3.4 基线估算

span 只有 bbox 没有基线：`baseline = y0 + 0.84 * fontsize`。不反推基线文字会下沉压线。

### 3.5 文本清理

- 剥 markdown 残标记：`**…**` 包裹/散落 `**`/成对 `*`（剥除即视为加粗提示）；
- CJK 字符与标点旁的多余空格删除（含全角空格）；
- 同视觉行被拆散的英文单词碎片拼回（前后 span 间距 <0.5pt、拉丁字符相接）；
- 行尾断词修复：`行尾字母+连字符` + `下行首字母` → 去连字符拼接；仅拉丁断词，名字中间的连字符（如 DeepSeek-V4-Pro）不在行尾，不受影响。

## 4. 补链接

三类来源：

1. **裸出现完整 URL**：正则 `https?://[^\s，。、）)】\]"'`<>]+`，再 `rstrip(".,;:!?`'\"")` 去尾标点；
2. **arXiv 编号**：`arXiv[:：]?\s*(\d{4}\.\d{4,5})` → `https://arxiv.org/abs/<编号>`；
3. **来源名/域名白名单**：按当前文档实际出现的来源建 `[(正则, url)]` 映射表，正则匹配后 `insert_link`。

防误挂：

- 已是完整 URL 的片段**不再套**名称映射；
- URL 正则字符类排除反引号/引号/尖括号，避免吞掉包裹符号；
- 重叠区间去重只挂第一个匹配；
- **字符下标是组内局部坐标，去重只在本组内进行**（跨组共享会误跳匹配，是大规模漏挂的根因）；
- 原 PDF 来源常只是纯文本（`get_links()` 为空）——如实告知用户是「补上真实链接」，不假装「恢复」。

## 5. 字体与颜色

- `fitz.Font` 不支持 `fontfile + fontindex` 选 TTC 字面（PingFang / 系统雅黑 ttc 不可靠），用自带 otf（`scripts/fonts/AlibabaPuHuiTi-Regular.otf` / `-Bold.otf`）或单个 ttf；
- 加粗判定（任一命中）：`**` 残标记、字号 ≥ 13、span `flags & 16`（bold）；
- 颜色加深：RGB 各通道 ×0.35；近白（`>= 0xF0F0F0`，背景/占位）不动；
- 存盘：`doc.save(dst, garbage=4, deflate=True)`。

## 6. AI 标识

原位编辑修改了内容语义，必须在末页右下角追加「内容由 AI 生成」：`from ai_label import ensure_ai_label; ensure_ai_label(dst, dst)`（幂等兜底）。纯页面操作不需追加。

## 7. 验收

1. 页数必须与原版一致（不一致即破坏版式）；
2. 按预览契约渲染关键页目检（`scripts/pdf_imaging.py render <pdf> <out_dir>`，输出 `page_<n>.png` 不补零、无 `--pages` 参数）；
3. 对照用户提出的验收点逐项核对。
