---
name: c4d-mcp-workflow
description: 用 Cinema 4D 内置 MCP 服务器（2026.4+）脚本化搭建、打光、做动画并渲染 3D 场景的完整工作流，含 68 个工具全表、Redshift GPU 验证、材质与关键帧坑位、c4dpy 无界面授权修复。当任务涉及 Cinema 4D、C4D、MCP、c4dpy、Redshift、搭建场景、布光、关键帧动画、MoGraph、渲染出图、材质节点，或需要脚本驱动 C4D 时使用。
---

# Cinema 4D 内置 MCP 工作流

## 前提

MCP 服务器内置于 **Cinema 4D 2026.4 及以上**完整版，Windows / macOS 都有，
不需要额外安装组件，也不需要 Node.js。实测环境：Cinema 4D 2027.1.0、
适配器 <REDACTED_IP>、Python 3.11.4。

**MCP 只在完整 GUI 版可用。** c4dpy、Commandline、Team Render 客户端/服务器、
Cineware、Lite 都不行，而且不会有任何提示。

启用（默认关闭，必须手动开）：

1. `Edit > Preferences > MCP`
2. **Server** 页勾选 **Allow MCP Server**
3. **Toolset** 页点 **Select All**（工具组全开）
4. **Security** 页确认 **Allow exec_python Command** 和
   **Allow Python-Bearing Operations** 已勾选（全新安装默认开启）

Preferences 里没有 MCP 页，说明启动时 Python 初始化被安全软件拦截，不是少装组件。

**启动顺序**：先启动 Cinema 4D，再启动 MCP 客户端。客户端通常只在启动时等一小会儿，
首次连接失败不会自动重试。

## 连接

默认端点 `http://127.0.0.1:5556/mcp`（Host / Port 在 Preferences > MCP 里改）。
协议是 Streamable HTTP：

- 请求头：`Content-Type: application/json`、
  `Accept: application/json, text/event-stream`、`Authorization: Bearer <token>`
- 响应可能是 `application/json`，也可能是 `text/event-stream`（SSE），两种都要能解析
- `initialize` 之后要发 `notifications/initialized`
- 响应头里的 `Mcp-Session-Id` 要在后续请求里带回
- 回环地址不要走代理，否则请求会被系统代理吃掉

**令牌**在 C4D 自己的偏好目录里，明文 32 字节：

```
`<C4D 偏好目录>\prefs\mcp\token`（偏好目录的实际路径在
Preferences > MCP 面板底部的 **Open Preferences Folder** 显示）
```

同一目录还有 `audit.log`（每次调用的审计记录）、`tool_descriptions.reference.yaml`
（工具描述参考副本，每次启动重新生成）和 `tool_descriptions.overrides.yaml`
（可编辑的覆盖层，用来按模型调整工具描述）。

**不要把令牌贴到聊天、文档或共享位置。** 客户端从文件读，不要抄写。

### 用本技能自带的客户端

`scripts/mcp_client.py` 只依赖标准库，令牌自动从上面那个文件找（取最新的一个），
可用环境变量 `C4D_MCP_ENDPOINT`、`C4D_MCP_TOKEN_FILE` 覆盖。

```
python scripts/mcp_client.py init                      # 握手，打印服务端说明全文
python scripts/mcp_client.py ping                      # 版本、渲染引擎、原生类型 id
python scripts/mcp_client.py tools                     # 工具名清单
python scripts/mcp_client.py schema <tool>             # 单个工具的完整 schema
python scripts/mcp_client.py call <tool> @args.json    # 调用；参数走文件避免引号被吃
python scripts/mcp_client.py py <script.py> [timeout]  # 把 .py 交给 exec_python
python scripts/mcp_client.py render <out.png> [frame]  # start_render + 轮询到结束
```

从 PowerShell 调用时**参数一律走文件**（`@args.json`）：直接把 JSON 当命令行参数传，
双引号会被剥掉。写参数文件用 `-Encoding ASCII` 或让客户端按 `utf-8-sig` 读
（PowerShell 5.1 的 `-Encoding UTF8` 会写 BOM）。

### stdio 客户端

官方给 stdio 客户端准备了中继脚本，配置由适配器自己写进客户端配置，不要手写：

```
python <C4D安装目录>/resource/mxn_plugins/mcp_adapter/scripts/stdio_relay.py \
    <endpoint-url> --token-file <path>
```

它只用标准库，读 stdin 的 JSON-RPC、POST 到端点、把回复写 stdout。
握手时会等 Cinema 4D 最多 20 秒，之后的调用立即应答。

## 标准流程

1. `ping` — 确认连接，拿 `render_engine`（Redshift）和
   `native_types`（light / camera / environment / sky 的类型 id）、单位。
   `session_id` 变了说明插件重启过，手里所有 handle 失效。
2. `get_document_settings` — 读 fps、帧范围、当前帧、活动相机、分辨率。
3. 建场景 — `create_entity`（带 `material` 字段可顺手加贴图标签），
   参数 id 用 `get_entity_description` 查，不要猜符号。
4. 材质 — 用 `create_entity` 的 `surface`，或 `set_material_surface` 改已有材质。
5. 灯光 — 建 RS Light 后**必须**显式设类型和强度（见下）。
6. 相机 — 建 RS Camera，挂 Target Expression 标签对准目标，
   再 `doc.GetActiveBaseDraw().SetSceneCamera(cam)` 设为渲染相机。
7. 动画 — `list_animation_tracks` → `set_keyframe`（一次一个通道）。
8. 验收 — `render_preview_image` 看构图和灯光，`start_render` 出单帧落盘。
9. 落盘 — `save_document` 勤存；序列帧用 `start_queued_render`。

## 硬约束

- **坐标系**：左手系，+X 右、+Y 上、**+Z 向前**。旋转 `{heading, pitch, bank}` 弧度。
- **句柄**：名字不唯一，用 `list_entities` 返回的完整 handle（`kind` + `path` + `id`）。
  切换文档会让所有 handle 失效。
- **撤销**：`exec_python` 要 `undo=true` **并且**每次改动前 `add_undo_change(node)`；
  只传标志什么都不记录。`set_document_settings`、`save_document`、`open_document`、
  `new_document`、`close_document` 不可撤销。
- **exec_python 禁止**：sleep、wait、同步渲染、模态对话框（没人能点）。
  命名空间里有 `c4d`、`doc`、`resolve(handle)`、`handle_for(node)`。
- **`SendModelingCommand` 必须传 `bc=c4d.BaseContainer()`**，省略会崩溃。
- **实验在副本上做**，不要拿用户正在做的文档试。
- Python 建的对象要补 `obj.Message(c4d.MSG_MENUPREPARE, doc)`（在设参数之前），
  否则没有 Phong 标签，渲染成棱面。

## 必查坑位

完整清单和证据见 `references/gotchas.md`。最容易踩的四条：

1. **默认 RS Light 是 Point + Intensity 1.0**，在几百厘米外照不亮任何东西，整帧纯黑。
   改 Area（Type id `10000` = 3）并把 Intensity（id `11004`）提到 200 起步。
2. **渲染相机要手动设**：`doc` 没有 `GetActiveCamera`，
   用 `doc.GetActiveBaseDraw().SetSceneCamera(cam)`。
3. **2027 参数符号变了**：球体是 `PRIM_SPHERE_RAD`（不是 `PRIM_SPHERE_RADIUS`）；
   环面没有 `PRIM_TORUS_ORAD`/`PRIM_TORUS_IRAD`，用 `Ring Radius` 1150 /
   `Pipe Radius` 1151。脚本要幂等——猜错符号会在中途抛错，已建对象留在场景里。
4. **`render_to_file_blocking` 默认被拒**，会冻结 UI。默认用
   `start_render` + 轮询 `get_render_status`。

另外：Python 建的贴图标签投影默认是 Spherical，要设
`tag[c4d.TEXTURETAG_PROJECTION] = c4d.TEXTURETAG_PROJECTION_UVW`。

## 材质颜色要单独核对

实测指定 `color [1.0,0.78,0.34]` + `metalness 1` 的金属球渲成银/铬色，
`[0.85,0.18,0.12]` 渲成浅粉，`[0.08,0.08,0.1]` 渲成中灰。
可能是灯光过曝，也可能是端口没写对。**颜色敏感的场景先渲一帧核对材质颜色**，
再往下做。

## 确认 GPU 真的被用到

`nvidia-smi` 的利用率采样对短渲染不可靠（4 秒的渲染实测全程读 1%）。
看 Redshift 日志：
`<C4D 偏好目录>\Redshift\Log\Log.Latest.0\log.html`（偏好目录见
Preferences > MCP 底部的 Open Preferences Folder），
确认有 `CUDA init ok`、`Device 1/1 : NVIDIA GeForce RTX 5060 Ti (VMM)`、
OptiX / OIDN 选中同一块卡。

## c4dpy 负责无人值守批处理

MCP 在 c4dpy 里不可用，所以分工是：MCP 交互式搭场景，c4dpy / Commandline 出序列。

c4dpy 首次运行会弹交互式授权菜单，即使 GUI 已授权也一样——因为它用的是
`_p` 后缀的另一个偏好目录，里面没有 `licensetype.prf`。两种修法（持久 / 每次带参数）
和完整用法见 `references/c4dpy.md`。无界面 Redshift 渲染已实测可行。

## 参考文件

| 文件 | 内容 |
|---|---|
| `references/tools.md` | 68 个工具的分组、描述、完整参数表（按需查） |
| `references/materials.md` | 材质创建、surface 键、节点图、着色器、资产库材质 |
| `references/animation-render.md` | 坐标系、关键帧、Target Expression、渲染工具、GPU 验证、验收顺序 |
| `references/gotchas.md` | 已实测的坑位清单（含参数 id 表和证据） |
| `references/c4dpy.md` | c4dpy 授权修复、命令行用法、无界面渲染脚本 |
| `scripts/mcp_client.py` | 标准库 MCP 客户端（init / ping / tools / schema / call / py / render） |

## 自检清单

搭完场景、渲染前逐条确认：

- [ ] `ping` 的 `session_id` 和开始时一致（没重启过）
- [ ] 渲染引擎是预期的那个（Redshift）
- [ ] 相机已经 `SetSceneCamera`
- [ ] 灯光类型和强度显式设过，不是默认 Point 1.0
- [ ] 每个对象都有 Phong 标签（建完发过 MSG_MENUPREPARE）
- [ ] 贴图标签投影是 UVW
- [ ] 材质颜色单独渲一帧核对过
- [ ] 分辨率、帧率、帧范围和交付规格一致
- [ ] 先出单帧预览确认，再出序列
