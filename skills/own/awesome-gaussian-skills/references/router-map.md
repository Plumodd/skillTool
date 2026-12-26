# 路由表与工作流配方（详细版）

> 本文件是 `SKILL.md` 路由表的扩展：科研全流程的编排配方、方法检索策略、空间智能专题地图。

## 一、科研全流程配方

### 配方 A：文献调研管线
**触发**："帮我调研 XX 方向"、"这个领域有哪些方法"、"写个 related work"

1. 明确方向关键词（中文/英文），映射到 23 个类别之一（Foundation / Antialiasing / Optimization / Surface / Image Rep. / Compression / Acceleration / Large-Scale / Feed-Forward / Language-Semantic / Generation / Autonomous Driving / Dynamic / HDR / SLAM / Sparse-View / Spatial Intelligence / Human-Avatar / Editing / Relighting / CAD / Cross-Domain / Simulation-Robotics 等）
2. `Grep` `3dgs-methods-overview.md` 中对应 `### 类别名` 段落，得到方法列表
3. 对代表性方法（3-8 个）逐个 Grep 方法名，提取：venue、核心创新、代码链接
4. 需要权威引用时 → 加载 `3dgs-spatial-intelligence-verified-references.md`，优先取 [VERIFIED] 条目
5. 执行 SKILL.md 的「引用准确性纪律」：arXiv API 验证每条引用
6. 产出对比表或综述初稿（可视化需求 → 路由 `3dgs-visualizer`）

### 配方 B：新方法立项管线
**触发**："我想做一个 XX 的新方法"、"帮我看这个 idea 是否已被做过"

1. 查新：Grep 知识库中与 idea 相关的关键词（机制词如 "pruning"、"deformation"、"feed-forward"），确认 novelty 空间
2. 路由 `3dgs-method-compare`：对比最接近的 2-4 个方法，找差异维度
3. 路由 `3dgs-experiment-planner`：设计数据集/基线/消融矩阵（对标目标 venue）
4. 涉及实现 → 路由 `3dgs-code-reviewer`（写码前防坑）+ `3dgs-training-debugger`（训练期）
5. 产出立项报告：novelty 声明 + 与最近邻方法的差异表 + 实验计划

### 配方 C：论文写作与投稿管线
**触发**："写论文"、"改 related work"、"准备投稿"

1. 立项/实验产物就绪后 → 路由 `cg-paper-writing`（写作规范）
2. 图表 → `3dgs-visualizer`（雷达图/时间线/对比表，PDF/PNG/HTML）
3. 数据核对 → `benchmark-data.md` + 论文原文溯源
4. 投稿 venue 策略 → `venues.md`
5. 中文期刊摘要润色不属本工具包，按用户既有规范处理（红色标注修订、清除 AI 痕迹）

### 配方 D：工程落地管线
**触发**："部署"、"上线"、"端侧"、"移动端"

1. 选型 → 路由 `3dgs-engineering-guide`（10 个行业垂直、GIS/BIM/ROS2/引擎集成）
2. 压缩量化 → 路由 `3dgs-compression-deploy`（标量/VQ/混合精度量化、剪枝、渐进式 LoD）
3. CAD/Mesh 桥接 → 路由 `cad-mesh-3dgs`
4. 数字孪生/交互 → 路由 `3dgs-articulated-reasoner` 或 `3dgs-mcp-renderer`（读仓库文件）

### 配方 E：审稿与答辩管线
**触发**："reviewer 提了 XX"、"rebuttal 怎么写"

1. 实验质疑 → `3dgs-experiment-planner` 的 reviewer concern 章节补实验
2. 基线缺失 → `baselines.md` + `benchmark-data.md` 补对标数据
3. 对比表重绘 → `3dgs-visualizer`

## 二、空间智能专题地图

**核心叙事**（出自仓库开源书籍）：具身智能体 = 空间表示 × 感知 × 规划 × 动作；3DGS 是唯一同时满足可渲染、可微、可编辑的表示。

| 主题 | 知识库文件 | 关联子技能 |
|------|-----------|-----------|
| 世界模型五流派（视频生成派/强化学习派/JEPA 派/空间智能派/自驾仿真派） | `world-models-spatial-intelligence.md` | `3dgs-spatial-agent` |
| 空间智能定义与李飞飞/LeCun 路线之争 | 同上 §1.2 | — |
| Physical AI 技术三角（World Model + 空间智能 + 具身） | 同上 §1.3 | — |
| VLA 谱系（RT/π0/GR00T/ReconVLA）、Sim2Real | `embodied-spatial-intelligence-papers.md` | `3dgs-spatial-agent` |
| 机器人空间记忆三层模型（几何→外观→语义） | 仓库书籍 CH 06 | `3dgs-spatial-agent` |
| 关节物体与 CAD·Mesh·3DGS 三角 | `slat-unified-representation.md` + `cad-3d.md`（仓库内） | `3dgs-articulated-reasoner`、`cad-mesh-3dgs` |
| 权威引用（逐条验证） | `3dgs-spatial-intelligence-verified-references.md` | 所有写作类任务 |

空间智能类选题的查新：Grep `3dgs-methods-overview.md` 中 `### Spatial Intelligence`、`SLAM`、`Autonomous Driving`、`Simulation` 段落。

## 三、方法检索策略细则

1. **先窄后宽**：先用精确方法名/机制词 Grep，命中不足再放宽到类别段落。
2. **单文件原则**：`3dgs-methods-overview.md` 是唯一全量清单；`methods-core.md`、`methods-semantic-editing.md`、`methods-systems-apps.md`、`papers-collection.md` 等在仓库 references/ 下作为补充，仅当 overview 命中不足时去仓库读取。
3. **每日增量**：仓库 `changelog/YYYY-MM-DD*.md` 记录每日新增方法；查"最近一周新方法"时按日期 Grep changelog。
4. **数据口径**：总量口径以仓库 README 最新版为准（v0.9.0：678 方法 / 23 类别 / 83% arXiv 验证 / 19% 代码链接）。引用统计数字时必须注明口径与审计日期，防止"计量口径不自洽"。

## 四、子技能快速索引

| 技能 | 一句话能力 |
|------|-----------|
| 3dgs-paper-reader | 读论文：架构、创新点、实验结果结构化提取 |
| 3dgs-method-compare | 11 维度方法对比 + 轴驱动分片加载 |
| 3dgs-experiment-planner | 数据集/基线/指标/消融矩阵，对标 CVPR/ICCV/ECCV/SIGGRAPH/TVCG |
| 3dgs-code-reviewer | 104 个已知 bug 模式的 3DGS 代码审查 |
| 3dgs-training-debugger | 60+ 运行时失败模式诊断（NaN/OOM/floaters/稠密化） |
| 3dgs-visualizer | 出版级可视化：雷达图/对比表/时间线（静态+交互） |
| nerf-to-3dgs-migrator | NeRF→3DGS 迁移：兼容性分析 + 代码模板 |
| cad-mesh-3dgs | CAD/Mesh/3DGS 三角转换：表面提取、逆向 CAD |
| 3dgs-engineering-guide | 生产部署：10 行业垂直 + GIS/BIM/ROS2/引擎 |
| 3dgs-compression-deploy | 量化/剪枝/渐进式压缩到端侧 |
| 3dgs-articulated-reasoner | 关节物体推理与数字孪生（URDF 桥接） |
| 3dgs-spatial-agent | 空间智能体：感知-规划-动作闭环 |
| 3dgs-mcp-renderer | MCP 渲染管线（未安装，读仓库 `skills/3dgs-mcp-renderer/SKILL.md`） |
| cg-paper-writing | CV/图形学论文写作 |
| patent-software-ip | 中国专利/软著材料 |
