# kid_asr — 儿童阅读辅助：本地中文语音识别模块

全离线运行，无需联网、无需 API Key，儿童语音数据不出本机。
基于阿里 FunASR 的 ONNX 量化模型（SenseVoice + FSMN-VAD + 流式 Paraformer），CPU 即可实时。

## 目录结构

```
kid-asr/
├── kid_asr/            Python 包
│   ├── recognizer.py   VAD 断句 + SenseVoice 识别（核心）
│   ├── streaming.py    流式识别（边说边出字）
│   ├── mic.py          麦克风采集（自动重采样到 16k）
│   └── cli.py          命令行入口
├── models/             已下载好的模型（约 740MB，勿删）
├── test_audio/         测试音频
└── requirements.txt
```

## 快速开始

```bash
# 环境（已建好，可跳过）
uv venv --python 3.12 .venv
uv pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

# 检查模型就绪状态
.venv/Scripts/python -m kid_asr info

# 识别音频文件
.venv/Scripts/python -m kid_asr transcribe test_audio/sentence1.wav
.venv/Scripts/python -m kid_asr transcribe test_audio/story.wav --detail   # 逐段输出

# 列出/选择麦克风
.venv/Scripts/python -m kid_asr devices
.venv/Scripts/python -m kid_asr mic --device 14        # 说一句出一句（VAD 自动断句）
.venv/Scripts/python -m kid_asr stream --device 14     # 边说边出字
```

## Python API

```python
from kid_asr import Recognizer, StreamingRecognizer, listen

# 1) 文件 / 数组识别（带 VAD 断句和标点）
rec = Recognizer()                       # language="zh"，可选 "auto"/"en"/...
text = rec.transcribe("book.wav")        # -> "小猴子爬上大树，摘了三个红苹果。"
segs = rec.transcribe_detail("book.wav") # -> [Segment(text, raw_text, start_ms, end_ms), ...]
text = rec.transcribe(wav_16k_array)     # 也可直接喂 16kHz float32 数组

# 2) 麦克风实时识别（说一句返回一句）
for seg in listen(rec):                  # Ctrl+C 结束
    print(seg.text)

# 3) 流式识别（你的软件自己控制音频采集时用）
sr = StreamingRecognizer()
partial = sr.feed(audio_block)           # 随时喂 16k float32 块，返回累计文本
final   = sr.finalize()                  # 说完后调用
sr.reset()
```

延迟参考（本机实测，i7 CPU）：4.5s 语音识别 0.13s，10s 语音识别 ~0.3s；
模型加载约 4s（建议常驻进程复用）。

## 接入阅读软件的建议

- 常驻一个后台线程持有 `Recognizer`，避免每次加载模型。
- 「孩子朗读绘本」用 `listen()` / `transcribe_detail()`：按 VAD 句子分段，可逐句比对原文。
- 「自由提问对话」可叠加 `StreamingRecognizer` 做实时字幕，说完用 `Recognizer` 出最终带标点文本。
- 麦克风采集由你自己控制时，喂给模块的音频统一为 **16kHz float32 单声道** 数组。

## 注意事项

- `models/` 目录可通过环境变量 `KID_ASR_MODELS` 重定向；随程序打包时带上即可。
- SenseVoice 输出自带标点，默认不再加载标点模型；需要更细的标点可 `Recognizer(use_punc=True)`（需 `models/punc/`）。
- 儿童音色与成人有差异，若识别偏弱可尝试 `language="auto"`，或后续在安静环境下补充录音频做微调。
