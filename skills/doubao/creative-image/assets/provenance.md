# 来源与上游覆盖说明

本成品由图像创作族 8 个成员合并而成（2026-11-25，canonical vendor = doubao）：

| 原成员 | 体积 | 去向 |
|---|---|---|
| doubao / doubao-creative-design | 16736.2 KB | 主干：任务路由、grounding 计数定位、提示词骨架、题材分流与验收规则折进 SKILL.md 与 references |
| own / byted-ark-seedream-skill | 170.9 KB | 模型档位、输入输出限制、编辑与图层参数表蒸馏进 `sizes-and-models.md`；Node CLI 绑定外部 AgentPlan 部署与宿主配置目录，未纳入 |
| qoder-cn / byted-ark-seedream-skill | 177.6 KB | 与 own 版高度重复，去重后只保留一套模型知识，脚本与镜像文档不重复收录 |
| doubao / seedream-55 | 3.6 KB | 5.5 固定模型路由规则与 grounding 约定并入 `sizes-and-models.md`、`qa-checklist.md` |
| codex / imagegen | 126.7 KB | 提示词骨架、分类 taxonomy、扩写纪律并入 `prompt-patterns.md`、`image-edit.md`；`remove_chroma_key.py` 保留；OpenAI CLI 回退通道与凭据约定未纳入 |
| doubao / gc-minimal-zine-poster-v0-1 | 1159.6 KB | zine 极简海报编译器、变体轴与色彩引擎折进 `style-and-poster.md`；6 张示例 JPEG 为演示成片，不入库 |
| kimi / kimi-design | 238.2 KB | 题材价值取向与设计判断折进 `style-and-poster.md`；其 .pptd DSL、kimi-slides CLI 通道与卡片交付机制归邻居生态，未纳入 |
| own / img-to-vector | 9.5 KB | 矢量化两条路径、描摹预设与 .cdr 说明并入 `vectorize.md`；`scripts/trace.py` 保留并清除硬编码解释器路径 |

## 未纳入项及原因

- doubao-creative-design 的 `assets/模板库/` HTML 合集 corpora、`assets/fonts/` 字体候选池 JSON、`assets/svg/` 与共享样式 CSS：绑定内部可编辑 HTML/长页面生产链路，不属于本族位图 / 矢量出图范围；版式取向已蒸馏进 `style-and-poster.md`，模板素材需要时按提示词现场生成。
- 该成员内部画布交付协议、KV 批准门禁、身份母版流程与宿主编排合同，与本族库内自包含定位不符，未迁移。
- seedream 两份镜像的注册表同步、浏览器导入、凭据读取脚本依赖外部配置目录与网络注册表，未迁移；模型知识以内置基线 + 宿主工具 schema 为准。
- codex/imagegen 的 `image_gen.py` CLI 依赖外部 OpenAI 凭据与仓库环境，未迁移；内置图像工具为默认路径。
- kimi-design 的 `pptd.md` DSL（77KB）与 CLI 文档绑定 kimi-slides 生态，未迁移。

## 脚本保留清单

- `scripts/stitch-images.py` — 等宽段图竖向拼接为 PNG（纯 Pillow）。
- `scripts/remove_chroma_key.py` — 纯色抠底转 alpha（纯 Pillow）。
- `scripts/make-craft-texture.py` — 确定性生成 SVG 纸纹 / 材质贴图（标准库）。
- `scripts/trace.py` — vtracer 位图描摹包装，含 standard / hd / light 预设。
- `scripts/quick_validate.py` — 技能结构校验（自样板族复制）。

## 上游覆盖风险

own / qoder-cn / codex / kimi 系镜像随其应用升级整目录覆盖，不会自动合入本族；上游升级后需手工摘取新增脚本与章节，并在本文件追加记录。
