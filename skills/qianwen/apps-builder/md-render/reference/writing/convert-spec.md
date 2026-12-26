# 按需语义增强规范

仅在用户明确要求卡片、图表等语义增强时加载本文件。普通 HTML 排版直接走 `md-render/scripts/markdown_convert.py`，不要求模型读完或重写全文，也不主动加组件。

## 内容与源码边界

- 原材料是内容依据，规范稿 `report.md` 是渲染唯一真相；所有修改回到 Markdown，禁止手写或 Edit HTML 正文。
- 保留原文事实、数字、时间/地点/口径等限定条件、章节内容、链接、图片与表格空值。范围不改成估计值，不补缺失事实，不生成 `[待补]` 占位内容。
- 允许复制和确定性脚本格式变换；禁止新增事实和模型全文重吐。已有文件只读待调整片段，模型所作语义修改使用 Write/Edit，已有内容修改只做局部 Edit。
- 保护原文件及旧产物；在独立位置准备规范稿。普通转换由脚本生成该稿，不另要求模型写第二遍；已经规范化的稿件直接复用。

## 准备规范稿（仅处理确有必要的部分）

- 只迁移原文开头明确存在的主标题、副标题、日期、纯段落摘要到对应的 `title` / `subtitle` / `date` / `abstract`；缺失字段不补写。复合日期行的附加口径必须保留，不能无损迁移时留在正文；含表格、列表等结构的摘要保留在正文。
- 不要求添加 `scenario` 或 `theme`；主题通过 `--style` 传入。不要臆造 frontmatter 参数，具体元信息契约仅在需要时查 `md-render/reference/render/markup.md`。
- 保留手写章节编号。普通转换默认 `numbering: false`，原文显式设置则尊重；自行准备稿件时也遵循这一规则。`--prepared` 不补写或修改元信息，不再探索其他编号开关。
- 明确的前置表题注移到对应表格之后，用 `表:` / `Table:`，保留完整题注文字及原编号（如 `表: 表7：样本`），不删除或重排编号；仅在确需交叉引用时添加 `{#label}`，引用使用 `[#label]`。不无故删除分隔线、章节、文末参考链接或其他原文内容。

## 语义块按需选用

写块前只读 `md-render/reference/render/markup.md` 中相关语法、字段和嵌套规则。以下均为引擎认识的真实块名，禁止臆造别名；不要求每篇报告使用组件。

| 明确要求的表达 | 块名 / 组合 |
|---|---|
| 核心发现 / 方法 / 建议 / 局限 | `box-keyfindings` / `box-methodology` / `box-recommendations` / `box-limitations` |
| 方案对比 | `method-grid` 内嵌 `method-card`，卡内用 `pros` / `cons` |
| 风险分级 | `clause-card`，修饰词 `risk-high` / `risk-medium` / `risk-low` |
| 提示框 | `note` / `warning` / `info` / `tip` / `takeaway` / `summary` |
| 流程 | `tech-flow` 内嵌 `tech-node` / `tech-arrow` |
| 指标卡 | `kpi-grid` 内嵌 `kpi-card` |
| 图片与题注 | `figure`，含原有图片及说明 |
| 数据图表 | `chart`，含一个 JSON 代码围栏中的 ECharts option |

- 默认保持普通 Markdown。新增语义块限用户所需范围，通常控制在 2–3 种，不因主题选择主动加卡片。
- 组件内容必须来自原文；不得推断新风险等级、优劣结论、指标或趋势。信息不足时保留原文，不为了填满组件补写。
- 原段落转为组件时，只局部替换已完整搬入组件的段落，不重复展示，也不删掉限定条件；不能无损搬入时不强转。
- 不主动添加裸 HTML 或 emoji；用真实语义块表达新增的组件，不为此清洗或删减原有内容。
- `chart` 只写 option 数据，不写初始化代码；标题写在块头，不写 `option.title`，不硬编码颜色。引擎负责主题配色与浏览器初始化；数据必须来自原文。ECharts 从 CDN 加载，含图表时需联网。

## 交给单一入口

完成所需局部修改后，直接调用 `md-render/scripts/markdown_convert.py --prepared`，不追加自查、全文重写或单独构建。命令遵守 `references/doc-render.md` 的绝对路径、独立单行及宿主身份注入约束。

```bash
python3 "<apps-builder-root>/md-render/scripts/markdown_convert.py" "<report.md绝对路径>" --style swiss-brief --prepared -o "<新HTML绝对路径>"
```

`--prepared` 不改写、不复制源稿；`-o` 指向新的 HTML 路径，省略则自动建目录。发生实际报错时只处理相关问题，成功直接交付，不追加校验或宣称完成未执行的测试。
