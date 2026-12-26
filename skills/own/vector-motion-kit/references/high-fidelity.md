# 高保真逐镜头复刻方法论

适用于用户明确要求「百分之一百复刻 / 重新细致模仿」的场景。核心是把复刻从「凭感觉归类做通用模块」升级为「测量—建模—渲染—逐帧对比—修正」的闭环。

## 一、工具链

脚本都在 `scripts/`，工作目录为视频所在目录。

| 脚本 | 作用 | 典型命令 |
|---|---|---|
| `measure.py` | 颜色采样、连通域包围盒、行/列扫描、帧差切点 | `python measure.py cut video.mp4 8 10` |
| `probe.py` | 按颜色类别测指定矩形内墨迹包围盒 / 扫描线 | `python probe.py bbox video.mp4 13.2 ink 380,240,900,460` |
| `track.py` | 一段时间里逐帧追踪包围盒，反推缓动曲线 | `python track.py video.mp4 11.45 12.45 0.05 ink 200,240,1080,420` |
| `compare.py` | 原片与成片同时间点上下并排输出对比图 | `python compare.py orig.mp4 mine.mp4 out.jpg 1,3,5 2 640` |
| `shoot.mjs` | 不渲染视频，直接把 GSAP 时间轴 seek 到指定时间截图（约 2 秒/批） | `node shoot.mjs comp.html shots 6.5,13.2,19.0` |
| `fit.mjs` | canvas 测字，按目标墨迹宽度反推字号 | `node fit.mjs '[{"id":"n","text":"Next","font":"700 100px \"Playfair\"","targetW":294}]'` |
| `matchfont.mjs` | 在候选字体目录里找与目标宽高比最接近的字体 | `node matchfont.mjs cand "So you know what to do" 677 68` |
| `specimen.mjs` | 多候选字体同段文字样张，肉眼比对字形 | `node specimen.mjs cand "text" "A.ttf,B.ttf" 68 out.png 400 -0.025` |
| `getfonts2.py` | 从 google/fonts GitHub 仓库下载 TTF（CSS API 返回的文件不可用） | `python getfonts2.py cand outfit nunito figtree` |
| `base.py` | HyperFrames 合成骨架，批量生成多镜头合成 | `from base import build; build(path, css, clips, js, duration)` |

`shoot.mjs` 是提速关键：完整渲染一次约 20 秒，定点截图每批约 2 秒。修一个参数后应先用 `shoot.mjs` 验证，再跑完整渲染。

## 二、测量类别（probe.py / track.py 的 mode）

- `dark`：R/G/B 均 < 90，用于近黑正文（注意会包含纯黑物体，如手表表壳）
- `ink`：max(R,G,B) < 160，包含抗锯齿边缘，比 `dark` 稍大
- `white`：R/G/B 均 > 240
- `purple`：紫色筛选；**渐变背景会污染结果**，必须先限定矩形
- `sat`：max−min > 60，用于从浅紫背景里筛出高饱和 3D 图形

测量时务必给出矩形，并把矩形边界开大一些——包围盒贴到矩形边界说明被截断。

## 三、字体校准

1. 先用 `probe.py` 量出原片文字的**墨迹**包围盒（宽 W、高 H），不是 CSS 盒子。
2. 用 `matchfont.mjs` 在候选字体里按 `W/H` 比排序。目标比例如 S6 的「So you know what to do」是 677/68 = 9.96。
3. 没有字体能精确命中时：选最接近的，用 `letter-spacing` 补偿宽度差。每字符补偿量 = (W目标 − W渲染) / (字符数−1)。
4. **不要动画 letterSpacing**——会触发逐帧 reflow 且吸附整数像素，lint 会报 `gsap_non_transform_motion`。需要"字距展开"效果时改成逐字符 span + x 位移，或静态设定字距。
5. 本机字体（已下载到 `replica/assets/fonts/`）：Poppins 400/700、Playfair 400/700、Inter、雅黑子集、Urbanist variable、Nunito variable。没有真正的斜体，用 `transform: skewX(-11deg)` 模拟。

## 四、相机 / 缩放曲线

不要用一个 ease 硬套。用 `track.py` 拿到逐帧包围盒后，把关键时间点的比例列成表，再用分段线性插值精确拟合：

```js
const piecewise = (pts) => (p) => {
  if (p <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) {
    if (p <= pts[i][0]) {
      const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
      return y0 + (y1 - y0) * (p - x0) / (x1 - x0);
    }
  }
  return pts[pts.length - 1][1];
};
```

固定焦点的缩放要同时设置 `transform-origin` 和常量平移：
```js
// 实测焦点 (668,463)，画布中心 (640,360)
tl.fromTo("#cam", { scale: S0, x: 640 - 668, y: 360 - 463 },
                  { scale: 1, x: 0, y: 0, duration: T, ease: camEase }, 0);
```

## 五、HyperFrames 约束（踩过的坑）

1. 合成总时长取 **GSAP 时间轴长度**，不是 clip 的 `data-duration` 之和。末尾加占位 tween 撑到目标时长。
2. 背景常驻层不要用 `class="clip"` 和 `data-*`，否则被识别为 `reference_background` 而从时长计算中剔除。
3. 根元素 `data-composition-id` 必须等于时间轴 key（`"main"`）。
4. lint 硬错误必须清零；`composition_file_too_large` / `timeline_track_too_dense` 只是建议，可保留。
5. 同一个属性多个 tween 不能重叠，特别是相对值 `"-=140"`——改成绝对值并把起点错开到前一个 tween 结束之后。
6. `tl.to()` 的目标时间不能越过所在 clip 的 `data-start + data-duration`。

## 六、五个视频的分镜地图（实测）

| 视频 | 时长 | 镜头边界（秒） | 矢量动效重点 |
|---|---|---|---|
| v5 软件宣传片 | 19.2 | 0 / 2.3 / 5.75 / 7.25 / 9.4 / 11.43 / 12.44 / 13.3 / 16.85 | 标题拉远、手机 3D、编号球、笔记本日历、逐词着色、3D 箭头、手表、Logo |
| xhs Aiko | 37.0 | 0 / 2.4 / 4.4 / 11.6 / 19 / 20.7 / 27 / 33.5 | kinetic 文字、logo 弹出、手机卡片、粒子环成 Logo |
| v2 随记（中文） | 60.0 | 3.75 / 4.75 / 5.75 / 10 / 14 / 21.88 / 31.88 / 39.88 / 45.88 / 50 | 蓝色卡片网格爆发、便签散落、音频波形、节点图、思维导图 |
| v3 Converse Bank | 20.46 | 3.5 / 4.25 / 14 / 16.75 | 聊天气泡、卡片、手机 mockup、特性词、Logo |
| v4 DOT（中文） | 69.0 | 3 / 6 / 11 / 15 / 24 / 30 / 35 / 46 / 57 | 彩色圆弧、聊天气泡、柱状图、HRV 环形、吉祥物、手机 UI |

实拍 / AI 生成段（人物、实景房间、花田、质感光影）按用户要求跳过，只用代码复刻矢量层。

## 七、交付物结构

```
replica/
  compositions/
    v5.html      # 19.2s 逐镜头高保真
    xhs.html     # 37.0s
    v2.html      # 60.0s
    v3.html      # 20.4s
    v4.html      # 69.0s
    base.py      # 骨架生成器
  out/*.mp4      # 渲染成片
  assets/fonts/  # 全部本地字体
  gen_xhs.py / gen_rest.py / patch_hd*.py   # 生成与修参脚本
```


## 八、节奏 / 缓动校准（用户反馈「节奏不对」时必走）

预设 ease（`power2.out`、`back.out`）只能保证「有动效」，不能保证「节奏像」。
按下列三层从原片反推，逐层量化，不要凭观感调参。

### 8.1 运动包络（第一层）

`envelope.py` 把镜头内每帧降采样成 160×90 灰度，算相邻帧平均绝对差 →
平滑 → 累计 → 归一化，得到真实「时间-进度」曲线。

```bash
python envelope.py curve <原片> <start> <end> 24 --json eases/x.json
python envelope.py diff  <原片> <成片> <start> <end>   # MAE <0.06 为好
python extract_eases.py                                 # 批量提取五条视频所有镜头
python apply_eases.py v5 xhs v2 v3 v4                   # 注入合成
```

注入脚本按 tween 在镜头内的相对位置截取包络子段并重新归一化，
只替换字符串型 ease；已手工拟合的函数型 ease（如相机曲线）保留。

### 8.2 事件铺开 + 环境运动（第二层）

很多合成的动画全挤在镜头开头 0.5 秒，之后数秒完全静止——这是「节奏烂」的常见根因，
换 ease 也救不了。`apply_eases.py` 的 `DATA.spread=true` 会：

1. 把入场 tween 的 `startTime` 线性映射到镜头的 10%–80% 区间（淡出 tween 不动）；
2. 给每个 `.clip` 动态包一层 wrapper，施加贯穿镜头 88% 时长的缓慢位移/缩放，
   避免入场后画面死住。wrapper 是父级变换，不干扰子元素已有的 tween。

### 8.3 逐镜头择优（第三层，必做）

铺开和环境运动对部分镜头是恶化。渲染前后各测一次，逐镜头取较优版本：

```bash
python select_best.py      # 写回 eases/<name>.json 的 skip_env 列表
python gen_xhs.py && python gen_rest.py
python add_player.py && python apply_eases.py xhs v2 v3 v4
```

实测经验：v3 S2 0.408→0.065、v2 S6 0.329→0.190、v4 S10 0.343→0.144，
但 v3 S5 0.096→0.437、xhs S8 0.043→0.940，所以必须择优而不是全量套用。

### 8.4 指标局限

- 原片静止定版（能量≈0）时 MAE 会失真地接近 1，此时应直接冻结动画，不要追指标。
  v5 S9 即如此：删除全部 tween，只保留 `tl.set("#s9",{opacity:1},16.85)`。
- 跳过实拍/AI 段后，复刻能量天然低于原片，MAE 高不一定是节奏问题。
  结合 `batch_diff.py` 输出的 energy 比值判断：x0.0–0.2 是内容缺失，不是缓动错。

### 8.5 合成页播放器（解决「播放不了」）

HyperFrames 合成页的 GSAP 时间轴是 `paused`，打开就是静止画面。
`add_player.py` 注入播放/暂停/逐帧/拖动条 + 空格与方向键，并把 CDN GSAP 换成本地
`vendor/gsap.min.js`（离线可用）。

三个必须遵守的坑：

1. 用 `tl.eventCallback("onUpdate", sync)` 更新 UI，**不要**用 `requestAnimationFrame`
   ——lint 会报 `requestanimationframe_in_composition` error；
2. 播放器在 headless 渲染时必须隐藏：`if (navigator.webdriver) bar.style.display="none"`
   ——渲染器截的是整个 viewport，否则控制条会被拍进成片；
3. 不要检测 UA 里的 `HeadlessChrome`，预览面板也可能是 headless，会误隐藏。

`assets/player.html` 是五条成片的原生 `<video>` 播放清单，用于交付时直接播放。
