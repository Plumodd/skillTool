# Tailscale 备用方案与延迟根因

## 一、为什么是备用

Tailscale 已安装并登录，但实测往返 420ms，远高于 <REDACTED_SERVICE> 的 32ms。仅在 <REDACTED_SERVICE> 故障时启用。

| 项 | 值 |
|---|---|
| 版本 | 1.106.4，服务 Automatic、开机自启 |
| 本机 IP | `<REDACTED_IP>`（IPv4）、`<REDACTED_IPV6>` |
| MagicDNS | `<MAGIC_DNS_HOST>` |
| 账号 | `<REDACTED_ACCOUNT>@`（此前已登录，安装后自动恢复） |
| 另一设备 | `<DEVICE_NAME>` / `<REDACTED_IP>`（长期离线） |
| 连接地址 | Windows App 填 `<REDACTED_IP>:3389` |

## 二、延迟根因（已量化）

```
本机（<ISP_CITY>，<REDACTED_IP>）
  → 纽伦堡 DERP（130ms）
  → 旧金山 DERP
  → iPhone
  往返 420ms
```

证据：

```powershell
& "C:\Program Files\Tailscale\tailscale.exe" netcheck
# UDP: true, MappingVariesByDestIP: true, PortMapping: (空)
# Nearest DERP: Nuremberg (130.5ms)

& "C:\Program Files\Tailscale\tailscale.exe" ping --c 5 <DEVICE_NAME>
# pong via DERP(sfo) in 420-432ms
# direct connection not established
```

**无法直连的原因**：`MappingVariesByDestIP: true` 表示本机是对称型 NAT；手机在移动网络通常也是对称 NAT；且无 UPnP/NAT-PMP 端口映射。双方对称 NAT 打洞必然失败，只能全程中继。

**关键判断**：这不是 Tailscale 配置问题，是网络拓扑的硬限制。所有免费境外中继（Tailscale DERP、Cloudflare）都无法规避出境绕路。

## 三、启用步骤

1. 确认 <REDACTED_SERVICE> 确实不可用（不是本机 DNS 假失败）
2. iOS Tailscale 登录同一账号，列表出现 `<HOST_NAME>`
3. Windows App 连 `<REDACTED_IP>:3389`
4. 防火墙已放行 `<REDACTED_IP>/10`，无需改动

**不要同时启动图形启动器与 frpc**的规则同样适用于此：Tailscale 与 <REDACTED_SERVICE> 不冲突（不同网段、不同通道），可并存，但不要在同一时刻用两个 RDP 客户端连本机。

## 四、Tailscale 的密钥过期

默认 180 天设备密钥过期，到期需重新登录。建议在 Tailscale 管理后台将该设备设为 **Disable key expiry**。

## 五、踩坑记录

| 坑 | 说明 |
|---|---|
| 排查初期未发现已安装 | 用户账号此前已登录过 Tailscale，装 1.106.4 后自动恢复。排查远程方案时应先查本机已装的组网工具 |
| 误以为 420ms 可优化 | 实测 DERP 节点、NAT 类型后确认是物理限制，不要再调参数 |
| 国内 DERP 反而更慢 | hkg 节点 373ms，高于 nue 的 130ms，就近节点未必最优 |
