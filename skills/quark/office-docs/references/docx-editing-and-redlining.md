# Word（DOCX）编辑、修订追踪与批注

> 适用：读取/诊断已有 docx、修订追踪（痕迹保留）、批注、拒绝修订、OOXML 结构级编辑、样式诊断。新建与套版见 `docx-authoring.md`。

## 读取与诊断（先读后改）

| 目的 | 脚本 | 说明 |
| --- | --- | --- |
| 提取正文（含脚注/尾注/上标编号/表格文本/超链接） | `scripts/extract_text.py <docx> -o <out.md> [--no-images] [--links=strip]` | 产出 `[^n]` 标记 + 文末脚注区，可与 md2docx 往返 |
| 提取表格结构 | `scripts/extract_tables.py <docx> [--format md\|csv]` | 列宽/合并单元格信息随表保留 |
| 提取内嵌图片 | `scripts/extract_images.py <docx> <out_dir>` | 按 `p{页}_img{序号}.{ext}` 落盘 |
| 文档结构/样式诊断 | `scripts/doctor.py <docx>` | 报告样式、编号、表格、图片与可疑问题 |
| 全文多维度读取（段落/样式/引用/图片） | `scripts/read.py <docx> [--mode all\|text\|style\|refs\|images]` | 复杂文档先通读再定位改动 |
| 参考文献引用核对 | `scripts/docx_citations.py <docx>` | 检查上标编号与文献条目对应 |
| 刷新已有 TOC 域 | `scripts/catalogue.py <docx>` | 需 `lark-cli` 环境；无则提示不处理 |

## 修订追踪（法律 / 学术 / 政府文档必走）

### 核心原则

- **仅标记实际变更的文本**；未变更部分保留原始 `<w:r>` 元素与 RSID，不重写整段。
- 按 **3–10 个相关变更分组**，逐批实施并验证；每批前重新 grep XML 定位（行号在每次脚本运行后变化）。
- 严禁修改他人 `<w:ins>`/`<w:del>` 内的文本；删除他人插入必须用**嵌套删除**；每处编辑必须用 `<w:ins>` 或 `<w:del>` 正确追踪。
- 署名：`w:author`/`w:initials` 具备归属含义，法律/学术场景务必显式指定；可用环境变量 `DOCX_AUTHOR`/`DOCX_INITIALS` 设默认。

### 标准 XML 模式

文本插入：

```xml
<w:ins w:id="1" w:author="张三" w:date="2026-11-25T10:00:00Z">
  <w:r w:rsidR="00792858"><w:t>插入文本</w:t></w:r>
</w:ins>
```

文本删除：

```xml
<w:del w:id="2" w:author="张三" w:date="2026-11-25T10:00:00Z">
  <w:r w:rsidDel="00792858"><w:delText>删除文本</w:delText></w:r>
</w:del>
```

删除他人插入（嵌套）：

```xml
<w:ins w:author="Jane Smith" w:id="16">
  <w:del w:author="张三" w:id="40"><w:r><w:delText>monthly</w:delText></w:r></w:del>
</w:ins>
<w:ins w:author="张三" w:id="41"><w:r><w:t>weekly</w:t></w:r></w:ins>
```

### 工作流

1. 取 Markdown 表示：`pandoc --track-changes=all file.docx -o "$SKILL_OUT/current.md"`
2. 按章节/类型/位置识别并分组变更；用 grep 模式定位，不用 Markdown 行号。
3. 通读 `src/ooxml.md`（重点「Document 编辑库」「修订追踪 XML 模式」）；解包 `python scripts/ooxml/scripts/unpack.py file.docx "$SKILL_OUT/unpacked"`，记录建议 RSID。
4. 分批实施：每批前 grep `word/document.xml` 确认文本位置与 `<w:r>` 拆分；`get_node` 定位 → 构造替换 XML → `doc.save()`。
5. 打包：`python scripts/ooxml/scripts/pack.py "$SKILL_OUT/unpacked" "$SKILL_OUT/<name>.docx"`（自动跑 schema 校验）。
6. 最终验证：`pandoc --track-changes=all "<name>.docx" -o "<name>-verification.md"`，逐批核对还原后文本与原始一致。

### Document 编辑库速览

初始化时库根目录指到含 `scripts/` 与 `ooxml/` 的那一层（不能指到 `scripts/`）。常用操作：最小编辑替换单词/数字、完整替换保留格式、插入新内容（属性自动注入）、部分删除/修改他人插入、整 run/整段删除、添加编号列表项；批注可跨修订、段落、对新修订批注、回复已有批注；拒绝修订（拒绝插入包裹为删除 / 拒绝删除创建插入恢复 / 拒绝段落内全部插入或删除）；图片插入（复制图片并算全宽尺寸、加关系与内容类型）。节点定位支持按文本、行号范围、属性、精确行号及组合过滤；文本重复时用行号范围消歧。完整 API 见 `src/ooxml.md`。

### 保存与验证

- `save()` 自动验证并回写；可保存到其他位置；`skip_validation` 仅调试用。
- 直接 DOM 操作：访问任意 XML 文件、DOM 增删节点、通用替换（无修订追踪）、节点前插入、链式插入。
- 保存经 `BytesIO` 缓冲再写盘。

## 批注

- 段落批注、跨修订批注、对新创建修订批注、回复已有批注，均走 Document 库批注 API；作者与时间随修订署名一致。
- 批注引用范围落在目标 run/段落的 `commentRangeStart`/`End` 之间，不要跨未相关内容。

## 样式与结构约束（OOXML）

- 段落/文本/标题/列表/表格/页面布局/关联文件/图片嵌入/超链接的元素速查，见 `src/ooxml.md`「内容元素速查」。
- 图片约束：嵌入图片需同步更新关系（`document.xml.rels`）与内容类型；全宽尺寸按页面可用宽等比换算。
- 修订标记规则、Schema 合规要求见 `src/ooxml.md` 开头两节。

## 坑位速查

| 问题 | 处置 |
| --- | --- |
| 校验报「他人 ins/del 文本被改」 | 恢复他人原文，改用嵌套删除/插入包裹自己的变更 |
| 打包 schema 校验失败 | 按校验信息修 XML；先修再交付，不要跳过校验 |
| 行号定位漂移 | 每批重新 grep；行号不能跨脚本运行沿用 |
| 改完段落格式丢失 | 未变更文本保留原 `<w:r>` 与样式；不要整段重写 |
| 图片显示红叉/缺失 | 检查 rels 关系与 content-type 是否同步更新 |
| TOC 页码不刷新 | 本地域需在 Word/WPS 打开后更新；无 lark-cli 时 `catalogue.py` 不处理 |

## 保留的上游原文

- `src/ooxml.md`：OOXML 编辑技术手册、Document 库 API、修订 XML 模式与工作流、DOM 操作
