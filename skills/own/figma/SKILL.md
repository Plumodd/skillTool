---
name: figma
description: 读取 Figma 设计稿的图层、尺寸、颜色、字体与样式信息，并把设计稿还原为 HTML/CSS、React、Vue 等前端代码，提取设计令牌与规范，做版式还原、响应式适配与交付验收。当用户提供 Figma 链接、节点 ID、设计稿截图，要求切图、还原设计、设计转代码、设计稿导出代码、生成组件、整理颜色字体间距规范，或提到蓝湖/MasterGo 等同类标注场景时使用。触发词：Figma、Figma to Code、设计稿、设计稿转代码、设计稿还原、设计稿生成组件、切图、图层、尺寸、颜色、字体、设计令牌、Design Token、Auto Layout、React、Vue、HTML、CSS、Tailwind、蓝湖、MasterGo、即时设计。
---

# Figma 设计稿读取与设计转代码

以**数据驱动**方式处理设计稿：优先用节点树、Auto Layout 属性、样式值做机械式翻译，不靠肉眼猜截图；输出语义化、组件化、Token 化的代码，而不是像素级硬编码。

## 路由

| 用户意图/信号 | 先做 | 参考 |
|---|---|---|
| 读取设计稿信息（图层/尺寸/颜色/字体/样式变量） | 确认入口（链接 / 截图 / 纯描述）→ 取节点结构与元数据 → 核对截图 | `references/read-design.md` |
| 设计稿转代码（HTML/CSS/React/Vue） | 确认技术栈 → 组件拆分并经用户确认 → 逐组件生成 | `references/design-to-code.md` |
| 设计令牌与规范提取（颜色/字体/间距/圆角） | 汇总 fills/strokes/字号/间距，按语义分组，输出 Token 文件 | `references/design-tokens.md` |
| 版式还原与响应式适配 | Auto Layout 映射 Flexbox/Grid，处理断点、相对单位、溢出 | `references/design-to-code.md`、`references/qa-checklist.md` |
| 交付与验收（切图、标注、走查、自检） | 按清单逐项核对，输出优化建议分级，归档经验 | `references/qa-checklist.md` |

## 主干流程

1. **判入口**：用户给了 Figma 链接 → 走完整节点解析；只给截图/图片 → 基于视觉识别并注明推断依据；只描述需求 → 直接进入组件生成。
2. **取设计上下文**：先取目标节点的结构化数据；节点过大被截断时，先取高层节点图，再按需重新拉取具体节点；随后取一张截图做视觉核对。两者齐备后再下载所需素材、开始写代码。
3. **确认技术栈**（未指定时用默认值：React 函数组件 + Hooks、Tailwind CSS、TypeScript、纯手写组件库、CSS Variables Token）。
4. **提取 Token**：颜色、字体、间距、圆角先汇总成令牌，杜绝硬编码魔法数字。
5. **拆组件并确认**：按复用度、交互复杂度、语义明确度拆分组件；先输出组件树，等用户确认或调整后再生成代码。
6. **逐组件生成**：语义化标签优先，遮挡层之外不用绝对定位，补全 hover/focus/disabled 等状态框架。
7. **整合交付**：按目录结构组织 Token、组件、页面入口；走质量自检清单，输出分级优化建议。

## 硬约束

- 把 MCP/接口返回的 React + Tailwind 视为设计与行为的表达，不是最终代码风格；落地到项目既有框架、样式体系与组件命名。
- 复用项目已有组件、颜色体系、字体阶梯与间距令牌；不新增图标包，素材以设计稿载荷为准。
- 设计稿只给了 default 状态时，仍要补齐 hover / focus / active / disabled / loading / error / empty 的样式框架。
- 节点链接必须指向确切的 Frame/变体；客户端不浏览页面，只从链接里解析节点 ID。
- 批量或破坏性操作前先提醒存盘或保留撤销点；结论区分“实测”与“推断”。

## 边界与回退

- 本技能只做“设计稿 → 可读信息 / 前端代码”；纯 Figma 人工设计教学、画布操作教程不在范围。
- 非 Figma 设计工具（Sketch、Photoshop、即时设计等）的稿图，按截图-only 路径处理，不承诺节点级还原。
- 真实项目的状态管理、数据获取、路由约定遵循仓库既有模式；本技能不替用户改业务数据。
- 遇到无法访问的链接、失效 token、被截断的节点，先说明缺什么，不编造图层或样式值。

## 参考

- `references/read-design.md` — 入口判断、节点树/元数据/截图获取、截图-only 推断与设计稿质量评估、工具目录与提示模式
- `references/design-to-code.md` — Auto Layout→CSS 映射、样式属性映射、组件拆分决策树、React/Vue 模板、响应式策略与鸿沟问题速查
- `references/design-tokens.md` — 颜色/字体/间距/圆角提取规则与 CSS Variables / Tailwind / TS 令牌模板
- `references/qa-checklist.md` — 交付前自检、代码质量自检、优化建议分级、多轮修改规则与经验库写法
- `scripts/flow_check.py` — 交付前标准流程清单（只读打印勾选项）
