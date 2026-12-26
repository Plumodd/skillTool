# 微云 MCP 通道

> 读它之前：已确认用户用的是微云；读它之后：通过 MCP 调用 `weiyun.*` 工具，
> 上传参数先用 `scripts/gen_block_info_list.py` 在本地算好。

## 服务与凭据

- MCP 服务为 Stateless HTTP 模式；token 由调用方在每次 MCP 调用时当场提供，
  不落盘、不写进技能目录。本技能不读取、不复制任何已保存凭据。
- 工具清单以 MCP 服务实际返回为准；下表为能力分组。

## 工具分组

| Tool | 功能 |
|---|---|
| `weiyun.list` | 目录列表，分页、排序，可按目录/文件过滤 |
| `weiyun.list_by_category` | 按文档/图片/视频等分类分页拉取，支持版本续拉 |
| `weiyun.download` | 批量获取文件 HTTPS 下载链接 |
| `weiyun.delete` | 批量删除（回收站或彻底删除，须独立确认） |
| `weiyun.upload` | 两阶段上传：预上传 → 分片上传，支持秒传 |
| `weiyun.gen_share_link` | 生成分享外链，可设分享密码 |
| `weiyun.rename_file` / `weiyun.rename_dir` | 改名文件 / 目录 |
| `weiyun.create_dir` | 创建文件夹 |
| `weiyun.move_dir` / `weiyun.move_file` | 移动目录 / 文件 |
| `check_skill_update` | 技能版本检查更新 |

## 上传协议

1. **本地算哈希**：`python scripts/gen_block_info_list.py <文件路径>`，
   输出 `file_sha`、`file_md5`、`block_sha_list`、`check_sha`、`check_data`
   与预上传 JSON 片段。哈希在客户端完成，服务端不接收原始文件算哈希。
2. **预上传**：把文件名、大小、`file_sha`、`file_md5`、`block_sha_list`、
   `check_sha`、`check_data` 传入 `weiyun.upload`；`file_exist=true` 即秒传完成。
3. **分片上传**：未秒传时用预上传返回的 `upload_key`、`channel_list`、`ex`
   循环传片；状态 `1` 继续、`2` 完成、`3` 等待其他通道。`upload_key` 与 `ex`
   为不透明字符串，原样传递，不做编解码。

## 分块常量与派生

- `BLOCK_SIZE = 524288`（512 KB）。
- `lastBlockSize = file_size % BLOCK_SIZE`，为 0 时取 `BLOCK_SIZE`。
- `checkBlockSize = lastBlockSize % 128`，为 0 时取 `128`。
- 非最后块取 SHA1 内部状态（小端序）；最后一块为标准 SHA1（大端序）。

## 常见错误码

| 错误码 | 说明 |
|---|---|
| -6014 | 空间不足 |
| -20001 | SHA1 校验错误 |
| -44001 | 参数无效 |
| -44003 | 权限不足 |
| -44010 | 文件名过长 |
| -89001 | 分片 SHA 校验失败 |

## 边界

- 腾讯文档类型文件由服务端过滤，不出现在列表中。
- 删除走回收站还是彻底删除须向用户说明并确认；不默认彻底删除。
