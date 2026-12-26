# frontmatter 与触发词

读它之前：SKILL.md 已就位，需要把 description 写准、或多技能抢触发要消解时读本文件。
读它之后：只改 frontmatter 与路由表，不靠正文里的“优先级”做仲裁。

## 1 唯一被始终读取的字段

Agent 只看 `name` 与 `description` 决定要不要读正文。因此：

- “何时使用”必须全部落在 description 里；正文写“何时使用本技能”等于没写。
- 正文写完后回头改 description：两者要能对上，description 承诺的能力正文必须有对应流程。

## 2 description 模板

```text
<做什么，一句话>。当用户<场景 1>、<场景 2>、<场景 3>时使用。触发词：<中文口语 3-6 个>、<英文别名 1-3 个>。
```

例：

```yaml
description: 读写与改造 .docx 文档（含修订、批注、格式保留、纯文本抽取）。当用户要新建或编辑 Word 文档、处理修订与批注、把 docx 转文本或转 PDF 时使用。触发词：Word、docx、文档修订、批注、转 PDF。
```

写法禁忌：

- 不写“这是一个用于…的 skill”这类元描述。
- 不写安装步骤、作者、版本、价格。
- 不堆同义词到 30 个词以上：覆盖用户真实说法即可，过长会稀释匹配。

## 3 触发冲突消解

同一句话被两个技能同时命中时，按下表处理，从上到下依次尝试：

| 手段 | 做法 | 例子 |
|---|---|---|
| 收窄上位技能 | 把宽泛技能的场景限定到明确的输入/产物 | `pdf` 不再声明“所有 PDF 相关”，改为“抽取、合并、拆分、表单、扫描件 OCR”，纯生成类 PDF 归 `office-docs` |
| 下放子能力 | 把子能力并入族技能，作为 reference 分支 | 23 个 `arkcli-*` 子命令合并为 `arkcli`，子命令进 references |
| 加否定边界 | 在 description 里写明“不负责 X，交给 Y” | “不做飞书文档在线编辑，那属于 lark-suite” |
| 换触发词 | 用用户真实口语替换内部术语 | “改一下简历”优先于“文档结构化重排” |

合并同类技能时，把被并入技能的原始触发词全部收进族技能的 description 或 references 路由表，不要丢失：用户仍会说老词。

## 4 命名

- 技能目录：小写 kebab-case，≤40 字符，用能力名而不是来源名（`office-slides` 好于 `pptx-qianwen`）。
- 合并族：族名要能概括其中最宽的用法（`lark-suite`、`browser-automation`），不要用“misc”“utils”“toolbox”。
- references 文件名：子能力名 + 语义，如 `references/calendar.md`、`references/form-filling.md`。

## 5 自查清单

- [ ] name 与目录名一致
- [ ] description ≤ 约 5 行，含“做什么 + 何时用 + 触发词”
- [ ] 触发词覆盖老技能的原始说法
- [ ] 与相邻技能的 description 无整句重复
- [ ] 正文不再重复“何时使用”
