# 读取设计稿信息

> 读这份之前：先判断用户给的是链接、截图还是纯描述（见 SKILL.md 路由）。

## 1. 入口与数据获取

### 有 Figma 链接（首选）

按固定顺序取数，不要跳过：

1. `get_design_context`：拉取目标节点的结构化数据（节点树、Auto Layout、样式值），并给出默认 React + Tailwind 表达。
2. 响应过大或被截断时，先用 `get_metadata` 取高层节点图（图层 ID / 名称 / 类型 / 位置 / 尺寸），再只按需重新拉取具体节点。
3. `get_screenshot`：取目标变体的截图，做视觉核对。
4. 结构化数据与截图都齐备后，再下载所需图片 / SVG 素材，开始实现。

### 通过 REST API 取节点树

需要文件级数据时，按 Figma 文件 key 与节点 ID 调用：

- `GET /v1/files/:key`：完整文件结构
- `GET /v1/files/:key/nodes?ids=...`：指定节点详情
- `GET /v1/images/:key`：导出图片 / SVG 资源

重点提取：

1. 节点层级：DOCUMENT → CANVAS → FRAME/GROUP → 具体元素
2. Auto Layout 属性：layoutMode、itemSpacing、padding*、primaryAxisSizingMode 等
3. 样式属性：fills、strokes、cornerRadius、effects
4. 文本节点：characters、fontFamily、fontSize、fontWeight、lineHeight
5. 组件实例：type=INSTANCE 的节点及其 componentId

### 只有截图/图片

基于视觉分析推断层级与布局；生成时必须注明哪些值是推断的，不能当作接口事实。

### 纯描述需求

跳过取数，直接进入组件生成；缺关键尺寸/颜色时先列出待确认项。

## 2. MCP 配置与可用性（出问题时再读）

- Figma MCP 为 streamable HTTP 服务，地址由服务方提供；鉴权 token 从启动客户端的运行时环境变量读取（变量名以服务方文档为准），不要把 token 写进技能文件或答复里。
- MCP 配置写在宿主 Agent 自己的 MCP 配置文件中（文件位置由运行时环境决定，本技能不假定具体目录）；改完配置需重启对应客户端或会话。
- 环境变量未生效时：确认它在启动客户端的同一会话里导出；若要持久化，加到当前 shell 的配置文件后重启 shell / IDE。
- OAuth 报错：核对客户端是否开启对应 RMCP 支持；token 不要带首尾引号。
- 区域头：与组织所用 Figma 区域保持一致，配置与请求两侧同步。

## 3. 工具目录速查

| 工具 | 用途 |
|---|---|
| `get_design_context` | 主工具：返回结构化设计数据与默认 React + Tailwind 代码；桌面端可按选区，远端按帧/图层链接解析节点 ID |
| `get_variable_defs` | 列出选区使用的变量/样式（颜色、间距、排版），用于对齐令牌 |
| `get_metadata` | 稀疏 XML 轮廓：图层 ID/名称/类型/位置/尺寸；大节点重拉前先取它 |
| `get_screenshot` | 选区截图，用于视觉一致性核对 |
| `get_figjam` | FigJam 图表（架构、流程）的 XML + 截图 |
| `create_design_system_rules` | 无文件上下文时生成一份面向当前技术栈的设计转代码规则文件 |
| `get_code_connect_map` | Figma 节点 ID 到代码组件的映射（codeConnectSrc / codeConnectName），用于复用已有组件 |
| `add_code_connect_map` | 新增/更新节点与代码组件的映射 |
| `whoami` | 远端模式下返回当前登录身份（邮箱、套餐、席位类型） |

## 4. 提示模式

- 换框架：“把 Figma 选区生成 Vue”“生成纯 HTML + CSS”“面向 iOS”。
- 复用已有组件：“用 `src/components/ui` 里的组件生成选区”。
- 组合：“用 `src/ui` 的组件并配 Tailwind 生成选区”。
- 查变量：“列出选区用到的颜色和间距变量”“选区里有哪些变量名和值”。
- Code Connect：“展示本选区的 code connect 映射”“把这个节点映射到 `src/components/ui/Button.tsx`，名称 `Button`”。

## 5. 设计稿质量评估

取数后快速评估并告知用户关键问题：

- 未使用 Auto Layout 的节点 → 代码会走绝对定位，质量较低。
- 固定宽度文本 → 可能溢出，需单独处理。
- 硬编码颜色值 → 建议提取为令牌。
- 缺少交互状态 → 仅有 default，hover/focus 等需手动补充。

## 6. 术语速查

| 术语 | 大白话解释 |
|---|---|
| Frame（画框） | 承载内容的顶层容器，相当于一块画布，支持自动排版 |
| Auto Layout（自动布局） | 容器内元素像弹力条一样自动排列/留间距，改内容不塌版 |
| Component（组件） | 可复用元素，改主件一处，所有引用同步更新 |
| Prototype（原型） | 把静态页面连成可点击的交互演示 |
| Design System（设计系统） | 颜色、字体、间距、组件的统一规范总库 |
