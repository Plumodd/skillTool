---
name: awesome-gaussian-skills
description: 3D 高斯泼溅（3DGS）/ NeRF / 空间智能科研总路由：678+ 经 arXiv 审计方法检索、方法对比、实验规划、代码审查、训练调试、可视化与知识库查询。当用户做 3DGS/高斯泼溅/NeRF/世界模型/具身智能的调研、选题、实验或工程，且不确定加载哪个子技能或知识库时使用。触发词：高斯泼溅、3DGS、NeRF、空间智能、世界模型、具身智能、Gaussian Splatting、spatial intelligence。不负责：本机图生 3D 建模与渲染出片（归 local-3d-rendering）；PMX 模型转 3ds Max（归 mmd2max-pipeline）；图像/视频生成（归 creative-image / creative-video）。
---

# Awesome Gaussian Skills — 总路由

Awesome-Gaussian-Skills 工具包的总入口与调度器：方法知识库（678+ 个 3DGS 方法，23 类别，每条含 arXiv ID、venue、核心创新点、代码链接）、科研全流程子技能与空间智能知识库。职责是**判断任务类型 → 路由到正确的子技能或知识库文件**，并强制执行引用准确性纪律。上游仓库：https://github.com/jaccen/Awesome-Gaussian-Skills ；本地仓库副本位置由调用方指定，本技能不绑定机器路径。

## 路由

| 任务意图 | 路由到 |
|---|---|
| 读/总结 3DGS、NeRF 论文；从 arXiv PDF 提取方法架构 | `3dgs-paper-reader` |
| 对比两个或多个 3DGS 方法；找某场景最优方法 | `3dgs-method-compare` |
| 设计实验：数据集、基线、指标、消融矩阵 | `3dgs-experiment-planner` |
| 审查 3DGS/CUDA 实现代码；渲染伪影排查 | `3dgs-code-reviewer`（104 个已知 bug 模式） |
| 训练崩溃：NaN、OOM、发散、floaters、稠密化失败 | `3dgs-training-debugger`（60+ 运行时模式） |
| 论文配图：雷达图、对比表、方法时间线 | `3dgs-visualizer` |
| NeRF 方法迁移到 3DGS；NeRF-3DGS 混合架构 | `nerf-to-3dgs-migrator` |
| CAD ↔ Mesh ↔ 3DGS 转换、表面提取、逆向 CAD | `cad-mesh-3dgs` |
| 部署到生产：行业选型、GIS/BIM/ROS2/引擎集成 | `3dgs-engineering-guide` |
| 压缩、剪枝、量化到端侧部署 | `3dgs-compression-deploy` |
| 关节物体推理、部件结构、数字孪生 | `3dgs-articulated-reasoner` |
| 空间智能体：感知-规划-动作闭环、空间记忆 | `3dgs-spatial-agent` |
| 计算机图形/3D 视觉学术论文写作 | `cg-paper-writing` |
| 中国专利/软著材料生成 | `patent-software-ip` |
| MCP 协议 3DGS 渲染管线 | `3dgs-mcp-renderer`（未安装时读上游仓库对应文件） |

**路由规则**：
1. 任务命中上表某一行 → 立即调用对应子技能，本技能不再展开。
2. 任务横跨多阶段（如"为我的新方法写论文"）→ 按流程链依次路由：方法检索（本技能）→ 实验设计 → 代码审查 → 可视化 → 论文写作。
3. 意图模糊时，先查下方知识库定位方法背景，再确认路由。

## 知识库使用（references/ 目录）

按需加载，**不要一次全读**：

| 文件 | 内容 | 加载时机 |
|---|---|---|
| `3dgs-methods-overview.md`（最大） | 全部方法按类别列表 | 需要检索方法、找相关工作时，**必须用 Grep 按关键词/类别检索**，禁止整读 |
| `3dgs-spatial-intelligence-verified-references.md` | 逐条验证过的 3DGS/空间智能/具身智能权威参考（[VERIFIED]/[CROSS-REF]/[UNVERIFIED] 三级标注） | 写综述、找权威引用时 |
| `world-models-spatial-intelligence.md` | 世界模型五流派、空间智能定义、Physical AI、商业化与研究方向 | 世界模型、空间智能选题调研 |
| `embodied-spatial-intelligence-papers.md` | 具身智能论文集（VLA 谱系、Sim2Real 等） | 具身智能、机器人方向 |
| `slat-unified-representation.md` | SLAT 统一编码-解码框架 | 表示转换类任务 |
| `benchmark-data.md` | 基准数据、MS-SSIM/VMAF/FID 指标、性能对比表 | 实验对标、报告数据 |
| `baselines.md` | 常用基线方法速查 | 实验设计 |
| `venues.md` | 目标会议/期刊信息 | 投稿规划 |
| `dynamic-datasets.md` | 动态场景数据集 | 动态场景实验 |

检索模式示例（对 `3dgs-methods-overview.md`）：按类别找方法 `Grep pattern="### Compression" -A 30`；按方法名查详情 `Grep pattern="Mip-Splatting"`；按 venue 找新作 `Grep pattern="ECCV 2026"`。详细工作流配方见 `references/router-map.md`。

## 硬约束：引用准确性纪律

知识库历史审计中曾有 181 条被移除、56 条 arXiv ID 错链——**任何要写进交付物的引用必须三重验证**：

1. **arXiv API 编号查询**：确认 ID 可达且标题/摘要含方法名（`https://arxiv.org/abs/<id>`）。
2. **标题检索**：WebSearch 交叉确认发表 venue 与年份。
3. **数据可溯源**：性能数字必须出自论文原文，不得转述知识库中无出处的数字。

知识库中标注 `[UNVERIFIED]` 或"venue 待核实"的条目，引用前必须完成验证，否则显式告知用户该条目未验证。方法总量以上游仓库 README 审计后口径为准。

## 边界与回退

- **归 local-3d-rendering**：本机单图生 3D、纹理烘焙、Blender/C4D/UE 命令行出片等工程实操。
- **归 mmd2max-pipeline**：MMD PMX 模型转 3ds Max 的骨骼装配调试。
- **归 creative-image / creative-video**：需要生成展示图或演示视频素材时；本技能只做科研检索与路由。
- 上游仓库每日更新；需要最新数据时由调用方指定本地仓库副本路径后 Grep 同名文件，或以 GitHub 在线检索器为准。

## 参考

- `references/router-map.md` — 科研全流程编排配方、方法检索策略、空间智能专题地图
- `references/3dgs-methods-overview.md` — 678+ 方法全库快照（Grep 检索，不整读）
- 其余知识库快照见上表
