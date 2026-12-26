# 来源与上游覆盖说明

本成品由视频创作族 7 个成员合并而成（2026-11-25，canonical vendor = doubao）：

| 原成员 | 体积 | 去向 |
|---|---|---|
| doubao / doubao-creative-video | 916.2 KB | 主干：主类型分流、工具选择、参数基线、路由与边界折进 SKILL.md 与 `text-to-video.md` |
| doubao / jimeng-drama | 1517.1 KB | 短剧 / 分集流程、分镜九列母版、连续性纪律、视频 prompt 正文写法并入 `multi-shot-and-drama.md`、`camera-and-motion.md`、`qa-checklist.md`；`count_chars.py` 保留为 `scripts/count_speech.py` |
| doubao / dreamina-canvas-cli | 357.7 KB | 导演提示词配方与镜头取向蒸馏进 `camera-and-motion.md`、`style-locks.md`；其 CLI 鉴权、画布节点与积分编排通道未纳入 |
| doubao / seedance-25 | 2.4 KB | 2.5 档会员专属提示、模型适配要点并入参数基线与 `style-locks.md` |
| doubao / gc-still-image-motion-director | 2606.5 KB | 静态图动态决策（motion / micro / static）、锁定清单、提示词公式与节奏并入 `image-to-video.md`；两张示例 PNG（2.2MB / 340KB）为演示成片，不入库 |
| own / camera-motion-prompt-optimizer | 72.5 KB | 五层运镜模型、场景→运镜速查、强度节奏、组合套路与冲突表并入 `camera-and-motion.md`；相机数据库 JSON 蒸馏为词典与速查表 |
| own / cinematic-shot-prompt-expert | 34.0 KB | 50 镜按叙事功能检索索引并入 `camera-and-motion.md`；原始模板提示词与场景标签缺陷未照抄，引用前须按实际世界观改写 |

## 未纳入项及原因

- jimeng-drama 的 `vendor/three.min.js`（732KB）为预演查看器第三方依赖，173KB 图标为演示素材；本族不携带预演 3D 渲染链路，预演只保留"镜头运动 / 景别 / 节奏参考"的使用约束。
- jimeng-drama 预演 node 脚本、doctor 的 sp/up 镜像提示对、CLI 命令与素材目录约定绑定私有编排通道，未迁移。
- gc-still 的两张示例行走 / 蝴蝶 PNG 为演示成片，按"示例大素材不进库"原则删除，改为提示词现场生成。
- doubao-creative-video 的内部交付协议（OrganizerAgent、RichMediaCard、Canvas 工作区 CLI、内部 genre playbooks）与本族库内自包含定位不符，未迁移；类型策略与节奏经验蒸馏进 references。
- dreamina-canvas-cli 的鉴权、画布发布与素材登记流程归宿主工具通道，未纳入本成品。

## 脚本保留清单

- `scripts/count_speech.py` — 台词 / 旁白时长与句数核对（纯标准库，自 jimeng `count_chars.py` 改名保留）。
- `scripts/quick_validate.py` — 技能结构校验（自样板族复制）。

## 上游覆盖风险

own 系镜像随其应用升级整目录覆盖，不会自动合入本族；上游升级后需手工摘取新增脚本与章节，并在本文件追加记录。
