# 来源与合并口径（provenance）

本族由 3 个历史成员合并为 `skills/doubao/computer-use`，canonical vendor 取 doubao。原目录已整体移入 `archive/作废_<vendor>_<原名>/`，内容未改，需要时可移回。

## 成员去向

| 成员 | 体积 | 去向 |
| --- | --- | --- |
| qianwen / computer-use | 47.1 KB | 主干：观察—定位—动作—复核循环、应用/窗口/桌面发现、动作矩阵、投递回执对照、有界重试与路径切换、收尾协议；Windows 与 macOS 两份正文合并为一套跨平台口径，平台差异在对应动作处标注 |
| doubao / computer-use-automation | 20.5 KB | 整屏归一化坐标约定、已运行应用切换、虚拟桌面（pip/main）口径、剪贴板与等待规则、核验必须读回/复核用户可见结果的要求，并入 `app-and-window.md`、`input-and-shortcuts.md`、`SKILL.md` |
| doubao / general-computer-use | 29.2 KB | 可访问性树状态维护（完整/增量）、窗口选择与恢复、覆盖窗口与拖拽遮挡、焦点/选区/控件值语义、应用清单与绑定跟随规则，并入 `app-and-window.md`、`input-and-shortcuts.md`、`native-dialogs.md`、`troubleshooting.md` |

## 未随成品携带的内容

- qianwen 成员的 `references/app-instructions/`（单应用补充指引与清单）属宿主在应用状态返回时下发的补充资源，不是静态技能文件；成品不内置单应用指引，运行时以宿主返回为准。
- 各成员绑定的具体后端工具名（结构化 GUI 工具、AX 脚本会话等）以当前宿主 schema 为准；成品不写死某一工具名。

## 上游覆盖风险

- qianwen、doubao 系镜像随其应用升级整目录覆盖，不会自动合入本族；升级后需手工摘取新增动作、回执与章节，并在本文件追加记录。
- 平台控件树、权限模型与快捷键随系统版本变化；执行时以当前宿主能力回执为准。
