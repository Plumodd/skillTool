---
name: comfyui-workflow-doctor
description: ComfyUI 工作流搭建与报错修复知识库：按需求搭/改/选 T2V、I2V、R2V、FLF2V 工作流图（API 格式、节点契约），诊断缺参、SaveVideo、history 空产物、上传失败、隧道 502 等报错。当用户要搭工作流、改图、调模板，或报告 ComfyUI 报错、生成失败、产物异常、提交轮询问题、DGX Spark 上的 ComfyUI 问题时使用。触发词：ComfyUI、工作流、搭图、报错、缺参、SaveVideo、object_info、DGX、FLF2V、首尾帧、workflow。不负责：本地生成/超分的显存与耗时参数选型（归 local-ai-video-pipeline）；剪映草稿装配（归 jianying-assistant）；视听语言拉片分析（归 film-analysis-workflow）。
---

# ComfyUI Workflow Doctor（MovieWeaver）

MiniMax-H3 视频生成管线的 ComfyUI 工作流搭建与修错知识库，契约全部实证自 DGX Spark 真机（RC1 2026-09-06 / RC2 2026-09-07 验收）。远端主机、端口、密钥均由运行时环境变量指定，本技能不绑定机器路径。

## 路由

| 用户意图 / 信号 | 先做 | 参考 |
|---|---|---|
| 搭新图 / 改既有图 / 选模板（T2V / I2V / R2V / FLF2V） | 需求归类 → 读配方选底图 → 注入参数 → 提交前验证 | `references/graph-recipes.md` |
| 构造或验证图：核对节点输入表、禁忌链、模型清单 | 按节点契约逐条自检 | `references/node-contracts.md` |
| 报告报错 / 生成失败 / 产物异常 / 提交轮询问题 | 提取报错签名 → 查速查索引 → 命中即按修复步骤 | `references/error-playbook.md` |

## 环境访问（运行时参数）

> 以下环境变量在使用前由调用方配置：`SPARK_SSH_HOST`（远端 IP）、`SPARK_SSH_PORT`（SSH 端口）、`SPARK_SSH_USER`（用户名）、`SPARK_SSH_KEY`（私钥路径）、`COMFYUI_REMOTE_PORT`（远端 ComfyUI 端口，默认 8188）。

- **远端**：`${SPARK_SSH_USER}@${SPARK_SSH_HOST}`，端口 `${SPARK_SSH_PORT}`，key `${SPARK_SSH_KEY}`（shell 别名 `spark`）。ComfyUI 只监听远端 `127.0.0.1:${COMFYUI_REMOTE_PORT}`。
- **隧道**：`ssh -i ${SPARK_SSH_KEY} -p ${SPARK_SSH_PORT} -N -L <本地端口>:127.0.0.1:${COMFYUI_REMOTE_PORT} ${SPARK_SSH_USER}@${SPARK_SSH_HOST}`；本地常用 8188 或 9190（隧道端口约定）。
- **本地地址**：`COMFYUI_BASE_URL` 环境变量（默认 `http://127.0.0.1:8188`），或脚本里写 9190。
- **纯 REST，无 websocket**：`/prompt`（提交）、`/history[/{id}]`（轮询）、`/queue`（队列）、`/interrupt`（打断执行中任务）、`/object_info[/{节点名}]`（节点真实输入表）、`/system_stats`（探活）、`/upload/{image,video,audio}`、`/view`（只服务图片，**不服务视频**）。
- **代理**：本机 Clash 会劫持 127.0.0.1 → 502；提交客户端已 `trust_env=False`，**新写脚本必须自设 `NO_PROXY=*`**。
- **产物目录**：远端 ComfyUI 的 `output/` 目录（SSH 登录后查看）；视频下载走 SCP（`/view` 不行）。

## 主干流程 A：搭建工作流（需求 → 可提交的图）

1. **需求归类**：T2V（纯文生视频）/ I2V（首帧图）/ R2V（参考图+视频+音频）/ FLF2V（首尾帧）。
2. **读配方**：打开 `references/graph-recipes.md`，按模板地图选底图。**首选改既有模板（`workflows/h3_t2v_api.json` 等），从零造图是最后手段。**
3. **注入参数**：一律走项目提交客户端的 inject 系列方法（`load_workflow` → `inject_prompt` / `inject_duration(h3_compat=True)` / `inject_first_frame` / `inject_references`），**禁止手写注入逻辑**（细节与行为差异见 graph-recipes §7）。
4. **提交前验证**（新图或改动图必须）：
   - `curl <BASE_URL>/object_info/<节点名>` 核对每个节点的真实输入表（**不信仓库旧 JSON**）；
   - 对照 `references/node-contracts.md` 的禁忌链逐条自检。
5. **提交**：通过提交客户端 `submit(wf, confirm=True, ...)`；提交前算参数指纹走 `resume()` 幂等（防重复烧钱）。
6. **轮询与收取**：`poll(task)`（单镜 5s 实测 ~13-14 分钟，别当卡死）→ `collect_outputs(task)`；outputs 空时 SSH `ls -t` 远端产物目录回退。
7. **产物校验**：size 阈值（<100KB 疑废片）+ `tools/verify_mp4.sh`。

## 主干流程 B：修复报错（症状 → 定位 → 修复）

1. **提取报错签名**（关键字段：HTTP 状态、异常消息、节点名），查 `references/error-playbook.md` 速查索引。
2. **命中条目** → 按该条的「修复」步骤执行。
3. **未命中** → 按诊断序排查：
   ① `curl <BASE_URL>/system_stats`（隧道/服务活否）；
   ② `curl <BASE_URL>/object_info/<涉及节点>`（节点输入表漂移——最常见根因）；
   ③ `GET /history/{prompt_id}` 看 status.messages（执行错误详情；`get_history` 不抛错，返回 `{"error":...}` dict）；
   ④ SSH 直查远端 `output/`（产物是否已落盘——缓存命中怪癖）。
4. **修复后必须重验**：改图 → 重跑流程 A 第 4 步验证 → 再提交。禁止只改不验。

## 硬约束

- `ImageSequenceToVideo` 之后不接任何节点（'str' object has no attribute 'get_dimensions'）。
- `VAEDecode` 输出是 IMAGE，不直连 `SaveVideo`。
- `MiniMaxH3ImageToVideo` / `MiniMaxH3ReferenceToVideo` 输出必须接采样链，不直连 `VAEDecode`。
- `SaveVideo.format` 合法键只有 auto/mp4/mkv/webm（非法值被静默剥离 → 执行期缺参）。
- H3 UNET 只允许 `batch_size=1`（用 `inject_duration(h3_compat=True)` 确保不覆写）。
- POST /prompt 永不自动重试；断线恢复只走参数指纹幂等，不走网络层重发。
- 任何新字段名以 `/object_info` 实测为准。

## 边界与回退

- **归 local-ai-video-pipeline**：16 GB 显卡上的生成/超分模型档位、显存耗时基准、FFmpeg 编码陷阱与出片编排；本技能只管图本身与报错。
- **归 jianying-assistant**：素材进入剪映草稿与成片导出。
- **归 film-analysis-workflow**：成片拉片、运镜识别与作业口径。
- 远端不可达 / 隧道断开时，按 error-playbook #6 先恢复链路再改图；不在本地臆造节点输入表。

## 参考

- `references/graph-recipes.md` — 流程 A：选模板/改图/注入参数（含 R2V socket 映射、需求→参数速查）
- `references/node-contracts.md` — 构造/验证图：节点输入表、两种图形态对比、禁忌链、模型清单
- `references/error-playbook.md` — 流程 B：12 条症状→根因→诊断→修复杂记 + 深挖入口
