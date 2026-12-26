# 单一入口与渲染约定

普通转换无需预读本文件；执行入口和常用主题已内联在 `references/doc-render.md`。仅在额外 CSS 或渲染边界需要说明时按需加载。不读构建源码来探索已有契约，不手写或 Edit HTML。

## 入口

接口：`python3 "<apps-builder-root>/md-render/scripts/markdown_convert.py" "<input.md>" [--style <theme>] [--style-hint "<偏好文本>"] [-o "<new-output.html>"] [--prepared] [--extra-css "<css>"]`。

```bash
python3 "<apps-builder-root>/md-render/scripts/markdown_convert.py" "<input.md绝对路径>"
```

- 将占位符替换为实际绝对路径和字面量参数。命令必须独立、单行，不换行/续行、不串联、不加管道、重定向、环境变量前缀或命令替换；宿主依靠入口绝对路径识别技能身份并注入运行环境，这是执行硬约束。
- 默认在当前会话 cwd 下建独立的时间戳-随机目录，写规范稿 `report.md` 和样式内联的 HTML；`-o` 使用指定的新 HTML 路径，普通转换的规范稿写在同目录。输入文件与输出父目录解析为 canonical path，不跟随最终输出文件的符号链接；保护原文件，拒绝覆盖已有产物。
- 普通转换只机械迁移开头主标题、副标题、明确日期、纯段落摘要及前置表题注；不扩写、不剥离原文编号、不主动添加语义组件。默认 `numbering: false`，尊重原 frontmatter 的显式设置。
- 主题优先级为 `--style` → frontmatter 的 `style` / `theme` → `--style-hint` → 已有 `scenario` → 正文唯一领域关键词 → `swiss-brief`。`scenario`、风格词与颜色词映射均以 `md-render/reference/render/themes/_index.md` 为唯一真相；自动路由只选择 CSS，不改写文稿。
- `--style-hint` 仅承接用户提供的视觉偏好文本，如“暗色科技感”“杂志感暖色”“蓝色”。脚本按映射表既定顺序处理多个风格或颜色词，不生成额外 CSS。
- `--prepared` 直接消费已规范化的 `report.md`，不改写、不复制该源文件。换主题复用旧稿，`-o` 必须指定新 HTML 路径，或省略让入口自动创建目录；不重复普通转换。
- 成功 JSON 的 `style_source` 标识主题来自 CLI、frontmatter、视觉偏好、scenario、关键词或通用回退；`scenario` 仅在脚本识别到受支持的领域时返回，`style_hint_match` 记录命中的风格或颜色规则。

## 渲染与直接交付

`md-render/scripts/markdown_convert.py` 完成规范化后调用 `md-render/scripts/build.py` 渲染并写入 HTML；不做围栏配平、表格/链接/图片数量对比或引用完整性校验。不完整语法沿用解析器容错，不为排版做额外审查。

- 写入成功后返回简短 JSON（主题、路径及外部运行依赖）；读到成功结果即交付，不 Read HTML 全文、不补写统计或校验脚本、不无错误重复构建。
- 发生实际报错时只处理相关问题，可能保留 `report.md` 供局部修改，再用 `--prepared` 和新 HTML 路径执行。
- 不删除已有文件绕过覆盖保护；没有具体修复或参数变化就停止重复尝试。无法修复时如实说明未完成。
- 不得声称完成未执行的验证。

## 额外 CSS

仅在用户要求的小幅样式调整需要时，用 `--extra-css "<CSS绝对路径>"`；不重写整套主题，不为纯转换主动制作额外 CSS。CSS 文件不存在会报错，不静默忽略。

级联顺序为 `md-render/styles/_core.css` → 主题 CSS → `md-render/styles/_polish.css` → 额外 CSS，统一内联到 HTML。优先覆盖已有 `:root` 变量；具体变量按需查 `md-render/reference/render/markup.md`，不要臆造参数。

```bash
python3 "<apps-builder-root>/md-render/scripts/markdown_convert.py" "<report.md绝对路径>" --style swiss-brief --prepared --extra-css "<tweaks.css绝对路径>" -o "<新HTML绝对路径>"
```

## 联网与交付边界

- ECharts 图表通过 CDN 加载，公式通过 CDN 加载 MathJax；这些功能打开时需要联网。
- 样式内联不等于所有资源离线：外部图片、字体或其他远程资源仍可能需要网络。无远程依赖的内容才可离线使用。
- 脚本不验证事实真实性或外链可达性，也不保证 CDN 可用。成功交付只说明套用的主题、必要的边界，并按 `references/doc-render.md` 按宿主协议交付返回的 HTML 路径。
- 内容修复只回到 `report.md`，原始输入与旧产物保留；换主题只复用规范稿，不重新抄写或生成内容。
