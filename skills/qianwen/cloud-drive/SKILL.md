---
name: cloud-drive
description: 云盘文件管理与资源下载：夸克网盘与微云的浏览、上传、下载、分享链接与转存、批量搬运、重命名，以及通用下载器的断点续传、限速与大小/哈希校验。当用户说云盘、网盘、夸克网盘、quark、微云、weiyun、上传到网盘、保存到网盘、网盘下载、分享链接、提取码、转存、网盘搜索、批量搬运、移动网盘文件、网盘改名、下载资源、断点续传、限速下载、校验文件大小或哈希时使用。触发词：云盘、网盘、夸克网盘、微云、上传、下载、分享链接、转存、提取码、share、saveas、upload、download、网盘整理、批量重命名、resource-download、quarkclouddrive、weiyun、断点续传、限速、哈希校验。
---

# cloud-drive 云盘与下载

覆盖两家网盘（夸克网盘、微云）的文件管理，以及与网盘无关的通用资源下载与校验。
网盘操作通过各平台官方 CLI / MCP 通道完成；凭据由运行时登录流程保管，
本技能目录不存放、不读写 token、cookie、`.env` 等任何凭据文件。

## 路由

| 用户意图 / 信号 | 先做 | 参考 | 入口 |
|---|---|---|---|
| 浏览网盘、上传、下载网盘文件 | 确认平台（夸克 / 微云）→ 检查登录态 → 调对应命令 | `references/quark-drive.md`、`references/weiyun.md` | `scripts/quark-drive.cjs`、微云 MCP |
| 分享链接、提取码、转存到网盘 | 解析分享 → 列出内容 → 确认后转存 | `references/share-and-permissions.md` | `quark-drive.cjs share / saveas`、微云 MCP |
| 批量搬运、归类、批量改名与撤回 | 出批次清单 → 确认后执行 → 保留撤销批次 | `references/quark-drive.md` | `organize` / `move` / `rename` |
| 通用资源下载（断点、限速） | 用下载器取 URL → 续传/限速 → 完成后校验 | `references/download.md` | `scripts/download.py` |
| 校验文件大小 / 哈希 | 比对期望大小与 sha1 / md5 | `references/verify.md` | `scripts/verify.py` |

## 平台入口

### 夸克网盘（Node CLI）

```bash
node scripts/quark-drive.cjs <command> [options]
```

- 运行前提：Node.js ≥ 16。命令清单可跑 `node scripts/quark-drive.cjs --help`。
- 首次使用先走登录（`login`）；登录态由 CLI 运行时保管，不在技能目录落盘凭据。
- 公共参数 `--session-input`、`--session-id` 按宿主会话透传；详见 `references/quark-drive.md`。

### 微云（MCP 通道）

- 通过微云 MCP 服务调用 `weiyun.*` 工具（列表、分类拉取、上传、下载、分享、
  改名、建目录、移动等），工具清单与字段见 `references/weiyun.md`。
- 上传前在本地用 `scripts/gen_block_info_list.py` 计算分块哈希参数；
  token 由调用方在 MCP 调用时当场提供，不写进脚本与技能目录。

## 主干流程

1. **判平台**：用户点名夸克走 CLI；点名微云走 MCP；只说“网盘”时先确认是哪家。
2. **查登录态**：未登录先引导登录；无凭据环境如实记录“未执行及原因”，不假装成功。
3. **列清单**：浏览 / 搜索 / 解析分享后，先把文件清单与目标位置呈现给用户。
4. **确认后执行**：上传、转存、搬运、改名等写操作以用户确认为前提；批量操作保留批次以便撤回。
5. **下载与校验**：通用下载走 `download.py`（断点续传、限速）；完成后按
   `verify.md` 比对大小与哈希，校验不过不交付。

## 硬约束

- 不读取、不复制、不落盘任何凭据文件（token / cookie / `.env` / `auth.json` / 密钥）。
- 网盘内的删除、永久清理须独立确认；默认优先保留可撤回的批次操作。
- 分享链接的提取码由服务端返回，不由调用方编造；私密链接需连同提取码一并告知用户。
- 下载只负责取给定 URL 的文件；不解析网页、不嗅探页面资源。
- 脚本内路径锚定库根；用户提供的本地目录与 URL 作为运行时参数传入。

## 边界与回退

- **不做网页抓取 / 全网找资源**：页面解析、候选发现交 browser-automation 族；本技能只下载已确定的 URL。
- **不做本地文件清理、整理、改名**：交 file-ops 族；本技能处理网盘侧与下载落地。
- 无 Node 运行时或未登录夸克：记录环境缺失原因，不强行安装、不伪造命令输出。
- 微云 MCP 不可达时，如实报告通道错误，不降级为网页操作。

## 参考

- `references/quark-drive.md` — 夸克 CLI 命令分组、上传续传、整理与改名撤回、结果字段
- `references/weiyun.md` — 微云 MCP 工具清单、上传两阶段协议与哈希参数
- `references/download.md` — 断点续传、限速、重试与落地命名规则
- `references/share-and-permissions.md` — 分享创建、详情解析、转存与权限口径
- `references/verify.md` — 大小与 sha1/md5 校验口径、失败处理
