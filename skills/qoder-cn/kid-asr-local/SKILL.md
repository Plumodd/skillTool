---
name: kid-asr-local
description: 本地离线中文语音识别（ASR）选型与落地经验：FunASR ONNX 量化组合（SenseVoice + FSMN-VAD + 流式 Paraformer）纯 CPU 实时方案。当用户要做本地或全离线语音识别、儿童阅读辅助（朗读识别、跟读比对）、实时 ASR 技术选型，或部署上述 CPU 实时方案时使用。触发词：离线语音识别、ASR、儿童朗读、跟读比对、FunASR、speech recognition。不负责：在线云语音转写服务接入；非语音类文档 OCR（交 office-docs）。
---

# kid-asr-local：本地离线儿童阅读 ASR 选型结论

在「儿童阅读辅助」项目中已实测验证的本地中文 ASR 方案：全离线运行，无需联网与 API Key，儿童语音数据不出本机。完整原始文档（快速开始、Python API、CLI 命令）见 `references/README.md`。

## 选型结论

采用 **FunASR ONNX 量化模型组合**（`funasr-onnx==0.4.5`），纯 CPU 即可实时，无需 GPU：

- **SenseVoice**：识别主模型，输出自带标点，默认无需再加载标点模型
- **FSMN-VAD**：语音活动检测，自动断句、按句返回结果
- **流式 Paraformer**：边说边出字，用于实时字幕

不选在线云 API（儿童语音隐私不出本机是硬约束），也不选更重的本地部署方案（模型组合开箱即用、部署简单）。

## 实测性能（i7 CPU）

- 4.5s 语音识别 0.13s；10s 语音约 0.3s —— 远超实时，满足交互场景
- 模型加载约 4s：**必须常驻进程/服务复用**，禁止每次请求重新加载模型
- 模型文件约 740MB；`models/` 目录可用环境变量 `KID_ASR_MODELS` 重定向，随程序打包时带上

## 依赖约束

- `references/requirements.txt` 为已验证清单：funasr-onnx==0.4.5、onnxruntime、sounddevice、soundfile、scipy、librosa
- **numpy 必须锁定 1.26.4**：更高版本与 funasr-onnx/onnxruntime 不兼容，勿升级
- Python 3.12；建议 `uv venv` 创建环境，用阿里 PyPI 镜像安装

## 落地要点

- 音频输入统一为 **16kHz float32 单声道**数组；麦克风采集自动重采样到 16k
- 三种用法按场景选择：
  - 文件识别 `Recognizer.transcribe()`（VAD 分段 + 标点）
  - 麦克风逐句 `listen()`（说一句出一句，适合朗读跟读）
  - 流式 `StreamingRecognizer.feed()`（自行控制采集时喂 16k 块，实时出字）
- 逐句比对原文（孩子朗读绘本、跟读打分）用 `transcribe_detail()`，返回带 start_ms/end_ms 的分段
- 推荐架构：后台常驻线程持有 `Recognizer`；对话场景叠加流式识别做实时字幕，说完再用 `Recognizer` 出最终带标点文本
- 验证环境时可直接跑 `assets/test_audio/` 的测试录音（sentence1.wav、story.wav）

## 已知局限

- **儿童音色识别偏弱**（模型训练数据以成人为主）：可尝试 `language="auto"`，或在安静环境下补充儿童录音做微调
- 更细的标点需 `Recognizer(use_punc=True)`，且需要 `models/punc/` 目录

## 资源

- `references/README.md` — 源工程完整文档（快速开始、Python API、CLI、接入阅读软件建议）
- `references/requirements.txt` — 已验证的依赖清单
- `assets/test_audio/` — 测试录音（sentence1.wav、story.wav），验证环境时可直接跑
