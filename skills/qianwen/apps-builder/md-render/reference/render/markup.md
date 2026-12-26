# 标记语法参考 —— 语义契约（唯一真相来源）

本文件是三方共享词汇的唯一真相来源：作者写的 **Markdown**、`md-render/scripts/build.py` 输出的
**HTML class**，以及每套主题定义的 **CSS 选择器**。**新增一种块，必须在三处都改**
（解析器 `md-render/scripts/build.py`、每套主题 CSS + `md-render/styles/_core.css`、本文件），否则样式会
悄无声息地失效。

渲染分层：`md-render/scripts/build.py` 每次渲染的级联固定为 `md-render/styles/_core.css`（领域组件的结构样式，
变量驱动）→ 所选主题（`:root` 变量 + 主题专属覆盖）→ `md-render/styles/_polish.css`（跨主题
通用打磨：数字等宽、外链上标化、打印分页等，自动加载）→ 可选 `--extra-css`。
因此领域组件在任意主题下都有样式，主题只需定义变量与少量覆盖。主题扁平存放在
`md-render/styles/*.css`（文件名即主题名），选型见 `md-render/reference/render/themes/_index.md` 的路由表。预览图不随包分发。

---

## 前置元信息（frontmatter）

文件开头的 `--- ... ---` 块。可识别的键：

| 键           | 含义 |
|--------------|------|
| `title`      | 文档标题（页眉主标题） |
| `subtitle`   | 可选副标题 |
| `author`     | 可选作者 |
| `date`       | 可选日期 |
| `abstract`   | 可选摘要；多段用 `|` 块标量（空行分段） |
| `style`／`theme` | 省略 `--style` 时使用的默认主题名（两者皆可，`style` 优先） |
| `scenario`   | 垂直场景键（`finance`/`legal`/`academic`/`science`…），供主题路由参考（渲染步骤读） |
| `report_type`| 报告类型（写作侧使用，渲染不消费） |
| `numbering`  | `true`（默认）或 `false` 关闭章节编号 |
| `lang`       | html lang 属性，默认 `zh-CN` |

```
---
title: 我的报告
subtitle: 副标题
date: 2026-07-01
scenario: finance
theme: finance-mckinsey
abstract: |
  摘要第一段。

  摘要第二段。
---
```

---

## 标准 Markdown

标题 `#`–`######`、段落、`**粗体**`、`*斜体*` / `_斜体_`、`` `代码` ``、`[链接](url)`、
`![alt](src)`、`-`/`*`/`+` 无序列表、`1.` 有序列表（**支持缩进嵌套**，有序/无序可混嵌，
子项比父项多缩进两个空格即可）、`> 引用`、围栏代码 ```` ``` ````、
`---` 分隔线，以及竖线表格。引擎在 `numbering: true` 时自动编号正文标题；普通转换默认
`numbering: false`，保留原文手写编号，原 frontmatter 显式设置则尊重。

> **已有文稿转换约定**：只迁移原文已有的主标题、副标题、日期和纯段落摘要，不补写缺失字段；
> 保留手写章节编号，不为启用自动编号而删除它们。详见 `md-render/reference/writing/convert-spec.md`。

## 外链渲染

正文与表格里的 markdown 链接 `[文本](url)`，引擎把这类**外链**统一渲染为
`<a class="ref" href="url" rel="noopener" target="_blank">[文本]</a>`——打 `ref` 类、
显示文本加中括号、新标签打开。配色由主题变量 `--ref-color` 控制
（`md-render/styles/_core.css` 给默认值，主题可覆盖）。

> 与交叉引用 `[#label]`（→ `<a class="xref">`，内部锚点跳转）是两套不同 class：
> `.ref` = 外部链接，`.xref` = 文档内部编号块跳转。两者不可混用。

---

## 语义块 —— 用 `:::` 围栏

通用形式。可选的 `{#label}` 让它可被 `[#label]` 交叉引用。块内可写完整 Markdown（可嵌套）。

```
::: <类型> <可选标题/修饰词> {#label}
内容
:::
```

### 定理族（自动编号，共用计数器）

`theorem`、`lemma`、`proposition`、`corollary`、`definition`、`example`、`remark`、
`claim`、`conjecture` → `<div class="theorem-block <类型>">` + `<p class="thm-title">` 抬头
（如"定理 1."）。类型词保持英文（class 契约），抬头中文显示。`proof` → `<div class="proof">`，
斜体"证明."引导 + `□` 收尾，不编号。

### 图（静态图片，自动编号）

`figure` → `<figure class="figure">`。块内图片成为图，剩余文字成为 `<figcaption>`，前缀"图 N."。

### 图表（ECharts，自动编号，与图共用「图 N」计数器）

`chart` → `<figure class="chart-figure">`，含一个 `<div class="chart">` 画布 + 一个
`<script type="application/json" data-chart="...">` 内联 option，标题渲染为
`<p class="chart-title">`（前缀"图 N."）。

```
::: chart 各品牌市占率（2026Q1） {#chart-share}
​```json
{ "tooltip": {"trigger":"item"},
  "series": [{"type":"pie","radius":["40%","68%"],
    "data":[{"name":"比亚迪","value":30.2},{"name":"其他","value":151.8}]}] }
​```
:::
```

规则（三条硬约束）：
1. **只写 option 数据**，不写 `init`/`setOption`/`resize`——引擎负责初始化与自适应。
2. **option 里不写 `title` 组件**——标题由围栏头提供，引擎会剥离 `option.title`（避免重复）。
3. **不硬编码颜色**（不写 `color` / `itemStyle.color`）——配色由引擎在浏览器端从主题变量
   `--chart-1..8`、`--color-text/muted/rule` 注入，从而换主题时图表配色随之改变。

含图表的报告打开时需联网（从 CDN 载入 ECharts），与含公式时载入 MathJax 同理。

### KPI 卡片 / 网格

`kpi-grid` → `<div class="kpi-grid">`（自适应网格包裹）。`kpi-card` → 单张卡片；卡片内容
为**一行管道字段**：`标签 | 数值 | 变化 | 趋势`，趋势取 `up`/`down`/`flat`（省略时按变化的
正负号自动推断）。输出 `<div class="kpi-card kpi-trend-<t>">`，内含 `.kpi-value`/`.kpi-label`/
`.kpi-delta`（`.kpi-up|.kpi-down|.kpi-flat` 决定涨跌配色）。

```
::: kpi-grid
::: kpi-card
季度营收 | 3,812 亿元 | +18.3% | up
:::
::: kpi-card
毛利率 | 24.6% | -1.2pp | down
:::
:::
```

### 风险条款卡（彩色左边框替代 emoji）

`clause-card` 首个修饰词取 `risk-high` / `risk-medium` / `risk-low`，其后为标题。→
`<div class="clause-card risk-high">` + `<p class="clause-head">`（仅标题）。
风险等级由卡片**左边框色**表达（红/琥珀/绿），不输出文字徽章。**禁止 emoji（🔴🟡🟢）**。

```
::: clause-card risk-high 供应链集中风险 {#risk-supply}
动力电池采购集中于单一供应商，占比 72%[12](url)，供应中断将直接影响交付。
:::
```

### 内容盒（固定抬头）

`box-keyfindings` / `box-methodology` / `box-recommendations` / `box-limitations` →
`<div class="content-box <kind>">` + `<p class="box-title">`，默认抬头分别为
**核心发现 / 研究方法 / 行动建议 / 局限与边界**（写围栏标题可覆盖）。

### 方案对比卡

`method-grid` → `<div class="method-grid">` 包裹若干 `method-card 方案名`（→
`<div class="method-card">` + `<p class="method-title">`）。卡内用 `pros` / `cons` 列优劣势
（→ `<div class="method-pros|method-cons">` + `<p class="proscons-title">`，绿/红标题）。

```
::: method-grid
::: method-card 纯电（BEV）
::: pros
- 结构简单、维护成本低
:::
::: cons
- 低温续航衰减
:::
:::
:::
```

### 技术流程

`tech-flow` → `<div class="tech-flow">`（横向 flex）包裹 `tech-node 步骤名`（→
`<div class="tech-node">` + `<p class="tech-node-title">`）与 `tech-arrow`（→
`<div class="tech-arrow">`，CSS 画箭头，去 emoji）。

```
::: tech-flow
::: tech-node 数据接入
上游输入文档 + 语义映射
:::
::: tech-arrow
:::
::: tech-node 渲染
build.py 出 HTML
:::
:::
```

### 通用提示框 callout（不编号）

其它任意类型 → `<div class="<类型> callout">`。各主题会上色的常见类型：`callout`、`note`、
`info`、`tip`、`takeaway`、`warning`、`summary`。可选标题成为 `<p class="callout-title">`。

---

## 带编号题注的表格

表格后加一行 `表:`（或 `Table:`，中英文冒号皆可），可带 `{#label}`。生成带编号的
`<caption>`（"表 N."）。题注已有 `表7：`、`表 7.` 或 `Table 7:` 等显式编号时，保留完整题注与编号，不再添加第二个编号；交叉引用沿用该号，后续未编号题注从已见最大号继续。前置题注转为后置 `表:` 时也保留其原编号。表格与题注行之间空一行也可以。引擎把每张表包进
`<div class="table-scroll">`：窄表正常铺满，宽表（列多/长 token）横向滚动而不撑破正文
宽度（PC 与移动端一致，样式在 `md-render/styles/_core.css`）。

```
| 品牌 | 销量 |
|------|-----:|
| 比亚迪 | 30.2 万辆[12](url) |

表: 2026Q1 各品牌销量 {#tab-sales}
```

## 公式

行内 `$...$`，独立显示 `$$ ... $$`。带 `{#label}` 的显示块获得右对齐编号并可引用。只有
文档**含公式时**（行内或块级）才注入 MathJax。

行内公式的边界规则（仿 Pandoc，避免美元金额被误判）：开 `$` 右侧、闭 `$` 左侧必须是
非空白字符，且闭 `$` 后不能紧跟数字。因此「价格从 $5 涨到 $8」不会被当成公式；
需要字面美元符时写 `\$`（如 `\$100`）。TeX 内容会做 HTML 转义，`a < b`、`&` 可放心写。

```
$$ {#eq-pen}
P(t) = \frac{1}{1 + e^{-k(t - t_0)}}
$$
```

## 交叉引用

给任意编号块打 `{#label}`，用 `[#label]` 引用 → 带类型、带链接的编号：节→"第 N 节"，
图/图表→"图 N"，表→"表 N"，公式→"公式 N"，定理族→"定理 N"…。失效引用渲染为
`<span class="xref-broken">`（醒目红色）便于排查。

---

## 输出的 class 契约（CSS 必须命中这些）

**基础（主题 CSS 提供）**：`report`、`doc-header`、`doc-title`、`doc-subtitle`、`doc-byline`、
`doc-author`、`doc-date`、`abstract`、`abstract-title`、`doc-body`、`secnum`、`theorem-block`
（+类型）、`thm-title`、`thm-head`、`proof`、`proof-title`、`qed`、`callout`（+类型）、
`callout-title`、`figure`、`figcaption`、`fignum`、`caption`、`tabnum`、`math-block`、`eqnum`、
`math-inline`、`code`、`ref`（外链，结构样式在 `md-render/styles/_core.css`）、`xref`、`xref-broken`。

**领域组件（`md-render/styles/_core.css` 提供结构，主题可补配色）**：
`chart-figure`、`chart-title`、`chart`；`kpi-grid`、`kpi-card`、`kpi-trend-up|down|flat`、
`kpi-value`、`kpi-label`、`kpi-delta`、`kpi-up|down|flat`、`kpi-note`；`clause-card`、
`risk-high|risk-medium|risk-low`、`clause-head`；`content-box`、
`box-keyfindings|box-methodology|box-recommendations|box-limitations`、`box-title`；
`method-grid`、`method-card`、`method-title`、`method-pros`、`method-cons`、`proscons-title`；
`tech-flow`、`tech-node`、`tech-node-title`、`tech-arrow`。

---

## CSS 变量清单（低成本覆盖用）

每套主题都在 `:root` 里定义基础变量；领域变量在 `md-render/styles/_core.css` 给出无障碍默认值、主题可覆盖：

**基础**：`--font-body`、`--font-head`、`--font-mono`、`--color-text`、`--color-muted`、
`--color-accent`、`--color-rule`、`--color-bg`、`--measure`（正文最大宽度）、`--base-size`、
`--leading`。（部分主题另用 `--color-accent-soft`。）

**领域**：`--chart-1` … `--chart-8`（分类图表色板，默认 Okabe-Ito 无障碍 8 色）、
`--sem-pos`（正面/低风险，绿）、`--sem-warn`（中性/中风险，琥珀）、`--sem-neg`（负面/高风险，红）、
`--chart-height`（图表画布高度，默认 400px）、`--ref-color`（外链色，默认 `#1a73e8`，
结构样式在 `md-render/styles/_core.css`，主题可覆盖以贴合自身配色）。

微调用 `--extra-css` 叠加，不重写整套：

```css
:root { --color-accent: #0a2540; --measure: 50rem; --chart-height: 340px; }
```
