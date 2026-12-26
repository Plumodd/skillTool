# agentskill.md · 技能与文档汇总规范 v1.0

> 生效：2026-11-24 ｜ 适用范围：`<SKILL_LIB>` 下全部技能、工具与 Markdown 文档
> 性质：规范性文件。新增、迁移、改名、清理都先对照本文件；与本文件冲突的旧习惯一律作废。

## 0. 一句话

`<SKILL_LIB>` 是所有 Agent 技能与项目文档的**唯一汇总点**：源目录只读，汇总区可检索、可追溯、可重建。

## 1. 设计原则

1. **单一入口**：找技能、找文档，先来 `<SKILL_LIB>`，不再满盘搜。
2. **非破坏**：默认复制，不移动、不改写任何源目录。各 Agent 的运行时依赖原位置。
3. **可追溯**：每个技能、每份文档都记录来源路径、迁移时间、内容指纹。
4. **内容去重**：同一份技能在四个 Agent 里各存一份时，汇总区只留一份，索引里记全来源。
5. **最小必要**：只收技能本体与文档，不收缓存、虚拟环境、模型权重、成片素材。
6. **只增不改**：第三方技能镜像只读；要改就在 `skills\own\` 下另建自有版本。

## 2. 目录结构

```text
<SKILL_LIB>\
├── agentskill.md              本规范（唯一入口）
├── skills\                    技能汇总
│   ├── own\                   自有技能与工具（可编辑）
│   ├── doubao\                豆包 Agent 技能
│   ├── claude\                Claude Code 技能
│   ├── codex\                 Codex 技能
│   ├── qoder\                 Qoder 技能
│   ├── trae\                  Trae CN 技能
│   ├── agents\                .agents 通用技能
│   ├── kimi\                  Kimi 技能
│   ├── qianwen\               通义千问技能
│   └── quark\                 夸克技能
├── toolkits\                  独立工具包（无标准 SKILL.md，带 agent_interface.json 或启动脚本）
│   ├── VideoUpscaler-720to1080\
│   └── watermark-remover\
├── docs\                      文档汇总
│   ├── projects\              按项目归集
│   │   ├── doubao-chats\
│   │   ├── desktop\
│   │   ├── workbuddy\
│   │   └── own\
│   ├── notes\                 零散笔记、速查
│   └── specs\                 规范、模板、清单
├── index\                     索引
│   ├── INVENTORY.md           人读索引
│   └── inventory.csv          机读清单
├── manifests\                 每次迁移的来源与指纹快照
├── tools\                     扫描、迁移、校验脚本
├── agent-memory\              跨 Agent 共享记忆（USER.md / CHANGELOG.md）
├── _inbox\                    未分类暂存，7 天内必须归位或清空
└── archive\                   停用、过期、重复版本
```

规则：
- 技能只能放在 `skills\<vendor>\<skill-name>\` 两层以内，不再嵌套更深。
- 独立工具包放 `toolkits\<tool-name>\`；有标准 `SKILL.md` 的一律进 `skills\`，不要两处并存。
- 文档只能放在 `docs\projects\<project>\...` 或 `docs\notes\`、`docs\specs\`。
- `archive\` 只收停用物，文件名前缀 `作废_`，不参与索引统计。

## 3. 技能单元规范

### 3.1 必需文件

每个技能目录**必须**有 `SKILL.md`，且 YAML frontmatter 只有两个字段：

```yaml
---
name: kebab-case-name
description: 做什么 + 什么时候用（含触发词与场景）
---
```

- `name` 与目录名一致；跨 vendor 重名时保留各自目录，不改名。
- `description` 必须写“做什么”和“何时用”，不写安装步骤、不写背景故事。
- 正文用祈使句，控制在 500 行内；细节拆到 `references/`。

### 3.2 资源目录

| 目录 | 放什么 | 不放什么 |
|---|---|---|
| `scripts/` | 可执行脚本、校验器 | 缓存、日志、临时输出 |
| `references/` | 按需加载的参考文档 | 与 SKILL.md 重复的内容 |
| `assets/` | 模板、字体、图标、示例素材 | 模型权重、成片、安装包 |

### 3.3 禁止项

技能目录内**不得**出现 `README.md`、`INSTALL.md`、`CHANGELOG.md`、`QUICK_REFERENCE.md` 等附加说明文档。说明只写在 `SKILL.md` 里，避免多个事实源打架。

例外：第三方技能的镜像保留原文件不动；该条强制约束只作用于 `skills\own\` 下的自有技能。

### 3.4 技能根判定

从扫描根向下走，**最上层**包含 `SKILL.md` 的目录即为一个技能单元；其子目录中的 `SKILL.md` 视为该技能的参考文件，不再单独计为技能。

### 3.5 编码

所有 `.md`、`.py`、`.json`、`.txt` 使用 UTF-8（不带 BOM），换行 LF 或 CRLF 均可；CSV 索引使用 UTF-8 with BOM，保证 Excel 直接打开不乱码。

## 4. 命名规范

| 对象 | 规则 | 示例 |
|---|---|---|
| 技能目录 | 小写 kebab-case，≤40 字符 | `creative-production-playbook` |
| vendor 目录 | 小写，见 §5 表 | `doubao` |
| 项目文档 | 优先保留原名；新建用 `日期_主题.md` | `2026-11-24_翻拍复盘.md` |
| 版本 | 后缀 `_v01`、`_v02`，只增不覆盖 | `分镜表_v02.md` |
| 作废物 | 前缀 `作废_`，移入 `archive\` | `作废_旧分镜.md` |
| 临时物 | 放 `_inbox\`，文件名带日期 | `2026-11-24_待归类.md` |

## 5. 分类与来源

### 5.1 tier

| tier | 含义 | 可编辑 | 处理 |
|---|---|---|---|
| `own` | 自己写的技能/工具 | 是 | 完整迁入 `skills\own\` |
| `vendor` | 第三方安装的技能 | 否 | 镜像到对应 vendor |
| `builtin` | Agent 自带、随版本更新 | 否 | 默认只登记来源与数量，不复制 |
| `archive` | 停用、被替代 | 否 | 移入 `archive\` |

### 5.2 vendor 代码表

| 代码 | 来源 |
|---|---|
| `own` | 本机自有：`C:/Users/<USER>\.workbuddy\skills`（WorkBuddy 用户级，主源）、`Desktop\工具`、`workspace\.user_skills`、自建技能 |
| `doubao` | `...\workspace\.skills` |
| `claude` | `C:/Users/<USER>\.claude\skills` |
| `codex` | `C:/Users/<USER>\.codex\skills` |
| `qoder` | `C:/Users/<USER>\.qoder\skills` |
| `qoder-cn` | `C:/Users/<USER>\.qoder-cn\skills` |
| `trae` | `C:/Users/<USER>\.trae-cn\skills` |
| `agents` | `C:/Users/<USER>\.agents\skills` |
| `kimi` | `...\kimi-desktop\daimon-share\daimon\skills` |
| `qianwen` | `...\qwen-agent\<id>\skills` |
| `quark` | `...\quark-agent\<id>\skills` |

新增来源先在本表登记，再进扫描配置。

## 6. 迁移规则

### 6.1 复制，不移动

源目录保持原样。迁移是“镜像”，不是“搬家”。唯一例外：已经位于 `<SKILL_LIB>` 根下的散放目录，可在汇总区内整理归位。

### 6.2 排除表

复制时跳过：

```text
目录：node_modules  .venv  venv  env  __pycache__  .git  .cache  .tmp  dist  build
文件：*.pyc  *.pyo  *.log  *.tmp  *.whl  *.exe  *.msi  *.zip  *.7z  *.mp4  *.mov  *.mkv
大小：单文件 > 20 MB
```

`.env`、密钥、token、cookie、证书一律不迁；如技能必须带配置，只保留 `.env.example`。

### 6.3 去重

- 计算技能目录指纹：`SKILL.md` 内容 + 全部文件的相对路径、大小、内容哈希。
- 指纹相同 → 只保留一份，索引里记录 `sources` 全部来源与 `duplicate_of`。
- 指纹不同但同名 → 各留各的 vendor 目录，不合并；确需并存时目录后缀 `-2`。

### 6.4 文档去重

- 按文件内容 SHA-1 去重；完全相同只留一份，索引记 `dup_of`。
- 同名不同内容视为不同版本，全部保留（历史版本有复盘价值）。

### 6.5 冲突处理

| 情况 | 处理 |
|---|---|
| 目标已存在且指纹相同 | 跳过，标 `unchanged` |
| 目标已存在且指纹不同 | 新建 `<name>-2`，标 `conflict` |
| 复制中断 | 删半成品重来，不留残缺目录 |
| 路径过长 | 用短哈希前缀，禁止静默截断 |

## 7. 索引与清单

### 7.1 `index\inventory.csv`

| 字段 | 说明 |
|---|---|
| `kind` | `skill` / `doc` |
| `vendor` | §5.2 代码 |
| `name` | 技能名或文档名 |
| `tier` | §5.1 |
| `path` | 汇总区相对路径 |
| `source` | 原始绝对路径 |
| `sources` | 全部重复来源，`;` 分隔 |
| `files` | 文件数 |
| `size_kb` | 体积 |
| `fingerprint` | 内容指纹前 12 位 |
| `status` | `new` / `unchanged` / `dup` / `conflict` |
| `migrated_at` | ISO 时间 |

### 7.2 `index\INVENTORY.md`

人读版：按 vendor 分组列技能数与体积；按项目列文档数；单列“重复来源”和“冲突待处理”。

### 7.3 `manifests\manifest-<时间戳>.json`

每次迁移一份：时间、来源根、跳过清单、错误清单、新增/去重统计。迁移结果以 manifest 为准，不以终端输出为准。

## 8. 同步与更新

- **vendor 技能**：只读镜像。季度或装新技能后重扫一次；指纹变了才覆盖，并保留旧版到 `archive\`。
- **own 技能**：WorkBuddy 用户级目录 `C:/Users/<USER>\.workbuddy\skills\` 是当前主源；改技能时**源与汇总区副本必须逐字节同步修改**，否则指纹不一致会让 `--apply` 生成 `<name>-2` 冲突目录。汇总区副本视为只读镜像，不在汇总区单独改内容。
- **自有技能副本**：自动排除 `README.md`/`INSTALL.md`/`CHANGELOG.md`/`QUICK_REFERENCE.md`（§3.3）；源目录里的这些文件保留不动，指纹计算也按排除后结果进行，保证迁移幂等。
- **新增流程**：先放 `_inbox\` → 判断 tier 与 vendor → 按 §6 迁入 → 更新索引。
- **停用流程**：移入 `archive\` → 索引标 `archive` → 不删源。
- `_inbox\` 不允许长期堆放，超过 7 天要么归位要么删。

## 9. 质量门禁

迁移结束必须全过：

1. 每个 `skills\*\*\` 目录都有 `SKILL.md`。
2. frontmatter 可解析，`name`、`description` 非空。
3. 技能目录内无 `README.md` 等附加说明文档。
4. `index\inventory.csv` 行数与实际目录数一致（doc 行与文件数一致）。
5. 无单文件 > 20 MB；无 `.env`、密钥、token。
6. `INVENTORY.md` 的统计与 CSV 汇总一致。
7. 重复来源已记录，冲突项已列在“待处理”。

校验脚本：`python tools\migrate.py --check`。

## 10. 安全与合规

- 不迁任何凭据：`*.key`、`*.pem`、`token*`、`cookie*`、`.env`、`auth.json`。
- 不迁含个人隐私的原始素材（身份证、住址、联系方式截图）；确需保留的放 `docs\notes\private\` 并在索引标 `private`。
- 第三方技能保留原始许可证文件；无许可证的标 `license: unknown`。
- 受版权保护的课程、商业字体、付费模板只登记路径，不复制本体。

## 11. 迁移流程（固定五步）

```powershell
# 1 扫描（只读，出清单，不动文件）
python tools\migrate.py --scan

# 2 预演（打印将复制/跳过的条目）
python tools\migrate.py --dry-run

# 3 执行
python tools\migrate.py --apply

# 4 校验
python tools\migrate.py --check

# 5 看索引
notepad index\INVENTORY.md
```

每一步都可以单独跑；中断后重跑是幂等的，不会重复复制。

文件级重复报告单独生成，不参与迁移：

```powershell
python tools\dedup_report.py    # 生成 index\DUPLICATES.md，只读
```

## 12. 附录

### 12.1 迁移记录示例

```json
{
  "started_at": "2026-11-24T23:10:00+08:00",
  "roots": ["...workspace\\.skills"],
  "copied": 53,
  "deduped": 71,
  "skipped_large": 3,
  "errors": []
}
```

### 12.2 技能目录示例

```text
skills\own\creative-production-playbook\
├── SKILL.md
├── references\
│   ├── film-pipeline.md
│   └── qa-gates.md
├── scripts\
│   ├── media_probe.py
│   └── scaffold_project.py
└── assets\
    └── 分镜表模板.md
```

### 12.3 判定口诀

- 有 `SKILL.md` → 技能；没有 → 文档或素材。
- 能重跑出同样结果 → 进 `scripts\`；只是给人看 → 进 `references\`；要拿来套用 → 进 `assets\`。
- 说不清属于哪 → 先 `_inbox\`，不要硬塞进技能目录。
