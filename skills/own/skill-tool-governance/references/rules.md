# 迁移与索引规则

## tier 判定

| tier | 含义 | 可编辑 | 处理 |
|---|---|---|---|
| `own` | 自己写的技能/工具，落 `skills\own\` | 是 | 库内完整维护 |
| `vendor` | 第三方历史镜像 | 否 | 保留在对应 vendor 目录，只增不改 |
| `archive` | 停用、被替代 | 否 | 移入 `archive\`，前缀 `作废_` |

库内模式不再扫描外部 Agent 自带/插件目录；这类历史信息若需留存，写进技能自己的 references，不进索引。

## 排除表

复制/盘点时跳过：

```text
目录：node_modules  .venv  venv  env  __pycache__  .git  .cache  .tmp  dist  build
文件：*.pyc  *.pyo  *.log  *.tmp  *.whl  *.exe  *.msi  *.zip  *.7z  *.mp4  *.mov  *.mkv
大小：单文件 > 20 MB
凭据：*.key  *.pem  token*  cookie*  .env  auth.json
```

技能必须带配置时，只保留 `.env.example`。排除表集中在 `tools\skilllib.config.json` 的 `scan` 段。

## 去重

- 技能指纹 = `SKILL.md` 内容 + 全部文件的相对路径、大小、内容哈希。
- 指纹相同 → 只留一份，索引 `sources` 记全部来源，`duplicate_of` 指向保留项。
- 指纹不同但同名 → 各留各的 vendor 目录，不合并；确需并存时目录后缀 `-2`。
- 文档按内容 SHA-1 去重，完全相同只留一份；同名不同内容视为不同版本，全部保留。
- 第三方镜像内部的共享库文件只读保留，明细进 `index\DUPLICATES.md`。

## 冲突处理

| 情况 | 处理 |
|---|---|
| 源与目标为同一目录 | 判 `unchanged`，绝不删除、绝不覆盖（安全红线） |
| 目标已存在且指纹相同 | 跳过，标 `unchanged` |
| 目标已存在且指纹不同 | 新建 `<name>-2`，标 `conflict` |
| 复制中断 | 删半成品重来，不留残缺目录 |
| 路径过长 | 用短哈希前缀，禁止静默截断 |

## inventory.csv 字段

`kind`（skill/doc/toolkit）、`vendor`、`name`、`tier`、`path`、`source`、`sources`（`;` 分隔）、`files`、`size_kb`、`fingerprint`、`status`（new/unchanged/dup/conflict/error）、`migrated_at`（ISO）。字段顺序与 UTF-8 with BOM 编码保持不变。

## 编码

`.md`、`.py`、`.json`、`.txt` 用 UTF-8 不带 BOM；CSV 索引用 UTF-8 with BOM，保证 Excel 直接打开不乱码。

## 库内维护规则

- 库内只有一份副本，不存在“源目录与汇总区副本逐字节同步”的要求；改技能直接改 `skills\` 下对应目录。
- `vendor` 技能：合并或改写前先留原件到 `archive\`；上游升级会覆盖本地改动，不自动合入，在 references 里记一行来源与覆盖风险。
- 停用：移入 `archive\` → 从 `suppressed` 登记或摘除对应条目 → 不物理删除。
- 族级改造不要跑 `--apply`；全库索引由收尾环节统一重建。

## 安全与合规

- 不迁含个人隐私的原始素材；确需保留的放 `docs\notes\private\` 并在索引标 `private`。
- 第三方技能保留原始许可证；无许可证标 `license: unknown`。
- 受版权保护的课程、商业字体、付费模板只登记路径，不复制本体。
- 不迁、不读凭据文件；脚本里不写库外绝对路径与用户目录占位符。
