---
name: openai-docs
description: 查询并引用 OpenAI 官方产品、API、模型与 Codex 文档，覆盖模型选型与迁移、提示词、SDK、Responses、Realtime、agents、evals、Chat/Work/Codex 对比、设置与排障。当用户询问 Codex 模型或定价、定时任务、技能、设置、安装、排障、定制、自动化，或 OpenAI API 与 ChatGPT Work 的用法、选型迁移、SDK 接入、模型对比时使用。触发词：OpenAI 文档、Codex 帮助、模型选型、模型迁移、API 怎么用、官方文档、OpenAI docs、model migration。不负责：新建或改造 Agent Skill（交 skill-creator）；与 OpenAI 文档无关的通用软件开发任务直接回答，不走本技能。
metadata:
  short-description: "Codex 模型/定价、设置、排障与自知识；OpenAI API 与 ChatGPT Work 官方文档查询。"
---

# OpenAI Docs

提供当前、可引用的官方 OpenAI 产品、API、模型与 Codex 指引；只读 0 到 1 份主参考。

## 路由

按首个匹配项选择，仅当任务确需该专门流程时才读对应参考：

| 用户意图 | 参考 |
|---|---|
| 显式请求本地文档集成 | `references/mcp-diagnostics.md`（仅当用户明确要求本地集成） |
| 模型迁移、升级或特定模型提示词 | `references/model-migration.md`（实际迁移规划、实现、目标解析或提示词改动） |
| 模型选型与对比 | `references/model-selection.md`（当前/最新/默认、成本、延迟、质量、模态权衡；单纯选型不跑迁移解析器） |
| 产品、API、ChatGPT Work 及混合对比文档 | `references/official-docs.md`（官方页未能解决来源选择、API schema 或实现时再读；本路线不走手册优先） |
| 宽泛的 Codex 上手、定向或跨主题综合 | `references/codex-self-knowledge.md`（需要合格 Codex 手册或更深流程时） |

只读一份主参考；不打开每条路由、打包模型指南或辅助脚本。简单事实或仅引用类请求（API 事实、ChatGPT Work 或混合对比、模型档位、别名、Pro 模式、推理设置、迁移基线、窄口径 Codex 事实）不读路由参考；ChatGPT Work 优先 `learn.chatgpt.com`。

## 主干流程

1. **第一动作**：用 2–6 个主题词的简洁查询，搜索用户明确请求的官方文档主题与具名模型。已有官方文档搜索与页面抓取能力时，先搜索再打开匹配官方页；否则先做官方域名网页搜索，再实际打开或抓取相关官方页。
2. 完成上述来源顺序后，才允许读参考、检查本地或仓库文件、跑 Codex 手册或模型解析器、拟计划或凭记忆作答。使用实际抓取到的页面，不用搜索摘要或未打开的链接。
3. 一个官方搜索或页面不足以回答时，再搜另一个合适官方域名并实际打开结果。
4. 保留用户明确指定的模型，绝不替换成更新模型；未指定的最新或当前迁移目标，只在搜索并抓取当前官方指引后解析。

## 硬约束

- 只搜索、打开、抓取和引用 `developers.openai.com`、`platform.openai.com`、`learn.chatgpt.com`；引用支撑结论的页面。
- 官方来源未确认定价、可用性、账号权限、限额或行为时，明确说明不确定。
- `references/latest-model.md` 仅作为当前官方模型指引答不上来时的披露兜底；`references/upgrading-to-gpt-6-astra.md` 仅用于实际请求的 GPT-6 迁移；`references/prompting-guide.md` 仅用于被请求的提示词工作。
- 构建、运行、编辑、调试或测试 API 应用前，可用时先取 `openai-platform-api-key`；文档、概念示例、模型选型与只读指引不需要密钥。
- 面向用户的回答称"OpenAI Docs"或"官方 OpenAI 文档"，官方引用与示例保持简洁准确。

## 边界

- 通用软件任务直接按软件任务回答；OpenAI 实现、调试、SDK、API、提示词、agent、eval 请求不属于通用任务。
- 仅当显式请求的、真正宽泛的跨主题 Codex 上手/定向/系统综合，且 shell 执行与允许的临时缓存可用时，才先走手册；具体 Codex 功能、设置、命令、报错、模型或引用仍文档优先。
- 混合 Chat/Work/Codex 对比是官方文档问题，不走手册优先。
- Agent Skill 的创建、改造、触发词设计与瘦身交 `skill-creator`。

## 参考

- `references/model-migration.md` — 模型迁移与升级流程
- `references/model-selection.md` — 模型选型与对比口径
- `references/official-docs.md` — 产品/API/ChatGPT Work 官方文档路线
- `references/codex-self-knowledge.md` — 宽泛 Codex 综合与手册优先条件
- `references/mcp-diagnostics.md` — 本地文档集成诊断
- `references/latest-model.md` — 当前模型兜底信息
- `references/upgrading-to-gpt-6-astra.md` — GPT-6 迁移专项
- `references/prompting-guide.md` — 提示词工作参考
- `references/upgrade-guide.md` — 升级指南补充
