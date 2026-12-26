# Windows 截图与 DPI 排查

## 截图 API 选型

| 场景 | 首选 | 备注 |
|---|---|---|
| 整个屏幕（含任意窗口） | GDI CopyFromScreen / `QScreen.grabWindow(0)` | 先做 DPI 感知；合成画面正常 |
| 指定窗口（前台、无遮挡） | PrintWindow | 普通窗口可用 |
| 指定窗口（GPU/D3D 合成） | 放弃 PrintWindow | PW_RENDERFULLCONTENT 也常返回全黑，改 CopyFromScreen 截屏幕区域 |
| 被遮挡窗口 | CopyFromScreen + 临时置顶 | HWND_TOPMOST + SWP_NOACTIVATE，截后还原 |

## DPI 感知

- 进程级：`SetProcessDPIAware()` 或 `SetProcessDpiAwareness(2)`（PER_MONITOR_AWARE）。
- 不声明时 CopyFromScreen 坐标系会被 DWM 虚拟化：125% 缩放下截到的是放大或截错的区域。
- Qt 6 默认高 DPI 感知；混合调 Win32 API 时注意换算：逻辑坐标 × devicePixelRatio = 物理坐标。
- 多显示器：坐标原点可能为负，用 `GetSystemMetrics(SM_XVIRTUALSCREEN/SM_YVIRTUALSCREEN)` 取虚拟屏范围。

## 黑图排查顺序

1. 抽查像素：先保存文件后读回采样，确认全黑/全白/正常。
2. 全黑 + 目标窗口是 GPU 合成 → 换 CopyFromScreen。
3. CopyFromScreen 也黑 → 检查 DPI 感知与坐标范围（是否在屏幕外）。
4. 窗口在屏幕外或最小化 → 系统不会绘制；先还原/移动再截。

## 临时置顶截取（不抢焦点）

```python
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
# ... CopyFromScreen ...
user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
```

- 不要用 SetForegroundWindow：后台进程调用常被系统拒绝，且会搅乱用户焦点。
- 截完记得还原原置顶状态（有些窗口本来就在置顶层）。

## Qt 路径（推荐默认）

- `QScreen.grabWindow(0)` 一次拿整屏 QPixmap，DPR 由 Qt 处理；给扫码桥接这类"整屏可读"需求足够。
- `pix.save(path, 'JPG', 85)` 直接落临时文件；后续 adb push 时用显式远程名。
- 从 pythonw 启动时 `self.screen()` 可能为空，取 `QApplication.primaryScreen()` 兜底。
