---
name: vector-motion-kit
description: 用代码复刻产品宣传片里的矢量动画（文字动效、粒子圆环、手机 mockup、卡片散落、音频波形、节点图、聊天气泡、景深卡片）。当用户给出宣传片/参考视频，要求「用代码实现」「复刻动画」「还原动效」「不要实拍和 AI 生成段」，或需要把视频拆成可编辑的 HTML 动画模板时使用。关键词：矢量动画、动画复刻、动效还原、HyperFrames、GSAP、文字动效、粒子动画、产品宣传片。
---

# 矢量动画代码复刻

把参考视频里的矢量/图形动画段用 HTML + CSS + GSAP 实现，产出可编辑、可复用的合成模板。**不处理实拍画面与 AI 生成画面**——那两类交给图生视频流程。

**用户说「百分之一百复刻 / 重新细致模仿 / 逐镜头还原」时，必须走高保真路径**：先读 `references/high-fidelity.md`，用测量工具逐镜头反推参数，禁止用「归类后的通用模块」直接交差。九个现成模块只用于快速出方案，不满足逐镜头保真要求。

## 核心判断：先分层，再决定做什么

拿到参考视频先做分层统计，不要一上来就全片复刻。

```bash
# 1. 规格
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate:format=duration -of csv=p=0 in.mp4
# 2. 逐秒缩略图（看结构）
ffmpeg -v error -i in.mp4 -vf "fps=1,scale=320:-1,tile=6x7" -frames:v 1 sheet.jpg -y
# 3. 切点（阈值 0.30/0.12 常为 0 命中，说明是渐变转场）
ffmpeg -hide_banner -nostats -i in.mp4 -vf "fps=5,scale=160:90,select='gt(scene,0.03)',showinfo" -f null - 2>&1 | grep -o "pts_time:[0-9.]*"
```

**scene 检测在 0.10 以上全零命中是常态**——产品宣传片几乎都是叠化/渐变转场，没有硬切。必须降到 0.03 并配合 fps=5 才能定位转场簇。

判断哪些段是矢量动画：纯色/渐变底、文字、UI 卡片、几何图形、粒子——这些用代码做。人物、实景、质感光影——这些归图生视频。

## 实测提取参数，不要凭印象估

复刻质量取决于参数精度。用**饱和度聚类**自动定位图形元素，比肉眼估坐标准得多：

```bash
# 解出原始像素（注意：JPEG 单帧输入需显式给 -frames:v 1）
ffmpeg -v error -i frame.jpg -pix_fmt bgr24 -f rawvideo frame.raw -y
```

```python
W, H = 1280, 720
d = open('frame.raw', 'rb').read()
def px(x, y):
    i = (y * W + x) * 3
    return (d[i+2], d[i+1], d[i])
# 按饱和度筛出图形像素，再按距离聚类
pts = [(x, y, *px(x, y)) for y in range(0, H, 2) for x in range(0, W, 2)
       if max(px(x, y)) - min(px(x, y)) > 45]
```

**聚类会多出假簇**：图形边缘的反光/柔光会被判成独立簇。必须按像素数 `n` 过滤——真实元素 n 通常在数百以上,反光只有几十。

配套测量项：背景色取四角、圆环半径取各粒子到圆心距离的均值、角度用 `atan2` 归一到 0–360、颜色取簇内最饱和的像素（不是均值，均值会被边缘稀释）。

## 本机渲染环境（已踩过的坑）

渲染前必须设这两个环境变量，否则报 `H264_ENCODER_UNAVAILABLE`：

```bash
export HYPERFRAMES_FFMPEG_PATH="D:/tools/ffmpeg-x264/ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe"
export HYPERFRAMES_FFPROBE_PATH="D:/tools/ffmpeg-x264/ffmpeg-master-latest-win64-gpl/bin/ffprobe.exe"
```

`C:\ffmpeg\bin\ffmpeg.exe` 无 libx264。BtbN 构建已装在 `D:/tools/ffmpeg-x264/`（含 libx264/libx265）。**不要改 PATH**，避免影响 MSYS2 FFmpeg。

## 字体必须显式声明

lint 会因未声明的字体族报 error。`assets/fonts/` 已备好三个文件，CSS 里这样引用：

```css
@font-face {
  font-family: "MK Inter";
  src: url("../assets/fonts/inter-v20-latin-regular.ttf") format("truetype");
  font-weight: 400;
}
@font-face {
  font-family: "MK YaHei";
  src: url("../assets/fonts/mk-yahei-subset.ttf") format("truetype");
}
```

`mk-yahei-subset.ttf` 是从 `msyh.ttc` 提取并子集化的中文字体（2271 字形，1.4 MB，含常用 3500 汉字 + 标点 + ASCII）。需要更多字符时用 `scripts/font_subset.py` 重新生成——纯标准库实现，不依赖 fontTools（pip 在本机不通）。

高保真复刻时字体已扩充：`urbanist.ttf`（窄几何无衬线，适合大段正文）、`nunito.ttf`（圆体 Black，适合 App 品牌字标）。两者都是 variable font，声明 `font-weight: 100 900`。候选字体可用 `scripts/getfonts2.py` 从 google/fonts 仓库下载到临时目录，再用 `scripts/matchfont.mjs` 按墨迹宽高比筛选。**不要**用 `fonts.googleapis.com/css2` 配合旧 UA 下载——拿到的是无法被浏览器识别的文件。

## 九个现成模块

`assets/` 下每个 HTML 是一个独立合成，`_base.css` 是共享基础层。改文案和配色即可复用。

| 模块 | 动画特征 | 适用场景 |
|---|---|---|
| `ring-burst` | 13 粒子圆环收拢 → 自转 → 失焦 → 散开，配逐词着色文字 | 品牌定版、情绪收尾 |
| `waveform-card` | 深色音频卡 + 波形起伏 + 逐行上屏 + 悬浮麦克风涟漪 | 语音/AI 能力展示 |
| `polaroid-scatter` | 拍立得飞入旋转归位 + 手绘虚线生长 + 贴纸弹出 | 手账/生活方式/UGC |
| `node-graph` | 深空星点 + 核心脉冲 + 连线生长 + 卫星节点 | 技术架构、流程说明 |
| `kinetic-type` | 大标题逐词着色 + 打字机 + 标签云视差 | 主张表达、概念页 |
| `phone-sheet` | 手机滑入 + 底部面板上滑 + 仪表弧描边生长 | App 功能演示 |
| `chat-bubble` | 远景卡片景深推近 + 气泡弹出 + 音频波形 | 对话式产品、提醒 |
| `depth-cards` | 景深呼吸切换 + 视差漂移 + 头像错位入场 | 数据卡片、多层信息 |
| `word-reveal` | 逐词模糊浮现 + 三栏要点上浮 + 图标弹入 | 结尾总结、卖点罗列 |

每个模块顶部都有 `CONFIG` 对象，集中放可调参数（文字、颜色、时长、种子）。

## HyperFrames 硬性约束

1. **时间轴必须注册**：`window.__timelines["composition-id"] = gsap.timeline({ paused: true })`，且 id 与 `data-composition-id` 一致。
2. **禁止非确定性**：不用 `Math.random()`、`Date.now()`、网络请求。随机效果用确定性伪随机（见各模块的 `prng(seed)`）。
3. **计时元素**：需要 `data-start` 和 `data-duration`；加 `class="clip"` 拿到全屏定位。
4. **`.clip` 会覆盖布局**：`.clip` 带 `position:absolute; inset:0`。若某元素同时是 flex 容器，必须外层包一个 `.clip` 容器、内层放 flex，否则布局会被覆盖——这是 `word-reveal` 踩过的坑。
5. **打字机不要用 `tl.set` 改 textContent**：seek 时结果不确定。改成每字符一个 span，用 opacity 控制。
6. **描边生长**：用 `getTotalLength()` + `strokeDasharray`/`strokeDashoffset`，不要用 CSS animation。
7. **层级用 track-index 或 z-index**，不要靠 DOM 顺序。

## 命令

```bash
npx hyperframes lint ./compositions/xxx.html --json   # 检查
npx hyperframes snapshot ./compositions/xxx.html --at 1.0,3.0   # 截图看效果
npx hyperframes render -c ./compositions/xxx.html -o out/xxx.mp4  # 渲染
```

注意 `render` 的位置参数是**目录**，不是文件；渲染子合成要用 `-c`。`snapshot` 则可直接吃文件路径。

## 验证流程

1. `lint --json` 必须 0 error。warning 里 `panel_out_of_canvas`、`escaped_container`（元素有意出画）、`contrast`（逐词由灰变深）、`first_frame_empty` 属设计选择，可忽略。
2. 截图看实际画面——lint 通过不代表好看。
3. 与原片对比时**按帧号严格对齐**（合成 0 s 对应原片第 N 帧），否则会把时序偏移误判成内容错位：

```bash
# 合成 0s = 原片 31.0s @60fps = 帧 1860
ffmpeg -v error -i mine.mp4 -vf "select='eq(n,60)+eq(n,120)',scale=320:-1,tile=6x1" -fps_mode passthrough -frames:v 1 mine.jpg -y
ffmpeg -v error -i orig.mp4 -vf "select='eq(n,1920)+eq(n,1980)',scale=320:-1,tile=6x1" -fps_mode passthrough -frames:v 1 orig.jpg -y
ffmpeg -v error -i orig.jpg -i mine.jpg -filter_complex vstack side.jpg -y
```

## 交付

给用户：成片 MP4 + 上下并排对比图 + 可继续编辑的 HTML 源码。说明哪些段做了、哪些段属实拍/AI 生成未处理、以及保留的已知偏差（字体、柔光等无法精确还原的部分）。
