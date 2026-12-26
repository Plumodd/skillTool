# 图配方 — 按需求选图 / 改图

> 本文件是「流程 A：搭建工作流」的详细配方。所有契约事实均核验自仓库一手来源（标注 `文件:行号` 或验收报告）。

## 1. 图格式：API 格式 vs UI 格式

| 格式 | 结构 | 可否直接提交 |
|---|---|---|
| **API 格式**（`workflows/*_api.json`） | 扁平 dict：`{"节点id": {"class_type": ..., "inputs": {...}}}`；连线值 = `["上游节点id", slot索引]` | ✅ 可直接 POST `/prompt` |
| UI 格式（`workflows/official/*.json`） | `nodes/links` 嵌套结构 | ❌ 不可直接提交，仅作 class_type / socket 名参考 |

提交体：`POST /prompt`，payload `{"prompt": <workflow>, "client_id": <id>}`。

## 2. 模板地图（workflows/）

| 模板 | UNET | steps | 形态 | 交付终点 | 用途 |
|---|---|---|---|---|---|
| `h3_t2v_api.json` | fl2va **bf16** | 20 | 14 节点原生节点 | SaveVideo(`mw_{shot_id}`, format=auto) | **生产主力**，含音轨 |
| `h3_t2v_bf16_api.json` | fl2va bf16 | 20 | 同上 | 同上 | 与 t2v_api 近似同构的副本 |
| `h3_t2v_turbo8_api.json` | fl2va bf16 | **8** | 同上 | 同上 | 快速草稿（注意：用的仍是 bf16 模型，非 turbo 模型） |
| `h3_i2v_api.json` | fl2va bf16 | 20 | **与 t2v_api 完全同构**（无 LoadImage） | SaveVideo | I2V 底图；首帧由 client 动态接线（§4） |
| `h3_r2v_api.json` | **ref2va** bf16 | **4** | 14 节点 + ReferenceToVideo | SaveVideo(`h3_r2v`) | 参考生成 R2V |
| `h3_t2v_v2.json` | fl2va int8_convrot | 20 | 9 节点 KSampler 备份形态 | **ImageSequenceToVideo**（自写盘） | smoke/备份；无音轨 |
| `workflow_api.json` | — | — | 默认模板 | — | `load_workflow("")` 的兜底 |
| `official/minimax_h3_{t2v,r2v,flf2v}_graph.json`、`t2v_ui.json` | — | — | UI 格式 | — | 仅参考，不可提交 |

选图原则：**优先改既有模板，从零造图是最后手段**。新需求先看上表能否通过改模板参数（UNET/steps/分辨率/时长/prefix）满足。

## 3. T2V 14 节点配方（生产主力形态）

`h3_t2v_api.json` 全链（节点 id → 下游）：

```
1  UNETLoader        unet_name=minimax_h3_fl2va_pruned_bf16.safetensors, weight_dtype=default
2  CLIPLoader        clip_name=qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors, type="minimax", device=default
3  VAELoader         vae_name=minimax_h3_video_vae_fp16.safetensors
4  VAELoader         vae_name=minimax_h3_audio_vae_fp32.safetensors
5  MiniMaxH3ImageToVideo  clip=[2,0], vae=[3,0], prompt="PLACEHOLDER_PROMPT",
                        width=1344, height=768, length=124  → 输出 CONDITIONING[0] + LATENT[1]
6  BasicGuider       model=[1,0], conditioning=[5,0]
7  KSamplerSelect    sampler_name="res_multistep"
8  BasicScheduler    model=[1,0], scheduler="simple", steps=20, denoise=1.0
9  RandomNoise       noise_seed=42（inject 时覆写）
10 SamplerCustomAdvanced  noise=[9,0], guider=[6,0], sampler=[7,0], sigmas=[8,0],
                        latent_image=[5,1]   ← 注意取 slot 1（LATENT）
11 VAEDecode         samples=[10,0], vae=[3,0]      → IMAGE（不是 VIDEO）
13 VAEDecodeAudio    samples=[10,0], vae=[4,0]      → 音频 latent 解码
12 CreateVideo       images=[11,0], audio=[13,0], fps=24, bit_depth=8 → VIDEO
14 SaveVideo         video=[12,0], filename_prefix="mw_{shot_id}", format="auto"
```

要点：
- 节点 5 的输出**必须接采样链**（BasicGuider 拿 slot 0，SamplerCustomAdvanced.latent_image 拿 slot 1），不能直连 VAEDecode。
- `length` 由节点自动 snap 到 **17k+5 网格**（填 120 → 实际 124，RC2 实证）；经 `inject_duration(duration_seconds, fps=24)` 会写入 `duration×fps`。
- 音轨来自双 VAEDecode + CreateVideo(images+audio)；v2 备份形态没有音轨。

## 4. I2V 配方 — 同构模板 + client 动态接线

`h3_i2v_api.json` 与 t2v_api 完全同构（模板里没有 LoadImage）。首帧接入**全部由 client 完成**，不要手改图：

```python
wf = client.load_workflow("h3_i2v_api")          # 或 h3_t2v_api（同构）
wf = client.inject_prompt(wf, prompt, seed=seed)
wf = client.inject_first_frame(wf, "/path/to/first_frame.png")
```

`inject_first_frame` 行为：
1. 找 `MiniMaxH3ImageToVideo` 节点作为 `first_frame` 消费者；
2. 找已有 `LoadImage`，没有则**新建节点 id "990"**；
3. 本地路径 → `upload_image()`（POST `/upload/image`）拿服务端文件名；**失败抛 RuntimeError 快速失败**（绝不让缺首帧的图去烧一次真钱）；已是服务端文件名则直接用；
4. 接线：`wf["990"]["inputs"]["image"]=服务端名`，`wf["5"]["inputs"]["first_frame"]=["990",0]`。

## 5. R2V 配方 — Ref2VA + 参考顺序即标签顺序

`h3_r2v_api.json`：UNET=ref2va_bf16、节点 5=**MiniMaxH3ReferenceToVideo**（clip/vae/audio_vae/prompt/width/height/length=124/`ref_image_size="match"`）、BasicScheduler **steps=4**、SaveVideo prefix=`h3_r2v`。

参考注入**必须走提交客户端的 `inject_references` 方法**：

```python
wf = client.load_workflow("h3_r2v_api")
wf = client.inject_prompt(wf, prompt, seed=seed)
wf = client.inject_references(wf, {"images": [...], "videos": [...], "audios": [...]})
```

Socket 映射（`R2V_SOCKET_MAP`）：

| 参考类型 | 数量上限 | socket | 加载节点 |
|---|---|---|---|
| 图片 | 3 | `ref_images.ref_image_0/1/2` | `LoadImage` |
| 视频 | 1 | `ref_videos.ref_video_0` | `VHS_LoadVideo`（socket 类型是 IMAGE，取帧） |
| 音频 | 1 | `ref_audios.ref_audio_0` | `LoadAudio` |

- **物理接线顺序必须与 prompt 标签严格一致**：第 i 张图 → `<Picture i+1>`，第 i 段视频 → `<Video i+1>`，第 i 段音频 → `<Audio i+1>`（详见 H3 prompt 规范文档 §5；客户端有 `reference_tags()` 辅助校验）。
- 上传走 `/upload/{image,video,audio}`；失败抛 `ReferenceUploadError`，异常信息自带回退指引（文件放 ComfyUI input 目录用服务端文件名直传）。
- 超出 socket 数量上限的参考被安全跳过；非 R2V 模板原样返回。

## 6. FLF2V（首尾帧）

官方参考图 `workflows/official/minimax_h3_flf2v_graph.json`（UI 格式）。需要 FLF2V 时：以 h3_t2v_api 为骨架，给 MiniMaxH3ImageToVideo 的 `first_frame`/`last_frame` 输入各接一个 LoadImage（仿 §4 接线方式），提交前用 `/object_info/MiniMaxH3ImageToVideo` 核对这两个输入在该构建上确实存在。

## 7. 注入规则（项目铁律：一律走客户端，禁止手写注入）

| 方法 | 关键行为 |
|---|---|
| `load_workflow(name)` | 找 `{workflow_dir}/{stem}.json`，找不到把 name 当路径；空名 → `workflow_api.json`；都不存在抛 `FileNotFoundError`（不静默兜底） |
| `inject_prompt(wf, prompt, seed=-1, node_id=None, text_field="prompt")` | 深拷贝后：① `text_field="prompt"` → 覆写所有 `inputs.prompt`（含 MiniMaxH3* 节点占位符）；② `text_field="text"` → **只覆写首个** conditioning 节点（Qwen3VLConditioning 风格），保留 negative CLIPTextEncode；③ `seed≥0` 覆写 `seed/noise_seed/rand_seed` 实现可复现，`<0` 用时间戳随机 |
| `inject_duration(wf, seconds, fps=24, h3_compat=True)` | **clamp 4–15s**（H3 官方 spec，<4s 明显掉质）；`total_frames=seconds×fps` 写入 `frame_count/frames/length/num_frames/total_frames`；`h3_compat=True` 跳过 `batch_size`（H3 UNET 仅允许 batch_size=1） |
| `inject_first_frame` / `inject_references` | 见 §4 / §5 |
| `submit(wf, confirm=True, ...)` | POST `/prompt`；confirm 机制见 error-playbook #11；拿到 prompt_id **立即落盘** `runtime/runs/` 供断线恢复 |
| `poll(task, interval=5, timeout=1800)` | 轮询 `/history/{prompt_id}` 至终态；1800s 默认是刻意留的（单镜 5s 实测 ~13-14 分钟） |

一次性封装：`generate()`（含 first_frame_path/references/resume 幂等）、`generate_r2v()`（校验 references 非空）。

## 8. 需求 → 参数速查

| 需求 | 做法 |
|---|---|
| 改分辨率 | MiniMaxH3 节点 `width/height`（模板默认 1344×768） |
| 改时长 | `inject_duration(seconds, fps=24)`；节点会把 length snap 到 17k+5 网格 |
| 可复现 | `inject_prompt(..., seed=<固定值>)`；换内容想重抽 → seed=-1 |
| 提速草稿 | 用 `h3_t2v_turbo8_api`（steps 8）或把 BasicScheduler.steps 调小 |
| 带音轨 | 用 `_api` 形态（双 VAEDecode+CreateVideo）；v2 形态没有音轨 |
| 产物命名 | SaveVideo `filename_prefix`；⚠️ 产物命名前缀被 pipeline 下载脚本靠 glob 定位，改前先查下游依赖 |
| 换 UNET | bf16=质量 / int8_convrot=v2 备份 / ref2va=R2V（DGX 还有 fl2v_turbo_8step_bf16，模板未引用） |
