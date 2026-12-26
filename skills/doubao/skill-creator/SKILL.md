---
name: skill-creator
description: 创建、改造、校验与安装 Agent Skill 的完整流程（含 description 触发词设计、正文瘦身、references 拆分、脚本化与打包安装）。当用户要新建一个技能、重写或合并已有技能、设计或消解技能触发词、把长技能压到 500 行内、生成 references/scripts/assets、跑 init_skill.py 或 quick_validate.py、从 GitHub 或压缩包安装技能时使用。触发词：创建技能、写 SKILL.md、改技能、技能触发词、description 怎么写、合并技能、技能瘦身、技能结构、安装技能、skill install、quick_validate。
---

# Skill Creator

面向“另一个 Agent 实例”写技能：只写它猜不到的东西，其余交给它自己的判断。

## 路由

先判断这次是四类动作里的哪一类，再读对应参考文件。

| 用户意图 | 先做 | 参考 |
|---|---|---|
| 新建技能 | 确认 3 个真实使用例子 → 落盘骨架 → 写正文 | `references/authoring.md` |
| 改/合并已有技能 | 盘点成员差异 → 定族名与路由表 → 拆 references | `references/authoring.md`、`references/provenance.md` |
| 触发不准、多个技能抢触发 | 重写 description 的“做什么+何时用+触发词” | `references/frontmatter-and-triggers.md` |
| 装/卸/校验技能 | 跑脚本，不手写目录 | `references/validation-and-install.md` |

## 骨架

```text
<skill-name>/
├── SKILL.md          必需；frontmatter 仅 name、description 两个字段
├── references/       按需加载的长文档（一个子能力一份，一级目录，不嵌套）
├── scripts/          确定性代码，可执行而无需读入上下文
├── assets/           输出用的模板、字体、图标，不进上下文
└── LICENSE.txt       来自第三方的脚本或许可证必须保留
```

不要创建 `README.md`、`INSTALL.md`、`CHANGELOG.md`、`QUICK_REFERENCE.md`：说明只写在 `SKILL.md`，多一个文件就多一个会过时的事实源。

## 六步

1. **问出例子**。拿到 2–3 句“用户真的会这么说”的原话，包含触发句；没有例子不动手。
2. **判复用点**。逐个例子推演：哪段会重复写（→ `scripts/`）、哪段知识会反复查（→ `references/`）、哪个文件会被反复套用（→ `assets/`）。
3. **定触发**。写 description：做什么 + 何时用 + 触发词，把“何时用”全部放进 description，正文不再写“何时使用本技能”。
4. **写正文**。祈使句，先给路由表，再给固定流程，最后给边界与失败回退；正文 ≤500 行，逼近上限就拆 references。
5. **拆参考**。references 只放 SKILL.md 里没有的细节，每份开头写一行“读它之前/之后做什么”，>100 行加目录。
6. **验收**。跑 `scripts/quick_validate.py <技能目录>`；用 3 条真实话术做触发测试，确认本技能命中且不与邻居抢；记录实测（任务、命令、结果）。

## 硬约束

- `name` 与目录名一致，小写 kebab-case，≤40 字符。
- frontmatter 只允许 `name`、`description`，不写 version、display_name、license 之类的扩展字段（历史技能里的扩展字段不改动，但新建一律不加）。
- description 一句话说清“做什么 + 何时用”，把用户可能说出的中文口语词一并列入触发词。
- 单个文件 ≤20 MB；缓存、`node_modules`、`.venv`、`__pycache__`、示例大素材一律不进技能目录。
- 改第三方技能前先留原件：可回滚优先于“改得干净”。

## 边界

- 只做技能文件本身，不替用户改业务数据；实测用只读或可回滚操作。
- 第三方上游会覆盖本地改动：合并或改写第三方技能时，在 `references/provenance.md` 级说明里记一行“来源 + 上游升级会覆盖”，别指望上游自动合入。
- 技能之间出现抢触发，优先改 description 的触发词，不要靠正文里的“优先级”说明。

## 参考

- `references/authoring.md` — 设计原则、自由度、渐进披露三种拆分模式
- `references/frontmatter-and-triggers.md` — description 写法、触发词冲突消解、命名
- `references/validation-and-install.md` — 五个脚本的用法与验收
- `references/openai-yaml.md` — `agents/openai.yaml` 字段规范
- `references/provenance.md` — 本技能的来源、合并口径与上游覆盖风险
