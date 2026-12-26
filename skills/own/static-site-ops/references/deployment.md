# 部署与域名绑定（已验证）

## 一、当前架构

```
用户浏览器
   ↓ HTTPS（Cloudflare 边缘，自动证书）
<REDACTED_DOMAIN> / www.<REDACTED_DOMAIN>   ── CNAME(proxied) ──→ <REDACTED_DOMAIN>
                                                              ↓
                                                   Cloudflare Pages 项目 <REDACTED_ID>
                                                              ↓
                                                   public/index.html（静态）
```

无服务器、无本地依赖。网站不依赖用户电脑开机。

## 二、wrangler 部署

### 环境

- wrangler 4.171.1 已全局安装
- 已通过 `wrangler login` 完成浏览器 OAuth，登录态由 wrangler 自身管理（默认配置目录）
- 该凭据是登录态，不复制到任何文档或共享目录，也不在文档中记录绝对路径

### 发布命令

```bash
cd /d/Project/<REDACTED_ID>
wrangler pages deploy public --project-name=<REDACTED_ID> --branch=main --commit-dirty=true
```

成功标志：

```
✨ Success! Uploaded N files
✨ Deployment complete! Take a peek over at https://<hash>.<REDACTED_DOMAIN>
```

生产域名会自动指向最新部署。若需固定某版本，可在 Cloudflare Dashboard 的 Deployments 中回滚。

### 失败路径：API + FormData（禁止复现）

尝试通过 Cloudflare API 的 `POST /accounts/{account_id}/pages/projects/<REDACTED_ID>/deployments` 上传文件：

- 需要 `manifest` 字段（路径 → SHA-256 映射）
- 接口返回 200、stage=success、`files` 记录了正确 hash
- **但页面返回 500 或 404，文件内容从未真正上传**

试过 `Blob`、`File`、`Uint8Array` 三种构造方式，均失败。结论：Pages 文件上传只能走 wrangler 或 Dashboard，不要用 API + FormData。

## 三、域名绑定

添加 Pages 自定义域名（API）：

```
POST /accounts/{account_id}/pages/projects/<REDACTED_ID>/domains
body: { "name": "<REDACTED_DOMAIN>" }
```

**Pages 不会自动创建 DNS 记录**，必须手动补两条 CNAME：

| name | type | content | proxied |
|---|---|---|---|
| `<REDACTED_DOMAIN>` | CNAME | `<REDACTED_DOMAIN>` | true |
| `www.<REDACTED_DOMAIN>` | CNAME | `<REDACTED_DOMAIN>` | true |

通过 API：

```
POST /zones/{zone_id}/dns_records
body: { "type":"CNAME", "name":"<REDACTED_DOMAIN>", "content":"<REDACTED_DOMAIN>", "proxied":true, "ttl":1 }
```

### 证书签发等待

域名状态变化：`initializing` → `pending`（Google 证书签发中）→ `active`，约 3–10 分钟。

期间可能出现：TLS 错误、403、Connection Closed。属正常，不是故障。用 `references/troubleshooting.md` 的方法确认真实状态。

## 四、项目约定

- 目录：`<PROJECT_ROOT>`
- 框架：Astro 5（`package.json` 中 scripts 已配好）
- 内容源：`src\content\work\*.md`，schema 在 `src\content\config.ts`
- 静态产物：`dist\`（`npm run build` 生成）
- 部署命令：`npm run deploy`（内含 build + wrangler）
- 交接文档：`<PROJECT_ROOT>`（第零节为当前状态）
- 项目内 README：`<PROJECT_ROOT>`
- 原 Hello World 已移至 `_backup_20261208\`，勿在 `public\` 下重建 `index.html`（会与 Astro 产物冲突）

## 五、历史节点

| 时间 | 事件 |
|---|---|
| 2026-12-08 09:26 | Pages 项目 `<REDACTED_ID>` 创建 |
| 2026-12-08 09:40 | Hello World 上线，两个域名均返回 200 |
| 2026-12-08 09:45 | 根域名状态转 `active` |
| 2026-12-08 20:25 | 技能与记忆汇总入 <SKILL_LIB> |
