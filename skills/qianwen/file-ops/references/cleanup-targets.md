# 清理目标判定口径

> 读它之前：已确认待处理的具体目录；读它之后：用 `scan_cleanup.py` 出候选清单。

清理只在调用方显式传入的根目录内进行。判定依据是**高置信的目录名、后缀与年龄**，
不读取文件内容，也不让模型凭目录名猜价值。

## 候选类别

| 类别 | 判定依据 | 默认处置倾向 | 确认级别 |
|---|---|---|---|
| 缓存 | 位于可再生缓存目录名内（cache / caches / __pycache__ / node_modules / .venv / tmp / temp / logs 等） | 可再生，建议清理 | 整类确认 |
| 临时文件 | 后缀 `.tmp` `.temp`，且超过最小年龄门槛 | 建议清理 | 整类确认 |
| 下载残留 | 后缀 `.crdownload` `.part` `.partial` `.download` `.aria2` `.opdownload`，至少 1 天未修改 | 未完成下载，建议清理 | 整类确认 |
| 大文件 | 体积 ≥ `--large-mb` 阈值（默认 200 MB） | 只列清单，逐项判断价值 | 逐项确认 |
| 陈旧文件 | 修改时间 ≥ `--stale-days`（默认 180 天） | 可能仍有价值，需人工确认 | 逐项确认 |
| 可恢复备份 | 后缀 `.bak` `.old` `.blend1` | 归入陈旧/备份类，不默认删除 | 逐项确认 |

## 缓存内的敏感组件（即便在缓存目录下也跳过）

`cookies`、`sessions`、`databases`、`local storage`、`indexeddb`、
`login data`、`history`、`extensions`、`sync data`、`web data`、
`application support`：可能包含账号状态、会话与站点数据，不能因为上级叫
Cache 就判为可再生。

## 年龄与阈值

- 下载残留最小年龄 1 天，避免把仍在进行中的下载列为候选。
- 临时/缓存文件默认不设最小年龄门槛；跨大目录扫描时可加 `--min-age-days` 收紧。
- 大文件阈值是内部筛选口径，面向用户只展示文件名、大小、位置与描述，
  不暴露内部默认阈值数字。

## 不进入清单的内容

- 凭据与敏感文件：`.env*`、token/cookie/credentials/secret/password/auth 命名、
  `.key` `.pem` `.pfx` `.p12` `.keystore`。
- 系统目录、受保护应用布局、个人数据目录本级（见 `safety-and-rollback.md`）。
- 符号链接、junction、重解析点、云占位文件。

## 呈现要求

- 去重项必须说明**保留哪一份**；缓存是不可恢复清理，需独立明确确认，
  不与普通文件的回收站流程合并。
- `reclaimable_bytes_estimate` 是方案估算值；执行后只统计实际成功并校验存在的项，
  未测量文件系统可用空间差值时，不得宣称“已释放 X 空间”。
