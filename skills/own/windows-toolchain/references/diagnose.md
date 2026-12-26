# 环境体检与主机诊断（只读）

> 读这份之前：已明确是本机问题；本文件所有采集命令均为只读，变更操作见 `troubleshooting.md` 与 SKILL.md 安全前置。

## 1. 环境体检项

| 维度 | 采集要点 | 命令/判据 |
|---|---|---|
| 系统版本 | 产品名、版本号、内部版本、发行渠道是否被改造 | `Get-CimInstance Win32_OperatingSystem` 的 `ProductName/EditionID/DisplayVersion/BuildNumber`；三者组合异常、组件包版本落后、关键服务被禁用是镜像改造迹象 |
| 账户身份 | 当前用户、是否内置 <USER>、本地账户/AAD 加入态 | `[System.Security.Principal.WindowsIdentity]::GetCurrent()`；SID 末段 `-500` = 内置 <USER>；`Get-LocalUser` 看 `PasswordLastSet` |
| UAC 状态 | 管理员批准模式、内置管理员过滤令牌 | 注册表值 `HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System` 的 `EnableLUA` / `Filter<USER>Token` / `ConsentPromptBehaviorAdmin`（只读取值） |
| 运行时版本 | Node/npm、Python/py launcher 等是否就位、版本与落点 | `node -v`、`npm -v`、`python -V`、`py -0p`；记录可执行文件路径，核对与 PATH 指向一致 |
| PATH 优先序 | 重复条目、shim 错位、同名命令落点冲突 | 打印 `$env:PATH` 分段，逐项检查重复目录与顺序；用 `where.exe <cmd>` 看实际命中的可执行文件 |
| 服务状态 | 时间服务、防护服务等关键服务是否被精简禁用 | `Get-Service`；`w32time` / `WinDefend` 停止常是镜像被精简的信号 |
| GPU 与显存 | 总显存、驱动版本 | **必须用** `nvidia-smi --query-gpu=memory.total,driver_version --format=csv`；不要用 WMI `Win32_VideoController.AdapterRAM`，它是 32 位整数，大于 4 GB 会截断误报 |

## 2. 主机诊断判据

### TPM / Secure Boot / 虚拟化

- TPM：`Get-Tpm`；或 CIM 类 `Win32_Tpm`（命名空间 `root\cimv2\security\microsofttpm`）。
- Secure Boot：`Confirm-SecureBootUEFI`。
- VBS / HVCI：CIM 类 `Win32_DeviceGuard`（命名空间 `root\Microsoft\Windows\DeviceGuard`）。
- 虚拟化：任务管理器“性能 → CPU → 虚拟化”，或 `Get-CimInstance Win32_Processor` 的 `VirtualizationFirmwareEnabled`。

### 设备与驱动

- `Get-PnpDevice`：关注 `Status` / `Problem` / `ProblemDescription`；**代码 45** = 设备当前未连接（常见为幽灵设备记录）。
- 生物识别：`Get-PnpDevice -Class Biometric`，排除 `-notmatch 'SOFTWARE'` 的软件装置；`Get-PnpDevice -Class Camera` 核对是否只是代码 45 记录。注意 `ROOT\WINDOWSHELLOFACESOFTWAREDRIVER\0000` 是软件装置，不代表存在红外摄像头。

### Windows Hello / PIN / 生物识别失败

按顺序排查：

1. **账户层**：内置 <USER> 不支持 Windows Hello，需改用普通本地账户；账户无密码也会失败（PIN 必须基于已有密码）。
2. **策略层**：检查 `HKLM:\SOFTWARE\Policies\Microsoft\PassportForWork`、`...\Biometrics` 是否存在封锁策略（只读）。
3. **硬件层**：是否有真实传感器（见上）；区分软件装置与物理设备。
4. **平台层**：TPM 2.0 是否 ready；Secure Boot 关闭会导致增强登录安全不可用；参考 `HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Winbio` 的 `ESSCapableOnLastStart`。
5. **网上偏方谨慎**：清 TPM、删除生物识别缓存目录、改 BIOS SGX 等，只有前置条件成立时才有意义；先验证再动手，且都属变更操作，需确认。

报错宿主为系统目录下的凭据注册宿主进程（服务 `CredentialEnrollmentManagerUserSvc`）；定位失败时优先看它对应的 Operational 日志。

### 事件日志取证

- 通用：`Get-WinEvent -LogName '<log>' -MaxEvents N`；按时间过滤 `-FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddHours(-3)}` + `Where-Object { $_.Message -match '...' }`。
- 相关日志：`Microsoft-Windows-Biometrics/Operational`、`Microsoft-Windows-HelloForBusiness/Operational`、`Microsoft-Windows-User Device Registration/Admin`；System 中的 Kernel-PnP 事件 219（设备/驱动加载失败）。
- 蓝屏线索：System 日志中的 Kernel-Power / BugCheck 事件；minidump 目录下的转储文件作为补充线索，不在本技能内做转储分析。

## 3. 本环境命令陷阱（实测规避）

1. **PowerShell 工具 stdout 可能不回传**：直接调用只返回退出码。把诊断逻辑写成 `.ps1`，脚本内 `Add-Content` 写入 `$env:TEMP` 下结果文件，再用 Read 读取；`$env:TEMP` 可能返回短路径，长路径同样可命中。
2. **落盘 `.ps1` 必须纯 ASCII**：Windows PowerShell 5.1 按 GBK/ANSI 解析，UTF-8 无 BOM 脚本里的中文会乱码并触发 ParserError。变量名、输出标签、注释全部用英文；需要中文结果时原样回显 `Get-WinEvent` 的 Message（本身是中文）。
3. **`sc.exe` 可能被安全策略拦截**：返回策略拦截提示时禁止重试或换壳。替代：`Get-Service`、`Get-CimInstance Win32_Service`，或只读读注册表 `HKLM:\SYSTEM\CurrentControlSet\Services\<name>` 的 `Start` / `ImagePath`。
4. **精简 shell**：部分 Bash 基础命令不可用；文件与内容检索一律用 Glob / Grep / Read。
5. **长命令/引号嵌套易静默失败**：优先“写脚本文件 → 运行 → 读结果文件”，不要把长命令塞进命令行参数。

## 4. 结论纪律

- 明确区分“实测”（命令输出支持）与“推断”（基于现象的判断）。
- 写明哪些操作**未执行**及原因；诊断阶段不改系统。
- 临时脚本用 `Remove-Item -LiteralPath` 逐项删除，避免通配符；批量删除可能返回退出码 1，改为逐项 try/catch。
