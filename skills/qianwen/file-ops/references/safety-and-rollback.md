# 安全前置与回滚

> 读它之前：任何清理 / 整理 / 改名 / 移动准备执行前；读它之后：按本文件的守卫、
> 暂存与 manifest 协议操作。

## 强制顺序

1. **清单**：dry-run 输出候选，`applied: false`。
2. **确认**：清单完整呈现给用户，取得明确授权；含糊回复继续追问，不视为同意。
3. **可恢复**：默认进暂存区，不永久删除。
4. **留痕**：manifest 记录逐项操作与状态，执行后复核。

## 守卫范围（命中即跳过）

### 系统根目录

`Windows`、`Program Files`、`Program Files (x86)`、`ProgramData`、
`Boot`、`EFI`、`Recovery`、`PerfLogs`、`$Recycle.Bin`、
`System Volume Information`、`Windows.old`、`Documents and Settings`
等跨版本稳定系统根；以及盘符根目录本身。

### 个人数据目录本级

`Desktop`、`Documents`、`Downloads`、`Pictures`、`Videos`、`Music`、
`Contacts`、`Favorites`、`OneDrive` 等目录本级不做递归删除；
其下用户点名的具体子目录可另行处理。

### 敏感组件与凭据

- 缓存目录下的 `cookies`、`sessions`、`databases`、`local storage`、
  `indexeddb`、`login data`、`history`、`extensions`、`sync data`、
  `web data`、`application support`。
- `.env*`、`token*`、`cookie*`、`credentials*`、`secret*`、`password*`、
  `auth*`、`.key`、`.pem`、`.pfx`、`.p12`、`.keystore`。

### 链接与特殊文件

符号链接、junction、重解析点、离线/云占位文件不跟随、不递归。

## 暂存区

- 位置：待处理根目录下 `.file-ops-staging/`（隐藏目录）。
- 被处置项按日期子目录移入；原件可从暂存区还原。
- 暂存区自身不参与整理、清理与改名。

## Manifest 字段

| 字段 | 含义 |
|---|---|
| `schema` | 固定 `file-ops.manifest/v1` |
| `plan_id` | 本轮计划 ID（时间戳） |
| `root` | 显式传入的待处理根目录 |
| `operation` | cleanup_staging / organize_move / organize_copy / rename |
| `items[].src` | 原路径 |
| `items[].dst` | 暂存或目标路径 |
| `items[].action` | move / copy / rename / stage |
| `items[].status` | planned / staged / moved / copied / renamed / missing / restored |

## 回滚步骤

1. 定位本轮 manifest（清单 JSON，路径在脚本输出的 `manifest` 字段）。
2. 调用回滚逻辑：按清单把 `staged` / `moved` 的项移回 `src` 原位置。
3. 还原后逐项核对存在性；缺失项标记 `restore_missing` 并报告。
4. 回滚不删除暂存区副本，确认无误后再由用户决定是否清空。

## 路径纪律

- 待处理根目录必须由调用方显式传入；脚本不展开用户主目录，不使用库外默认路径。
- 路径必须落在显式根目录内；越界路径直接跳过。
- 不凭目录名、stdout 摘要重建处置路径；执行只认清单内的精确路径。
