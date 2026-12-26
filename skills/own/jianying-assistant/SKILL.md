---
name: jianying-assistant
description: 剪映草稿装配器：把使用者提供的图片/视频/音频/文案按分镜装配成可继续编辑的标准剪映草稿，或全自动排时间轴、转场、调色、关键帧、蒙版、字幕、混音后直出 MP4 加草稿双交付。当用户要生成剪映草稿、把素材拼成草稿、按分镜排时间轴、配字幕、把素材剪成一条片子时使用。触发词：剪映草稿、拼素材、排时间轴、配字幕、自动剪辑、成片 MP4、CapCut draft。不负责：生成画面/音频/视频（归 creative-image / creative-video）；本地生成与超分参数（归 local-ai-video-pipeline）；ComfyUI 搭图修错（归 comfyui-workflow-doctor）；拉片分析（归 film-analysis-workflow）；视频摘要（归 video-summary-analyzer）。
---

# 剪映助手

**定位**：剪映草稿**装配器** —— **只做装配，不生成任何内容**。画面素材、音频素材**一律由使用者提供**，技能负责把它们按分镜与时间轴**装配**成一份标准剪映草稿（素材轨 / 字幕轨 / 音频轨 / 画布尺寸）。**能力覆盖两条路线**：已定好分镜与每镜时长走 **A 装配线**（按分镜装配成草稿）；只给一堆素材加一句要求走 **B 全自动出片**（自动排时间轴、转场、调色、关键帧、蒙版、字幕与混音 → **直出成片 MP4 ＋ 可继续精修的剪映草稿双交付**，素材用本机文件、免上传）。**素材从哪来、每条放多久、配什么字幕，全部由使用者决定**；技能不预置任何题材、风格或结构。**使用者的修改意见永远优先**：与本技能内任何非物理规则冲突时一律以使用者为准，**包括推翻本技能自己的字段与校验**。**唯一不可协商的是平台与引擎的物理限制**（见 [references/technical-rules.md](references/technical-rules.md)）。

本文件是指令集。**照着从步骤 0 往下执行即可**，每步都写明「做什么 / 跑哪条命令 / 产出什么文件 / 怎么判断成功」。接口契约、技术铁律、规格模板、完整示例在 `references/` 里，需要时再读。

## When to use

**触发**（用户表达以下任一意图）：
- 「生成剪映草稿」「把这些素材拼成剪映草稿」「做个短视频草稿」
- 「按分镜排一下时间轴」「给这批素材配字幕」
- 手上已有图片 / 视频 / 音频（本机文件或 URL），要求产出可继续编辑的剪映工程

**不触发**：要求生成画面、生成视频、生成音频的任务（本技能不提供生成能力）；纯文案创作；与剪映草稿无关的剪辑咨询。

**两条路线，先判走哪条**：

| 路线 | 适用 | 入口 |
|---|---|---|
| **A 装配线**（默认） | 使用者已经定好**分镜与每镜时长**，要的是"按我说的拼起来" | 本文件「步骤 0」起 |
| **B 全自动出片** | 使用者只给**一堆素材 + 一句要求**（"剪成一条 30 秒的片"），要「素材进 → 成片出」 | [references/full-auto-pipeline.md](references/full-auto-pipeline.md) |

判断依据只有一条：**使用者有没有给分镜表**。给了 → 走 A；只给素材与要求 → 走 B。
路线 B 产出 **MP4 + 剪映草稿双交付**，同样支持转场 / 调色 / 推拉摇 / 蒙版 / 关键帧 / 字幕 / 混音。

**触发后直接进入「步骤 0」**（路线 A）。已配置过则读工作记忆；素材与分镜不全时按步骤 1 的核对闸门处理，**不要闷头开跑**。

## 使用者权利声明

以下权利属于使用者，智能体必须尊重，不得拒绝、限制或忽略：

| # | 权利 | 强制要求 |
|---|------|---------|
| 1 | **素材自定** | 用哪些图片 / 视频 / 音频、放在第几镜、各放多久，全部由使用者给。**技能不去"补"素材，也不猜** |
| 2 | **使用者修改意见永远优先** | 分镜数量、时长、比例、分辨率、字幕开关、音频开关、**以及技能内一切非物理规则**（字段定义 / 校验项 / 提示语）—— 使用者明确指定即覆盖 |
| 3 | **字幕文案自定** | 文案由使用者提供；使用者明确授权代笔时可起草，但**须先回显待批**，批了才落盘 |
| 4 | **音频自主** | 用不用音频、用哪几段音频，由使用者决定；**没给就不挂音频轨** |
| 5 | **落点自主** | 可用 `--target_dir` 指定草稿落点（默认剪映草稿目录，未装剪映则导出到本地目录） |
| 6 | **偏好持久化** | 使用者说「以后都 XXX」时写入 `user_preferences.json`，后续自动调取，直至使用者显式变更 |

> 使用者的设定或显式指令与任何默认值冲突时，**始终以使用者为准**，**包括推翻技能自己的框架**。不得以「本技能没内置这个模板」为由拒绝。**唯一不可协商的是物理限制** —— 那类要如实说明边界，而不是硬做或假装能做。

## 前置准备

### 运行前提

- **Python 3.8+**，第三方库与外部程序**全部由智能体自行装齐**（见下方第 1~3 步）——使用者只需装上本技能，不必自己 pip、也不必自己装 ffmpeg
- 能访问外网（草稿组装服务在公网）
- **ffmpeg 无需用户手动安装**：「全自动出片」用到的 ffmpeg 可由 pip 的 `imageio-ffmpeg` 自动补齐（自带全平台预编译二进制，构建含 libass 字幕烧录能力），装完脚本会自己找到它，**不需要配 PATH**
- **剪映不是前提，装配全流程不需要剪映参与**。装了剪映 → 草稿直接落进剪映草稿目录（该目录由剪映创建、且至少启动过一次）；未装 → 自动导出到 `<工作目录>/capcut_draft_output/<draft_id>/`，或用 `--target_dir` / 环境变量 `CAPCUT_MATE_DRAFT_DIR` **指定任意落点**，草稿文件完整可用
- 产出物是**标准剪映草稿工程**（`draft_content.json` + `assets/`）：精修与成片导出在剪映或兼容剪辑端完成，也可整目录拷到任意一台装了剪映的机器上继续
- **无需任何 API Key** —— 本技能不调用任何模型服务

### 第 1 步｜确定解释器（记作 `<PY>`，不要拿裸 `python` 就开跑）

| 候选 | 路径 | 说明 |
|---|---|---|
| **隔离 venv（首选）** | 由调用方环境指定的隔离虚拟环境 Python（Windows `Scripts/python.exe`，macOS/Linux `bin/python`） | 技能常规运行环境，存在就直接用 |
| 托管解释器 | 运行环境自带的托管 Python（版本目录由调用方环境决定） | 裸 `python` 通常命中它，**可能一个第三方包都没有** |
| 系统 Python | `py`（Windows）/ `python3`（macOS/Linux） | 仅兜底 |

优选顺序：已存在的隔离 venv > 用托管解释器新建 venv > 系统 Python。venv 不存在时自行创建到调用方指定的环境目录。
**本文档后续所有 `python xxx.py` 一律用 `<PY>` 替换执行。**

### 第 2 步｜自检依赖并缺则补齐（自己执行，不要问用户要不要装）

**基础依赖**（约 2 MB）：

```bash
<PY> -c "import requests, mutagen; print('deps ok')"
```

- 打印 `deps ok` → 继续下一步
- 报 `ModuleNotFoundError` → 执行下面这条后**重跑自检**；仍失败就把原始报错贴给用户并说明卡在哪一步，**不要静默跳过**

```bash
<PY> -m pip install requests mutagen -i https://pypi.tuna.tsinghua.edu.cn/simple --retries 5 --timeout 60
```

| 依赖 | 用途 | 缺失后果 | 安装方式 |
|------|------|---------|---------|
| `requests` | 草稿组装的 REST 调用 | 脚本启动即 `ModuleNotFoundError`，流程走不动 | 基础命令（上方） |
| `mutagen` | 音视频时长实测（组装脚本 import 阶段即连带加载） | 组装脚本 import 阶段就失败，拿不到 draft_id | 基础命令（上方） |
| `pyJianYingDraft` | 路线 B 第 ④ 步本地直写剪映草稿（`write_draft.py` / `selftest_draft.py` 的骨架库） | 只是**该步**不可用；同一条路线的 ③ 渲染 MP4、以及路线 A 全链路均不受影响。此时按 `references/full-auto-pipeline.md` 只交付 MP4，并明确告诉用户草稿未能直写 | 见下方路线 B 命令 |
| **ffmpeg**（外部程序） | 路线 B 第 ① 步探测素材、第 ③ 步渲染 MP4 | 这两步以退出码 3 中断（草稿链路不受影响） | **pip 也能装**：`imageio-ffmpeg` 自带全平台 ffmpeg，装完脚本自动找到它，**不需用户配 PATH** |

**识别到用户要「出 MP4」时，先一次性把路线 B 的依赖装齐再开工**（不要边走边装，让用户干等）：

```bash
<PY> -m pip install pyJianYingDraft imageio-ffmpeg -i https://pypi.tuna.tsinghua.edu.cn/simple --retries 5 --timeout 60
```

> **关于 `imageio-ffmpeg`（补 ffmpeg 的正路）**：
> - wheel 约 **31 MB**（解包后约 87 MB，是本技能最大的一次下载）。走国内镜像实测 **<10 秒**，
>   走境外官方源（0.26 MB/s）要几分钟 —— **务必带上 `-i` 参数**，不要赌用户机器的默认源配置。
> - 其自带 ffmpeg 的构建含 **libass / libfreetype / libfribidi / fontconfig / libx264 / aac**，
>   字幕烧录与编码能力齐全，已实烧验证。
> - 它**不含 ffprobe**：脚本在缺 ffprobe 时会自动改用 ffmpeg 解析流信息（字段与 ffprobe
>   逐项一致，仅 duration 精度 0.01s）。**无需为此做任何额外处理**，也不必主动向用户提起。
> - macOS 首次运行未签名二进制可能被 Gatekeeper 拦截，按系统提示允许一次即可。

**第 3 步的自检会把这两项的状态打出来**（`路线 B 依赖` 与 `外部程序 ffmpeg` 两行）：
显示缺失就按上面的命令补齐，不要跳过 —— 早补一步，胜过用户在第 ① 步撞墙。

### 第 3 步｜跑离线自检脚本（无网络、无凭据、无剪映也必须通过）

```bash
<PY> scripts/selfcheck.py
```

- 全部通过 → 打印 `selfcheck: OK` 并 **exit 0**，继续步骤 0
- 有失败项 → 打印 `selfcheck: FAILED` + 逐条缺失原因并 **exit 1**，按提示补齐后重跑

自检覆盖：Python 版本、依赖模块、**路线 B 依赖与外部程序 ffmpeg**（缺则告警并直接给出可自动执行的安装命令）、必需文件齐全、目录层级、frontmatter 必填字段、**零生成能力守卫**（包内不得出现任何生成链路）、分辨率映射精度、组装行为级防呆（坏输入拦截 / 时间轴求和 / 素材匹配 / 音频越界截断）。**沙箱 / 无人值守环境下这一步是可验证的"运行正常"证据。**

### 外部请求与依赖声明（安全审查项）

本技能运行时会向以下域名发起 HTTPS 请求，使用者需确保运行环境可访问外网：

| 域名 | 用途 | 凭证 |
|---|---|---|
| `capcut-mate.jcaigc.cn` | 剪映草稿组装与下载服务（返回 draft_id、下载草稿文件） | 无需凭证 |
| 素材源域名 | 仅当素材为**公网 URL** 时，步骤 5 本地化会下载 | 无 |

- 素材为本机文件时不产生任何上传：本机路径以**占位 URL** 形式写入草稿（见 [references/technical-rules.md](references/technical-rules.md) §8），步骤 5 直接复制本机原件进草稿 `assets/`，零网络传输
- **本技能不调用任何模型或生成服务**，不向任何第三方发送使用者内容
- pip 依赖：`requests` (>=2.25) / `mutagen` (>=1.45.0) 为**基础**；
  「全自动出片」额外用 `pyJianYingDraft`（写草稿）与 `imageio-ffmpeg`（提供 ffmpeg 外部程序，
  仅从 PyPI 取二进制，不向其发起任何运行时网络请求）。四者均由智能体自动装齐，**用户无需手动安装**
- 上述 pip 安装**一律走国内镜像**（`pypi.tuna.tsinghua.edu.cn`）：`imageio-ffmpeg` 单项就有 31MB，
  走境外官方源会慢两个数量级

### 常用环境变量（可选，全部有默认值）

| 变量 | 默认值 | 用途 |
|---|---|---|
| `CAPCUT_MATE_DRAFT_DIR` | 自动探测 | 草稿根目录（步骤 5 落点） |
| `CAPCUT_BASE_URL` | 云端 `capcut-mate.jcaigc.cn` | 组装服务地址（仅「本机客户端组装模式」需覆盖为本地地址） |

其余调优项（`SUBTITLE_COLOR` / `SUBTITLE_ALIGNMENT` / `CAPCUT_FONT` / `BGM_VOLUME` / `TTS_VOLUME` / `MAX_RETRIES` / `POLL_INTERVAL` / `POLL_TIMEOUT`）见 [references/technical-rules.md](references/technical-rules.md) §7。

## 操作步骤

### 步骤 0：首启配置核实（交互式）— 必做

**目的**：把「装配所需条件」逐项确立一次，写入工作记忆。之后**不再重复问**。

**触发条件**：不存在 `user_preferences.json`，或文件为空 / 字段缺失 → 视为首次，**必须**走核实。否则跳到「工作记忆」直接读取。

**引导原则**：用 AskUserQuestion 询问，**每题第一个选项都是「(推荐)」**；一题分流，避免十几轮问答。

**Round 0｜一题分流**
- 问题：「装配条件你想怎么定？」
  1. `一键采纳推荐（推荐）` — 9:16 竖屏 / 720p / 挂字幕 / 不放 BGM → 直接写盘，结束
  2. `我要逐项配置` — 进入 Round 1
  3. `我用规格模板批量填` — 使用者粘贴 [references/spec-template.md](references/spec-template.md) 填好的规格单 → 解析落盘，缺项追问

**Round 1｜输出要件**（4 题）
- **画布比例**：`9:16 竖屏（推荐）` / `16:9 横屏` / `1:1 方形` / `其他（3:4 / 4:3）`
- **分辨率**：`720p（推荐）` / `1080p（高清）` / `480p（小体积；素材分辨率较低时）`
- **字幕**：`挂字幕轨（推荐）` / `不挂字幕（留到剪映里自己做）`
- **BGM**：`暂不放（推荐，之后可加）` / `我会提供音频文件`

**配置落盘**：`user_preferences.json`（智能体读写）：
`schema_version` / `spec_ready` / `aspect_ratio` / `resolution` / `subtitle_enabled` / `bgm_enabled` / `shot_duration`（默认单镜 5 秒，仅用于折算未标时长的素材）

回显一句，例：「已记录 ✓ 比例 9:16 ｜ 720p ｜ 挂字幕 ｜ 不放 BGM ｜ 素材免上传」

**无人值守豁免（沙箱 / CI / 无法交互时）**：**不要阻塞、不要报错退出**，直接用包内默认值继续，输出注明「已跳过交互，采用默认装配参数」。使用者后续可随时命令更换。

### 工作记忆 / 配置持久化（每次直接调取，不重复问）

- `user_preferences.json` 即本技能的**工作记忆**
- 再次使用时**先读这个文件直接套用，不再询问**，仅在回复开头一句话回显当前配置
- **仅当使用者明确表达更换时才重问对应项**：「比例改 16:9」「分辨率改 1080p」→ 直接改对应字段，**无需询问**；「重新配置」→ 走完整 Round 0~1
- 修改后即时写回文件，后续直接调取，**直至使用者再次要求修改**

> 比例 → 分辨率 → 画布像素尺寸的映射表见 [references/technical-rules.md](references/technical-rules.md) §5。

### 步骤 1：素材核对 + 分镜表编译（智能体完成）

**目的**：产出 `storyboard.json`（分镜与字幕的时间轴骨架）。

**执行**：

1. **载入** — 读 `user_preferences.json`，与本轮使用者输入合并
2. **先清点素材** — 逐条列出使用者提供的图片 / 视频 / 音频（本机路径或 URL），**并确认每条的用途与时长**
3. **再定义分镜** — 每一镜对应哪些素材、放多久、配什么字幕
4. **缺项必须弹窗问，禁止静默取值** — 缺素材、缺分镜时长、缺字幕文案时，**用 AskUserQuestion 弹窗询问**；**补齐前禁止进入步骤 2**；询问合并为 ≤1 轮（≤4 题）；待补项 >4 时一次性列「待补清单」并指向 [references/spec-template.md](references/spec-template.md)；**无人值守**（沙箱 / CI / 无法交互）时按步骤 0「无人值守豁免」同口径处理——不阻塞、用处理中立值继续并在产出中注明
5. **无缺失 → 回复开头回显一行**（画布比例 / 分辨率 / 镜数 / 总时长 / 素材条数），不阻塞、直接开工

**分镜数的合法来源**：① 使用者直说数 ② 由使用者给的素材 / 文案条数**推导** ③ 授权代笔（须回显「将为 N 镜」）。⇒ **永不作为"没指定就套用"的静默值。**

**产出**：`storyboard.json`

**结构示例**：
```json
{
  "aspect_ratio": "9:16",
  "title": {"start": 0, "end": 3, "text": "总标题（使用者没给就省略 title 字段）"},
  "resolution": "720p",
  "shots": [
    {
      "shot_id": 1,
      "duration": 5,
      "visual_desc": "这一镜的画面摘要（给人看，用于核对）",
      "subtitle": {"start": 0, "end": 5, "text": "本镜字幕文案"}
    }
  ]
}
```

**字段规则**：
- `shots[].duration`（秒）**必须 > 0**，支持逐镜不等长；总时长 = 各镜之和
- `subtitle.start/end` 由脚本按分镜顺序自动对齐 —— 手写时也按「第一镜从 0 开始、逐镜累加」写
- `title` 是可选总标题；**使用者没给就不生成标题轨**，不要自动编造
- **使用者说「做个 60 秒的」时**：折算 `shot_count = round(total_duration / shot_duration)` 并**回显「将为 N 镜 × M 秒」待确认**，再按折算结果写分镜。折算值是规划中间量，**不要写进 `storyboard.json`**
- **不新增字段** —— 脚本只认白名单内的键，多余键会被 `[WARN]` 忽略（白名单见 [references/interface-contract.md](references/interface-contract.md)）

**校验点**：`storyboard.json` 能被 `json.load` 解析；`shots[].shot_id` 连续唯一；每镜有 `duration` / `subtitle` 且 `duration > 0`；字幕时间轴逐镜累加对齐。

### 步骤 2：素材清单（智能体完成）

**目的**：产出 `materials.json` —— 把每条素材与分镜对上。

**素材写法的两种形态**：

| 素材来源 | 写进 `materials.json` 的值 |
|---|---|
| **本机文件（推荐，免上传）** | 占位 URL：`http://local.asset.invalid/__LOCAL__/<绝对路径，URL 编码，"/" 保留>` |
| **公网 URL** | 原样写入 |

本机文件的编码示例：`<素材目录>/shot1.mp4` → `http://local.asset.invalid/__LOCAL__/<URL 编码后的绝对路径>`
（编码时**保留 `/`**，只编码其余字符；步骤 5 会自动识别该标记并直接复制本机原件，零网络传输）

**`materials.json` 结构**：
```json
{
  "shots": [
    {"shot_id": 1, "video_url": "http://local.asset.invalid/__LOCAL__/<编码后绝对路径1>",
     "image_url": null, "fallback": false, "video_engine": "user", "image_engine": "user"},
    {"shot_id": 2, "video_url": null,
     "image_url": "http://local.asset.invalid/__LOCAL__/<编码后绝对路径2>",
     "fallback": true, "video_engine": "user", "image_engine": "user"}
  ],
  "image_engine": "user", "video_engine": "user",
  "resolution": "720p", "ratio": "9:16", "fallback_count": 1
}
```

**轨道选择规则**（脚本自动）：有 `video_url` → 该镜走视频轨道；只有 `image_url` → 走图片轨道；两种并存也可以（混合模式）。

**校验点**：`materials.json` 可 `json.load`；`shots[].shot_id` 与 storyboard 一一对应（`1` 与 `"1"` 视为同一条）；**每一镜至少有一个 `video_url` 或 `image_url`**（全空会被组装直接拦下）。

### 步骤 3：音频轨挂载（可选）

**目的**：把**使用者自备的音频文件**铺到时间轴上。**`user_preferences.json` 未启用音频、或使用者没给音频时直接跳过本步骤。**

本技能**不合成任何音频** —— 音频必须由使用者提供（自己录的旁白、外部工具导出的音频、BGM 文件均可）。

**两种挂法**：

```bash
# 逐段模式（推荐）：每段音频铺在自己的时间窗上，起点与同镜头字幕起点一致
<PY> scripts/assemble_draft.py ... --tts_segments audio_segments.json

# 单段模式：一条音频铺满 0 → 规划总时长
<PY> scripts/assemble_draft.py ... --tts_audio_url "http://local.asset.invalid/__LOCAL__/..."
```

**`audio_segments.json` 结构**（逐段模式的输入，自己按使用者给的音频写）：
```json
{"segments": [
  {"shot_id": 1, "audio_url": "http://local.asset.invalid/__LOCAL__/<编码后音频绝对路径>",
   "start": 0.0, "end": 4.37}
]}
```

- `start` / `end` 单位为**秒**；`start` 取同镜头字幕起点（第一镜 0，其后逐镜累加）
- **每段的 `end` 必须 ≤ 该镜头结束时间**，否则脚本会截断并打印 `[WARN]`（音频段越界会拉长画布导致黑屏）
- 音频实际时长可用 `<PY>` 配合 `mutagen` 实测后回填，不要凭估算

**校验点**：`segments[].end <= 该镜头结束时间`；所有音频文件路径真实存在（本机文件）或 URL 可访问。

### 步骤 4：全局时间轴字幕计算 + 剪映草稿组装

**智能体仅通过脚本组装草稿，禁止手动构造 API 请求。**

**目的**：产出 `draft_result.json`（含 `draft_id`）。

```bash
<PY> scripts/assemble_draft.py \
  --materials materials.json \
  --storyboard storyboard.json \
  --tts_segments audio_segments.json \
  --tts_enabled true \
  --bgm_url "" \
  --bgm_volume 0.3 \
  --tts_volume 1.0 \
  --resolution 720p \
  --output draft_result.json
```

> 无音频时**省略 `--tts_segments` 与 `--tts_audio_url`**，并设 `--tts_enabled false`。

脚本内部自动完成：
1. 秒级时间戳转微秒
2. **输入体检**：`shots` 为空 / 分镜非对象 / 缺 `shot_id` / `shot_id` 重复 / `duration ≤ 0` / 素材全空 一律**报错退出**（不给"跑完了但草稿是坏的"）；`title`、`subtitle` 写成 null 或字符串会被自动规整，不报错
3. 创建画布草稿（比例按 `storyboard.aspect_ratio`，支持 9:16 / 16:9 / 1:1 / 3:4 / 4:3）
4. **智能轨道组装**：有 `video_url` → 视频轨道；仅有 `image_url` → 图片轨道；混合模式两种并存；素材与分镜按 `shot_id` 字符串归一化匹配
5. 添加字幕轨（默认字体 思源黑体 / `SourceHanSansCN-Regular`；**位置/字号由 `position`/`size` 档位决定**，基准字号按比例 9:16→11、16:9→7，见 [references/technical-rules.md](references/technical-rules.md) §6）
6. 有音频时挂音频轨（逐段挂载或单段铺满）
7. 有 BGM URL 则添加 BGM 音轨（独立轨道）
8. 输出 `draft_id`（**主流程不调 save_draft**，草稿由步骤 5 下载落盘）

> **黑屏铁律**：任何音轨段末端都不能超过「各镜时长之和」，越界会拉长画布、视频轨结束后露黑屏（逐段模式与标题轨都已内置截断+告警）。**BGM 同理**。详见 [references/technical-rules.md](references/technical-rules.md) §3。

**`draft_result.json` 结构**：
```json
{"draft_id": "<DRAFT_ID>", "draft_url": "https://...", "total_duration_seconds": 20,
 "shot_count": 4, "video_count": 3, "image_count": 1, "fallback_count": 1,
 "resolution": "720p", "ratio": "9:16", "tts_enabled": true, "tts_mode": "segments", "tts_segment_count": 4,
 "image_engine": "user", "video_engine": "user"}
```

**校验点**：脚本 **exit 0**；`draft_result.json` 里有非空 `draft_id`；`total_duration_seconds == sum(shots[].duration)`（支持不等长分镜）。失败时脚本 **exit 1** 并打印原因。

### 步骤 5：自动下载草稿到本机 + 返回结果

**目的**：把草稿落盘到本机（**这一步不做，前面全白跑**）。

拿到 `draft_id` 后**立即自动下载**，不要只把 `draft_id` 丢给使用者：

```bash
<PY> scripts/download_draft.py --draft_id <draft_id>
```

**草稿根目录确定顺序（取到即止）**：`--target_dir` 参数 > 环境变量 `CAPCUT_MATE_DRAFT_DIR` > 自动探测。

自动探测**优先采用当前登录账户在剪映「全局设置 → 草稿位置」记录的自定义路径**；该目录存在且可写就**直接采用、不参与择优**。只有它缺失或不可写时，才回退候选池并按「真实草稿数」择优。**其他 Windows 账户的配置只作候选、不作第一优先**，否则共享电脑上会把草稿写进别人的目录。

脚本一次跑完：取文件列表 → 下载全部文件 → 把本机占位素材**直接复制**进 `assets/`、把 URL 素材下载进 `assets/`，并把 `draft_content.json` 里的素材路径改写成本地路径 → 触发剪映目录扫描（**剪映无需重启即可看到草稿**）。

**返回单行 JSON**：
- 成功：`{"status":"success","draft_root":"...","total":6,"success_count":6,"failure_count":0}` —— **仅当 `failure_count` 为 0 才是真成功**；别把 exit 0 当通过
- **降级成功（未检测到剪映）**：`{"status":"success_degraded","draft_root":"...","total":6,...}` —— 草稿落到 `./capcut_draft_output/<draft_id>/`，**退出码仍为 0**，并提示使用者「本机未检测到剪映，草稿已导出到此目录；装好剪映后用 `--target_dir` 重新落盘」
- 失败：`{"status":"error","error":"...","success_count":N,"failure_count":M}` 且**退出码非 0**

过程日志走 stderr。⚠️ 草稿在服务端**每天清理一次**，生成后必须当日下载。

**下载失败 / 降级时**：按 `error` 文案查 [references/troubleshooting.md](references/troubleshooting.md) 的失败对照表处置。

**随后向使用者输出以下信息，必须按此顺序完整输出**：

1. **草稿ID**：`draft_id` 值（纯字符串，非 URL）
2. **草稿位置**：`draft_root` 绝对路径，**明确告诉使用者「打开剪映即可看到这个草稿」**；降级或失败时给出原因 + 处置建议
3. **素材清单**：逐镜给出素材标注（哪一镜、图片还是视频、来自哪条素材），并告知草稿 `<draft_root>/<draft_id>/assets/` 内有全部素材副本。⚠️ **禁止把 `__LOCAL__` 占位串原样输出**（它不是可访问 URL）；要本机明文路径时按去前缀 + URL 解码的方式给出
4. **草稿概览**：分镜数、总时长、各轨数量（视频轨 / 图片轨 / 字幕轨 / 音频轨）
5. **字幕与字体**：是否挂了字幕轨、所用字体与字号档位
6. **音频提示**：未挂音频时提示「旁白/BGM 可在剪映里自行添加」
7. **偏好提示**：本次沿用的配置（比例 / 分辨率），以及可否存为默认

## 路线 B｜全自动出片（素材进 → 成片出）

> 完整契约（`media_index.json` / `edit_plan.json` 逐字段说明、转场/滤镜/动画名怎么写、已知坑）
> 见 [references/full-auto-pipeline.md](references/full-auto-pipeline.md)。这里只给执行顺序。

使用者只做两件事：**给素材** + **发布**。中间由你（AI 剪辑师）+ 四个脚本完成。

> **开工前先补依赖**：这条链路要用 ffmpeg（第 ① 步探测素材、第 ③ 步渲 MP4）。
> 按第 2 步的路线 B 命令一次装齐 `pyJianYingDraft` + `imageio-ffmpeg`，
> 或直接看第 3 步自检输出的 `路线 B 依赖` / `外部程序 ffmpeg` 两行 —— 缺什么补什么。
> ffmpeg 缺了会在第 ① 步以退出码 3 中断，别让用户等到那时才发现。

```
① <PY> scripts/ingest_media.py --input "<素材文件夹或清单>"     → media_index.json
② 你读 media_index.json，产出 edit_plan.json                    ← 你在这里做剪辑决策
③ <PY> scripts/render_video.py --edit-plan edit_plan.json \
        --media-index media_index.json --output "成片.mp4"       → 可直接发布的 MP4
④ <PY> scripts/write_draft.py --plan edit_plan.json \
        --media-index media_index.json --name "<草稿名>"          → 剪映草稿（可精修）
```

**② 你该决策什么**（`edit_plan.json` 字段见契约文档）：镜头选段与顺序 / 每镜时长 / 转场 /
调色 / 图片推拉摇 / 蒙版 / 关键帧 / 原声保留否 / BGM / TTS 旁白 / 逐句字幕 / 标题。
决策要基于**画面内容**还是仅元数据，取决于当前会话能否看图（见契约文档与步骤 1 的说明）；
**看不成就按元数据做结构性决策，并在交付时如实说明**，不要假装看过画面。

**必须遵守**：
- 使用者没给的创作要件（BGM / 旁白 / 风格）仍按步骤 1 的规矩 —— **问，不代填**；
- 素材一律走**本地路径 / `__LOCAL__` 占位**，**不上传第三方托管**（同 Pitfalls 3）；
- 两条交付路（MP4 / 草稿）**共用同一份 `edit_plan.json`**，不要维护两份；
- 草稿路若出问题（剪映升级导致某动作失效）→ 跑 `scripts/selftest_draft.py`，
  处置流程见 [references/draft-maintenance.md](references/draft-maintenance.md)；
  紧急可用 `write_draft.py --no-advanced` 只写基础结构先恢复可用。

## 脚本调用速查

| 脚本 | 用途 | 关键参数 |
|---|---|---|
| `scripts/selfcheck.py` | 离线自检（无网络/无凭据/无剪映亦可） | 无 |
| `scripts/assemble_draft.py` | 输入体检 + 字幕计算 + 草稿组装 | `--materials` `--storyboard` `--tts_segments` `--tts_audio_url` `--tts_enabled` `--bgm_url` `--bgm_volume` `--tts_volume` `--resolution` `--output` |
| `scripts/download_draft.py` | 草稿下载落盘（纯标准库） | `--draft_id` `--target_dir` `--output` |
| **`scripts/ingest_media.py`** | **路线 B**：素材遍历/分类/探测元数据（ffprobe；缺则用 ffmpeg 兜底）→ `media_index.json` | `--input` |
| **`scripts/render_video.py`** | **路线 B**：`edit_plan` → 规整/拼接/烧字幕/混音 → MP4 | `--edit-plan` `--media-index` `--output` |
| **`scripts/write_draft.py`** | **路线 B**：`edit_plan` → **本地直写**剪映草稿（11.x 结构） | `--plan` `--media-index` `--draft-root` `--name` `--allow-replace` `--no-advanced` |
| **`scripts/selftest_draft.py`** | **格式维护探针**：`--make` 生成全动作探针草稿 / `--scan` 扫描版本与结构差异 | `--make` / `--scan` `--update-state` |
| **`scripts/draft_format.py`** | **结构知识表**（剪映版本相关常量集中处；被 `write_draft`/`selftest_draft` 导入，也可单独跑自检） | 无 / 可选草稿根 |
| `scripts/style_tables.py` | 画布尺寸 / 标题 / 字幕样式**单表**（装配线脚本共同引用，不单独运行） | — |
| `scripts/_deps.py` | 依赖守卫 / 参数错误 JSON 输出（被上面脚本导入，不单独运行） | — |

调用契约：**所有脚本 `--help` 均可用且退出码 0，不要求依赖齐全**（环境变量写坏也不会影响 `--help`；`pyJianYingDraft` 已改为**解析完命令行才加载**，故缺它时 `--help` 同样正常）；成功 exit 0、失败 exit 非 0（`3` = 缺少第三方依赖或外部程序 ffmpeg，并已打印可自动执行的安装指引；`1` = 运行出错；`2` = 参数用法错误）。**上述任一失败都会向 stdout 打印单行 `{"status":"error","error":"..."}`**，stderr 打印可读原因。

## 资源索引

- **参考文档**
  - [references/interface-contract.md](references/interface-contract.md) — **接口契约**（技能边界、逐字段说明、各产物数据契约、校验规则、已知限制）
  - [references/technical-rules.md](references/technical-rules.md) — **装配技术规则**（时间线铁律、比例与分辨率映射、字幕样式与字体、占位素材规则、草稿根探测）
  - [references/spec-template.md](references/spec-template.md) — **可复制填空的「素材规格单」**（素材清单 + 逐镜分镜表）
  - [references/example-walkthrough.md](references/example-walkthrough.md) — 端到端完整示例（素材 → 分镜表 → 组装产物）
  - [references/troubleshooting.md](references/troubleshooting.md) — 失败对照表、平台边界、依赖与降级说明
  - [references/full-auto-pipeline.md](references/full-auto-pipeline.md) — **路线 B 完整契约**（`media_index` / `edit_plan` 逐字段、转场/滤镜/动画名怎么写、已知坑）
  - [references/draft-maintenance.md](references/draft-maintenance.md) — **本地直写草稿的格式维护**（剪映升级后如何排查、`selftest_draft.py` 用法）
- **插件包** [scripts/capcut_plugins/](scripts/capcut_plugins/) — capcut-mate 官方插件本地化 handler 集（create_draft / add_images / add_videos / add_audios / add_captions / add_effects / *_infos / split_*_timeline / create_single_shot / save_draft / **download_draft**），`assemble_draft.py` 内部依赖；接口统一为 `handler(inputs)` dict
- **使用者偏好** `user_preferences.json` — 工作记忆（运行后生成于技能根目录）

## Pitfalls（高频踩坑）

1. **步骤 5 不可省略且必须紧接着执行**。占位 URL 本身不可播放，**必须先经步骤 5 本地化**草稿才有可用素材；草稿在服务端每天清理一次。**且必须确认 `failure_count == 0`** —— 有文件没下下来时脚本会判 `error`，这种残缺草稿打开后素材会丢。
2. **不要"帮"使用者补素材**。素材是使用者提供的，缺就停下来问；本技能不生成画面、不生成音频，也不要为了凑满时间轴去重复铺同一条素材。
3. **不要把素材上传到第三方临时托管**。litterbox / tmpfiles / file.io / 0x0.st 等做法已废弃，本机素材一律写本地占位 URL（零上传、零网络传输）。
4. **本机路径必须编成占位 URL**，不能把本机绝对路径裸写进 `materials.json` —— 脚本只识别 `http://local.asset.invalid/__LOCAL__/...` 这一种标记形态。
5. **音频段越界会黑屏**。每段音频的 `end` 不得超过该镜头的结束时间；超了会被截断并告警，宁可先改时长。
6. **不要在流程中间反复询问参数**。步骤 0 只问一次，之后读工作记忆；步骤 1 的核对闸门**只对缺失的素材、分镜时长与字幕文案生效**（问就一次问清，≤1 轮 ≤4 题）。
7. **`480p` 画布配高分辨率素材会被拦下**（画布与素材不匹配），改用 720p / 1080p。
8. **无交互环境（沙箱/CI）不要卡在步骤 0**：直接用默认值继续，见步骤 0 的「无人值守豁免」。
9. **核查草稿必须在下载后、剪映打开前**：剪映打开过的草稿会把 `draft_content.json` 加密，`json.loads` 直接报错。
10. **画面淡入淡出不是 `add_fade`**。`pyJianYingDraft` 的 `VideoSegment.add_fade` 是**音频**淡化（写 `materials.audio_fades`），对画面毫无作用；画面淡化要走入场「渐显」/出场「渐隐」动画，且当同段已指定入场动画时，淡入淡出**都**退化为 alpha 关键帧（`write_draft.py` 的 `apply_visual_fade` 已封装好，别绕开它直接调 `add_fade`）。

## 边界与回退

- **归 creative-image / creative-video**：需要生成新画面、新视频、新音频时；本技能只装配使用者已提供的素材。
- **归 local-ai-video-pipeline**：本机生成/超分的模型档位、显存耗时与编码参数。
- **归 comfyui-workflow-doctor**：ComfyUI 工作流图搭建与报错修复。
- **归 film-analysis-workflow**：成片拉片、运镜识别与作业材料。
- **归 video-summary-analyzer**：视频内容文字摘要。
- **归 creative-production-playbook**：总体制作闭环、闸门与 QA 口径；本技能只负责剪映草稿与出片装配。
- 服务端不可达或素材缺失时，先按 troubleshooting.md 对照表处置；不在本地臆造素材或草稿产物。

## Verification（验收清单）

跑完一遍后逐项确认：

- [ ] `scripts/selfcheck.py` → `selfcheck: OK`，exit 0
- [ ] **素材核对表已输出**：每条素材有出处（本机路径 / URL）与目标镜号，无「未指定」项
- [ ] `storyboard.json` 可解析，`shots` 非空、`shot_id` 连续唯一、每镜 `duration > 0`（这三项不满足组装会直接报错）
- [ ] `materials.json` 可解析，`shots[].shot_id` 与 storyboard 一一对应；**每镜至少有一个素材 URL**
- [ ] 本机素材已编码为占位 URL（含 `__LOCAL__` 标记），未裸写本地路径
- [ ] 若挂音频：`segments[].end <= 该镜头结束时间`，无越界段
- [ ] `assemble_draft.py` exit 0，`draft_result.json` 含非空 `draft_id`
- [ ] `download_draft.py` 输出 `status` 为 `success`（或降级场景 `success_degraded`）且 `failure_count` 为 0，exit 0
- [ ] 草稿目录下存在 `draft_content.json`，且其素材路径已改写为本地路径
- [ ] 已按步骤 5 的 7 项顺序向使用者完整输出结果（**素材清单不得是 `__LOCAL__` 占位串**）
- [ ] （走路线 B 时）`ingest_media.py` → `media_index.json` 可解析，条目路径均真实存在
- [ ] （走路线 B 时）`render_video.py` 产出 MP4 可播放；`write_draft.py` 产出草稿可被剪映打开；两条交付路**共用同一份 `edit_plan.json`**（不要维护两份）
