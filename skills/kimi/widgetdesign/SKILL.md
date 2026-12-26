---
name: widgetdesign
description: 小组件视觉与布局设计规范：会话内/画布尺寸选择、设计系统配色与组件类、图标体系。在写组件 HTML/CSS 前作为设计依据阅读。当用户要定组件排版、配色、卡片样式、图标或布局尺寸时使用。不提供组件生命周期工具（交 widget），不做自动化、绑定与画布摆放。触发词：组件排版、配色、卡片样式、图标、布局尺寸；widget design, design system。
---

# Widget 设计规范

Design compact visual or interactive answers using the system prompt's Default visual policy.
Choose the layout, chart form, density, and interactions that best serve the content within the
Kimi design system. Static visuals are sufficient when interaction adds no value.

Follow the system prompt's product terminology in visible UI text and accessibility labels.

## 路由

| 场景 | 先读 |
|---|---|
| 会话内联展示（默认） | 本文件“Size in conversation”，不读画布布局参考 |
| 明确要放到画布、固定窗口或全屏 | `references/layout-and-sizing.md` 选目标尺寸 |
| 写代码前的视觉规则、宿主组件类与配色令牌 | `references/design-system.md` |
| 使用图标 | `references/icon-system.md` 与 `references/icons/` 清单 |

## Choose the display surface

Default to inline conversation display unless the task explicitly targets another surface.
A dashboard, comparison, or multi-panel composition can still be a conversation widget.

- **Conversation only:** use the complete layout guidance in "Size in conversation" below.
  Do not read `references/layout-and-sizing.md` or the `canvas` skill for layout; grid spans,
  drag regions, and placement size tiers do not apply to this task.
- **Explicitly targeting Canvas, a pinned window, or fullscreen:** read
  [references/layout-and-sizing.md](references/layout-and-sizing.md) for available sizes and
  host behavior, then choose a target size.
- **Moving a conversation widget onto Canvas:** read the layout reference even if the inline
  version already renders well. Follow the `canvas` skill's conversion guidance: inspect the
  existing HTML and adjust only what the chosen placement needs, preserving what works.

## Read the visual guidance

Unless the user has already specified the precise styling for this widget, you MUST read
[references/design-system.md](references/design-system.md) before writing code. It contains
visual rules, reusable host classes, component examples, and the token map. Small or static
widgets still use it.

If using icons, also read [references/icon-system.md](references/icon-system.md) for the manifest,
exact `<kimi-icon>` names, sizing, and construction rules.

## Runtime contract

The widget runs in a sandboxed iframe with the Kimi design system CSS already loaded. Use its
variables and component classes; never redefine them or hardcode colors, fonts, or radii.

- Use HTML, SVG, CSS, inline JavaScript, and native browser APIs.
- Do not use external scripts, modules, stylesheets, images, fonts, CDN libraries, npm packages,
  `fetch`, or WebSocket. Build charts and diagrams with SVG, Canvas, CSS, or the DOM.
- Keep explanatory prose, introductions, and summaries in the surrounding response. After the
  widget renders, add only information it cannot show; do not repeat or narrate the visual.
- Put content in one root wrapper with `padding-block-start: var(--kimi-space-4)` and
  `padding-inline: var(--kimi-space-4)`. Bottom padding follows the composition.

## Design for the intended size

Choose a target size that suits the content and surface; use the user's requested size when
provided. A widget that works well at one chosen size is a complete result. Check that size;
additional layouts, compact summaries, and fullscreen adaptations are optional unless requested.
Available sizes and component examples inform the design without prescribing its composition.

## Size in conversation

- Connect the visual to the surrounding answer and avoid unnecessary scrolling. There is no
  preferred portrait or landscape ratio: the content column sets width and content sets height.
- Let the outer wrapper fit the content column with `width: 100%`.
- Keep `html`, `body`, and the outer wrapper in normal document flow, with height following
  content. Avoid viewport-based root heights such as `height: 100%` or `100vh`, and spacers that
  inflate the measured height. Size individual charts and controls as their design requires.
- Aim to keep the inline composition within 720px, the current Desktop's inline frame height cap.
  Do not add empty space to reach that height. Simplify or reveal details through interaction
  when the content would otherwise outgrow the conversation.

## 边界

- 组件的创建、展示、更新、校验、删除、槽位事件与文件操作等生命周期工具归 `widget`；本技能只提供设计规范与参考。
- 自动化执行、产物连线、画布摆放分别归 `automation`、`binding`、`canvas`，不在设计规范内。
- 本技能不生成可独立运行的组件工程；落地代码由 `widget` 流程承载。
