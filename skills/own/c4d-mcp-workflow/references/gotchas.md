# 已验证的坑位（实测记录）

以下每条都在 Cinema 4D 2027.1.0 + 适配器 <REDACTED_IP> + Redshift 上实测过。

## 渲染出黑帧

**默认灯光照不亮场景。** `c4d.BaseObject(1036751)` 建出来的 RS Light 默认是
Point 类型、Intensity 1.0（Image 单位）。在 400–500 cm 的距离上几乎不产生照明，
整帧纯黑。必须显式改成面光并提高强度：

| 参数 | id | 说明 |
|---|---|---|
| Type | 10000 | 0 Infinite / 1 Point / 2 Spot / 3 Area / 4 Dome / 5 Photometric IES / 6 Portal / 7 Physical Sun |
| Intensity | 11004 | Image 单位下 1.0 太暗，实测 200 起步可用 |
| Units | 11005 | 0 Image / 1 Lumens / 2 Nits / 3 Watts / 4 Radiance / 5 Candelas / 6 Luminous Exitance |
| Exposure (EV) | 11022 | |
| Color | 11000 | |
| Temperature (K) | 11003 | |
| Area Shape | 11010 | 0 Rectangle / 1 Disc / 2 Sphere / 3 Cylinder / 4 Mesh |
| Size X / Y / Z | 11016 / 11017 / 11018 | 场景单位（cm） |
| Enabled | 906 | |

**渲染相机不会自动用你建的相机。** `doc` 上没有 `GetActiveCamera`（2027 已移除）。
正确做法：

```python
base_draw = doc.GetActiveBaseDraw()
base_draw.SetSceneCamera(camera)
```

`get_document_settings` 的 `active_camera` 和 `viewport_camera.is_scene_camera`
可以确认当前渲染视角。

## 2027 的参数符号变化

| 对象 | 正确写法 | 备注 |
|---|---|---|
| 球体半径 | `c4d.PRIM_SPHERE_RAD` | `PRIM_SPHERE_RADIUS` 不存在 |
| 环面 | `Ring Radius` 1150 / `Pipe Radius` 1151 | `PRIM_TORUS_ORAD` / `PRIM_TORUS_IRAD` 不存在 |
| 环面分段 | `Ring Segments` 1153 / `Pipe Segments` 1152 | |
| 平面 | `PRIM_PLANE_WIDTH` / `PRIM_PLANE_HEIGHT` | |
| 圆柱 | `PRIM_CYLINDER_RADIUS` / `PRIM_CYLINDER_HEIGHT` | |
| 立方体 | `PRIM_CUBE_LEN`（Vector） | |

参数 id 用 `get_entity_description` 查，不要靠猜符号。猜错会抛
`AttributeError`，脚本在出错处中断，已建的对象留在场景里——脚本要写成幂等的
（开头按名字清掉旧对象）。

## 对象缺 Phong 标签会渲染成棱面

`c4d.BaseObject()` 建出来的对象没有 Phong 标签，也不带 field/falloff 设置，
渲染是棱面。菜单和 `create_entity` 会自动补，Python 不会。建完对象立刻补：

```python
obj.Message(c4d.MSG_MENUPREPARE, doc)
```

必须在设置参数**之前**发，因为 MENUPREPARE 会重置参数。只发给对象；发给还没挂到
对象上的标签会让 Cinema 4D 崩溃。

## 贴图标签投影默认是球面

Python 建的 `c4d.TextureTag()` 不写投影参数，未设置时读成第一个枚举项 Spherical，
对象自己的 UV 被忽略。改成 UVW：

```python
tag[c4d.TEXTURETAG_PROJECTION] = c4d.TEXTURETAG_PROJECTION_UVW  # 值 6
```

## 阻塞渲染默认被拒

`render_to_file_blocking` 默认拒绝，拒绝信息里说明可以传 `allow_blocking=true`。
它会冻结 UI 和适配器整个渲染期间。默认用 `start_render` + 轮询 `get_render_status`，
`render_to_file_blocking` 只在「调用返回时文件必须已存在」时用。

## exec_python 的硬限制

- 不能 sleep、wait、同步渲染；不能开模态对话框（`MessageDialog`、`QuestionDialog`）——没人能点。
- 命名空间里有 `c4d`、`doc`、`resolve(handle)`、`handle_for(node)`。
- 撤销要 `undo=true` **并且**每次改动前调 `add_undo_change(node)`；只传标志不记录任何东西。
- `SendModelingCommand` 必须传 `bc=c4d.BaseContainer()`，省略会崩溃。
- 用 `resolve(handle)` 而不是 `doc.SearchObject(name)`——后者会静默返回同名对象里的第一个。

## 材质颜色可能和指定值不一致

实测：指定 `color [1.0,0.78,0.34]` + `metalness 1` 的金属球渲出来是银/铬色；
`[0.85,0.18,0.12]` 的立方体渲成浅粉；`[0.08,0.08,0.1]` 的地面渲成中灰。
可能是灯光强度 200 过曝，也可能是 `surface.color` 没写进对应端口。
**做颜色敏感的场景前先单独渲一帧核对材质颜色**，不要直接信任参数值。

## list_plugins 的 kind/filter 组合可能返回空

`list_plugins(kind="object", filter="redshift")` 实测返回 `total: 0`。
要拿 Redshift 原生类型 id，用 `ping` 的 `render_engine.native_types`：
light 1036751、camera 1057516、environment 1036757、sky 1036754。

## 从 PowerShell 调 MCP 客户端

- 把 JSON 直接当命令行参数传，双引号会被吃掉（`{"kind":"object"}` 变成 `{kind:object}`）。
  改成从文件读：客户端支持 `@args.json`。
- `Set-Content -Encoding UTF8` 在 PowerShell 5.1 会写 BOM，客户端读参数文件要用
  `encoding="utf-8-sig"`。
- 传 `.py` 脚本用 `py <file> [timeout]` 子命令，不要把代码塞进 JSON。

## 其他

- `BaseList2D.GetData` 自 2024.0 起弃用，改用 `GetDataInstance`。
- `ping` 的 `session_id` 变了说明插件重启过（C4D 崩溃），手里的 handle 全部失效，
  未保存的改动丢失。崩溃后场景副本在偏好目录的 `_bugreports` 里。勤用 `save_document`。
- MCP 只在完整 GUI 版可用：c4dpy、Commandline、Team Render、Cineware、Lite 都没有。
- 远程连接需要单独开 `Allow Remote Connections` 并检查 `Whitelisted IPs`；连接不加密。
