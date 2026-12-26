# 目录结构与归属

## 目录树

```text
<库根>\
├── agentskill.md      历史规范全文（正文保持不动，差异以 docs\specs 为准）
├── skills\            技能，只放 skills\<vendor>\<skill-name>\
│   ├── own\           自有技能与工具（可编辑）
│   ├── doubao\        豆包 Agent 历史镜像
│   ├── claude\        Claude Code 历史镜像
│   ├── codex\         Codex 历史镜像
│   ├── kimi\          Kimi 历史镜像
│   ├── qianwen\       通义千问历史镜像
│   ├── qoder-cn\      Qoder CN 历史镜像
│   ├── quark\         夸克历史镜像
│   └── trae\          Trae CN 历史镜像
├── toolkits\          独立工具包（有 SKILL.md 的一律进 skills\，不两处并存）
├── docs\              projects\ | notes\ | specs\
├── index\             INVENTORY.md（人读）| inventory.csv（机读）| merge-reports\
├── manifests\         每次迁移的指纹快照
├── tools\             migrate.py | skilllib.py | dedup_report.py | skilllib.config.json
├── _inbox\            未分类暂存，7 天内归位或清空
└── archive\           停用物，前缀 作废_，不计入索引
```

库根解析：环境变量 `SKILL_LIB_ROOT` 优先；未设置时取 `tools\` 的父目录。脚本一律用 `Path(__file__).resolve().parents[N]` 上溯定位，不写死盘符。

## vendor 代码表

下表与 `tools\skilllib.config.json` 的 `vendors` 字段互为对照；新增 vendor 先登记配置，再进扫描。vendor 现在只是“历史来源标签”，新合并族只取 canonical vendor，不再对应某个库外安装目录。

| 代码 | 说明 | 可编辑 |
|---|---|---|
| `own` | 库内自有技能与工具 | 是 |
| `doubao` | 豆包 Agent 历史镜像 | 否 |
| `claude` | Claude Code 历史镜像 | 否 |
| `codex` | Codex 历史镜像 | 否 |
| `kimi` | Kimi 历史镜像 | 否 |
| `qianwen` | 通义千问历史镜像 | 否 |
| `qoder-cn` | Qoder CN 历史镜像 | 否 |
| `quark` | 夸克历史镜像 | 否 |
| `trae` | Trae CN 历史镜像 | 否 |

## 家底怎么查

实时数量与体积以 `python tools\migrate.py --scan`、`--check` 输出为准；不要在本文档手抄静态快照（库一直在改造）。`index\inventory.csv` 是上一次全库重建的索引，族级改造期间可能滞后，不手改。

## suppressed 与 archive 机制

- `archive\` 位于 `skills\` 之外，扫描器只遍历 `skills\<vendor>\`，天然不会进入归档目录；归档内容一字不改，不物理删除。
- 配置 `suppressed.paths`：库内 `skills\` 下停用或已合并、必须跳过的相对路径（POSIX 风格）。扫描时命中即跳过，不进清单、不进索引。
- 配置 `suppressed.archived`：已移入 `archive\` 的历史目录登记，仅供溯源与回滚对照，扫描器本就不读 `archive\`。
- 目录名带归档前缀 `作废_` 的，扫描器同样跳过。
- 恢复：把归档目录移回 `skills\<vendor>\<原名>\`，并从 `suppressed` 清单摘除对应条目。

## 已知偏差（待补）

- 历史 `agentskill.md` 正文仍写“源目录只读、镜像复制”“vendor 为固定来源”等旧口径；库内自包含口径以 `docs\specs\merge-family-spec.md` 第 8 节为准，正文不追改。
- 历史第三方镜像可能带 `display_name`、`version`、`agent_created` 等扩展 frontmatter 字段，属已知例外；新建技能只加 `name`、`description`。
