# 图文 HTML 报告生成规范

<!-- ⚡ 核心约束 -->
> **本步职责**：以 `<相关标题>.md` 为底稿，套用骨架模板，生成带主题样式、图文混排的 `<相关标题>.html`（与 md 同名）。图片是本报告的一等公民，需渲染为响应式配图并带图注。

---

## ✖ 工具约束（硬性）

- 骨架 HTML **必须使用 Write 工具**创建
- **禁止**通过 Python/shell 脚本生成报告文字内容（脚本仅用于 MD→HTML 格式转换填充）

---

## 流程总览

`<相关标题>.md` 往往很长，一次性写完整 HTML 容易被截断或出错。因此**分步生成**：

```
Phase A: Agent 手写骨架 HTML（Write 工具）→ report-skeleton.html
Phase B: 调用脚本填充章节内容（图片 → figure/连续多图→等大网格，末尾追加图片汇总）→ <相关标题>.html
```

---

## Phase A: 写骨架（一次 write）

基于模板 `<skill_dir>/template/template.html` 写出 `report-skeleton.html` 的完整骨架，包含标题、摘要、正文占位符与**全部样式**。正文区只放一个 `<!-- CONTENT -->` 占位符，后续由脚本一次性填充。

**产出文件**：`<输出目录>/report-skeleton.html`

### 骨架包含内容

- **`<head>` 与样式**：模板 `<style>` 已内置结构组件样式（标题区、章节标题、三线表、`.summary-card`、`.chart-box`、`.ref`）以及**图文组件样式（`figure`/`figure img`/`figcaption`、连续多图网格 `.figure-grid`、图片汇总 `.gallery-grid`/`.gallery-card`）**。**改 `:root` 里的 `--primary` 等变量贴合主题配色，不要重写这些组件样式。**
- **title-block**：主标题 + 副标题 + 报告时间，下方一条分隔线；**不要加封面和目录**。
- **摘要**：若 `<相关标题>.md` 有摘要，紧接 title-block 之后用 `.summary-card` 写入；摘要直接在骨架写好，不经过脚本填充。
- **正文区占位符**：摘要之后放**唯一**一行 `<!-- CONTENT -->`，脚本会将 <相关标题>.md 正文（含图片）一次性转为 HTML 并替换此处。
- **尾部脚本**：模板末尾有两个 `<script>`（包裹表格的脚本 + 图片汇总搜索/标签筛选脚本），均保留在 `</body>` 前。模板现有 `<style>` 规则、尾部两个 `<script>` **只可新增、不可删改或移位**。

### 样式要求（骨架阶段）

- 简洁克制，留白充分，排版清晰，适合图文阅读
- 配色：改模板 `<style>` 顶部 `:root` 的 `--primary`/`--primary-2`/`--primary-bg`/`--ref-color`（2-3 个主色贴合主题即可）
- 图文组件（`figure`）、摘要卡 `.summary-card`、三线表裸 `<table>`、图表 `.chart-box`、溯源 `<a class="ref">` 直接套用模板
- **上述之外的自定义组件样式不在骨架阶段预置**

### 骨架自检（写完骨架时顺手确认，不单独安排检查轮次）

- HTML 结构完整（`<head>`/`<body>`/`<script>` 闭合）
- `:root` 配色已按主题修改
- title-block 内容正确（主标题、副标题、日期）
- 摘要已用 `.summary-card` 写入
- `<!-- CONTENT -->` 占位符存在且全文唯一（摘要后、`</body>` 前）
- 模板的 `figure`/`figcaption`、`.figure-grid`、`.gallery-grid`/`.gallery-card` 图文样式保留未删

---

## Phase B: 脚本一次性填充正文（含图片渲染 + 图片汇总）

执行填充脚本，将 `<相关标题>.md` 正文一次性转为 HTML 并填充到骨架的 `<!-- CONTENT -->` 占位符（第四个参数传 `addition_info`，用于在报告末尾生成「图片汇总」章节）：

```bash
python3 <skill_dir>/scripts/md_to_html.py <输出目录>/report-skeleton.html <输出目录>/<相关标题>.md <输出目录>/<相关标题>.html <输出目录>/addition_info
```

- 脚本自动跳过标题区与摘要章节，将剩余正文整体用 `markdown` 库转换
- **图片处理**：脚本会把 markdown 图片 `![alt](url)` 渲染为 `<figure><img src="url" alt="alt" loading="lazy"><figcaption>alt</figcaption></figure>`，形成带图注的配图
- **连续多图网格化**：脚本自动把相邻的多张图片合并进 `<div class="figure-grid" data-count="N">`，模板 CSS 据 N 排成等大多列（单图 data-count="1" 为固定尺寸）——无需手写网格 HTML
- **图片汇总**：若传入 `addition_info`（或省略时命中 md 底稿同目录的 addition_info），脚本在正文末尾追加 `## 图片汇总` 章节：把 `addition_info` 中所有图片（按 url 去重）写成内联 JSON（`<script id="gallery-data">`），由模板内置 JS 渲染为**支持搜索框 + 标签筛选**的卡片网格（标签取自每张图片的 `search_pic_query`）
- 溯源链接 `<a>` 自动加 `class="ref"`
- `report-skeleton.html` 保持不变（可重新填充）

> **依赖说明**：脚本依赖 Python `markdown` 库。若提示 `缺少 markdown 库`，先执行 `pip install markdown` 再重跑。

**产出文件**：`<输出目录>/<相关标题>.html`

**填充后立即 Read `<相关标题>.html`**，确认：
- 无残留 `<!-- CONTENT -->` 占位符
- 各章节标题、正文、**图片（figure）** 完整
- 连续多图已包裹为 `.figure-grid` 等大展示，单图尺寸固定
- 末尾已生成 `## 图片汇总`，带搜索框与标签筛选，`#gallery-data` 内联了全部图片数据，卡片网格正常渲染
- 图片 `src` 为真实 url（无 `@@IMG_` / `@@REF_` 残留标记），图注正常显示
- 溯源链接已转为 `<a class="ref" href="url">[站点名]</a>` 格式

---

## 注意事项（生成全程遵循，边做边满足）

以下是本步需要持续遵循的原则，**在生成时直接满足**；除上方"填充后立即 Read"一次性确认外，不安排额外逐条自检轮次。

- 模板原有 `<style>` 规则不删改（只可追加），末尾包裹表格的 `<script>` 保留在 `</body>` 前
- `:root` 配色变量按主题修改
- 无残留 `<!-- CONTENT -->` 占位符，正文完整填充
- 所有章节内容、图片均存在，无丢失
- 图片渲染为 `figure` + `img`（真实 url）+ `figcaption`，响应式显示正常
- 连续多图合并为 `.figure-grid` 等大网格，单图尺寸固定（无大小不一）
- 末尾 `## 图片汇总` 已生成，含搜索框 + 标签筛选，`#gallery-data` 内联全部图片（按 url 去重），图片汇总 JS 不删改
- 无图片重复、无图文不符
- 表格是裸 `<table>`，有标题
- 溯源链接为 `<a class="ref" href="url">[站点名]</a>`，显示站点名（带中括号）
- 全文无 emoji，`<相关标题>.md` 内容无丢失