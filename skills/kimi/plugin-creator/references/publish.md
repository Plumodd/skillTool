# 打包发布与市场条目

> 读这份之前：插件已通过本地校验（见 `debug-and-load.md`）。本文件说明市场条目规范、策略默认值、资源要求与交付链接。

## 1. 市场条目结构（Codex 方言）

`marketplace.json` 顶层：

```json
{
  "name": "personal",
  "interface": { "displayName": "Personal" },
  "plugins": [
    {
      "name": "plugin-name",
      "source": { "source": "local", "path": "./plugins/plugin-name" },
      "policy": { "installation": "AVAILABLE", "authentication": "ON_INSTALL" },
      "category": "Productivity"
    }
  ]
}
```

- `plugins[]` 数组顺序即宿主界面渲染顺序；新条目默认追加，用户未要求重排不要乱动顺序。
- `displayName` 属于顶层 `interface`，不属于单个 `plugins[]` 条目。
- `source.path` 相对市场根；个人与仓库市场统一用 `./plugins/<plugin-name>` 相对写法。

## 2. 策略取值（每条都必须写全）

| 字段 | 允许值 | 新条目默认 |
|---|---|---|
| `policy.installation` | `NOT_AVAILABLE` / `AVAILABLE` / `INSTALLED_BY_DEFAULT` | `AVAILABLE` |
| `policy.authentication` | `ON_INSTALL` / `ON_USE` | `ON_INSTALL` |
| `category` | 展示分类桶 | `Productivity` |

- 只有用户显式指定其他允许值时才覆盖默认。
- `policy.products` 是产品覆盖项，省略；除非用户明确要求按产品门控。
- 新建市场文件时，顶层写 `name`、`interface.displayName` 和空 `plugins` 数组，再加入第一条。

## 3. 市场位置与安装

- 个人市场：默认由宿主隐式发现；不要为默认个人市场渠道执行 `marketplace add`。
- 仓库/团队市场：仅当用户明确要求该目的地时，通过 `--path` 与 `--marketplace-path` 显式指定；该市场路径不会被隐式发现，需先 `codex plugin marketplace add <市场根路径>` 安装，再给重装命令。
- `--marketplace-name` 只用于默认 `personal` 名称已被占用、需要新建另一个市场文件的例外场景；已有市场文件不要用它原地改名。
- 指定了非默认市场路径时，先确认该市场已安装，再给重装指令。

## 4. 图标与截图资源

- Kimi：图标按文件名约定放在插件根（`icon.png/jpg/jpeg/svg/webp`，≤256 KiB）；清单 `interface.iconUrl` 保留给本地插件展示。找不到合适图标可留空，宿主回退默认图标，不要编造 URL。
- Codex：`composerIcon` / `logo` / `logoDark` 指向插件内真实文件；`screenshots` 必须是 `./assets/` 下的 PNG，路径相对插件根。
- 资源只放真实文件；校验会核对路径存在性。

## 5. 交付链接

### Kimi 方言

- 注册类命令的 CLI JSON 输出带 `link` 字段（`kimi-work://plugin?id=<id>`）；最终答复按 Markdown 链接给出：`Plugin link: [<displayName>](kimi-work://plugin?id=<id>)`，并附一句“点击打开插件详情”。
- 链接必须取自脚本/CLI 输出，不要自行拼装；`cachebuster.py` 路径也会打印插件链接。
- 批量场景的链接从注册报告 `registered[].link` 取，不按名字猜测；只引用标准输出里出现过的示例链接。

### Codex 方言

- 生成市场条目后，最终答复给应用内交接：`View <normalized plugin name>` 与 `Share <normalized plugin name>` 两个 Markdown 链接。
- View 深链：`codex://plugins/<normalized name>?marketplacePath=<marketplace.json 绝对路径>`；Share 同 URL 加 `&mode=share`。
- 路径段与查询值按需 URL 编码；不要加 `pluginName` / `hostId` 查询参数（宿主点击后自行推导）。
- 未创建或更新市场条目时，不要输出这两个链接。

## 6. 发布前检查

- [ ] 对应方言校验 0 错误
- [ ] 市场条目含 `policy.installation`、`policy.authentication`、`category`
- [ ] 条目 `name` 与目录名、清单 `name` 一致
- [ ] 图标/截图路径真实存在
- [ ] 未提交凭据、TODO 占位、假 URL
- [ ] 交付说明用自然语言请求示例（3–5 条），不贴内部 CLI 命令清单
- [ ] 含 `setup.sh` / 钩子的插件已提示用户先审阅
