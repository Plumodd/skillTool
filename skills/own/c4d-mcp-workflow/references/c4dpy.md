# c4dpy 无界面

c4dpy 是随 Cinema 4D 发布的独立 Python 解释器，本质是一个**没有 GUI 的 Cinema 4D 实例**：
能加载文件、建场景、保存、启动渲染、跑插件；不能读视口内容、不能开对话框。

**MCP 在 c4dpy 里不可用**（Maxon 官方 FAQ 明确：MCP 需要用户界面，只在完整版应用里跑；
Commandline、Team Render 客户端/服务器、c4dpy、Cineware、Lite 都不行）。
所以分工是：MCP 负责交互式搭场景，c4dpy / Commandline 负责无人值守批处理。

## 授权：首次运行会弹交互菜单

```
Enter the license method:
  1) Maxon App
  2) Maxon Account
  3) Maxon License Server
  4) RLM
  Q) Quit
Please select:
```

即使 GUI 版已经通过 Maxon App 授权，c4dpy 仍然会弹这个菜单。原因是 c4dpy 用的是
**另一个偏好目录**：GUI 用 `Maxon Cinema 4D <版本>_<hash>`，c4dpy 用
`Maxon Cinema 4D <版本>_<hash>_p`。授权类型文件 `licensetype.prf` 只写在 GUI 那个目录里。

### 修法一（推荐，持久）：把 licensetype.prf 复制给 `_p` 目录

```powershell
Copy-Item "$env:APPDATA\Maxon\Maxon Cinema 4D 2027_C7F976AA\licensetype.prf" `
          "$env:APPDATA\Maxon\Maxon Cinema 4D 2027_C7F976AA_p\licensetype.prf"
```

实测：复制后 `c4dpy.exe 脚本.py` 不带任何参数直接跑通。

### 修法二（每次都要带）：g_licenseModel 参数

```
c4dpy.exe g_licenseModel=LICENSEMODEL::MAXONAPP 脚本.py
```

**必须是等号形式、不能带横杠。** 实测：

| 写法 | 结果 |
|---|---|
| `g_licenseModel=LICENSEMODEL::MAXONAPP` | 正常退出 |
| `-g_licenseModel LICENSEMODEL::MAXONAPP` | 仍弹菜单并挂住 |
| `脚本.py -g_licenseModel LICENSEMODEL::MAXONAPP`（参数在脚本后） | 仍弹菜单并挂住 |

可选值：`LICENSEMODEL::MAXONAPP`、`LICENSEMODEL::MAXONACCOUNT`、`LICENSEMODEL::RLM`、
`LICENSEMODEL::LICENSESERVER`。MAXONACCOUNT 需要配合 `-g_licenseUsername` /
`-g_licensePassword`（凭据不要写进脚本或配置文件）。

**这个参数不持久化**：官方手册说后续运行不再弹菜单，实测不带参数仍然弹。

### 不要用的办法

- 管道 / 重定向标准输入喂 `1`：c4dpy 读的是控制台，喂不进去，会一直挂住。
- 手工改 `licensetype.prf` 里的字节：文件是 Maxon 的二进制容器格式，别手改。

## 已知首启卡死（2025.3.0）

官方手册记录 2025.3.0 有首次运行无限卡死的问题，绕过办法是加
`g_disableConsoleOutput=false`，只需一次。2027.1.0 上实测加这个参数也能跑通，
但单独加它不解决授权菜单。

## 用法

```
c4dpy.exe 脚本.py          # 第一个无名单数参数是脚本
c4dpy.exe -c "print(1)"    # 执行代码字符串
c4dpy.exe -m ensurepip     # 按模块执行
c4dpy.exe -V               # Python 版本
```

注意：c4dpy 里**没有** Script Manager 的全局变量 `op` / `doc`，要自己
`documents.BaseDocument()` 或 `documents.LoadDocument(...)`。

## 无界面渲染（已实测可行）

```python
import c4d
from c4d import documents

doc = documents.BaseDocument()
cube = c4d.BaseObject(c4d.Ocube)
doc.InsertObject(cube)

camera = c4d.BaseObject(1057516)          # RS Camera，id 来自 ping 的 native_types
camera.SetRelPos(c4d.Vector(300, 300, 300))
doc.InsertObject(camera)
target = c4d.BaseTag(c4d.Ttargetexpression)
target[c4d.TARGETEXPRESSIONTAG_LINK] = cube
camera.InsertTag(target)
doc.GetActiveBaseDraw().SetSceneCamera(camera)   # 必须设，否则渲染视角不对

light = c4d.BaseObject(1036751)           # RS Light
light.SetRelPos(c4d.Vector(-200, 300, 200))
light[10000] = 3                          # Area
light[11004] = 200.0                      # Intensity
doc.InsertObject(light)

render_data = doc.GetActiveRenderData()
render_data[c4d.RDATA_XRES] = 320
render_data[c4d.RDATA_YRES] = 180
render_data[c4d.RDATA_RENDERENGINE] = 1036219   # Redshift

bitmap = c4d.bitmaps.BaseBitmap()
bitmap.Init(320, 180)
result = documents.RenderDocument(doc, render_data.GetData(), bitmap, c4d.RENDERFLAGS_EXTERNAL)
print("RENDER_RESULT", result)
print("SAVED", bitmap.Save(out_path, c4d.FILTER_PNG))
```

实测 320×180 Redshift 无界面渲染约 10 秒出图，立方体带明暗。
`c4d.bitmaps.MultipassBitmap` 在 2027 的 Python 里构造签名和旧版不同，
`BaseBitmap().Init(w, h)` 更稳。

## 弃用警告

`BaseList2D.GetData` 自 2024.0 起弃用，2025.0 移除，改用 `GetDataInstance`。
`render_data.GetData()` 会触发 `PendingDeprecationWarning`。
