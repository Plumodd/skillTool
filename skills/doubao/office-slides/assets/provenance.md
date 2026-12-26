# 来源与上游覆盖说明

本成品由演示族 5 个成员合并而成（2026-11-25）：

| 原成员 | 去向 |
|---|---|
| doubao / ppt | 主干：场景路由、新建流程、风格与校验经验折进 SKILL.md 与 references |
| qianwen / pptx | 从零生成 / 模板改版 / 局部编辑流程、抽取与渲染脚本并入本族 |
| quark / pptx | 与 qianwen/pptx 高度重复，去重后只保留一份流程与脚本 |
| kimi / pptx-surgical | `scripts/surgical/` 四件套（prep/edit/verify/pptx_parts）原样保留，纯标准库 |
| own / ppt-beautify | 美化排版诉求并入 `references/beautify-and-layout.md`；其外部设计 CLI 通道未纳入本成品 |

## 未纳入项及原因

- doubao/ppt 的 SVG 图表绘制引擎（`svg_lib/`）与其在线幻灯片 XML 模型绑定，不适用本地 `.pptx` 链路；本地数据图走 python-pptx 原生图表。
- 各成员捆绑的 ECMA/OOXML XSD 校验包在本成品中去除，结构校验由 OPC 解析与 `verify.py` 承担。
- kimi 的桌面端 IPC 折回脚本（request_fold.py）依赖其私有通道，未迁移。

## 上游覆盖风险

qianwen / quark / kimi / own 系镜像随其应用升级整目录覆盖，不会自动合入本族；
上游升级后需手工摘取新增脚本与章节，并在本文件追加记录。
