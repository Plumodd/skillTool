# 精准局部手术：只改点名的几页，其余字节不动

> 读它之前：确认是改**现有** `.pptx`，且只动指定页的指定文字；没有可对齐的生成脚本副本。
> 本链路只用 Python 标准库直改 OOXML，**不经过 python-pptx**——那一层保存时会整包重序列化，未建模部件（think-cell、内嵌工作簿、内嵌字体）能否活下来取决于其实现，与"除了点名的几个字一个字节都不动"的承诺冲突。

## 1. 三步闭环

脚本在 `scripts/surgical/`，用绝对路径调用；路径含空格加引号。

```bash
# ① 看清：页面清单 + 每段文字的稳定地址 + 碰不得的部件
python scripts/surgical/prep.py "报告.pptx"
python scripts/surgical/prep.py "报告.pptx" --slide 4

# ② 落刀：ops 点名要改哪几段（先 dry-run）
python scripts/surgical/edit.py "报告.pptx" --ops ops.json --dry-run
python scripts/surgical/edit.py "报告.pptx" --ops ops.json

# ③ 核对：结构没坏、只有该变的页变了
python scripts/surgical/verify.py --self "报告.pptx"
python scripts/surgical/verify.py --before ".报告.pptx.before.pptx" --after "报告.pptx"
```

## 2. 两种 op（可混用、可跨页）

```json
[
  {"id": "s4#p0", "text": "架构拆解：KDA 与注意力残差"},
  {"slide": 4, "find": "百万上下文", "replace": "长上下文"}
]
```

| 写法 | 语义 |
|---|---|
| `{"id": "s4#p0", "text": "新文字"}` | 整段替换；`id` 来自 `prep.py`，最精确 |
| `{"slide": 4, "find": "旧", "replace": "新"}` | 该页所有段落子串替换；一段都没命中即报错退出，不假装改过 |

- 页号永远是**放映顺序**（`p:sldIdLst` 第 N 条），不是 `slideN.xml` 里的数字。
- 含软换行的段落（`prep.py` 标 `{2 行}`、文字显示 `⏎`）：新文本必须给出**同样行数**，用 `\n` 分隔；行数不一致直接报错。增删换行请在编辑器里做。
- 含自动字段（页码/日期，`a:fld`）的段落拒绝改写：改了也会被自动值覆盖。

## 3. 内置保护

- **文件锁**：另一任务正在改同一份文件时报错退出，不排队；进程死亡锁自动释放。
- **自动备份**：就地编辑前在同目录留 `.<文件名>.before.pptx`（恒定一份）；核对失败时它是恢复原件的唯一依据。
- **写盘前复检**：编辑期间文件被别的程序改动（典型：用户在 PowerPoint 里保存）则放弃写盘，原文件保持对方新内容，基于现状重跑。
- **三道自检**：改过的 XML 必须能解析；部件类别不许减少、页数不许变；逐 op 复核目标段落真的变成预期文字。任一不过不写盘。

## 4. 保证与代价

**保证**

- 没被点名的部件（`ppt/tags/`、`ppt/embeddings/`、`ppt/webextensions/`、`ppt/fonts/`、`ppt/media/`、母版与版式）在新包里与原包字节一致；重打包逐条克隆 `ZipInfo`，压缩方式与时间戳不动。
- 只重写点名页面的 slide 部件；别的页在审阅面板里不会变成待审。

**代价（有意取舍）**

- 一段内原本多种格式（半句粗体）时，新文字整体继承该段第一个 run 的格式；保住分段格式就分别改每个 run 所在段落。
- 只改文字。加页/删页/挪版面/换图不在本链路范围，转改版或美化路由。
- 改前请用户关闭 PowerPoint/WPS 里打开的这份文件；含大嵌入媒体的 deck 编辑较慢，不要并发改多个大 deck。

## 5. 何时放弃本链路

- 需要整页重构、重排版式、新增组件 → `template-retarget.md`。
- 原稿有对齐的生成脚本/工作副本 → 改工作副本，不碰 `.pptx`。
- 检测到加载项但需要改其关联内容 → 保留原件说明，不在手术链路上硬改。
