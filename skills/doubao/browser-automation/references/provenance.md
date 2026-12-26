# 来源与合并口径（provenance）

本族由 10 个历史成员合并为 `skills/doubao/browser-automation`，canonical vendor 取 doubao。原目录已整体移入 `archive/作废_<vendor>_<原名>/`，内容未改，需要时可移回。

## 成员去向

| 成员 | 体积 | 去向 |
| --- | --- | --- |
| doubao / browser-use | 63 KB | 主干：观察—定位—动作—复核循环、观察 API、定位/坐标约定、接管规则、站点研究口径；与 browser-use-automation 为同一份内容，只保留一套 |
| doubao / browser-use-automation | 63 KB | 与上者重复，未重复保留；规则并入本族 SKILL.md 与各 references |
| qianwen / browser-agent | 5626 KB | 可执行脚本包保留在 `scripts/browser_agent/`；5.0 MB 内嵌 node_modules 压缩包作为缓存依赖删除；步数规划、任务描述规范、中断续跑、风险确认规则并入 `forms-and-flows.md`、`auth-and-session.md`、`mcp-and-scripts.md`；脚本默认路径改为锚定技能内 `.var/` |
| quark / browser-pack | 533.7 KB | 站点别名与场景数据保留在 `assets/data/`（sites.json、scenarios.json）；登录墙/验证墙/支付墙判定、诚信考试边界、风险拦截口径并入 `auth-and-session.md`、`forms-and-flows.md`；其余按站点的流程长文未随成品携带，原件在归档 |
| kimi / in-app-browser | 12 KB | 动作清单、标签身份、对话框/等待/截图等口径并入 `navigate-and-extract.md`、`troubleshooting.md` |
| qoder-cn / ego-browser | 43.5 KB | 清理 cookie/缓存/存储的风险提示并入 `troubleshooting.md`；面向外部 ego-lite 应用的安装说明与站点示例脚本未随成品携带（依赖外部应用安装，不符合库内自包含口径） |
| own / ego-browser | 43.6 KB | 与 qoder-cn 份重复，未重复保留 |
| trae / agent-browser | 76.2 KB | 命令行后端动作族、会话/状态复用、超时与对话框排查并入 `mcp-and-scripts.md`、`auth-and-session.md`、`troubleshooting.md`；模板脚本未随成品携带 |
| quark / browser-history-lookup | 77.5 KB | 检索脚本保留在 `scripts/history-lookup/`；入参、模式决策、时间窗口、交付契约并入 `browser-data.md` |
| kimi / kimi-webmcp | 9.4 KB | WebMCP 枚举/调用/不可信数据/等待人工/结果状态口径并入 `mcp-and-scripts.md` |

## 上游覆盖风险

- qianwen、quark、kimi、trae、qoder-cn、own 系镜像随其应用升级整目录覆盖，不会自动合入本族；升级后需手工摘取新增脚本与章节，并在本文件追加记录。
- `scripts/browser_agent/` 中部分模块依赖宿主提供的通道、浏览器后端与能力接口；脱离原宿主运行时，这些模块只作为逻辑参考，不保证独立可执行。
- 站点规则（价格、登录策略、表单结构）会随站点改版失效；执行时以当前页面观察为准。
