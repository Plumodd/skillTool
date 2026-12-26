# 流程坑位（都是本项目踩过的）

## ffmpeg（本机 9.0.2）

- 没有 libx264：`Unrecognized option 'crf'`；用 `-c:v h264_mf -b:v 24M`。
- 没有 `-vsync`：抽帧用 `-vf fps=12` 之类，不要写 `-vsync 0`。
- 没有 `drawtext`：预览视频不能烧录字幕。
- 输出必须给文件路径；用 `subprocess.check_output` 读 stdout 会报
  `At least one output file must be specified`（先落 WAV 再用 `scipy.io.wavfile` 读）。
- mp3 直接加 `alimiter=limit=0.89:attack=3:release=60` 再编码会输出**全静音**；
  先落 WAV、加滤镜、再编码 mp3。
- concat demuxer + `-c copy` 拼接视频会丢帧（289×2 只出 372 帧）；改用两个 image2 输入 + `concat` 滤镜重新编码。
- mp3 的 concat demuxer 给出错误时长；音频拼接用 `concat` 滤镜。
- `-shortest` 在视频偏短时会把视频裁掉；混流时不要用。

## PowerShell

- 内联 `python -c "..."` 里带中文或嵌套引号会被拆坏（`SyntaxError: unterminated string literal`）；
  写成 `.py` 文件再跑，或只用 ASCII 锚点做替换。
- `Copy-Item -LiteralPath` 不能同时用 `-f` / `-Filter`（参数歧义）。
- 控制台是 GBK，打印中文会 `UnicodeEncodeError`；调试输出只打 ASCII / 码点。

## 字体

- 免费中文字体约覆盖 7000 字，**缺 U+00B7（·）、U+30FB（・）**；分隔符自己画。
- 排版前用 `fontTools` 查 cmap；生僻构件名要逐字确认。
- PIL 可变字体：`ImageFont.truetype(path, size).set_variation_by_axes([900])`
  （`NotoSansSC-VF` / `NotoSerifSC-VF` 支持，范围 200–900）。

## 素材

- 屋顶交付的 `*_alpha.mov` 实测 alpha 平面全是 255 → 两层无法合成，主体只能取 `zaojing` 层。
- 交付前用 `-vf extractplanes=a` 实测 alpha，不要相信文件名。

## 配乐

- `music_generate` 不给 lyrics 时会报 `Without lyrics, provide prompt and auto_lyrics=true`；
  给结构标签 + `auto_lyrics=false` 可得纯器乐。
- 生成曲尾部可能带"本内容由人工智能生成"中文女声播报；截段前用多模态模型"听"一遍定位干净段。
- 截段后要重新测拍点相位（本例 0.023 s ≈ 半帧）与逐拍响度，确认对齐与结尾衰减。
- 多模态模型对"是否淡出"的判断不可靠（实测有 4 秒淡出仍报"突然中断"）；
  以实测逐 0.25 秒 RMS 为准。

## 合成与校验

- 纹理 / 纹样要**静态**（按章节缓存），否则循环闭合会被破坏。
- 循环闭合比较时先模糊（`GaussianBlur`）去掉颗粒；比较"入场帧之后的 f003"与最后一帧。
- 每批改动都出联系表并用多模态模型逐帧复查；模型对缩略图上的小字 / 帧号容易误读，
  关键结论要自己用数值复核（像素差、响度、ffprobe）。
