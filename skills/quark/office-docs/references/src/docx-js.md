# docx-js 文档生成手册

使用 JavaScript/TypeScript 生成 .docx 文件的完整参考。

**阅读须知：开始创建文档前请完整阅读本文件。** 关键格式规则和常见陷阱贯穿全文，跳过可能导致文件损坏或渲染异常。

## 样式规范决策优先级（生成前必读，最高准则）

设定字体、字号、行距、配色等一切样式时，**严格按以下优先级取值，高优先级覆盖低优先级**：

1. **用户指令中明确的规范** —— 用户直接指定的字体/字号/行距/颜色等，无条件照做。
2. **参考附件中体现的规范** —— 若用户提供了参考文档（.docx/.pdf/图片）：
   - 先用 `scripts/extract_text.py` 提取文本/表格，或用 `soffice + PyMuPDF(fitz)` 转图观察，
   - 识别其字体、字号、行距、主色板，作为本文档的规范来源，覆盖内置主题默认值。
3. **内置设计规范（兜底）** —— 用户与附件都未覆盖的部分，采用本文件「设计令牌与主题」提供的默认主题，保证精美一致。

> ⚠️ 内置主题是**兜底**，不是强制风格；与用户指令/附件冲突时，一律让位。

## 中文文档排版场景与规范

中文 Word 文档按用途分三大场景，各有约定俗成的字体、字号与版面规范。**选主题/字体/字号前先确定场景。**

### 党政机关公文（GB/T 9704-2012）

有国家标准，格式具有强制参考性：

| 元素 | 字体 | 字号 | 备注 |
|------|------|------|------|
| 标题 | 方正小标宋体（macOS 降级：华文中宋 STZhongsong） | 二号（22pt / sz44） | 居中，不加粗 |
| 正文 | 仿宋（macOS 降级：STFangsong） | 三号（16pt / sz32） | 首行缩进 2 字符 |
| 一级标题 | 黑体（macOS：STHeiti） | 三号（16pt / sz32） | 不加粗 |
| 二级标题 | 楷体（macOS：STKaiti） | 三号（16pt / sz32） | 不加粗 |
| 三级标题 | 仿宋 | 三号（16pt / sz32） | **加粗** |
| 页边距 | 上 3.7cm / 下 3.5cm / 左 2.8cm / 右 2.6cm | | 装订侧加宽 |
| 行距 | 固定值 28-30 磅（560-600 twips） | | |

> 公文全文统一三号字，标题不加粗（字体本身提供足够权重），不使用彩色。

### 学术论文

各高校/期刊有具体格式要求，公约数如下：

| 元素 | 字体 | 字号 |
|------|------|------|
| 论文标题 | 黑体 | 小二（18pt）或二号（22pt） |
| 章节标题 | 黑体 | 三号（16pt）或四号（14pt） |
| 正文 | 宋体 | 小四（12pt） |
| 摘要/关键词 | 楷体 或 宋体 | 小四（12pt） |
| 表格内容 | 宋体 | 五号（10.5pt） |
| 参考文献 | 宋体 | 五号（10.5pt） |
| 脚注/图注 | 宋体 | 小五（9pt） |
| 行距 | 1.5 倍（360 twips）或固定 20-22 磅 | |

### 商务 / 日常办公

无国标，约定俗成：正文宋体小四号（12pt），标题黑体按层级递减，文字纯黑，表头可加主题底色。汇报类材料正文可放大到四号（14pt）以提升阅读舒适度。

### 中文字号与 docx size 对照

| 字号 | 磅值（pt） | docx size | 典型用途 |
|------|-----------|-----------|---------|
| 二号 | 22pt | 44 | 公文标题、封面主标题 |
| 小二 | 18pt | 36 | 论文标题 |
| 三号 | 16pt | 32 | 公文正文、一级标题 |
| 四号 | 14pt | 28 | 章节标题、汇报正文 |
| 小四 | 12pt | 24 | **最常用正文字号** |
| 五号 | 10.5pt | 21 | 表格、参考文献 |
| 小五 | 9pt | 18 | 脚注、图注 |

> **原则：正文用宋体，标题用黑体，颜色纯黑。** 这是中文 Word 文档最广泛接受的搭配。微软雅黑/苹方等无衬线体适合屏幕展示（PPT/网页），打印到纸上笔画偏粗，不是 Word 正文的首选。

## 精美文档 Checklist（生成流程总纲）

按此顺序决策，避免遗漏：

1. **定场景** → 先确定文档类型（公文/学术/商务），参考「中文文档排版场景与规范」
2. **定优先级** → 依上「决策优先级」确定字体/字号/配色来源
3. **选主题** → 从「内置主题」挑一套（默认「标准」），得到 `THEME` 色板
4. **定字体** → 选 `FONT` 预设（默认「标准/宋体+黑体」），中西文分设
5. **套令牌** → 用 `FS` 字号 + `SPACING` 间距 + `MARGIN` 页边距，注册 `styles`（Title/H1/H2/H3/正文/图注）
6. **正文排版** → 标题层级清晰、正文行距 1.5、中文首行缩进 2 字
7. **表格** → 选表格风格（网格/斑马纹/三线表），表头配色、数字右对齐、跨页重复表头
8. **图片** → 等比缩放、适配页宽、居中、加图注
9. **页面** → 页边距、页眉页脚、页码；长文档加目录（TOC）
10. **校验** → 生成后转图（soffice→PyMuPDF）核对观感

## 环境与基础

docx 已安装（`npm install --install-links docx`，兼容 OSS/云存储等不支持 symlink 的文件系统）。

```javascript
const {
  Document, Packer, Paragraph, TextRun,
  Table, TableRow, TableCell,
  ImageRun, Media, Header, Footer,
  AlignmentType, PageOrientation, LevelFormat,
  ExternalHyperlink, InternalHyperlink, TableOfContents,
  HeadingLevel, BorderStyle, WidthType,
  TabStopType, TabStopPosition, UnderlineType,
  ShadingType, VerticalAlign, SymbolRun,
  PageNumber, FootnoteReferenceRun, PageBreak,
} = require("docx");
// ⚠️ docx v9 起已无 Footnote 类，脚注内容改用 Document 的 footnotes 选项声明

const doc = new Document({
  sections: [{ children: [ /* 内容 */ ] }],
});

// Packer.toBuffer() 在内存中生成完整 Buffer，直接写入（兼容 OSS/云存储）
const fs = require("fs");
const outputPath = `${process.env.SKILL_OUT || "."}/output.docx`;
Packer.toBuffer(doc).then((buffer) => {
  fs.writeFileSync(outputPath, buffer);
});
```

## 文本与格式

> **⚠️ 严禁 `\n` 换行** — 必须用独立的 `Paragraph` 元素。

> **⚠️ 严禁用 emoji / `SymbolRun` 做装饰：** `SymbolRun` 仅用于正文中真正需要的符号（© ™ ° ± 等）。**严禁在标题/段落开头插入 emoji（📌✅🔴🟢👉 等）或 `SymbolRun` 作为"小图标/项目符"装饰**——强调用加粗 + 主题色，列表一律用正规 `LevelFormat.BULLET`。

## 长文本安全编写（必读）

生成的 JS 脚本中包含大段中文内容时，极易出现 `SyntaxError`。**必须遵守以下规则：**

```javascript
// ⚠️ 规则 1：所有 TextRun 文本必须用反引号 ` `，严禁普通引号
// ❌ new TextRun("很长的中文文本...")
// ✅ new TextRun(`很长的中文文本...`)

// ⚠️ 规则 2：严禁混入中文引号 "" ''，全部使用英文引号或直角引号「」
// ❌ new TextRun(`系统实现了"智能分析"功能`)  // 中文引号破坏字符串边界
// ✅ new TextRun(`系统实现了"智能分析"功能`)

// ⚠️ 规则 3：超过 80 字符的文本，拆分为多个短 TextRun 或使用变量
const description = [
  `智慧运营平台V3.0项目三期是在系统一二期基础功能建设的基础上，`,
  `向"智能决策与业财一体化"阶段的关键跃升。`,
  `三期核心目标是从"执行"上升到"决策"。`,
].join("");
new TextRun(description)

// ⚠️ 规则 4：文本中包含反引号时用转义 \`
new TextRun(`使用 \`config\` 命令配置系统`)
```

**速查清单（生成 JS 前逐条核对）：**

1. 所有 TextRun 文本参数使用反引号 `` ` `` 而非双引号 `"`
2. 文本内无中文引号 `"` `"` `'` `'`（替换为英文引号或直角引号「」）
3. 单个字符串不超过 120 字符（超过则拆分为变量 + `join("")`）
4. 字符串内无 `\n`（用独立 Paragraph 代替）
5. 脚本保存为 UTF-8 编码

## 样式体系

覆盖内置样式用精确 ID（`"Heading1"`、`"Heading2"`、`"Heading3"`）。`HeadingLevel.HEADING_1` 对应 `"Heading1"` 样式；`outlineLevel` 必须设置（H1=0, H2=1...），否则 TOC 不工作。

**中文字体规范（P0，必设）：**

Arial 不含中文字形，中文会回退到系统默认字体，导致中西文割裂、跨机器渲染不一致。**中文文档必须用 `font` 对象分设中西文字体：**

```javascript
run: { font: { ascii: "Times New Roman", eastAsia: "宋体" } }
```

**三套字体预设（FONT）——默认「标准」（宋体/黑体，中文排版正统搭配）：**

```javascript
// ✅ 默认：标准（正文宋体、标题黑体 —— 中文 Word 最广泛接受的搭配）
const FONT = {
  heading: { ascii: "Times New Roman", eastAsia: "黑体" },
  body:    { ascii: "Times New Roman", eastAsia: "宋体" },
};

// 备选：屏幕（PPT/网页/汇报演示，无衬线体更清晰）
const FONT_SCREEN = {
  heading: { ascii: "Arial", eastAsia: "微软雅黑" },   // macOS 降级为苹方 SC
  body:    { ascii: "Arial", eastAsia: "微软雅黑" },
};

// 备选：公文（GB/T 9704 风格，标题仿宋体、正文仿宋）
const FONT_OFFICIAL = {
  heading: { ascii: "Times New Roman", eastAsia: "方正小标宋体" }, // macOS 降级：STZhongsong
  body:    { ascii: "Times New Roman", eastAsia: "仿宋" },         // macOS 降级：STFangsong
};
```

> **中文字体 macOS 兼容性**：宋体、黑体、仿宋、楷体在 Windows 上为标准字体名；macOS 上 Word 通常能识别，但若渲染异常，可替换为 STSong / STHeiti / STFangsong / STKaiti。微软雅黑为 Windows 专有字体，macOS 不存在。

**⚠️ paragraphStyles 内置 ID 陷阱：**

使用 `"Title"`、`"Heading1"`、`"Heading2"` 等内置 ID 注册 paragraphStyles 时，docx-js 会在 styles.xml 中生成重复条目（built-in 在前），**Word 优先使用 built-in 样式**（Heading1 默认蓝 2E74B5），导致自定义颜色/字体不生效。

**解决方案：必须在 TextRun 内联属性覆盖 `font`/`bold`/`color`/`size`**，不能仅依赖 paragraphStyles 定义。或使用自定义 ID（如 `"MyHeading1"`）避免与内置冲突。

**样式要点：**

- **用自定义样式代替内联格式** — 保证全文一致性，避免逐处手写字号/颜色
- **必须设置全局默认字体**（含 `eastAsia`）：`styles.default.document.run.font`
- **用字号建立视觉层次：标题 > 小标题 > 正文**（见下 `FS`）
- **用 `spacing` 的 `before`/`after` + `line` 设置间距与行距**（见下 `SPACING`）
- 配色取自选定 `THEME`，极度克制：文字和标题一律纯黑，主题色仅用于表头底色

## 设计令牌与主题（P0 核心）

**先按「决策优先级」确定来源**：用户指令/附件优先；未覆盖处用下列内置令牌兜底。集中定义三类令牌，全文引用，避免魔法值。

### 字号令牌 FS（docx 中 size 为半磅值，pt × 2；取值对齐国标字号）

```javascript
const FS = {
  coverTitle: 44, // 二号 22pt 封面主标题
  h1: 32,         // 三号 16pt 一级标题
  h2: 28,         // 四号 14pt 二级标题
  h3: 24,         // 小四 12pt 三级标题（与正文同字号，靠 bold 区分）
  body: 24,       // 小四 12pt 正文
  table: 21,      // 五号 10.5pt 表格文字
  caption: 18,    // 小五  9pt 图注/表注
  footnote: 18,   // 小五  9pt 脚注/页脚
};
```

> **H3 与正文同字号**：中文排版惯例中，三级标题靠加粗（`bold: true`）与正文区分，不靠字号差异。
> **汇报场景放大正文**：如需更大正文，可覆盖 `FS.body = 28`（四号 14pt）、`FS.h1 = 36`（小二 18pt），其余按比例调整。

### 间距令牌 SPACING（twips，1440 = 1 英寸；行距 240 = 单倍）

```javascript
const SPACING = {
  lineBody: 360,        // 正文行距 1.5 倍（紧凑可用 312≈1.3）
  paraAfter: 120,       // 正文段后 6pt
  h1: { before: 360, after: 200 }, // 段前 18pt / 段后 10pt
  h2: { before: 280, after: 160 }, // 段前 14pt / 段后 8pt
  h3: { before: 200, after: 120 }, // 段前 10pt / 段后 6pt
  firstLineIndent: 480, // 中文正文首行缩进 2 字（12pt≈240/字）
};
```

> **标题间距原则**：段前 > 段后，让标题贴近其下方内容、与上方内容保持距离。

### 页边距预设 MARGIN（twips，1cm ≈ 567 twips）

```javascript
const MARGIN = {
  standard: { top: 1440, right: 1440, bottom: 1440, left: 1440 },          // 四边 2.54cm（通用）
  formal:   { top: 2098, right: 1474, bottom: 1984, left: 1588 },          // 公文：上3.7/右2.6/下3.5/左2.8cm
  academic: { top: 1440, right: 1440, bottom: 1440, left: 1800 },          // 论文：左侧加宽装订
};
```

### 配色令牌 THEME（克制用色，贴合中文文档惯例）

GB/T 9704-2012 明确规定"如无特殊说明，公文中文字的颜色均为黑色"。正式中文文档遵循"克制 = 权威"原则，颜色越少越正式。本 skill 内置 3 套主题，**文字与标题一律纯黑**，主题色仅用于表头底色等极少量装饰元素。

```javascript
// 通用中性色（各主题共用）
const NEUTRAL = {
  text: "000000", textSecondary: "4D4D4D", textMuted: "808080",
};

// 默认：标准（纯黑白，最正式的中文文档样式）
const THEMES = {
  standard: {
    primary: "000000", tableHeaderBg: "000000", tableHeaderText: "FFFFFF",
    zebra: null, border: "000000", tableStyle: "threeline",
  },
  business: {
    primary: "000000", tableHeaderBg: "1F3A5F", tableHeaderText: "FFFFFF",
    zebra: "F5F5F5", border: "D0D7DE", tableStyle: "grid",
  },
  official: {
    primary: "000000", tableHeaderBg: "000000", tableHeaderText: "FFFFFF",
    zebra: null, border: "000000", tableStyle: "threeline",
    redLine: "CC3333",  // 仅用于红头分隔线/发文机关标志
  },
};
```

**主题选择指南：**

| 主题 | 场景 | 表头底/字 | 斑马纹 | 边框 | 表格风格 |
|------|------|-----------|--------|------|----------|
| 标准（默认） | 公文/学术/正式汇报/合同/通知 | `000000`/白 | 无 | `000000` | 三线表 |
| 商务蓝 | 内部汇报/业务分析/方案/报告 | `1F3A5F`/白 | `F5F5F5` | `D0D7DE` | 网格 |
| 公文红头 | 红头文件/公告/通知 | `000000`/白 | 无 | `000000` | 三线表 |

> **用色铁律**：所有正文和标题文字颜色为纯黑 `NEUTRAL.text`，**严禁**将主题色用于正文、标题或行内强调。正文强调一律加粗，不用彩色。
> **对比度**：深色表头上的文字一律用白色 `tableHeaderText`。
> **选色建议**：公文/学术/对外正式文档 → 标准；内部业务汇报/分析报告 → 商务蓝；需要模拟红头文件 → 公文红头。中文正式文档中，文字颜色永远是纯黑，不因主题而改变。

### 注册样式（组合 FONT + FS + SPACING + THEME）

```javascript
const THEME = THEMES.standard;  // 或 THEMES.business / THEMES.official

const doc = new Document({
  styles: {
    default: {
      document: {
        run: { font: FONT.body, size: FS.body, color: NEUTRAL.text },
        paragraph: { alignment: AlignmentType.LEFT },  // 全局兜底对齐
      },
    },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal",
        run: { size: FS.coverTitle, bold: true, font: FONT.heading, color: NEUTRAL.text },
        paragraph: { spacing: { before: 240, after: 120 }, alignment: AlignmentType.CENTER } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: FS.h1, bold: true, font: FONT.heading, color: NEUTRAL.text },
        paragraph: { spacing: SPACING.h1, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: FS.h2, bold: true, font: FONT.heading, color: NEUTRAL.text },
        paragraph: { spacing: SPACING.h2, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: FS.h3, bold: true, font: FONT.heading, color: NEUTRAL.text },
        paragraph: { spacing: SPACING.h3, outlineLevel: 2 } },
      // H3 与正文同字号（FS.h3 = FS.body = 24），靠 bold 区分 —— 中文排版惯例
      { id: "Body", name: "Body", basedOn: "Normal",
        run: { size: FS.body, font: FONT.body, color: NEUTRAL.text },
        paragraph: { spacing: { after: SPACING.paraAfter, line: SPACING.lineBody },
          indent: { firstLine: SPACING.firstLineIndent } } },
      { id: "Caption", name: "Caption", basedOn: "Normal",
        run: { size: FS.caption, font: FONT.body, color: NEUTRAL.textMuted },
        paragraph: { spacing: { before: 60, after: 120 }, alignment: AlignmentType.CENTER } },
    ],
    characterStyles: [
      { id: "Emphasis", name: "Emphasis", run: { color: NEUTRAL.text, bold: true } },
    ],
  },
  sections: [{
    properties: { page: { margin: MARGIN.standard } },
    children: [ /* ... */ ],
  }],
});
```

> ⚠️ 由于 paragraphStyles 内置 ID 陷阱（见上方），**使用 HeadingLevel 时必须在 TextRun 内联覆盖 font/color/size**，不能仅依赖样式定义。

## 列表（必须使用正规列表，严禁 Unicode 符号）

```javascript
numbering: {
  config: [
    {
      reference: "bullet-list",
      levels: [{
        level: 0, format: LevelFormat.BULLET, text: "\u2022",
        alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 720, hanging: 360 } } },
      }],
    },
    {
      reference: "numbered-list",
      levels: [{
        level: 0, format: LevelFormat.DECIMAL, text: "%1.",
        alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 720, hanging: 360 } } },
      }],
    },
  ],
}
// 使用时：new Paragraph({ numbering: { reference: "bullet-list", level: 0 }, children: [...] })
```

**关键规则：**

- `LevelFormat.BULLET` 是常量，不是字符串 `"bullet"`，且需要 `text: "\u2022"`
- **严禁 Unicode 符号模拟列表**：`new TextRun("• Item")` 或 `SymbolRun` 做项目符都是错误的
- **编号 reference 规则**：相同 reference 连续编号，不同 reference 重新编号

## 表格

同时设置 `columnWidths` 数组和每个单元格的 `width`。DXA 单位：1440 = 1 英寸，Letter 可用宽度 = 9360 DXA（1 英寸页边距）。边框设置在 `TableCell` 上（不是 `Table` 上），表格级 `margins` 统一单元格内边距。

**⚠️ 列宽计算（必须严格遵守，否则表格文字会被压缩成竖排无法阅读）：**

```javascript
const PAGE_WIDTH_DXA = 9360; // Letter 纸张，1 英寸页边距
const columnCount = 5;
const colWidth = Math.floor(PAGE_WIDTH_DXA / columnCount);
const columnWidths = Array(columnCount).fill(colWidth);
// 每个 TableCell 的 width 也必须设为 colWidth
```

**预计算列宽速查表（Letter 纸张，1 英寸页边距 = 9360 DXA）：**

| 列数 | 每列 DXA | 约英寸 |
| ---- | -------- | ------ |
| 2    | 4680     | 3.25   |
| 3    | 3120     | 2.17   |
| 4    | 2340     | 1.63   |
| 5    | 1872     | 1.3    |
| 6    | 1560     | 1.08   |

**⚠️ 超过 5 列时必须切换横向纸张（`PageOrientation.LANDSCAPE`），否则文字必然压缩变形：**

```javascript
properties: {
  page: {
    size: { orientation: PageOrientation.LANDSCAPE },
    margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 },
  },
},
// 横向可用宽度 = 12240 DXA，重新计算列宽
const LANDSCAPE_WIDTH_DXA = 12240;
const colWidth = Math.floor(LANDSCAPE_WIDTH_DXA / columnCount);
```

**横向纸张预计算列宽（12240 DXA）：**

| 列数 | 每列 DXA | 约英寸 |
| ---- | -------- | ------ |
| 5    | 2448     | 1.7    |
| 6    | 2040     | 1.42   |
| 7    | 1748     | 1.21   |
| 8    | 1530     | 1.06   |

### 表格美观

**① 表头样式**：加粗 + 主题底色 + 白字 + 居中 + 垂直居中 + 跨页重复。

```javascript
new TableRow({
  tableHeader: true,
  children: [ new TableCell({
    shading: { fill: THEME.tableHeaderBg, type: ShadingType.CLEAR }, // ⚠️ 必须用 CLEAR，SOLID 导致黑色背景
    verticalAlign: VerticalAlign.CENTER,
    children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: `指标`, bold: true, color: THEME.tableHeaderText,
        font: FONT.heading, size: FS.table })] })],
  }) ],
});
```

**② 斑马纹**：奇偶行交替浅底。

```javascript
const zebra = (i) => (i % 2 === 1 ? { fill: THEME.zebra, type: ShadingType.CLEAR } : undefined);
```

**③ 列级对齐（必须整列统一，杜绝"一列左一列右"错乱）**：docx 对齐只在 Paragraph 级、无列对齐概念，**对齐必须按"列"统一定义，不得按单格内容逐个判断**。

- 文本/名称/描述列 → `LEFT`；纯数值/金额/百分比 → `RIGHT`；状态/分类/日期 → `CENTER` 或 `LEFT`
- 同一列的**表头 + 所有数据格 + 空值/占位符一律用同一对齐**
- **每个单元格都必须显式设 `alignment` 与 `verticalAlign`**，禁止依赖默认
- 数值形态但非数量（年份/编号/电话/ID）按文本处理，不右对齐

```javascript
const colAlign = [AlignmentType.LEFT, AlignmentType.RIGHT, AlignmentType.CENTER];
const mkCell = (text, c, opts = {}) => new TableCell({
  borders: cellBorders,
  width: { size: colWidth, type: WidthType.DXA },
  verticalAlign: VerticalAlign.CENTER,
  shading: opts.shading,
  children: [new Paragraph({
    alignment: colAlign[c],
    children: [new TextRun({ text: String(text), ...opts.run })],
  })],
});
```

**④ 三线表**（学术/正式风）：只保留顶线、表头下线、底线，去掉竖线与内部横线。

```javascript
const line = { style: BorderStyle.SINGLE, size: 4, color: THEME.text };
const none = { style: BorderStyle.NONE };
// 表格上下边框用 line；表头行 bottom 用 line；单元格 left/right/top 用 none
```

**表格美观要点：**
- 表头：加粗 + 主题底 + 白字 + `verticalAlign: CENTER` + `tableHeader: true`
- **对齐按列统一**：先定 `colAlign[c]`，同列表头/数据/空值均用同一对齐
- **`verticalAlign: CENTER` 加到所有单元格**，避免多行格垂直错位
- 风格三选一：**网格**（默认）｜**斑马纹**（弱化竖线）｜**三线表**（正式）
- 单元格 `margins` 统一（如上/下 80、左/右 120），文字不贴边

## 链接、引用与参考文献

### 链接与导航

```javascript
// 目录（依赖标题样式，标题必须仅用 HeadingLevel，不要叠加自定义样式）
new TableOfContents("Table of Contents", { hyperlink: true, headingStyleRange: "1-3" }),

// 外部链接
new ExternalHyperlink({
  children: [new TextRun({ text: `Google`, style: `Hyperlink` })],
  link: `https://www.google.com`
}),

// 内部链接与书签
new InternalHyperlink({ children: [new TextRun({ text: `跳转到章节`, style: `Hyperlink` })], anchor: `section1` }),
new Paragraph({ children: [new TextRun(`章节内容`)], bookmark: { id: `section1`, name: `section1` } }),
```

### 引用处理（P0 — 带引用的 Markdown 转 Word 的头号翻车点）

**典型输入**：`……任务成功率从约12%跃升至约66%[stanford.edu](https://hai.stanford.edu/…)。`

把这种「来源标注」当普通行内链接渲染，Word 里会变成 `……跃升至约66%stanford.edu。`——来源文字与正文同字号、无分隔符、夹在数字和句号之间。**这是必须避免的默认失败模式。**

**✅ 正确：上标编号 + 文末参考文献（默认策略）**

```javascript
// 全局引用注册表：同一 URL 全篇复用同一编号
const CITES = new Map();
function citeEntry(url, label) {
  if (!CITES.has(url)) CITES.set(url, { n: CITES.size + 1, label: label, url: url });
  return CITES.get(url);
}

// 引用标记：上标 + 可点击；相邻引用合并为 [1,3]
function citeRuns(entries) {
  const sup = (txt) => new TextRun({ text: txt, superScript: true, size: FS.body, color: NEUTRAL.text, font: FONT.body });
  const runs = [sup(`[`)];
  entries.forEach((e, i) => {
    if (i > 0) runs.push(sup(`,`));
    runs.push(new ExternalHyperlink({ link: e.url, children: [sup(String(e.n))] }));
  });
  runs.push(sup(`]`));
  return runs;
}

// 文末《参考文献》：用字面文本编号，保证与上标编号严格一致
const displayUrl = (u) => String(u).replace(/^https?:\/\//i, ``).replace(/^www\./i, ``);
Array.from(CITES.values()).sort((a, b) => a.n - b.n).forEach((e) => {
  children.push(new Paragraph({
    alignment: AlignmentType.LEFT,
    spacing: { after: 60, line: 300 },
    children: [
      new TextRun({ text: `[` + e.n + `]`, bold: true, size: FS.table, color: NEUTRAL.text, font: FONT.body }),
      new TextRun({ text: ` ` + e.label + ` — `, size: FS.table, font: FONT.body }),
      new ExternalHyperlink({ link: e.url, children: [new TextRun({ text: displayUrl(e.url), style: `Hyperlink`, size: FS.table, font: FONT.body })] }),
    ],
  }));
});
```

**三档策略（按文档类型选择）**

| 策略 | 适用场景 | 正文形态 | 实现 |
| ---- | -------- | -------- | ---- |
| **编号上标（默认）** | 研究报告、学术、政府公文 | `…约66%^[1]。` + 文末《参考文献》 | `superScript: true` + 文末编号列表 |
| **脚注** | 需逐页查证来源的正式文档 | `…约66%^1` + 页底脚注 | `FootnoteReferenceRun` + `footnotes` |
| **括注降级** | 内部速读稿、要求保留域名可见 | `…约66%（stanford.edu）` | 小一号 + 灰色 + 不加下划线 |

**⚠️ 三条硬性规则：**

1. **引用与正文必须可区分** —— 上标编号、脚注或括注降级三者任选其一；严禁来源文字与正文同字号直接相邻
2. **不得凭空补 URL** —— 材料给了链接才用；材料只有文献文字时，按无 URL 引用渲染
3. **不要为「像引用」的文本做推断** —— 只处理显式标记（`[^id]` 或 `[域名](URL)`）；拿不准就原样保留

**无 URL 引用的写法（材料只有文献文字时用这个）：**

```markdown
正文……写入党代会报告[^1]。另有学者作了论述[^2]。

[^1]: 黄恩华、刘荣健：坚持以习近平文化思想为引领[J]，军事文化研究，2024年第3期。
[^2]: 周遥、乔一新：部队学习贯彻习近平文化思想"六主"要诀[J]，政工学刊，2024年第11期。
```

- 脚注只输出文献文字，不追加 `—` 或链接
- 同一 `[^id]` 在多处引用时复用同一编号
- 文献类型标识用 ASCII 半角 `[J]`/`[EB/OL]`/`[N]`，符合 GB/T 7714，**不要改成全角【J】**

**实现建议（非强制）：**

- 引用注册表用「URL（若有）否则文献文字」作主键，这样无 URL 引用也能拿到编号
- 标记置于句末标点之前；同一来源全篇同号；相邻引用合并为 `[1,3]`
- `superScript: true` 时不要再手动缩小字号
- 图片语法 `![alt](url)` 必须先于链接语法判定
- 表格单元格内的引用走同一条渲染路径
- 参考文献段落左对齐，URL 紧跟标题流式输出

**本手册明确不覆盖的引用形态**（遇到原样保留，不要加启发式去猜）：
带页码的「同上/Ibid.」、作者-年制、`①②③` 圈号编号、URL 真实性校验。

### 脚注 API（docx v9 写法）

```javascript
// ⚠️ v9 起没有 Footnote 类；脚注内容用 Document 的 footnotes 选项声明，键为字符串编号
const doc = new Document({
  footnotes: {
    1: { children: [new Paragraph({ children: [new TextRun({ text: `来源：Stanford HAI`, size: FS.footnote })] })] },
  },
  sections: [{ children: children }],
});
// 正文插入标记：new FootnoteReferenceRun(1)
```

### 推荐：直接用现成转换器，不要现写 md 解析器

`scripts/md2docx.js` 已实现上述全部规则（分词器、引用识别、编号去重、参考文献打通、表格/列表/代码块/引用块/图片）：

```bash
node scripts/md2docx.js input.md "$SKILL_OUT/<name>.docx" --cite-style=number --theme=business
```

只有当用户对版式有本手册未覆盖的特殊要求时，才另写脚本；此时上述硬性规则依旧适用。

## 图片（排版好看的关键）

**核心原则：等比缩放 + 适配页宽 + 居中 + 图注。** `transformation` 的 `width/height` 单位为像素（px）。

```javascript
// ⚠️ 必须指定 type（png/jpg/jpeg/gif/bmp/svg）；width/height 必须按原图宽高比
new Paragraph({
  alignment: AlignmentType.CENTER,
  spacing: { before: 120, after: 60 },
  children: [
    new ImageRun({
      type: "png",
      data: fs.readFileSync("image.png"),
      transformation: { width: 480, height: 300 }, // 等比，勿拉伸
      altText: { title: "标题", description: "描述", name: "Name" }, // 三个字段都必需
    }),
  ],
});
```

**等比缩放 + 页宽适配（推荐用 image-size 读原图尺寸）：**

```javascript
const sizeOf = require("image-size");  // npm i image-size（无则手填原图宽高）
const MAX_W = 560;  // A4 纵向 1 英寸边距可用宽约 560px
function fitImage(path) {
  const { width, height } = sizeOf(path);
  const w = Math.min(width, MAX_W);
  const h = Math.round((height / width) * w);  // 按比例算高
  return { width: w, height: h };
}
```

**图注 caption**：使用注册的 Caption 样式，居中、灰色小字、编号。

```javascript
new Paragraph({ style: "Caption", children: [new TextRun(`图 1：季度营收趋势`)] });
```

**多图并排**：用 1 行多列、无边框表格承载，每个单元格放一张图 + 图注，列宽均分。

**图片要点：**
- **必须等比**：`height = 原高 / 原宽 × 目标宽`，严禁凭空写死导致变形
- **不溢出页宽**：目标宽 ≤ 正文可用宽度（A4 纵向约 560px）
- 图片段落 `alignment: CENTER` + 上下 `spacing`，图注紧随其后用 `Caption` 样式

## 分页

```javascript
// ⚠️ PageBreak 必须在 Paragraph 内部，独立使用会生成无效 XML
new Paragraph({ children: [new PageBreak()] });
// 或段前分页：new Paragraph({ pageBreakBefore: true, children: [...] });
```

## 页眉/页脚

标准结构：`headers.default = new Header({ children: [...] })`，`footers.default = new Footer({ children: [...] })`。

```javascript
// 页码：第 X 页，共 Y 页
new Footer({
  children: [new Paragraph({
    alignment: AlignmentType.CENTER,
    children: [
      new TextRun(`第 `),
      new TextRun({ children: [PageNumber.CURRENT] }),
      new TextRun(` 页，共 `),
      new TextRun({ children: [PageNumber.TOTAL_PAGES] }),
      new TextRun(` 页`),
    ],
  })],
})
```

## 常量速查

- **下划线**：`SINGLE`, `DOUBLE`, `WAVY`, `DASH`
- **边框**：`SINGLE`, `DOUBLE`, `DASHED`, `DOTTED`
- **编号**：`DECIMAL` (1,2,3), `UPPER_ROMAN` (I,II,III), `LOWER_LETTER` (a,b,c)
- **制表符**：`LEFT`, `CENTER`, `RIGHT`, `DECIMAL`
- **符号**：`"2022"` (•), `"00A9"` (©), `"00AE"` (®), `"2122"` (™), `"00B0"` (°), `"F070"` (✓), `"F0FC"` (✗)

## 关键陷阱与规避

**字符串与文本（最常见崩溃原因）：**

- **所有 TextRun 文本必须用反引号** `` ` `` — 普通引号遇长文本/中文标点极易 `SyntaxError`
- **严禁混入中文引号** `"` `"` `'` `'` — JS 引擎无法识别
- **单个字符串不超 120 字符** — 超长用变量 + `join("")` 拆分
- **严禁 `\n` 换行** — 必须用独立 Paragraph
- **Paragraph children 必须用 TextRun** — 不要直接用 text 属性

**表格（第二常见渲染问题）：**

- **列宽必须用公式动态计算** — `Math.floor(PAGE_WIDTH_DXA / 列数)`
- **columnWidths 和每个 TableCell.width 必须同时设置且一致**
- **超过 5 列必须切换横向纸张** — `PageOrientation.LANDSCAPE`（可用宽度 12240 DXA）
- **表格着色必须用 ShadingType.CLEAR** — SOLID 导致黑色背景
- **长表格表头用 `tableHeader: true`** — 跨页自动重复
- **对齐是列级、必须整列统一** — 先定 `colAlign[c]`，严禁按单格内容逐个判断
- **每个单元格都要显式设 `alignment` 与 `verticalAlign`**
- **数字列右对齐** — 文本左对齐、表头居中

**段落对齐（跨阅读器渲染差异的头号来源）：**

- **每个段落都必须显式声明 `alignment`** — 不写 `w:jc` 时对齐值落到阅读器内置 Normal 样式：**中文版 Word 内置正文是「两端对齐」**，含长 URL 的行会被拉散；**LibreOffice 默认左对齐**，`soffice` 转 PDF 校验看不出此问题
- **同时给文档默认值兜底** — `styles.default.document.paragraph = { alignment: AlignmentType.LEFT }`
- **含长 URL / 参考文献 / 列表项一律 `LEFT`** — 两端对齐会把 URL 前的短行拉满整行
- 中文正文用 `AlignmentType.BOTH`（两端对齐是中文排版惯例）
- **对齐规则要简单**：每类块固定一个对齐值，不要动态切换

**结构与组件：**

- **PageBreak 必须在 Paragraph 内** — 独立使用生成无效 XML
- **DXA 单位**：1440 = 1 英寸 | 每个单元格至少含 1 个 Paragraph | TOC 仅识别 HeadingLevel
- **必须设置全局默认字体** — `styles.default.document.run.font`（含 `eastAsia`）
- **图片必须等比缩放** — 按原图宽高比算尺寸并适配页宽
- **样式优先级** — 用户指令 > 参考附件 > 内置主题（兜底）
- **专业外观优先用自定义样式** — 而非内联格式
- **严禁 Unicode 符号模拟列表** — 必须用 `LevelFormat.BULLET` 常量
- **严禁标题/段首加 emoji 与装饰符号** — 强调用加粗+主题色，列表用正规列表
- **ImageRun 必须指定 type** — "png", "jpg", "jpeg", "gif", "bmp", "svg"
- **LevelFormat.BULLET 是常量** — 不是字符串 "bullet"，且需要 `text: "•"`
- **编号 reference 规则** — 相同 reference 连续编号，不同 reference 重新编号
- **TOC 标题不要叠加自定义样式** — 仅用 HeadingLevel
- **表格边框设在 Cell 上** — 不是 Table 上
- **表格 margins 设在 Table 级** — 统一单元格内边距
