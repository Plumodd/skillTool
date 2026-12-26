---
name: skill-tool-governance
description: 维护本自包含技能库的操作手册：扫描、预演、迁移、校验、建索引，判定 vendor 与停用归档，处理重名冲突与去重，新增或合并技能。当用户提到整理技能、技能汇总、技能库治理、迁移技能、去重、指纹、INVENTORY、合并族、归档作废时使用。
---

# 技能库治理

本库是独立、自包含的技能库：技能只在库内 `skills\<vendor>\<name>\` 维护，不镜像、不引用任何库外目录。规范全文见 `docs\specs\merge-family-spec.md`，本技能只摘操作要点。

## 库根与入口

- 本技能位于 `skills\own\<name>\`，库根为其上溯三级；脚本与配置一律按自身位置定位，不写死盘符。
- 工具入口：`<库根>\tools\migrate.py`；配置：`<库根>\tools\skilllib.config.json`；vendor 代码表以配置 `vendors` 为准。
- 库根也可用环境变量 `SKILL_LIB_ROOT` 覆盖；未设置时取 `tools\` 的父目录。

## 固定五步

```powershell
python tools\migrate.py --scan      # 只读，出清单
python tools\migrate.py --dry-run   # 预演，打印将收录/跳过
python tools\migrate.py --apply     # 执行（全库索引由收尾环节统一重建，族级改造勿跑）
python tools\migrate.py --check     # 质量门禁
```

每步可单独跑；中断后重跑幂等。文件级重复报告单独生成、不参与迁移：`python tools\dedup_report.py`。

## 新增一个技能

1. 先落 `_inbox\`，文件名带日期，7 天内必须归位或停用。
2. 判 vendor（见配置 `vendors` 与 `references\structure.md`）。
3. 迁入 `skills\<vendor>\<skill-name>\`，两层为限，不再嵌套。
4. 必须写 `SKILL.md`，frontmatter 只要 `name`、`description`；正文祈使句，≤500 行。
5. 细节按用途分流：能重跑 → `scripts\`；只给人看 → `references\`；拿来套用 → `assets\`。
6. 全库索引由收尾环节统一重建；族级改造不要跑 `--apply`。

自有技能（`skills\own\`）目录内不得出现 `README.md`、`INSTALL.md`、`CHANGELOG.md`、`QUICK_REFERENCE.md`；第三方镜像保留原文件不动。

## 合并族流程

1. 判族：按能力而非名字前缀归并同族；单例不合并，只做 description 与瘦身。
2. 定 canonical vendor：取成员内容最完整的那份所在 vendor，成品只落这一个目录。
3. 被合并的原目录移入 `archive\作废_<vendor>_<name>\`，内容一字不改，不物理删除。
4. 每族产出 `index\merge-reports\<family>.json` 与同名 `.md`；字段与实测要求见 `docs\specs\merge-family-spec.md` 第 6、7 节。
5. 族级改造只跑只读命令：`--scan`、`--dry-run`、`--check`、`quick_validate.py`；全库索引收尾统一重建。

## 收尾必查

```powershell
python tools\migrate.py --check
```

通过后确认：每个 `skills\*\*\` 都有 `SKILL.md`；frontmatter 可解析；行数、description、体积、库外路径门禁无新增问题；重复来源与冲突项已登记。判定细则见 `references\gates.md`。

## 铁律

1. 库内维护：技能只在库内改动；不把库外 Agent 目录当源，不做镜像复制。
2. 同一目录不删除：源与目标为同一目录时判 `unchanged`，绝不 `rmtree` 目标。
3. 单一入口：找技能、找文档先查本库索引，不要满盘搜。
4. 第三方只增不改：要改就在 `skills\own\` 下另建自有版本；上游升级会覆盖本地改动，不自动合入。
5. 不迁凭据：`*.key`、`*.pem`、`token*`、`cookie*`、`.env`、`auth.json` 一律跳过；需要配置只留 `.env.example`。
6. 结果以 manifest 为准，不以终端输出为准。

## 命名

| 对象 | 规则 | 示例 |
|---|---|---|
| 技能目录 | 小写 kebab-case，≤40 字符 | `skill-tool-governance` |
| 项目文档 | 优先保留原名；新建用 `日期_主题.md` | `2026-11-24_翻拍复盘.md` |
| 版本 | 后缀 `_v01`、`_v02`，只增不覆盖 | `分镜表_v02.md` |
| 作废物 | 前缀 `作废_`，移入 `archive\` | `作废_旧技能` |
| 临时物 | 放 `_inbox\`，文件名带日期 | `2026-11-24_待归类.md` |

## 判定口诀

- 有 `SKILL.md` → 技能；没有 → 文档或素材。
- 目录内有启动脚本或 `agent_interface.json`、无标准 `SKILL.md` → `toolkits\<tool-name>\`，不进 `skills\`。
- 说不清属于哪 → 先 `_inbox\`，不要硬塞进技能目录。

## 库内自包含约束

- 禁止在技能文件与脚本里写库外绝对路径，或配置 `out_of_library_paths` 列出的库外用户目录占位符；`--check` 扫到即 WARN。
- 脚本默认路径锚定自身位置：库根用 `Path(__file__).resolve().parents[N]` 上溯，不引用库外安装目录。
- 允许来自库外的只有用户当场提供的输入（一个 PDF、一个网址），不预存、不复制。
- 归档目录 `archive\` 不参与扫描与索引统计；停用/已合并目录登记在配置 `suppressed`，不会被重新收录。

## 参考

- `references\structure.md` — 目录树、vendor 代码表、家底与 suppressed 机制
- `references\rules.md` — 排除表、去重、冲突、索引字段、编码、安全
- `references\gates.md` — 质量门禁、排错、manifest 与记录模板
- 合并族规范：`docs\specs\merge-family-spec.md`
