# OOXML 编辑技术手册

**阅读须知：使用 Document 库编辑 Word 文档前，请完整阅读本文档。** 内容涵盖：

- [XML 规范与约束](#xml-规范与约束) — Schema 合规、命名空间、元素排序
- [内容元素速查](#内容元素速查) — 段落、标题、列表、表格、图片、超链接的 XML 模式
- [Document 编辑库](#document-编辑库) — Python API 初始化、修订追踪、批注管理、图片插入
- [修订追踪 XML 模式](#修订追踪-xml-模式) — 插入/删除/嵌套修订的标准 XML 结构

## XML 规范与约束

### Schema 合规要求

- **`<w:pPr>` 子元素顺序**：`<w:pStyle>` → `<w:numPr>` → `<w:spacing>` → `<w:ind>` → `<w:jc>`
- **空白保留**：含前导/尾随空格的 `<w:t>` 必须声明 `xml:space='preserve'`
- **字符编码**：ASCII 内容中的 Unicode 字符需转义 — `"` → `&#8220;`，`'` → `&#8217;`，`—` → `&#8212;`

### 修订标记规则

- `<w:del>` 和 `<w:ins>` 置于 `<w:r>` **外部**，携带 `w:author="Claude"` 属性
- 标签必须正确闭合：`<w:ins>...</w:ins>`、`<w:del>...</w:del>`，严禁混用
- RSID 格式为 8 位十六进制：仅含 `0-9` 和 `A-F`，如 `00AB1234`
- `<w:trackRevisions/>` 在 settings.xml 中位于 `<w:proofState>` 之后

### 图片约束

- 图片文件放入 `word/media/`，在 `document.xml` 中通过关系 ID 引用
- 必须计算尺寸防止页面溢出，保持宽高比

## 内容元素速查

### 段落与文本

```xml
<w:p>
  <w:r><w:t>正文内容</w:t></w:r>
</w:p>
```

### 标题与样式

```xml
<!-- 文档标题 -->
<w:p>
  <w:pPr>
    <w:pStyle w:val="Title"/>
    <w:jc w:val="center"/>
  </w:pPr>
  <w:r><w:t>文档标题</w:t></w:r>
</w:p>

<!-- 二级标题 -->
<w:p>
  <w:pPr><w:pStyle w:val="Heading2"/></w:pPr>
  <w:r><w:t>章节标题</w:t></w:r>
</w:p>
```

### 文字格式

```xml
<w:r><w:rPr><w:b/><w:bCs/></w:rPr><w:t>粗体</w:t></w:r>
<w:r><w:rPr><w:i/><w:iCs/></w:rPr><w:t>斜体</w:t></w:r>
<w:r><w:rPr><w:u w:val="single"/></w:rPr><w:t>下划线</w:t></w:r>
<w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>高亮</w:t></w:r>
```

### 列表

```xml
<!-- 有序列表 -->
<w:p>
  <w:pPr>
    <w:pStyle w:val="ListParagraph"/>
    <w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>
    <w:spacing w:before="240"/>
  </w:pPr>
  <w:r><w:t>第一项</w:t></w:r>
</w:p>

<!-- 重新编号：使用不同的 numId -->
<w:p>
  <w:pPr>
    <w:pStyle w:val="ListParagraph"/>
    <w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr>
    <w:spacing w:before="240"/>
  </w:pPr>
  <w:r><w:t>新列表第一项</w:t></w:r>
</w:p>

<!-- 无序列表（二级缩进） -->
<w:p>
  <w:pPr>
    <w:pStyle w:val="ListParagraph"/>
    <w:numPr><w:ilvl w:val="1"/><w:numId w:val="1"/></w:numPr>
    <w:spacing w:before="240"/>
    <w:ind w:left="900"/>
  </w:pPr>
  <w:r><w:t>子项</w:t></w:r>
</w:p>
```

### 表格

```xml
<w:tbl>
  <w:tblPr>
    <w:tblStyle w:val="TableGrid"/>
    <w:tblW w:w="0" w:type="auto"/>
  </w:tblPr>
  <w:tblGrid>
    <w:gridCol w:w="4675"/><w:gridCol w:w="4675"/>
  </w:tblGrid>
  <w:tr>
    <w:tc>
      <w:tcPr><w:tcW w:w="4675" w:type="dxa"/></w:tcPr>
      <w:p><w:r><w:t>单元格 1</w:t></w:r></w:p>
    </w:tc>
    <w:tc>
      <w:tcPr><w:tcW w:w="4675" w:type="dxa"/></w:tcPr>
      <w:p><w:r><w:t>单元格 2</w:t></w:r></w:p>
    </w:tc>
  </w:tr>
</w:tbl>
```

### 页面布局

```xml
<!-- 分页符 -->
<w:p>
  <w:r><w:br w:type="page"/></w:r>
</w:p>

<!-- 居中段落 -->
<w:p>
  <w:pPr>
    <w:spacing w:before="240" w:after="0"/>
    <w:jc w:val="center"/>
  </w:pPr>
  <w:r><w:t>居中文本</w:t></w:r>
</w:p>

<!-- 段落级字体 -->
<w:p>
  <w:pPr>
    <w:rPr><w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/></w:rPr>
  </w:pPr>
  <w:r><w:t>等宽字体</w:t></w:r>
</w:p>

<!-- 行内字体 -->
<w:p>
  <w:r>
    <w:rPr><w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/></w:rPr>
    <w:t>Courier New 字体</w:t>
  </w:r>
  <w:r><w:t> 默认字体</w:t></w:r>
</w:p>
```

### 关联文件更新

添加内容时需同步更新：

**`word/_rels/document.xml.rels`：**

```xml
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>
<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>
```

**`[Content_Types].xml`：**

```xml
<Default Extension="png" ContentType="image/png"/>
<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>
```

### 图片嵌入

```xml
<w:p>
  <w:r>
    <w:drawing>
      <wp:inline>
        <wp:extent cx="2743200" cy="1828800"/>
        <wp:docPr id="1" name="Picture 1"/>
        <a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
          <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
            <pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
              <pic:nvPicPr>
                <pic:cNvPr id="0" name="image1.png"/>
                <pic:cNvPicPr/>
              </pic:nvPicPr>
              <pic:blipFill>
                <a:blip r:embed="rId5"/>
                <a:stretch><a:fillRect/></a:stretch>
              </pic:blipFill>
              <pic:spPr>
                <a:xfrm><a:ext cx="2743200" cy="1828800"/></a:xfrm>
                <a:prstGeom prst="rect"/>
              </pic:spPr>
            </pic:pic>
          </a:graphicData>
        </a:graphic>
      </wp:inline>
    </w:drawing>
  </w:r>
</w:p>
```

### 超链接

**外部链接：**

```xml
<!-- document.xml -->
<w:hyperlink r:id="rId5">
  <w:r>
    <w:rPr><w:rStyle w:val="Hyperlink"/></w:rPr>
    <w:t>链接文本</w:t>
  </w:r>
</w:hyperlink>

<!-- word/_rels/document.xml.rels -->
<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
              Target="https://www.example.com/" TargetMode="External"/>
```

**内部书签链接：**

```xml
<!-- 链接 -->
<w:hyperlink w:anchor="myBookmark">
  <w:r>
    <w:rPr><w:rStyle w:val="Hyperlink"/></w:rPr>
    <w:t>跳转到书签</w:t>
  </w:r>
</w:hyperlink>

<!-- 书签目标 -->
<w:bookmarkStart w:id="0" w:name="myBookmark"/>
<w:r><w:t>目标内容</w:t></w:r>
<w:bookmarkEnd w:id="0"/>
```

**Hyperlink 样式定义（styles.xml 必需）：**

```xml
<w:style w:type="character" w:styleId="Hyperlink">
  <w:name w:val="Hyperlink"/>
  <w:basedOn w:val="DefaultParagraphFont"/>
  <w:uiPriority w:val="99"/>
  <w:unhideWhenUsed/>
  <w:rPr>
    <w:color w:val="467886" w:themeColor="hyperlink"/>
    <w:u w:val="single"/>
  </w:rPr>
</w:style>
```

## Document 编辑库

使用 `scripts/document.py` 中的 Document 类处理修订追踪和批注。该库自动管理基础设施（people.xml、RSID、settings.xml、批注文件、关系、内容类型）。仅在库不支持的复杂场景下才使用直接 XML 操作。

**Unicode 与实体处理：**

- **查找**：实体表示法和 Unicode 字符均可 — `contains="&#8220;Company"` 和 `contains="\u201cCompany"` 匹配相同文本
- **替换**：两种写法均可，系统根据文件编码自动转换（ascii → 实体，utf-8 → Unicode）

### 初始化

**定位 skill 根目录**（包含 `scripts/` 和 `ooxml/` 的目录）：

```bash
find /mnt/skills -name "document.py" -path "*/docx/scripts/*" 2>/dev/null | head -1
```

**设置 PYTHONPATH 运行脚本：**

```bash
# 必须是 skill 根目录（含 scripts/ 与 ooxml/ 的那一层），不能指到 scripts/
PYTHONPATH=<skill根目录> python your_script.py
```

**脚本中导入：**

```python
from scripts.document import Document, DocxXMLEditor

# 基础初始化（自动创建临时副本并配置基础设施）
doc = Document('unpacked')

# 自定义作者（署名会写入 w:author，具备归属含义，法律/学术场景务必显式指定）
doc = Document('unpacked', author="John Doe", initials="JD")

# 也可用环境变量设定默认署名，免得每处都传：
#   export DOCX_AUTHOR="张三"  DOCX_INITIALS="Z"

# 启用修订追踪模式
doc = Document('unpacked', track_revisions=True)

# 指定 RSID
doc = Document('unpacked', rsid="07DC5ECB")
```

### 修订追踪操作

**核心原则**：仅标记实际变更的文本。未变更文本保留在 `<w:del>`/`<w:ins>` 标签之外。

**属性自动注入**：Document 类自动为新元素注入 w:id、w:date、w:rsidR、w:rsidDel、w16du:dateUtc、xml:space 等属性。保留原文时，复制原始 `<w:r>` 元素及其属性以维护文档完整性。

**方法选择指南**：

- **修改普通文本**：`replace_node()` 配合 `<w:del>`/`<w:ins>` 标签，或 `suggest_deletion()` 删除整个 `<w:r>`/`<w:p>`
- **部分修改他人修订**：`replace_node()` 在其 `<w:ins>`/`<w:del>` 内嵌套你的修改
- **完全拒绝他人插入**：对 `<w:ins>` 使用 `revert_insertion()`（不要用 `suggest_deletion()`）
- **完全拒绝他人删除**：对 `<w:del>` 使用 `revert_deletion()` 恢复已删内容

```python
# 最小编辑 — 替换单词："The report is monthly" → "The report is quarterly"
node = doc["word/document.xml"].get_node(tag="w:r", contains="The report is monthly")
rpr = tags[0].toxml() if (tags := node.getElementsByTagName("w:rPr")) else ""
replacement = f'<w:r w:rsidR="00AB12CD">{rpr}<w:t>The report is </w:t></w:r><w:del><w:r>{rpr}<w:delText>monthly</w:delText></w:r></w:del><w:ins><w:r>{rpr}<w:t>quarterly</w:t></w:r></w:ins>'
doc["word/document.xml"].replace_node(node, replacement)

# 最小编辑 — 替换数字："within 30 days" → "within 45 days"
node = doc["word/document.xml"].get_node(tag="w:r", contains="within 30 days")
rpr = tags[0].toxml() if (tags := node.getElementsByTagName("w:rPr")) else ""
replacement = f'<w:r w:rsidR="00XYZ789">{rpr}<w:t>within </w:t></w:r><w:del><w:r>{rpr}<w:delText>30</w:delText></w:r></w:del><w:ins><w:r>{rpr}<w:t>45</w:t></w:r></w:ins><w:r w:rsidR="00XYZ789">{rpr}<w:t> days</w:t></w:r>'
doc["word/document.xml"].replace_node(node, replacement)

# 完整替换 — 保留格式
node = doc["word/document.xml"].get_node(tag="w:r", contains="apple")
rpr = tags[0].toxml() if (tags := node.getElementsByTagName("w:rPr")) else ""
replacement = f'<w:del><w:r>{rpr}<w:delText>apple</w:delText></w:r></w:del><w:ins><w:r>{rpr}<w:t>banana orange</w:t></w:r></w:ins>'
doc["word/document.xml"].replace_node(node, replacement)

# 插入新内容（属性自动注入）
node = doc["word/document.xml"].get_node(tag="w:r", contains="existing text")
doc["word/document.xml"].insert_after(node, '<w:ins><w:r><w:t>new text</w:t></w:r></w:ins>')

# 部分删除他人插入
node = doc["word/document.xml"].get_node(tag="w:ins", attrs={"w:id": "5"})
replacement = '''<w:ins w:author="Jane Smith" w:date="2025-01-15T10:00:00Z">
  <w:r><w:t>quarterly </w:t></w:r>
  <w:del><w:r><w:delText>financial </w:delText></w:r></w:del>
  <w:r><w:t>report</w:t></w:r>
</w:ins>'''
doc["word/document.xml"].replace_node(node, replacement)

# 修改他人插入的部分内容
node = doc["word/document.xml"].get_node(tag="w:ins", attrs={"w:id": "8"})
replacement = f'''<w:ins w:author="Jane Smith" w:date="2025-01-15T10:00:00Z">
  <w:r><w:t>in silence, </w:t></w:r>
</w:ins>
<w:ins>
  <w:r><w:t>soft and unbound</w:t></w:r>
</w:ins>
<w:ins w:author="Jane Smith" w:date="2025-01-15T10:00:00Z">
  <w:del><w:r><w:delText>safe and sound</w:delText></w:r></w:del>
</w:ins>'''
doc["word/document.xml"].replace_node(node, replacement)

# 删除整个 run
node = doc["word/document.xml"].get_node(tag="w:r", contains="text to delete")
doc["word/document.xml"].suggest_deletion(node)

# 删除整个段落（自动处理普通段落和编号列表）
para = doc["word/document.xml"].get_node(tag="w:p", contains="paragraph to delete")
doc["word/document.xml"].suggest_deletion(para)

# 添加编号列表项
target_para = doc["word/document.xml"].get_node(tag="w:p", contains="existing list item")
pPr = tags[0].toxml() if (tags := target_para.getElementsByTagName("w:pPr")) else ""
new_item = f'<w:p>{pPr}<w:r><w:t>New item</w:t></w:r></w:p>'
tracked_para = DocxXMLEditor.suggest_paragraph(new_item)
doc["word/document.xml"].insert_after(target_para, tracked_para)
```

### 批注管理

```python
# 跨越两个修订的批注
start_node = doc["word/document.xml"].get_node(tag="w:del", attrs={"w:id": "1"})
end_node = doc["word/document.xml"].get_node(tag="w:ins", attrs={"w:id": "2"})
doc.add_comment(start=start_node, end=end_node, text="变更说明")

# 段落批注
para = doc["word/document.xml"].get_node(tag="w:p", contains="paragraph text")
doc.add_comment(start=para, end=para, text="段落批注")

# 对新创建的修订添加批注
node = doc["word/document.xml"].get_node(tag="w:r", contains="old")
new_nodes = doc["word/document.xml"].replace_node(
    node,
    '<w:del><w:r><w:delText>old</w:delText></w:r></w:del><w:ins><w:r><w:t>new</w:t></w:r></w:ins>'
)
doc.add_comment(start=new_nodes[0], end=new_nodes[1], text="按要求将 old 改为 new")

# 回复已有批注
doc.reply_to_comment(parent_comment_id=0, text="同意此修改")
```

### 拒绝修订

```python
# 拒绝插入（包裹为删除）
ins = doc["word/document.xml"].get_node(tag="w:ins", attrs={"w:id": "5"})
nodes = doc["word/document.xml"].revert_insertion(ins)

# 拒绝删除（创建插入恢复内容）
del_elem = doc["word/document.xml"].get_node(tag="w:del", attrs={"w:id": "3"})
nodes = doc["word/document.xml"].revert_deletion(del_elem)

# 拒绝段落内所有插入
para = doc["word/document.xml"].get_node(tag="w:p", contains="paragraph text")
nodes = doc["word/document.xml"].revert_insertion(para)

# 拒绝段落内所有删除
para = doc["word/document.xml"].get_node(tag="w:p", contains="paragraph text")
nodes = doc["word/document.xml"].revert_deletion(para)
```

### 图片插入

**注意**：Document 类使用临时副本 `doc.unpacked_path`，图片必须复制到该临时目录。

```python
from PIL import Image
import shutil, os

doc = Document('unpacked')

# 复制图片并计算全宽尺寸
media_dir = os.path.join(doc.unpacked_path, 'word/media')
os.makedirs(media_dir, exist_ok=True)
shutil.copy('image.png', os.path.join(media_dir, 'image1.png'))
img = Image.open(os.path.join(media_dir, 'image1.png'))
width_emus = int(6.5 * 914400)  # 6.5 英寸可用宽度
height_emus = int(width_emus * img.size[1] / img.size[0])

# 添加关系和内容类型
rels_editor = doc['word/_rels/document.xml.rels']
next_rid = rels_editor.get_next_rid()
rels_editor.append_to(rels_editor.dom.documentElement,
    f'<Relationship Id="{next_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>')
doc['[Content_Types].xml'].append_to(doc['[Content_Types].xml'].dom.documentElement,
    '<Default Extension="png" ContentType="image/png"/>')

# 插入图片
node = doc["word/document.xml"].get_node(tag="w:p", line_number=100)
doc["word/document.xml"].insert_after(node, f'''<w:p>
  <w:r>
    <w:drawing>
      <wp:inline distT="0" distB="0" distL="0" distR="0">
        <wp:extent cx="{width_emus}" cy="{height_emus}"/>
        <wp:docPr id="1" name="Picture 1"/>
        <a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
          <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
            <pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
              <pic:nvPicPr><pic:cNvPr id="1" name="image1.png"/><pic:cNvPicPr/></pic:nvPicPr>
              <pic:blipFill><a:blip r:embed="{next_rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
              <pic:spPr><a:xfrm><a:ext cx="{width_emus}" cy="{height_emus}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
            </pic:pic>
          </a:graphicData>
        </a:graphic>
      </wp:inline>
    </w:drawing>
  </w:r>
</w:p>''')
```

### 节点定位

> 解包后的 XML 声明为 `encoding="ascii"`，非 ASCII 字符（中文、智能引号）以
> `&#23395;` 这类字符引用存储。`contains=` 传中文原文即可正常匹配，无需自行转义。
> 但**不要**用文本方式把 UTF-8 中文直接写进解包后的 `.xml` 文件——那会与 ascii
> 声明冲突，报 `ParseError: not well-formed`。写入请走 `replace_node()` 等库方法。

```python
# 按文本内容（中文直接写原文）
node = doc["word/document.xml"].get_node(tag="w:p", contains="季度报告")

# 按文本内容
node = doc["word/document.xml"].get_node(tag="w:p", contains="specific text")

# 按行号范围
para = doc["word/document.xml"].get_node(tag="w:p", line_number=range(100, 150))

# 按属性
node = doc["word/document.xml"].get_node(tag="w:del", attrs={"w:id": "1"})

# 按精确行号（标签开始行）
para = doc["word/document.xml"].get_node(tag="w:p", line_number=42)

# 组合过滤
node = doc["word/document.xml"].get_node(tag="w:r", line_number=range(40, 60), contains="text")

# 文本重复时用行号范围消歧
node = doc["word/document.xml"].get_node(tag="w:r", contains="Section", line_number=range(2400, 2500))
```

### 保存

```python
# 保存并自动验证（回写到原始目录）
doc.save()

# 保存到其他位置
doc.save('modified-unpacked')

# 跳过验证（仅调试用）
doc.save(validate=False)
```

### 直接 DOM 操作

用于库未覆盖的复杂场景：

```python
# 访问任意 XML 文件
editor = doc["word/document.xml"]
editor = doc["word/comments.xml"]

# DOM 直接操作
node = doc["word/document.xml"].get_node(tag="w:p", line_number=5)
parent = node.parentNode
parent.removeChild(node)
parent.appendChild(node)

# 通用替换（无修订追踪）
old_node = doc["word/document.xml"].get_node(tag="w:p", contains="original text")
doc["word/document.xml"].replace_node(old_node, "<w:p><w:r><w:t>replacement text</w:t></w:r></w:p>")

# 在节点之前插入
doc["word/document.xml"].insert_before(node, "<w:r><w:t>前置内容</w:t></w:r>")

# 链式插入 — 用返回值维持顺序
node = doc["word/document.xml"].get_node(tag="w:r", line_number=100)
nodes = doc["word/document.xml"].insert_after(node, "<w:r><w:t>A</w:t></w:r>")
nodes = doc["word/document.xml"].insert_after(nodes[-1], "<w:r><w:t>B</w:t></w:r>")
nodes = doc["word/document.xml"].insert_after(nodes[-1], "<w:r><w:t>C</w:t></w:r>")
```

## 修订追踪 XML 模式

**使用上述 Document 类处理所有修订。** 以下模式供构造替换 XML 字符串时参考。

### 验证规则

验证器检查还原修订后文档文本是否与原始一致：

- 严禁修改他人 `<w:ins>` 或 `<w:del>` 内的文本
- 必须使用嵌套删除来移除他人的插入
- 每处编辑必须用 `<w:ins>` 或 `<w:del>` 正确追踪

### 标准模式

**文本插入：**

```xml
<w:ins w:id="1" w:author="Claude" w:date="2025-07-30T23:05:00Z" w16du:dateUtc="2025-07-31T06:05:00Z">
  <w:r w:rsidR="00792858">
    <w:t>inserted text</w:t>
  </w:r>
</w:ins>
```

**文本删除：**

```xml
<w:del w:id="2" w:author="Claude" w:date="2025-07-30T23:05:00Z" w16du:dateUtc="2025-07-31T06:05:00Z">
  <w:r w:rsidDel="00792858">
    <w:delText>deleted text</w:delText>
  </w:r>
</w:del>
```

**删除他人插入（必须嵌套）：**

```xml
<w:ins w:author="Jane Smith" w:id="16">
  <w:del w:author="Claude" w:id="40">
    <w:r><w:delText>monthly</w:delText></w:r>
  </w:del>
</w:ins>
<w:ins w:author="Claude" w:id="41">
  <w:r><w:t>weekly</w:t></w:r>
</w:ins>
```

**恢复他人删除：**

```xml
<w:del w:author="Jane Smith" w:id="50">
  <w:r><w:delText>within 30 days</w:delText></w:r>
</w:del>
<w:ins w:author="Claude" w:id="51">
  <w:r><w:t>within 30 days</w:t></w:r>
</w:ins>
```

## 修订追踪工作流

**核心原则**：仅标记实际变更的文本，未变更部分保留原始 `<w:r>` 元素及 RSID。

**批处理策略**：按 3-10 个相关变更分组，逐批实施并验证。

### 工作流步骤

> 本工作流所有中间产物（unpacked 目录、pandoc 转换出的 Markdown、最终 reviewed.docx）统一落到工作区目录（`$SKILL_OUT`，即 cwd）；同名文件必须更换名称，严禁覆盖。

1. **获取 Markdown 表示**：

   ```bash
   pandoc --track-changes=all file.docx -o "$SKILL_OUT/current.md"
   ```

2. **识别并分组变更**：按章节/类型/位置组织批次，使用 grep 模式定位（不要用 Markdown 行号）

3. **阅读文档并解包**：
   - **必须完整阅读** [`references/ooxml.md`](references/ooxml.md)，重点关注 "Document 编辑库" 和 "修订追踪 XML 模式"
   - 解包：`python ooxml/scripts/unpack.py file.docx "$SKILL_OUT/unpacked"`
   - 记录解包脚本建议的 RSID

4. **分批实施变更**：
   - 每批前先 grep `$SKILL_OUT/unpacked/word/document.xml` 确认文本位置和 `<w:r>` 拆分
   - 用 `get_node` 定位 → 构造替换 XML → `doc.save()`
   - 行号在每次脚本运行后会变化，每批前重新 grep

5. **打包文档**：

   ```bash
   python ooxml/scripts/pack.py "$SKILL_OUT/unpacked" "$SKILL_OUT/<name>.docx"
   ```

6. **最终验证**：
   ```bash
   pandoc --track-changes=all "$SKILL_OUT/<name>.docx" -o "$SKILL_OUT/<name>-verification.md"
   grep "original phrase" "$SKILL_OUT/<name>-verification.md"   # 应找不到
   grep "replacement phrase" "$SKILL_OUT/<name>-verification.md" # 应找到
   ```
