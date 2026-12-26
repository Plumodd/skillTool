# 校验与安装

读它之前：技能目录已写好，需要生成骨架、校验、或从外部装技能时读本文件。
读它之后：直接用脚本，不手写目录结构或 frontmatter。

以下脚本都在本技能 `scripts/` 下，路径相对技能目录；用 `python` 直接调用。

## 1 生成新技能骨架

```bash
python scripts/init_skill.py <skill-name> --path <技能根目录>
```

- 在 `<技能根目录>` 下新建 `<skill-name>/`，生成带 TODO 的 `SKILL.md`，并预建 `scripts/`、`references/`、`assets/` 与示例文件。
- 示例文件用完删掉，别留在成品里。
- 技能根取本库自身的 `skills\<vendor>\`，不要指向库外目录；脚本里的默认路径一律按 `Path(__file__).resolve().parents[4]` 锚定库根。

## 2 校验

```bash
python scripts/quick_validate.py <技能目录>
```

检查 frontmatter 是否可解析、`name` 与 `description` 是否非空、`name` 与目录名是否一致、目录内是否出现被禁止的附加说明文档。报错就改文件，不要改脚本。

## 3 生成 agents/openai.yaml

```bash
python scripts/generate_openai_yaml.py <技能目录>
```

字段含义见 `references/openai-yaml.md`。只在需要对外发布或兼容该目录结构的运行时里生成。

## 4 列出与安装外部技能

```bash
python scripts/list-skills.py --help
python scripts/install-skill-from-github.py --help
```

安装脚本从 GitHub 拉取单个技能目录到本地技能根，支持指定分支与目标目录。安装前先 `list-skills.py` 清点现有同名技能，避免生成 `<name>-2` 之类的重复目录。

## 5 交付前验收（必须留痕）

| 检查 | 判据 |
|---|---|
| frontmatter | `quick_validate.py` 通过 |
| 行数 | `SKILL.md` ≤500 行，超了拆 references |
| 体积 | 目录内无 >20 MB 单文件，无缓存目录 |
| 触发 | 3 条真实话术测试，本技能命中、邻居不抢 |
| 可用 | 至少跑一次真实最小任务（只读或可回滚），记下命令与结果 |

实测记录写进技能的 `references/` 说明或治理库的合并说明文档，格式：任务原话 → 执行的命令/步骤 → 结果 → 是否需回退。
