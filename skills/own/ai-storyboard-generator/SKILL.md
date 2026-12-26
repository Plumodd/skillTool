---
name: ai-storyboard-generator
description: 分镜生成：把剧本、场景或广告创意拆成可执行分镜表，并出一至四张经确认的关键分镜图。当用户说剧本转分镜、要分镜头脚本、分镜表、故事板、拍摄脚本、短剧/漫剧/广告分镜、动画故事板时使用。触发词：剧本转分镜、分镜头脚本、分镜表、故事板、拍摄脚本、短剧分镜、storyboard、shot list、script to storyboard。不负责：成片拉片与运镜分析（归 film-analysis-workflow）；视频内容摘要（归 video-summary-analyzer）；持续角色参考库与纯图像/视频生成（归 creative-image / creative-video）。
---

# AI 分镜生成器

把剧本、场景或广告创意说明拆成可执行镜头表，并制作一至四张经确认的关键分镜图。交付应描述景别、构图、机位、运动、动作、时长、台词和声音提示；不将静态关键帧误称为成片或动态预览。先证明镜头能成立，再考虑精美图。用户只要表不要图时，停在文字分镜。

## 路由

| 用户意图 / 信号 | 先做 | 参考 |
|---|---|---|
| 只有剧本/场景/简报，要镜头表 | 收集素材与口径 → 拆叙事节拍 → 出镜头表待批 | `references/workflow.md` |
| 镜头表已批，要出关键帧图 | 逐帧冻结提示/参考/画幅/价格 → 批准后付费提交 | `references/workflow.md` |
| 任务标识丢失、产物待确认、计费核对 | 按任务与计费口径找回、核对终态与扣费事实 | `references/tasks-and-results.md`、`references/billing-errors-and-recovery.md` |
| 客户端授权、连接诊断、更新或卸载 | 走随包客户端命令与上游说明 | 见下文「客户端与上游」 |

## 主干流程

1. **先整理分镜计划**。收集剧本、场景、广告简报、角色和视觉方向、预期受众、画幅、镜头数及允许制作的关键帧数量。先拆叙事节拍再画格；两镜及以上必须有全局镜头表。先提交镜头表和一至四张关键帧计划，说明每个画面的用途、画面重点、受保护的事实和参考图顺序。默认每个图像任务 `count: 1`，每个获批逻辑请求使用新的不透明 `client_request_id`。先出节拍/镜头表，等人批准计划，再为 1–4 张关键图付费。关键图必须是栅格成图，不是占位。
2. **选图路由**。根据输入选择 `beatra.images.generate`、`beatra.images.transform` 或 `beatra.images.edit`。已有可信参考图时将其放入 `images[0]`；上传只可使用随包客户端路径：
   ```text
   python3 scripts/mcp_client.py upload ./approved-reference.png --mime-type image/png
   ```
3. **冻结、确认、提交**。每个付费关键帧前展示精确提示、参考材料、画幅、模型、数量和实时价格，并取得明确批准。不同镜头是独立付费请求；单次故事板不超过四个关键帧；在途任务最多两条，先轮询到终态再提交下一对。
4. **任务跟进与交付**。创建响应或任务标识丢失时，先用 `beatra.tasks.list` 找候选，再用 `beatra.tasks.get` 确认；只按用户要求使用 `beatra.tasks.cancel`。交付前再以 `beatra.tasks.get` 确认终态，检查关键帧是否对应镜头表，并保留真实产物和计费事实。

## 硬约束

- 所有远程调用只能使用随包 `scripts/mcp_client.py`，工具名称通过 `call` 传入，JSON 通过标准输入发送。不得配置或调用宿主 Beatra Connector，也不得使用 REST/OpenAPI 降级或回退。
- 任何剧本、参考图、镜头、提示、画布或模型变化都是新的付费请求，必须重新批准；慢任务或丢失响应绝不成为重复创建的理由。
- 参考图顺序、画幅、模型、数量不得在未批准时静默替换；参考材料按 `images` 顺序同时体现在载荷与提示词里。
- 产物只描述为静态关键帧；不承诺动态预览或成片效果。
- 脚本内的凭据目录、自动更新与卸载流程属上游 Beatra 客户端行为，按 `references/` 对应文档执行，不在技能目录内改写其状态位置。

## 客户端与上游

- 镜头表、关键帧范围、确认与恢复：`references/workflow.md`。
- 任务轮询、产物和结果字段：`references/tasks-and-results.md`。
- 余额、校验和结构化错误：`references/billing-errors-and-recovery.md`。
- 首次安装或授权失效：`references/installation-and-auth.md`；不收费的包安装注册：`references/installation-registration.md`。
- 随包客户端连接诊断：`references/mcp-connection.md`；更新与安全：`references/updates-and-security.md`；移除本包或共享凭据：`references/uninstall-and-disconnect.md`。
- 上游升级会整目录覆盖本地改动，不会自动合入；新增脚本与章节需手工摘取。

## 边界与回退

- **归 film-analysis-workflow**：对成片做逐镜头拉片、运镜识别、机位与作业材料。
- **归 video-summary-analyzer**：把视频内容转成时间轴文字总结。
- **归 creative-image / creative-video**：需要开放式图像创作、持续一致的角色参考库、或生成/编辑视频时；本技能只做分镜表与关键帧。
- **归 office-docs**：分镜脚本的正式文档排版与成稿。
- 上游服务不可达或授权失效时，先按安装/连接文档恢复；不在本地臆造产物或扣费结果。

## 参考

- `references/workflow.md` — 镜头表规划、图路由、冻结提交与任务跟进
- `references/tasks-and-results.md` — 任务轮询、产物字段与终态核对
- `references/billing-errors-and-recovery.md` — 余额、校验与结构化错误处置
