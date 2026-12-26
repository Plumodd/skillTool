# 站点排障

## 四层排查顺序

按此顺序逐层验证，不要跳步。每层都有明确的"通过"标准。

### 第 1 层：DNS 是否生效

用 Cloudflare DoH，绕开本机 DNS 缓存：

```bash
curl -H "accept: application/dns-json" \
  "https://cloudflare-dns.com/dns-query?name=<REDACTED_DOMAIN>&type=A"
```

通过标准：`Answer` 中有 A 记录（历史上是 `<REDACTED_IP>` / `<REDACTED_IP>`，以实时为准）。

若返回 `SOA` 或空 `Answer` → 域名记录缺失或负缓存未过期。

### 第 2 层：本机 DNS 是否被劫持

用户机器的 DNS 环境复杂，会产生**假失败**：

| 现象 | 真实原因 |
|---|---|
| `getaddrinfo failed` | Windows DNS 缓存了旧结果 |
| 解析到 `<REDACTED_IP>` | **Clash Verge 的 fake-ip**，非真实 IP |
| 校园网 DNS `<REDACTED_IP>` 返回 SOA | 负缓存（建记录前查询过，缓存了"无记录"） |
| `ERR_CONNECTION_CLOSED` | TUN 网卡劫持 DNS，但 Clash GUI 已关、流量无出口 |

对照查询：

```powershell
Resolve-DnsName <REDACTED_DOMAIN> -Server <REDACTED_IP> -Type A -DnsOnly
Resolve-DnsName <REDACTED_DOMAIN> -Server <REDACTED_IP> -Type A -DnsOnly
Resolve-DnsName <REDACTED_DOMAIN> -Server <REDACTED_IP> -Type A -DnsOnly
```

2026-12-08 实测：阿里 <REDACTED_IP> 与校园网 DNS 返回 SOA（负缓存），腾讯 <REDACTED_IP> 与 Cloudflare <REDACTED_IP> 返回正确 A 记录。**域名本身是好的，是本地 DNS 的问题。**

### 第 3 层：服务端是否响应

绕过 DNS，直连 Cloudflare IP 并指定 SNI：

```bash
python scripts/verify_site.py
```

脚本做两件事：
1. DoH 查询 A 记录
2. 对每个 A 记录建立 TLS 连接（`server_hostname=<REDACTED_DOMAIN>`），发送 `Host` 头，检查状态码

通过标准：HTTP 200 且响应体含预期内容。

### 第 4 层：证书与 Pages 状态

```powershell
# Pages 域名状态
# GET /accounts/{account_id}/pages/projects/<REDACTED_ID>/domains
# 期望 status=active, verification_data.status=active
```

`status=pending` 表示 Google 证书签发中，等待即可。

## 已废弃子域名

以下曾用于远程控制项目，**DNS 记录已删除，不要恢复**：

- `mcp.<REDACTED_DOMAIN>` — MCP Server
- `screen.<REDACTED_DOMAIN>` — 网页远程屏幕

若用户要求恢复这些功能，转 `remote-access-ops`，并明确告知恢复需要重建 DNS + Tunnel + ingress。

## 常见误判

| 误判 | 纠正 |
|---|---|
| 本机打不开 = 网站挂了 | 先用 DoH 验证，多数是本地 DNS 问题 |
| 部署成功 = 页面可访问 | 必须用 wrangler；API+FormData 会假成功 |
| 证书报错 = 配置错了 | 域名刚绑定时为签发中，等 3–10 分钟 |
| Clash 开着 = DNS 正常 | Clash GUI 关闭但服务在跑时，TUN 仍劫持 DNS，可能全断 |
| www 通 = 根域也通 | 两条 DNS 记录独立，证书也独立签发 |

## 操作注意

排查中若临时停止 `clash_verge_service`，必须立即恢复。停止期间 TUN 网卡会消失，但系统 DNS 可能仍指向它，导致整机 DNS 解析失败。恢复后若 DNS 仍异常，提示用户重启 Clash Verge GUI 重建 TUN。
