# 远程开机（WOL）决策与常开配置

## 一、结论：不启用 WOL，保持电脑常开

用户于 2026-12-08 明确选择「不关机、保持开机」。WOL 方案不实施。

## 二、为什么 <REDACTED_SERVICE> WOL 在本场景走不通

<REDACTED_SERVICE> 官方文档原话：

> 关机后隧道就不在线了，也没办法收到开机指令实现远程开机。
> **因此 WOL 隧道必须在内网里其他长期运行的设备（如路由器）上启动。**

本机只有一台电脑，没有第二台常开设备作为唤醒代理。**电脑无法自己唤醒自己**——关机后 frpc 停止，魔术包无人发送。

## 三、硬件 WOL 能力（备查）

| 网卡 | WakeOnMagicPacket | S5 关机唤醒 | MAC |
|---|---|---|---|
| Intel I225-V（以太网，当前 Disconnected） | **Enabled** | **已启用** | `<REDACTED_MAC>` |
| MediaTek MT7922（WLAN，当前在用） | Unsupported | — | `<REDACTED_MAC>` |

**关键约束**：若将来启用 WOL，必须插网线走有线网卡。WiFi 网卡不支持关机唤醒。

当前网络走 WLAN（DHCP `<REDACTED_IP>`），以太网口空闲。

## 四、常开配置（已应用）

| 项 | 设置 | 说明 |
|---|---|---|
| 睡眠（AC） | `0`（永不休眠） | 原已为 0 |
| 显示器超时（AC） | 20 分钟 | 防烧屏，不影响运行 |
| 硬盘超时 | `0` | 不关闭硬盘 |
| 休眠 | 未启用 | — |
| WLAN 网卡节能 | **已关闭** | 原 Enabled，空闲时会断网 |
| 以太网卡节能 | **已关闭** | 同上 |

配置命令：

```powershell
powercfg /change standby-timeout-ac 0
powercfg /change monitor-timeout-ac 20
powercfg /change disk-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
Disable-NetAdapterPowerManagement -Name "WLAN"
Disable-NetAdapterPowerManagement -Name "以太网"
```

**网卡节能是常开场景的隐形杀手**：原本「允许计算机关闭此设备以节约电源」为 Enabled，会在空闲时掐断网络，导致远程突然连不上。

## 五、若将来改成"关机 + 远程开机"

按优先级排序：

1. **智能插座 + BIOS「AC 恢复自动开机」**（约 ¥30–50，最可靠，不依赖第二台设备）。手机点一下通电，BIOS 自动开机，frpc 计划任务自动拉起隧道。
2. **路由器作为唤醒代理**：若路由器支持 WOL（华硕、小米、OpenWrt 部分型号），在其上跑 frpc WOL 隧道。
3. **增加常开设备**：NAS / 树莓派 / 旧笔记本，跑 frpc WOL 隧道。

无论哪种，都必须让 frpc 在开机后自动运行（计划任务 `<REDACTED_SERVICE>` 已配置好）。

## 六、开机自启链路

```
电脑开机（或智能插座通电 + BIOS AC 恢复）
  → Windows 启动
  → 计划任务 <REDACTED_SERVICE> 以 SYSTEM 启动（不依赖用户登录）
  → frpc 连接 <REDACTED_SERVICE> 节点，拉取隧道配置
  → 隧道 <FRP_ENDPOINT>:<PORT> 可用
  → 手机做访问认证 → Windows App 连入
```

这条链路中，计划任务是关键：若改用图形启动器，其「开机自启」需用户登录桌面后才生效，无人值守时隧道不会起来。
