# 来源与上游覆盖说明

本成品由表格族 4 个成员合并而成（2026-11-25）：

| 原成员 | 去向 |
|---|---|
| doubao / sheet | 主干：本地 Excel 引擎流程、视觉规范、读写与样式脚本经验折进 SKILL.md 与 references |
| qianwen / excel | 数据体检、公式手册、透视汇总、结构校验脚本并入本族 |
| quark / excel | 与 qianwen/excel 重复，去重后只保留一份流程与脚本 |
| qianwen / data-visualization | 图表选型表与渲染器选择原则并入 `references/charts.md`；其 Node/Playwright 截图链路未纳入 |

## 未纳入项及原因

- 数据可视化成员的 ECharts/Plotly/Mermaid HTML 报告与浏览器截图脚本依赖 Node 运行时，本地 xlsx 链路不携带；需要 HTML 报告时按 `charts.md` 的渲染器选择另起。
- 各成员捆绑的任务编排器（task_runner / 依赖探测 shim）与宿主环境耦合，未迁移；本成品脚本直连 openpyxl/pandas。

## 上游覆盖风险

qianwen / quark 系镜像随其应用升级整目录覆盖，不会自动合入本族；
上游升级后需手工摘取新增脚本与章节，并在本文件追加记录。
