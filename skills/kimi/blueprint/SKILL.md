---
name: blueprint
description: Daimon Blueprint 域总路由：在自动化、小组件、绑定、画布四类资产之间判断用户意图并分流到对应技能。当用户要搭面板、做卡片、定时跑任务、打通数据、摆到看板，或不确定该用哪个 Blueprint 能力时使用。只做归属判断与分流，不直接执行具体资产操作。触发词：蓝图、Daimon、搭面板、用哪个能力、分流；blueprint, Daimon。
---

# Blueprint 域路由

Blueprint 有四类资产，本技能只判断归属并分流：

- `Automation`：从手动、一次性、日程、间隔、条件或组件事件触发执行工作。
- `Widget`：渲染一个响应式 `index.html`，持有展示数据、输入态与 UI 事件。
- `Binding`：把 Automation 产物连到 `Widget.slots.main`，并把 `Widget.events.submit` 路由回 Automation 输入。
- `Canvas`：摆放 Widget，持有摆放布局、层级与摆放本地视图态。

## 通用规则

- Every tool output is structured JSON: success is `{ "ok": true, ... }` with trimmed per-action fields; failure is `{ "ok": false, "error": { "code", "message", ... } }`. Branch on `ok` before reading further.
- Use returned ids; never invent `automationId`, `widgetId`, `bindingId`, `canvasId`, `mountId`, or `viewId`.
- Resolve named assets with `list`; use `read` for details. Paged outputs carry `page: { "total", "nextOffset?" }`; keep reading with `offset` set to the returned `nextOffset` until it disappears.
- Argument mistakes return `invalid_argument` with a machine-readable `error.path`; repair that field. Domain rule failures return `validation_failed`; repair the owning contract. A quota or onboarding failure appends a `<SYSTEM-REMINDER>` to `error.message` and is never retryable.
- Use the shortest asset chain that satisfies the request.
- Do not report completion until the matching verification below passes.
- Use platform file APIs and `FileResourceRef` for uploads and generated files.
- Automation limits count only enabled regular tasks. Cron jobs and widget tasks have separate limits.
- Disabled tasks are kept. A downgrade disables older tasks by `createdAt`; running tasks finish.
- Pass `verbose: true` to any Blueprint tool to see the full canonical JSON when debugging; defaults stay trimmed.

## 路由

| 用户意图 | 加载技能 |
|---|---|
| 可执行工作、日程、条件、运行、取消或交付 | `automation/SKILL.md` |
| HTML 界面、数据渲染、输入控件或组件文件 | `widget/SKILL.md`，写 iframe API 代码前读 `widget/references/runtime-api.md` |
| 产物到组件的数据交付或组件提交回传 | `binding/SKILL.md` |
| 看板创建、组件摆放、移动、尺寸、层级或视图态 | `canvas/SKILL.md` |

## Standard Chains

- Static Widget: `Widget.create` -> write `workspaceRoot/index.html` -> `Widget.validate` -> `Widget.show` or `Canvas.placeWidget`.
- Automation: `AutomationCreate` -> write Python entry when using code execution -> `AutomationControl` with `action: "run"` -> `AutomationControl` with `action: "readRun"`.
- Automation-backed Widget: define matching schemas -> create Automation and Widget -> write and validate `index.html` -> `Binding.create` -> run Automation -> verify delivery and `Widget.latestData.main`.
- File Widget: pick and submit `FileResourceRef` -> Automation reads and registers outputs -> Binding -> Widget/Canvas host preview, download, reveal, and copy actions.

## Verification

- Widget: `index.html` renders on the requested surface.
- Automation: the run reaches terminal `status: "succeeded"`.
- Binding delivery: the run has a succeeded delivery row and `Widget.read` shows the expected `latestData.main` and `lastRun`.
- Canvas placement: `Canvas.read` contains the generated `mountId` with the expected `widgetId`.
- `pending_run` means the Binding is configured; it does not mean fresh data has been delivered.

Ownership: Automation owns execution/results; Widget presentation/interaction; Binding the durable edge; Canvas placement only.

## Boundaries

- Pass files between assets as `FileResourceRef`; the full persistence rule (what may never enter persisted JSON or notifications) lives in `widget/references/runtime-api.md`.
- Run-local paths may be used only inside the current Automation run. Register output files before delivery.
- Widget iframe code uses `window.DaimonWidget` and `window.DaimonCanvas`; it never calls agent-facing Blueprint tools directly.
- Scheduled work uses `Automation.trigger`; do not use legacy Cron, instant-widget, or retired archive paths.
- Treat behavior absent from the current tool schema or an observed tool result as unavailable.
