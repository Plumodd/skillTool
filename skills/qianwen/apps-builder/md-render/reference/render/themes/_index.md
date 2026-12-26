# 主题路由表 —— 领域路由 + 表现风格路由

渲染步骤据此选 `--style`。主题以**文件名**为名，全部扁平存放在 `md-render/styles/*.css`；
按下方场景、风格、色系路由及主题档案选择主题。

渲染级联（`md-render/styles/_core.css` → 主题 → `md-render/styles/_polish.css` → `--extra-css`）见 `md-render/reference/render/markup.md`。

## 路由一：场景 → 推荐主题（写作侧命中垂直领域时）

场景键（`scenario`）与 frontmatter 的 `scenario` 一致。

| scenario | 首选 | 备选 | 说明 |
|----------|------|------|------|
| `finance`（投研/行业/市场） | `gilded-ledger` | `finance-mckinsey` / `enhanced-market` | 打印交付选 gilded-ledger；深冷投行感选 finance-mckinsey；高视觉冲击选 enhanced-market |
| `finance`（盘后快评/屏幕阅读/加密） | `market-noir` | `gilded-ledger` | market-noir 为暗色屏幕优先，打印自动翻浅色 |
| `finance`（高管简报/董事会） | `swiss-brief` | `finance-mckinsey` | 数据密度高、结论先行 |
| `legal` | `enhanced-legal` | `athenaeum` | athenaeum 书卷气适合法学评注|
| `academic` | `athenaeum` | `modern-minimalist` / `latex` | 期刊感 + 完整视觉组件用 athenaeum；灰度克制用 modern-minimalist；纯 LaTeX 复刻用 latex |
| `science`（科技趋势/AI/前沿） | `quanta` | `tech` | quanta 更有杂志生气；tech 更冷静的靛蓝科技感 |
| `science`（可持续/环境子类） | `forest-canopy` | `quanta` | |
| `science`（医疗/生命科学子类） | `arctic-frost` | `quanta` | |
| 通用 / 未命中（正式） | `swiss-brief` | 
| 通用（叙述长文/人文） | `editorial` | `quanta` | |

## 路由二：表现风格 → 主题（用户对观感有明确形容词时优先）

用户 query 里出现风格词时，**风格词优先于场景映射**；多词命中取交集里最靠前者。

| 风格关键词 | 首选 | 备选 |
|-----------|------|------|
| 简约 / 极简 / 干净 / 素雅 | `modern-minimalist` | `swiss-brief` / `latex` |
| 专业 / 正式 / 商务 / 咨询感 | `swiss-brief` |  `finance-mckinsey` |
| 权威 / 稳重 / 庄重 | `enhanced-legal` | `gilded-ledger` / `athenaeum` |
| 高端 / 贵重 / 印刷感 / 纸质感 / 复古 | `gilded-ledger` | `athenaeum` / `editorial` |
| 杂志感 / 叙事 / 人文 / 优雅 | `editorial` | `quanta` / `gilded-ledger` |
| 学术 / 论文 / 期刊 / 书卷气 | `athenaeum` | `latex` / `modern-minimalist` |
| 暗色 / 深色 / 夜间 / 终端 / 酷 | `market-noir` | ——（唯一暗色主题） |
| 科技感 / 现代 / 前沿 | `quanta` | `tech` / `market-noir` |
| 活泼 / 明快 / 有生气 / 年轻 | `quanta` | `enhanced-market` |
| 数据密度 / 看板感 / 数字驱动 | `swiss-brief` | `market-noir` / `enhanced-market` |
| 清新 / 冷淡 / 医疗感 | `arctic-frost` | `modern-minimalist` |
| 自然 / 环保 / 绿色 | `forest-canopy` | —— |
| 信任 / 沉稳 / 深青 | `finance-mckinsey` |
| 冲击力 / 鲜艳 / 营销感 | `enhanced-market` | `quanta` |

指定色系时：蓝→`swiss-brief`(克莱因蓝)/`tech`(靛蓝)/`arctic-frost`(冷蓝)；
绿→`forest-canopy`；青→`ocean-depths`；紫→`quanta`；红/酒红→`athenaeum`/`enhanced-legal`；
金/暖色→`gilded-ledger`/`editorial`；黑/暗→`market-noir`。命中不到的色系用最接近主题 +
`--extra-css` 覆盖 `--color-accent`/`--chart-*`。

## 主题档案

| 主题 | 一句话画像 | 底色 | 字族 |
|------|-----------|------|------|
| `swiss-brief` | 瑞士国际主义：克莱因蓝 + 黑白网格，超大章节序号，锐利直角 | 白 | 无衬线 |
| `editorial` | 杂志叙事：赭红 + 首字下沉 + 居中引语 | 暖白 | 衬线 |
| `gilded-ledger` | 财经报章/私人银行：暖纸 + 湖青/酒红/鎏金 + booktabs 财务表 | 暖纸 | 衬线 |
| `finance-mckinsey` | 投行报告：深海军蓝 + 铂金，封面感页眉 | 白 | 无衬线 |
| `market-noir` | 交易终端夜盘：终端黑 + 琥珀/青蓝，等宽微标签（唯一暗色） | 深黑 | 无衬线+等宽 |
| `ocean-depths` | 信任深青：金融/法律通用的沉稳蓝绿 | 白 | 无衬线 |
| `enhanced-market` | 市场调研：蓝/珊瑚/青撞色，高视觉冲击 | 白 | 无衬线 |
| `enhanced-legal` | 法律合规:酒红 + 象牙 + 衬线标题，权威稳重 | 米白 | 衬线标题 |
| `athenaeum` | 大学出版社：象牙纸 + 勃艮第红 + small-caps + amsthm 定理 | 象牙 | 衬线 |
| `latex` | LaTeX article 复刻：黑白、两端对齐、首行缩进 | 白 | 衬线 |
| `modern-minimalist` | 灰度克制：近乎无色，数据可视化优先 | 白 | 无衬线 |
| `quanta` | 现代科普杂志：鸢尾紫→青渐变母题，几何标题 × 衬线正文 | 白 | 混排 |
| `tech` | 科技趋势：靛蓝/石板色，冷静理性 | 白 | 无衬线 |
| `forest-canopy` | 可持续/环境：森林绿系 | 白 | 无衬线 |
| `arctic-frost` | 医疗/生命科学：冷冽蓝系 | 白 | 无衬线 |

## 预设 + 回退（与写作侧一致）

主题预设是「命中即用」的加速器，不是穷举清单。**命中不到任何场景/风格时不要卡住、
也不要强套**：
- 有观感要求 → 按路由二映射到最接近主题，必要时 `--extra-css` 覆盖 `:root` 变量微调
  （`--color-accent` / `--measure` / `--chart-*` / `--chart-height` 等）。
- 无明确要求 → 通用兜底 `swiss-brief`（正式）/ `editorial`（叙述）/ `athenaeum`（学术）。
- 所有主题共享同一套 class 契约，换主题不改内容、不影响编号，选错重建即可。
- 打印交付注意：`market-noir` 为屏幕优先（打印自动翻浅色，但图表配色按暗色注入），
  以打印为主要交付场景时优先选浅色主题。
