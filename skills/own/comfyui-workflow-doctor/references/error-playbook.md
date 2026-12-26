# 报错手册 — 症状 → 根因 → 诊断 → 修复

> 「流程 B：修错」的对照表。按报错签名查表，命中即按修复步骤执行；未命中走 SKILL.md 流程 B 的诊断序。每条附一手来源。

## 速查索引

| # | 症状关键词 |
|---|---|
| 1 | 502 Bad Gateway（POST/GET 全挂） |
| 2 | execute 缺参 / 提交校验缺字段 |
| 3 | 'str' object has no attribute 'get_dimensions' |
| 4 | status=success 但 history outputs 空 |
| 5 | /upload/video、/upload/audio 上传失败 |
| 6 | Connection refused / 连接超时（隧道断） |
| 7 | 担心重复提交（烧两次钱） |
| 8 | 队列卡住 / 排队不执行 |
| 9 | 产物太小疑似废片 |
| 10 | length 设了 120 产物却是 124 帧 |
| 11 | 非 TTY 环境提交被拒 |
| 12 | 生成十几分钟没动静，像卡死 |

---

**#1 POST /prompt（或任何请求）返回 502 Bad Gateway**
- 根因：本机 Clash 类系统代理（HTTPProxy=127.0.0.1:7890）劫持发往 127.0.0.1 的请求——代理以自身视角解析回环地址。
- 诊断：`scutil --proxy` 看是否开了代理；请求路径是 `127.0.0.1:<隧道端口>`（2026-09-06 幂等测试 502 根因实证）。
- 修复：使用项目提交客户端（Session 已 `trust_env=False`）；**新写的脚本必须**设 `NO_PROXY=*`/`no_proxy=*` 或 `Session().trust_env=False`。

**#2 提交报 execute 缺参（如 SaveVideo 缺 format）**
- 根因：图里用了非法参数值，DGX 的 v3 规范化层把它**静默剥离**——提交时服务端校验通过，执行时节点拿不到参数。典型：`SaveVideo.format="video/h264-mp4"`（旧格式值）。
- 诊断：`curl <BASE_URL>/object_info/<节点名>` 看该输入的真实合法值集合。
- 修复：换成合法键。SaveVideo.format → auto/mp4/mkv/webm（RC2 报告实证："video/h264-mp4" 被剥离为非法值）。

**#3 `'str' object has no attribute 'get_dimensions'`**
- 根因：把 SaveVideo（或其他节点）串在 `ImageSequenceToVideo` 之后——该构建的 v3 IO 层把 ImageSequenceToVideo 的 VIDEO 输出字符串化成路径 str 传给下游。
- 修复：删掉 ImageSequenceToVideo 之后的节点，**以它为交付终点**（它 OUTPUT_NODE=True 自己写盘）；要 SaveVideo 交付就换 `_api` 形态（CreateVideo → SaveVideo），不要两者混搭（2026-09-06 两跑验收实证）。

**#4 任务 success 但 history outputs 恒空**
- 根因：DGX 构建怪癖——全缓存命中时 history outputs 报空，但产物实际已落盘远端 `output/`。
- 诊断：SSH 直列远端 ComfyUI 的 `output/` 产物目录：`ssh ${SPARK_SSH_USER}@${SPARK_SSH_HOST} -p ${SPARK_SSH_PORT} -i ${SPARK_SSH_KEY} 'ls -t <远端ComfyUI>/output/<prefix>* | head -5'`（注意给 ssh 进程设 NO_PROXY）。
- 修复：脚本内置 SSH 回退找产物；`collect_outputs` 已做泛化扫描（任意列表型字段找 filename），两道保险都要有。

**#5 /upload/video 或 /upload/audio 报错（ReferenceUploadError）**
- 根因：该 DGX 构建未暴露对应上传端点（老版本只有 /upload/image）。
- 修复：把文件放进 ComfyUI 的 `input/` 目录（scp 直传），再以**服务端文件名**传给参考注入/首帧注入方法。图片上传失败则快速失败不提交——绝不能拿本地文件名硬提交烧额度。

**#6 Connection refused / 请求超时（隧道断了）**
- 根因：SSH 隧道进程挂了，或 ComfyUI 只监听远端 127.0.0.1:8188 而本地没打通。
- 诊断序：① `curl <BASE_URL>/system_stats` 探活；② 检查隧道进程 `ps aux | grep "ssh.*-L"`；③ 必要时 `pkill -f "ssh -f -N -L <端口>"` 后重建。
- 修复：重建隧道 `ssh -i ${SPARK_SSH_KEY} -p ${SPARK_SSH_PORT} -N -L <本地端口>:127.0.0.1:${COMFYUI_REMOTE_PORT} ${SPARK_SSH_USER}@${SPARK_SSH_HOST}`，等 ~4s 再 /system_stats 复探。

**#7 担心重复提交同一任务（双倍烧钱）**
- 根因防线（多层，都已内建）：
  1. 提交客户端的 Retry 只在 **connect 级**重试且 `allowed_methods=GET`——POST /prompt 永不自动重发；
  2. 参数指纹幂等 + `find_resumable()`/`resume()`：断线后相同参数恢复原任务而不是重提（prompt_id 在提交瞬间已落盘 `runtime/runs/`）；
  3. `submit(confirm=True)` 默认确认钩子。
- 修复：任何新脚本提交前先算 params_hash → `resume()` → 命中就轮询，没命中才 submit。

**#8 队列卡住 / 任务排队不执行**
- 诊断：`GET /queue`（client.queue_status()）看 running/running_text/pending 数量。
- 修复：清单个队列项 `POST /queue {"delete": ["<prompt_id>"]}`（`cancel(prompt_id)`）；**注意 delete 只对排队中项生效，正在执行的任务要 POST /interrupt 打断**；清空整个队列 `{"clear": true}` 慎用（多用户共用会误杀）。排队多任务前先等队列 idle。

**#9 下载的产物特别小（<100KB）疑似废片**
- 诊断：`ls -l` 看字节数；pipeline 产物下限有配置项，smoke 脚本对视频 >10KB、图片 >1KB 才收。
- 修复：小于阈值直接弃掉重跑；技术验收用 `tools/verify_mp4.sh <file>`（逐帧抽检，不放过单帧废片）。缓存命中怪癖（#4）不要误判成这条——先 SSH ls 确认远端真实文件大小。

**#10 明明设了 length=120，产物却是 124 帧**
- 根因：**不是 bug**。MiniMaxH3ImageToVideo.length 被节点自动 snap 到 17k+5 网格（120→124，RC2 实测）。
- 修复：无需修复；需要特定时长时按网格反推合法 length（17k+5，k≥0），或在 prompt 侧接受近似时长。

**#11 非 TTY 环境 submit 被拒（"[confirmer] 非交互环境…拒绝提交"）**
- 根因：安全默认——容器/CI/管道里 stdin 非 TTY 时 `default_confirmer` 直接拒绝（无人值守放行等于烧真钱）。
- 修复：显式传 `confirm=False`（表示你已确认要花这笔钱）或自定义 confirmer 回调；绝不要改客户端的默认安全行为。

**#12 提交后十几分钟无动静，像卡死**
- 根因：大概率是**正常**——单镜 5s bf16 实测 ~13-14 分钟（GB10 满载）；client.poll 默认 timeout=1800s 是刻意留的。
- 诊断：远端 `nvidia-smi` 看 GPU 占用（%>90 即在算）；`/history/{id}` 状态仍是 running 就继续等。
- 修复：不要贸然重提（见 #7）；确认真死了（GPU 空转 + 状态长期不变）才 cancel 后走幂等恢复。

---

## 深挖入口

| 资源 | 内容 |
|---|---|
| `docs/reports/` | RC1/RC2 真机验收报告（14 节点生产图跑通、format 键实证、snap 实证、缓存命中怪癖首证） |
| `scripts/verification/` | 隧道/提交/轮询/SSH 回退/SCP 下载的参考实现（含全部报错注释）；生产模板真机验收脚本（`--confirm` 触发） |
| `docs/engineering/` | DGX Spark 部署文档 |
| prompt 规范文档 | H3 prompt 规范（R2V 标签顺序 §5） |
| `vendor/comfyui-env-snapshot/` | ComfyUI 版本/模型清单/锁文件快照 |
| `decisions/` | 架构决策记录 |
