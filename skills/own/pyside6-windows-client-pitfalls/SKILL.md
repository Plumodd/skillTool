---
name: pyside6-windows-client-pitfalls
description: PySide6/Qt6 在 Windows 上写单窗口实时客户端的隐蔽坑与解法：pythonw 无控制台导致首窗不可见、高 DPI 窗口越界、截图黑屏、跨线程信号、PyAV 帧转 QImage、文件拖拽、子进程黑框、关窗联动停后端。当用户用 PySide6 做桌面工具或镜像窗口、窗口 show 了却不显示、窗口跑出屏幕、截图全黑、拖拽无反应、视频花屏卡顿、后台服务不随窗口退出时使用。触发词：PySide6 窗口不显示、grabWindow 黑屏、PrintWindow、Qt 拖拽、pythonw、Qt DPI。
---

# PySide6 · Windows 单窗口客户端坑位

## 启动与可见性

- pythonw / VBS `WScript.Shell.Run` 用 `SW_HIDE(0)` 启动时，Qt 首个窗口会继承隐藏状态：`show()` 之后 `IsWindowVisible(hwnd)` 仍是 False。
- 修法：启动器用样式 1 正常显示；代码里再兜底：

  ```python
  hwnd = int(win.winId())
  if not ctypes.windll.user32.IsWindowVisible(hwnd):
      ctypes.windll.user32.ShowWindow(hwnd, 5)
  ```

- `show()` 后尺寸/位置在事件循环第一轮才最终生效：贴边校正、焦点设置等后置动作放 `QTimer.singleShot(0, ...)`。

## 高 DPI 越界

- 125%/150% 缩放下用物理分辨率算窗口尺寸会跑出屏幕：用 `QApplication.primaryScreen().availableGeometry()`（逻辑像素）。
- 校正：取 `frameGeometry()` 与可用区的差集算 dx/dy，再 `move()`；首次显示后跑一次。
- 窗口宽高比跟着内容（视频设备比例）走：先按可用高度夹出高度，再乘比例推宽度。

## 截图（电脑屏幕）

- 整屏用 `QScreen.grabWindow(0)`，DPR 自动处理；`QPixmap.save(path, 'JPG', 85)` 直接落盘。
- 要截"GPU 合成的窗口"别用 PrintWindow(PW_RENDERFULLCONTENT)——对 D3D 合成窗口常返回全黑；改用 CopyFromScreen（先声明 DPI 感知）。
- 被遮挡：临时 `SetWindowPos(HWND_TOPMOST, …, SWP_NOACTIVATE)` 截完还原；不要用 SetForegroundWindow 抢焦点（后台进程会被系统拒绝）。
- 截完抽查像素：全黑/全白先怀疑合成与 DPI，而不是 save 失败。

## 实时视频帧

- PyAV 解帧后 `reformat(format='bgra')`；QImage 用 `Format_ARGB32`（小端 BGRA），stride 取 `plane.line_size`。
- QImage 引用原始 buffer，**必须 `.copy()`**，否则 PyAV 复用内存导致花屏/崩溃。
- 缩放绘制开 `SmoothPixmapTransform`；等比适配居中留边，不拉伸变形。

## 线程模型

- 解码/网络放 QThread 或 threading.Thread；回 UI 只发信号（QObject 信号跨线程自动排队），worker 里不碰控件。
- QTimer 只能建在 GUI 线程；worker 用 `Event.wait(timeout)` 驱动秒级循环。
- websocket-client：`settimeout(0.02)` + 循环 `recv()` + 捕获 `WebSocketTimeoutException` 继续；`recv()` 文本帧返 str、二进制帧返 bytes，按类型分派。
- 出站消息用 `queue.Queue`，网络线程每轮 drain，避免 GUI 线程阻塞在 send。

## 文件拖拽

- `widget.setAcceptDrops(True)`；`dragEnterEvent` / `dragMoveEvent` 里 `acceptProposedAction()`；`dropEvent` 取 `mimeData().urls()` 过滤 `isLocalFile()`。
- 路径可能来自 Windows 短文件名（TEMP 下 `ADMINI~1`）：测试断言比对 basename / 真实存在性，不要比字面路径。
- 文件夹同样按 URL 取，交给后续推送逻辑处理。

## 子进程

- GUI 程序里所有 subprocess 调用加 `CREATE_NO_WINDOW`（0x08000000），否则黑框闪烁。
- pythonw 下 `sys.stdout is None`：日志函数先判空再 print（或统一写文件）。
- 前端拉起后端：先探 health 接口，失败再 `Popen(node server.js, stdout=日志文件, stdin=DEVNULL)`，轮询 health ≤10s。

## 关窗联动与退出顺序

- `closeEvent`：停 worker（Event）→ 断会话/通知后端（如 POST 关闭接口，timeout 约 1.5s）→ `super().closeEvent()`；后端负责还原设备状态后自退。
- 不要在 closeEvent 里做长阻塞；adb/网络清理超过 2 秒的交给后端异步收尾。

## 中文输入法

- 开 `WA_InputMethodEnabled`，实现 `inputMethodEvent`：`preeditString` 非空时只组词不发；`commitString` 到手才外发。
- 组词期间屏蔽 `keyPressEvent` 的可打印字符，避免拼音字母漏进目标输入框。

细节：Windows 截图 API 矩阵与 DPI 排查见 `references/windows-capture-and-dpi.md`。
