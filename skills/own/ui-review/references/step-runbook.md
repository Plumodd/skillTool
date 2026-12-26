# 分步执行手册（需要干预时用）

一键流程见 SKILL.md「快速开始」；以下是拆成单步、便于干预或排查时使用的命令序列。脚本目录记为 `ui-review/scripts`。

## 分步命令

```bash
SCRIPTS=ui-review/scripts

# ① 采集实现侧（多视口 DOM 快照 + 截图）
node $SCRIPTS/capture.mjs --target <url|html> --out .uireview/capture.json --viewports 1440,768,375 [--click "<选择器>" [--click "<第二步>"]] [--label "页面名"]

# ② 接入设计源
node $SCRIPTS/ingest.mjs --source <图片|zip|html|figma-url|dsl> --out .uireview/design.json

# ②' 设计稿在 Ardot 时：先把设计帧导成 PNG（画布是 WebGL，直接采集只能拿到空白）
node $SCRIPTS/design-ardot.mjs --url "https://<DESIGN_TOOL_HOST>/file/<id>?node_id=0%3A1" --out .uireview/design
#    再把 manifest.json 里每帧的 file 填进 pages.json 的 design 字段

# ③ 元素对齐（auto 模式会按文本锚点自动估计并校正设计源与页面的全局平移；跨宽度差异大时自动等比缩放）
node $SCRIPTS/align.mjs --design .uireview/design.json --capture .uireview/capture.json --out .uireview/align.json

# ④ 检测（八类 + 五级）
node $SCRIPTS/detect.mjs --capture .uireview/capture.json --design .uireview/design.json --align .uireview/align.json --out .uireview/issues.json

# ⑤ 出报告（默认只产出 report.html + fix-task.md，截图内嵌）
node $SCRIPTS/report.mjs --issues .uireview/issues.json --capture .uireview/capture.json --design .uireview/design.json --align .uireview/align.json --out .uireview/report.html

# ⑤' 多页合并出报告（配合 review-multi.mjs 的产物目录）
node $SCRIPTS/report.mjs --pages .uireview/.parts/pages.json --out .uireview/report.html
```

## 纯图片设计源的额外一步

`ingest.mjs` 会生成 `.uireview/design-vision-task.md`（若本机已装 pngjs，还会附上**脚本确定性提取的 8 色主色板**，供填色时取用）。
**用多模态模型读取设计图**，按其 schema 产出 elements JSON，写回 `design.json` 的 `elements`（`tier` 改为 `A`），再从第 ③ 步继续。

> 不补这一步也**不会**变成「什么都没比对」：`detect.mjs` 会自动跑**图像层对照**（设计图 ↔ 实现截图）给出图像一致度与差异区域，
> 实现侧有 DOM 时还会并列单侧结构问题（带选择器）。补这一步的目的是把「区域级 + 结构级」两份清单**合成一份元素级清单**。
