# 节点契约 — DGX Spark（ComfyUI 自定义构建）实测输入表

> 本文件是构造/验证新图的契约依据。所有事实来自 2026-09-06/07 RC1、RC2 真机验收与 `/object_info` 实测（见 SKILL.md 环境速查）。
> **调试总守则：提交任何图前，先 `curl /object_info/<节点名>` 拿该构建的真实输入表；不信仓库旧 JSON 的字段名。**

## 1. H3 原生节点（_api 形态核心）

| 节点 | 关键输入 | 输出 / 契约要点 |
|---|---|---|
| `MiniMaxH3ImageToVideo` | `clip`、`vae`、`prompt`、`width`、`height`、`length`；可选 `first_frame`/`last_frame`（RC2 实证存在） | 输出 **CONDITIONING[0] + LATENT[1]**，必须接采样链（BasicGuider ← slot0；SamplerCustomAdvanced.latent_image ← slot1），**不能直连 VAEDecode**；`length` 自动 snap 到 **17k+5 网格**（120→124） |
| `MiniMaxH3ReferenceToVideo` | `clip`、`vae`、`audio_vae`、`prompt`、`width`、`height`、`length`、`ref_image_size="match"`；参考 socket 见 graph-recipes §5 | 同上（接采样链）；旧节点 `MinimaxHailuo03ReferenceNode` 的 socket 为 `model.reference_*` 形态，client 两种都识别 |
| `CLIPLoader` | `clip_name=qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`、**`type="minimax"`（合法值，RC2 实证）**、`device` | — |
| `VAELoader` | `vae_name`：`minimax_h3_video_vae_fp16.safetensors` / `minimax_h3_audio_vae_fp32.safetensors` | 视频/音频两个 VAE 都要加载 |
| `VAEDecode` | `samples`（采样输出）、`vae`（**video vae**） | 输出 **IMAGE，不是 VIDEO** → 不能直连 SaveVideo，须先 CreateVideo/ImageSequenceToVideo |
| `VAEDecodeAudio` | `samples`、`vae`（**audio vae**） | 音轨来源 |
| `CreateVideo` | `images`（VAEDecode 输出）、`audio`（VAEDecodeAudio 输出）、`fps=24`、`bit_depth=8` | 输出 VIDEO → 接 SaveVideo |

## 2. 采样链五件套（_api 形态）

| 节点 | 输入 |
|---|---|
| `BasicGuider` | `model=[UNET,0]`、`conditioning=[H3节点,0]` |
| `KSamplerSelect` | `sampler_name="res_multistep"` |
| `BasicScheduler` | `model=[UNET,0]`、`scheduler="simple"`、`steps`（生产 20 / turbo 8 / R2V 4）、`denoise=1.0` |
| `RandomNoise` | `noise_seed`（inject_prompt 覆写） |
| `SamplerCustomAdvanced` | `noise`、`guider`、`sampler`、`sigmas`、`latent_image=[H3节点,1]`（LATENT slot） |

## 3. 交付节点

| 节点 | 关键输入 | 契约要点 |
|---|---|---|
| `SaveVideo` | `video=[CreateVideo,0]`、`filename_prefix`、`format` | `format` 是 **v3 动态组合框**，合法键 **auto / mp4 / mkv / webm**（旧值如 `"video/h264-mp4"` 被规范化层**静默剥离** → 执行期缺参炸点）；`codec` 可选 |
| `ImageSequenceToVideo` | `images=[VAEDecode,0]`、`frame_rate=24`、`filename_prefix` | **OUTPUT_NODE=True**：自己写盘并回报 history，就是交付终点；其 VIDEO 输出在该构建实际以 `str` 传递 → **身后禁止再接任何节点**（SaveVideo 也不行） |

**两条合法终点链**（择一，不可混搭）：
- `_api` 形态：`... → VAEDecode+VAEDecodeAudio → CreateVideo → SaveVideo(format=auto)`
- `v2`/smoke 形态：`... → VAEDecode → ImageSequenceToVideo（终点，产物即落盘）`

## 4. KSampler 备份形态节点（v2 / smoke 形态）

| 节点 | 输入 | 要点 |
|---|---|---|
| `DUALCLIPLoader` | `clip_name1=qwen3vl_32b AWQ`、`clip_name2=""`、`clip_type="wan"` | v2 形态的文本编码加载器 |
| `CLIPTextEncode` | `text`、`clip` | 正/负两个；negative 是长串固定模板 |
| `EmptyLatentImage` | `width=1344`、`height=768`、**`batch_size=1`** | H3 UNET 仅允许 1 |
| `KSampler` | `seed`、`steps=20`、`cfg=7.0`、`sampler_name="uni_pc"`、`scheduler="simple"`、`denoise=1.0`、`model`、`positive`、`negative`、`latent_image` | 传统采样形态，无原生 H3 节点 |

## 5. 参考资源加载节点（R2V）

| 节点 | 输入 | 要点 |
|---|---|---|
| `LoadImage` | `image=<服务端文件名>` | I2V 首帧由 client 建节点 "990" 承载 |
| `VHS_LoadVideo`（VideoHelperSuite） | `video=<服务端文件名>` | `ref_videos` socket 类型是 **IMAGE**（取视频帧），所以用输出帧的加载器 |
| `LoadAudio` | `audio=<服务端文件名>` | 输出 AUDIO → `ref_audios` |

## 6. DGX 模型清单（全部在位，RC2 静态核查实证）

- diffusion_models：`minimax_h3_fl2va_pruned_bf16` / `minimax_h3_fl2va_pruned_int8_convrot` / `minimax_h3_fl2v_turbo_8step_bf16` / `minimax_h3_ref2va_pruned_bf16`（.safetensors）
- vae：`minimax_h3_video_vae_fp16` / `minimax_h3_audio_vae_fp32`
- clip：`qwen3vl_32b_minimax_h3_nvfp4_awq`

## 7. 禁忌链（构造新图时逐条自检）

1. `ImageSequenceToVideo` 之后**不接任何节点**（v3 IO 层字符串化 VIDEO → `'str' object has no attribute 'get_dimensions'`）。
2. `VAEDecode` 不直连 `SaveVideo`（IMAGE ≠ VIDEO）。
3. `MiniMaxH3ImageToVideo`/`MiniMaxH3ReferenceToVideo` 不直连 `VAEDecode`（输出是 CONDITIONING+LATENT，必须过采样链）。
4. `SaveVideo.format` 只用 auto/mp4/mkv/webm。
5. H3 节点所在图不覆写 `batch_size`（`inject_duration(h3_compat=True)`）。
6. 任何新字段名，以 `/object_info` 实测为准，不抄仓库旧 JSON。
