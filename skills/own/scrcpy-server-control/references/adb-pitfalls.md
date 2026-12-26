# adb 侧坑位（Windows 实测）

## 1. adb push 中文文件名丢扩展名

- 现象：`adb push 文件 /sdcard/Download/`（隐式目标只给目录）时，`drop-test-文件.txt` 到手机变成 `drop-test-文件.`；ASCII 名不受影响。
- 排查手法：`adb shell ls -la /sdcard/Download/`，必要时把文件拉回用 `od -c` 核对字节。
- 修复：push 时给**显式远程文件名** `/sdcard/Download/<原名>`；目录整体推送仍可用隐式形式（无文件名问题）。
- 结论：带中文或潜在特殊字符的文件名，一律显式目标路径。

## 2. 新文件要媒体扫描

- 推送/生成后广播：

  ```text
  adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/<name>
  ```

- 手机端 shell 收到的是整条字符串，路径含空格/中文时先在本地 quote（如 Python shlex.quote）。
- 只写文件不扫描：相册与部分文件管理器看不到，往往重启后才出现。

## 3. Git Bash / MSYS 改写参数

- 从 Git Bash 直接调 `adb push ... /sdcard/...`，MSYS 会把 `/sdcard` 改写成 `<Git 安装目录>/sdcard`，目标错位。
- 规避：在 Python/Node 的 subprocess/execFile 里调 adb（参数不经 shell）；或临时设 `MSYS2_ARG_CONV_EXCL=*`。
- `adb shell` 内联命令里的远程路径同样先被本地 shell 展开，需按上处理。

## 4. 相机占用检测（dumpsys media.camera）

- 截取 `Active Camera Clients:` 到 `Allowed User IDs:` 之间的段落：
  - `[]` → 空闲；
  - 含包名/PID 条目 → 有应用在用相机。
- 正则：`Active Camera Clients:(.*?)(?:\nAllowed User IDs:|\Z)`（re.S），strip 后判空。
- 事件日志段（Camera service events log）只作佐证，不作为状态源；息屏（Dozing）不代表相机空闲。
- 用途：相机一开就 1fps 推电脑截屏；相机空闲立即停，别持续写存储。

## 5. stay_awake 与还原

- 会话期间：`adb shell settings get global stay_on_while_plugged_in` 为 7。
- 正常 stop（杀 child + 按 scid pkill）后服务端自行还原（实测 7→0）。
- 本地进程被强杀时手机值可能停在 7；退出路径读一次核对，必要时 `adb shell settings put global stay_on_while_plugged_in 0`（adb shell 有 WRITE_SECURE_SETTINGS，无需 root）。

## 6. 会话进程清理

- `adb shell pkill -f 'com.genymobile.scrcpy.Server.*scid=<hex>'`：只杀本会话。
- 不带 scid 的全局 pkill 会误杀重启后的新会话（换关键帧时自伤）。
- 停止顺序：杀本地 child → pkill 手机端 → `adb forward --remove tcp:<port>`。

## 7. 设备枚举与选择

- 解析 `adb devices -l`：serial、state（device / unauthorized / offline）、model/product。
- 自动选择时排除 `emulator-*`；固定设备用 serial 指定，避免多设备插拔时错控。
- `unauthorized` → 手机上确认 USB 调试授权；`offline` → 重插或 `adb reconnect`。

## 8. 控制台与编码

- adb.exe 输出按 UTF-8 解码（decode('utf-8','replace')）；cp936 终端直接 print 可能显示乱码，字节层面通常是 UTF-8。
- GUI 程序（pythonw）里调 adb 一律加 `CREATE_NO_WINDOW`，否则每次调用闪黑框。
