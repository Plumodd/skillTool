# 夸克网盘 CLI

> 读它之前：已确认用户用的是夸克网盘；读它之后：用 `scripts/quark-drive.cjs` 分组调用。

## 运行前提

- Node.js ≥ 16；命令帮助：`node scripts/quark-drive.cjs --help`。
- 首次使用先 `login`；登录态由 CLI 运行时保管，技能目录内不出现凭据。
- 公共参数：`--session-input <当前会话输入>`、`--session-id <会话标识>`，
  同一对话内复用；`--verbose` 仅诊断用。

## 命令分组

| 分组 | 命令 | 说明 |
|---|---|---|
| 账号 | `login` / `unauthorize` / `logout` / `get-user-info` / `subscribe-vip` | 登录授权、解除授权、查看信息、会员开通链接 |
| 浏览检索 | `browse` / `search` | 列目录、按关键词搜网盘文件；browse 的 JSONL 默认写当前工作目录 `browse` 子目录 |
| 上传 | `upload <路径...> [--parent-fid <fid>]` | 多路径上传，文件夹递归；秒传在结果 `instantUpload` 标识 |
| 上传续传 | `upload list [--state]` / `upload resume --record-id <id>` / `upload delete --record-id <id>` | 持久化任务列表、恢复、删除记录；中断会自动存断点 |
| 下载 | `download` | 下载网盘文件到本地 |
| 目录管理 | `create-folder` / `move <fids...>` | 建目录、移动文件 |
| 整理 | `organize` / `organize-copy` / `organize-move` / `file-organize` | 整理任务校验、执行、恢复与撤回；复制与移动分开确认 |
| 改名 | `rename` / `rename-revert` | 按确认批次批量重命名；按原批次整批撤销 |
| 智能能力 | `summary` / `qa` | 文件内容总结、基于文件的知识问答 |

## 上传要点

- 目标目录未明确时，**不要**自行补 `--parent-fid`（`"0"` 才是根目录）；
  用户明确说“传到根目录”才传 `"0"`。
- 进度行 `type: progress` 给汇总字节与百分比；子任务终态 `type: list`；
  最后一行 `type: result`。部分失败保留已成功文件，不自动整批重传。
- 空间不足 / 单文件超限等错误码以服务端返回为准；不凭容量值自行生成会员话术。

## 结果展示规则

- 每次命令执行后读取最终 `result.notice.text`；非空时在业务结果后另起一段
  原样展示，不省略、不概括、不改写。
- 私密链接提取码从 `data.passcode` 读取；会员提示中的链接按原文渲染为可点击
  蓝链，环境不支持时展示完整原始 URL，不放进代码块。
- `fullPath` 为空或不含 `/` 时，只说“已上传到夸克网盘”，禁止说“根目录”。

## 边界

- CLI 内的总结 / 问答只作用于网盘内已有文件；不替代本地文档处理技能。
- 卸载属不可逆操作，调用前须二次确认；本技能不把卸载脚本写进执行流程。
