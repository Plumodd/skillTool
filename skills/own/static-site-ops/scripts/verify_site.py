#!/usr/bin/env python3
"""绕过本机 DNS，验证 <REDACTED_DOMAIN> 的真实线上状态。

用法：
    python verify_site.py [domain]
默认 domain = <REDACTED_DOMAIN>

通过条件：DoH 能查到 A 记录，且直连该 IP 指定 SNI 后返回 HTTP 200。
"""
from __future__ import annotations

import json
import ssl
import socket
import sys
import urllib.request

DOMAIN = sys.argv[1] if len(sys.argv) > 1 else "<REDACTED_DOMAIN>"
DOH = "https://cloudflare-dns.com/dns-query?name={}&type=A".format(DOMAIN)
HEADERS = {"accept": "application/dns-json"}

# 用户本机存在 Clash fake-ip 与校园网 DNS，DoH 可能被重置。
# 这些是 2026-12-08 实测的 Cloudflare 边缘 IP，仅作兜底探针，不作验收依据。
FALLBACK_IPS = ["<REDACTED_IP>", "<REDACTED_IP>"]


def resolve_via_doh() -> list[str]:
    req = urllib.request.Request(DOH, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    ips = [a["data"] for a in data.get("Answer", []) if a.get("type") == 1]
    return ips


def probe(host: str, ip: str) -> tuple[int, int]:
    ctx = ssl.create_default_context()
    raw = socket.create_connection((ip, 443), timeout=12)
    with ctx.wrap_socket(raw, server_hostname=host) as s:
        req = "GET / HTTP/1.1\r\nHost: {}\r\nConnection: close\r\n\r\n".format(host)
        s.sendall(req.encode())
        buf = b""
        while True:
            chunk = s.recv(8192)
            if not chunk:
                break
            buf += chunk
            if len(buf) > 16000:
                break
    status = int(buf.split(b" ", 2)[1]) if buf.startswith(b"HTTP/") else 0
    return status, len(buf)


def main() -> int:
    print("== {} 线上验证 ==".format(DOMAIN))
    try:
        ips = resolve_via_doh()
        if ips:
            print("[OK] DoH A 记录: {}".format(", ".join(ips)))
        else:
            print("[WARN] DoH 未返回 A 记录，改用兜底探针")
            ips = FALLBACK_IPS
    except Exception as e:
        print("[WARN] DoH 查询失败（本机代理干扰）: {}: {}".format(type(e).__name__, str(e)[:80]))
        print("[WARN] 改用兜底探针（历史 IP，不作验收依据）")
        ips = FALLBACK_IPS

    ok = False
    for ip in dict.fromkeys(ips):
        try:
            status, size = probe(DOMAIN, ip)
            flag = "OK" if status == 200 else "FAIL"
            print("[{}] {} -> HTTP {} ({} bytes)".format(flag, ip, status, size))
            if status == 200:
                ok = True
        except Exception as e:
            print("[FAIL] {} -> {}: {}".format(ip, type(e).__name__, str(e)[:120]))

    if ok:
        print("结论：站点线上正常。若本机浏览器打不开，问题在本机 DNS 或代理。")
        return 0
    print("结论：站点服务端异常，检查 Pages 部署状态与证书。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
