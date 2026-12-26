# 来源与合并说明

读它之前：需要判断本技能能否被上游覆盖、或想知道某段内容出自哪一份原始技能时读本文件。
读它之后：不要在正文里补写来源路径；来源只记在本文件与治理库的合并说明里。

## 1 本技能是合并族

| 成员（原始技能名） | 来源镜像 | 并入方式 |
|---|---|---|
| `skill-creator-for-work` | doubao 镜像 | 主体骨架、六步流程、创建位置规则并入正文 |
| `skill-creator` | kimi 镜像 | 命名规则、打包与发现章节并入 `references/authoring.md`、`references/frontmatter-and-triggers.md` |
| `skill-creator` | codex 镜像 | `scripts/init_skill.py`、`scripts/quick_validate.py`、`scripts/generate_openai_yaml.py`、`references/openai-yaml.md`、`LICENSE.txt` 原样保留 |
| `skill-installer` | codex 镜像 | 安装类脚本 `install-skill-from-github.py`、`list-skills.py`、`github_utils.py` 与安装流程并入 `references/validation-and-install.md` |

四个原始目录已移入治理库 `archive\`，前缀 `作废_`，内容未删改，需要比对时可原样取回。

## 2 合并口径

- 同一能力只保留一个触发入口，原始技能的触发词全部收进本技能 description 或路由表。
- 四份文档重复的“什么是 Skill / 渐进披露 / 自由度”只保留一份，落 `references/authoring.md`。
- 脚本不重写，原样搬运并保留许可证；脚本内的路径参数改为调用时传入，不写死任何磁盘位置。

## 3 上游覆盖风险

codex 与 kimi 的镜像随其应用版本更新，上游升级会整目录覆盖本地版本，**不会自动合入本技能**。因此：

- 上游若新增脚本或章节，需手工摘取到本技能对应文件，并在本文件追加一行记录。
- 本技能不再依赖任何库外目录；即使上游目录被删除或移位，本技能仍可独立使用。

## 4 变更记录

| 日期 | 变更 | 影响文件 |
|---|---|---|
| 2026-11-25 | 由 4 个同族技能合并为首版 | `SKILL.md`、`references/*`、`scripts/*` |
