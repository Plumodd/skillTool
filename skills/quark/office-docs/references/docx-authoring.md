# Word（DOCX）生成与套版

> 适用：从零新建 Word、Markdown 转 Word、按模板套版/填占位、样式主题、目录与参考文献。修订追踪、批注与结构编辑见 `docx-editing-and-redlining.md`。

## 生成路径选择

| 场景 | 路径 | 工具 |
| --- | --- | --- |
| 已有 .docx 模板（公文/简历/信函/纪要等），填占位或替换内容 | 解包模板 → 改 XML → 打包校验 | `scripts/ooxml/scripts/pack.py` 解包 / `unpack.py` 打包；模板见 `assets/templates/` |
| Markdown 报告（含标题/表格/列表/引用/脚注/参考文献） | 现成转换器，不要现写 md 解析器 | `scripts/md2docx.js` |
| 结构化新文档、自定义样式体系/主题/列表/表格/页眉页脚 | docx-js（Node） | 完整手册 `src/docx-js.md` |
| 纯 Python 生成/拼装、对象模型操作 | python-docx | `requirements.txt` 内 `python-docx` |
| 旧版 `.doc` 先转 `.docx` | 引擎转换 | `scripts/doc2docx.py`，见 `conversion-matrix.md` |

## 模板套版流程

1. 先用 `scripts/extract_text.py` 通读模板结构与占位位置；需要图片/版式参照时 `extract_images.py` 取图。
2. 解包：`python scripts/ooxml/scripts/pack.py <template.docx> <out_dir>`。
3. 在 `word/document.xml`（及页眉页脚 `header*.xml`/`footer*.xml`）内定位占位段落或文本，做最小编辑：保留原有 run、样式与 RSID；只替换目标文本，不重排整段。
4. 打包：`python scripts/ooxml/scripts/unpack.py <dir> <out.docx>`；打包自动跑 OOXML schema 校验，校验不过先修 XML 再交付。
5. 保存 `.docx` 走 `BytesIO` 缓冲再写盘，避免云文件系统 `seek` 失败。

模板清单（`assets/templates/`，只保留一套复用件；大简历变体已精简）：

- 公文/事务：上行文、事项通知、信函格式、命令（令）、印发/批转/转发通知、常委会会议纪要、专题会议纪要、工作简报、呈签单、呈阅单
- 简历：英文标准版/紧凑版、学术英文标准版、中文标准版

## Markdown → Word（md2docx.js）

```bash
node scripts/md2docx.js <input.md> <output.docx> [--cite-detect auto|domain|all|off] [--cite-style gb7714|apa|ieee] [--theme business|standard|official]
```

支持元素与行为细则见 `src/md2docx.md`，要点：

- 标题 1–4 级；表格按内容列宽、数字列右对齐、跨页重复表头、单行不跨页；列表用 Word 正规列表（非 Unicode 符号）；引用块左色条；代码围栏等宽底块；图片等比缩放 + 图注（alt 文本）。
- 主题：`business` 斑马纹 + 表头底色；`standard`/`official` 三线表、表头纯黑加粗（避免白字白底不可见）。

### 引用处理（带引用文档的头号翻车点）

- 编号键优先 URL，无 URL 取引用文字；同一 URL 全篇同号；连续引用合并为一个上标如 `[1,3]`；标点按 GB/T 7714 置于句末标点之前。
- `--cite-detect=auto`：纯域名标注、同源品牌名、句末紧贴正文的标注上标化；已编号 `[1]` 视为已编号；自然语言短语链接（“详见官方文档”）保留原位超链接。
- 文献类型标识 `[J]`/`[EB/OL]`/`[N]`/`[M]` 原样保留；文末原有参考文献小节被吸收进《参考文献》，未被引用的条目单列《延伸阅读》。
- 不支持：带页码重复引用（同上/Ibid./p.35）、作者-年制转脚注、圈号编号；URL 不联网校验。

### 生成后必做校验（引用类文档）

> LibreOffice 转 PDF 不能替代对齐校验：中文版 Word 正文默认两端对齐，未显式声明 `alignment` 的段落会把长 URL 行拉散。

```bash
python scripts/extract_text.py "<out>.docx" -o "<verify>.md" --no-images --links=strip

# 断言 1：来源域名紧贴正文且紧跟句末标点 = 引用没有上标化
grep -nE '[一-龥0-9%]([a-z0-9-]+\.)+(com|org|net|ai|io|cn|edu|gov)([。，；、）】]|$)' "<verify>.md" \
  && echo "❌ 引用未上标化" || echo "✅ 无引用与正文混排"

# 断言 2：每个含文字段落都显式声明对齐（缺 w:jc 会被两端对齐拉散）
python3 - "<out>.docx" <<'PY'
import re, sys, zipfile
x = zipfile.ZipFile(sys.argv[1]).read('word/document.xml').decode('utf-8')
miss = [p for p in re.findall(r'<w:p>(.*?)</w:p>', x, re.S) if '<w:t' in p and 'w:jc' not in p]
print("❌ %d 个段落未声明对齐" % len(miss) if miss else "✅ 所有段落均显式声明对齐")
PY

# 断言 3：正文上标编号数与《参考文献》条目数一致
grep -oE '\[[0-9]+(,[0-9]+)*\]' "<verify>.md" | tr -d '[]' | tr ',' '\n' | sort -un | wc -l
grep -cE '^\[[0-9]+\] ' "<verify>.md"
```

`extract_text.py` 产出的 `[^n]` 正文标记 + 文末「脚注：」区，可作为 md2docx 的显式通道输入转回 Word 脚注，无需 URL。

## docx-js 编写约束（P0）

- 所有字符串用**反引号**包裹；单串不超 120 字符；不用 `\n` 换行（多行拆成多个段落）。
- 列表必须用正规 `BulletLevel`/`NumberLevel`，严禁 `-`/`*`/`·` Unicode 符号冒充列表。
- 引用必须上标编号 / 脚注 / 括注降级，**不得**做成行内链接。
- 字体：正文中文宋体/黑体、西文 Times New Roman 或 Calibri；字号为半磅值（pt × 2）；行距 twips（240 = 单倍）；页边距 1cm ≈ 567 twips。
- 表格：定义列宽、表头重复、单元格垂直居中；斑马纹/底色克制；图片按页宽等比缩放，给图注。
- 设计令牌（字号/间距/边距/配色）、公文 GB/T 9704、学术论文、商务场景规范、脚注 API、分页与页眉页脚，全部见 `src/docx-js.md`。

## 目录

文档需要自动目录时：在 Word 中插入 TOC 域（标题样式已套用的前提下）；`scripts/catalogue.py` 可在具备 `lark-cli` 环境时刷新已有 TOC 域。纯本地生成的目录页码需在 Word/WPS 打开后更新域。

## 坑位速查

| 问题 | 处置 |
| --- | --- |
| `docx` npm 包缺失 | 在技能根目录 `npm install`；不要手写 md 解析器替代转换器 |
| 表格白字白底不可见 | `standard`/`official` 主题表头用纯黑加粗，不用 `headerText` 白字 |
| 长 URL 行被拉散 | 跑断言 2，补显式 `alignment=left` |
| 参考文献两套体系 | 转换器自动吸收原文献小节；未引用条目进《延伸阅读》 |
| 保存后损坏 | 确认经 `BytesIO` 写盘；重新打包跑 schema 校验 |

## 保留的上游原文

- `src/docx-js.md`：docx-js 样式规范、设计令牌、列表/表格/引用/脚注/图片/分页/页眉页脚全手册
- `src/md2docx.md`：转换器元素行为、引用识别规则、不支持项与告警
- `src/md-struct.md`：Markdown 结构约定
