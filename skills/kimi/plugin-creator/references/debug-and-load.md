# 本地调试、加载与报错排查

> 读这份之前：插件骨架与清单已生成。本文件覆盖校验门、版本缓存、重装验证与常见报错。

## 1. 校验门

注册/交付前必须跑对应方言的校验脚本，0 错误才继续：

```bash
# Kimi 方言
python3 scripts/validate_plugin.py <plugin-dir>
# Codex 方言
python3 scripts/validate_codex_plugin.py <plugin-dir>
```

- 校验项：必填字段、semver、组件路径、图标存在性、残留 TODO 占位、清单 schema 形状。
- 注册脚本内置强制校验门：`register_personal.sh/.py`、`create_plugin.py --with-register` 都会先跑校验，0 错误才注册；唯一绕过方式是显式 `--skip-validate`（需说明理由）。
- 校验脚本自身崩溃也算失败，先修脚本/环境，不能跳过校验硬注册。

## 2. 改源码后让改动生效

### Kimi 方言

- 只改 `SKILL.md` 正文或脚本源码：直接改文件，然后 bump 版本：

```bash
python3 scripts/cachebuster.py <plugin-dir>
```

  版本改写为 `<base>+local.<时间戳>`，不污染正式 semver；用户在 Personal 标签点“更新”即可，无需重新注册。

- 改元数据（displayName/description/icon/keywords/MCP URL）：用 `update_plugin.py` 一步完成改字段、bump 版本、重新注册：

```bash
python3 scripts/update_plugin.py <plugin-dir> --display-name "<新名>" \
  [--description ...] [--icon-url <已核验图标>] [--market <market>]
```

  非 personal 市场的插件必须显式传 `--market`，否则条目落到 personal、原市场条目残留。

### Codex 方言

- 迭代已有本地插件时，先用 `read_marketplace_name.py` 读取市场名：

```bash
python3 scripts/read_marketplace_name.py [--marketplace-path <path>]
```

- 刷新版本缓存后缀：

```bash
python3 scripts/update_plugin_cachebuster.py <plugin-path>
# 可选：--cachebuster <token>，默认 UTC 时间戳
```

  保留版本前缀（`+` 之前部分），后缀统一为 `<base>+codex.<cachebuster>`；不要靠递增数字版本号触发重装。

- 重装：`codex plugin add <plugin-name>@<marketplace-name>`；默认 personal 市场由宿主隐式发现，不需要 `codex plugin marketplace add`。
- 重装后提示用户开新会话测试，新技能与工具才会被加载。

## 3. 读回验证

Kimi 注册完成后，注册脚本会回读市场条目核对 id / 版本 / 源路径：

- 核对通过：打印 `verified -> ...`。
- 核对失败：如实告警，提示用户到 Personal 标签确认条目存在；不伪造成功。
- 源路径以市场条目 `sourcePath` 指向的**源目录**为准；已安装目录是守护进程整包复制的托管副本，不要直接改它。

## 4. 迭代红线

- 只改源目录，不碰已安装目录里的托管副本；直接改副本会在下次“更新”时被整包覆盖。
- 日常更新禁止 `create_plugin.py --force`：`--force` 按标志重建清单、未传字段重置默认值，并覆盖技能桩正文，已写内容会丢；它只用于推倒重来。
- “改名”改的是 `interface.displayName`（`--display-name`），清单 `name` 是插件 ID，不是展示名；改 ID 等于新建插件，旧条目会残留。
- 找不到源目录时先查市场条目记录，不要在安装目录里改。

## 5. 常见报错排查表

| 症状 | 根因 | 处置 |
|---|---|---|
| 校验报缺必填字段 | 清单未填真实值 | 补齐 `name/version/description/author.name` 及必需 interface 字段后重跑校验 |
| 校验报残留 TODO | 桩文件占位未清 | 清空所有 `[TODO: ...]` 与 `TODO_` 占位，再校验 |
| 校验报资源路径不存在 | 图标/截图路径失效 | 把真实文件放进 `./assets/` 或插件根，修正相对路径 |
| 校验报版本格式错 | 非 semver | 改为 `X.Y.Z`；本地迭代用 `+local.*` / `+codex.*` 后缀 |
| `PLUGIN_ID_CONFLICT` | ID 被安装路径（非市场渠道）占用 | 引导用户先在 Installed 标签卸载同名插件，再重新注册 |
| 注册后市场里看不到 | 未点 ＋ 安装 / 看错标签 | 先确认已在 Personal 标签点 ＋；守护进程热重载，无需重启客户端 |
| 改了源码但不生效 | 只改了安装副本 / 版本号没变 | 回到源目录修改，bump 版本后点“更新”或重装 |
| 非 personal 市场更新后旧条目残留 | 未传 `--market` | `update_plugin.py --market <market>` 重新注册 |
| MCP 服务不可用 | 命令不在 PATH / 依赖缺失 / 后端不可用 | 核对 command 在 PATH 上、依赖可安装；本地 stdio 服务给出安装方式；远程 URL 可连通 |
| 导入的 MCP 配置带凭据 | 凭据未迁移 | URL 去 userinfo/query，敏感值改 `${VAR}` 占位，安装后由用户重配 |
| 权限/许可证扫描命中 | 命中受限措辞或厂商信号 | 进入待审阅桶；用户确认有权后再加 `--confirm-rights` 重试，不代用户确认 |
| 市场条目写不进去 | 缺少写权限 | 先请求写市场文件的批准；用户倾向自己写时，给出准确脚手架命令，从校验步骤继续 |

## 6. 交付前自检

- [ ] 对应方言校验 0 错误
- [ ] 清单无 TODO、假 URL、坏图标、明文凭据
- [ ] 版本号与改动匹配，缓存后缀已刷新
- [ ] 含 setup.sh / 钩子的插件已列给用户审阅
- [ ] 交付说明只给自然语言用法示例，不把内部 CLI 命令清单丢给用户
