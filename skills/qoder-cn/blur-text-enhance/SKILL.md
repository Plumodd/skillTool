---
name: blur-text-enhance
description: 对模糊截图、扫描件或老图中的文字做去模糊增强与识别预处理，产出高倍放大、高对比的字符裁块 PNG。当用户要求增强或清晰化图片文字、给截图或扫描件去模糊、恢复看不清的文字、为老图或扫描文档文字做 OCR 前预处理时使用。触发词：文字增强、去模糊、截图清晰化、老图恢复、text enhance、deblur。不负责：图片生成或改图（交 creative-image）；整页长文档 OCR 抽取（交 office-docs）。技术路线：estimate_sigma 噪声估计加 NLM 去噪、高斯 PSF Richardson-Lucy 反卷积、Wiener 频域逆滤波、高反差保留与锐化放大、按墨迹空白列分段裁块。
---

# 模糊截图文字增强（blur-text-enhance）

## 概述

把发虚的文字截图/扫描件当作"高斯模糊 + 噪声"的逆问题：先估噪声并 NLM 去噪，再用高斯 PSF 做 Richardson-Lucy 反卷积恢复墨迹对比度，配合 Wiener 频域逆滤波做快速对照，最后高反差保留 + LANCZOS 放大，按墨迹空白列自动分段裁块输出 PNG。最适合几百像素宽的小尺寸模糊文本图；大图先自行等比缩小（长边 ≤1000px）再跑。

## 依赖

- Python（Windows 用 `py` 启动器）+ numpy / scipy / scikit-image / Pillow
- 缺失时：`py -m pip install numpy scipy scikit-image pillow`

## 统一约定

- 脚本均在 `scripts/` 下、可独立运行：`py scripts/<脚本>.py INPUT [--out deblur_out]`
- `INPUT` = 图片路径或已缓存的 gray.npy；传图片时自动转灰度 float64 [0,1] 并写 `<out>/gray.npy` 供后续脚本复用
- 文本行带（bands）默认按行墨迹投影自动检测（`(1-a).sum(axis=1)` 超过峰值 15% 的连续行合并成段），行带粘连或漏检时用 `--bands "r0:r1,r0:r1"` 手工覆盖
- 渲染统一做 percentile 0.5/99.5 拉伸再转 uint8，输出 PNG 落在 `--out` 目录

## 流程（5 步）

### 1. 载入与全图基线 — `deblur.py`

`py scripts/deblur.py 输入图 --out 输出目录 --scale 6`

产出 gray.npy 缓存与基线渲染：LANCZOS 放大、RL(σ=1.0/1.6/2.2)、Wiener(1.6,0.02)/(2.2,0.005)、高反差保留 `a + 3.5·(a - gauss(a,1.2))`。先看基线判断模糊量级。

### 2. PSF σ 标定 — `psf.py` + `spectrum.py`

- `py scripts/psf.py INPUT --out 输出目录`：对 σ∈{1.0…3.5} 各跑 RL(400 迭代)，按 bimodality（Otsu 类间方差比，越大越好）、TV、reblur 残差选最优
- `py scripts/spectrum.py INPUT --out 输出目录`：径向功率谱找拐点（功率 <1% 峰值的半径 k），σ ≈ H/(2πk) 交叉验证；同时输出不加反卷积的 boost/raw 参照裁块
- 经验值：截图/缩放型模糊 σ≈1.7 最优；扫描件、拍照件可到 2.0-2.5

### 3. NLM 去噪 + Richardson-Lucy 主增强（旗舰）— `final.py`

`py scripts/final.py 输入图 --out 输出目录 [--sweep-iters 1200] [--iters 800] [--sigma 1.7]`

1. `estimate_sigma` 估噪声 → `denoise_nl_means(patch_size=5, patch_distance=6, h=0.01, sigma=估计值)`
2. σ 扫描 1.0-4.0 步长 0.5，打印 dark-pixels% / inkmean 对比度恢复指标
3. 用最优 σ（默认 1.7）跑 RL → 拉伸 → 10x 放大 → 每行带按 `--chars 4 --pitch 20` 裁块输出 `GRL_行_块.png`
4. 末段打印每行带的空白列 gap（≥5px）＝布局/分段信息

大图或超时先降 `--sweep-iters`（300 的粗扫足以排序 σ）；RL 迭代过多会放大噪声，400-1200 间权衡。

### 4. Wiener 频域逆滤波（对照手段）— `deblur.py` 内置

`W = conj(P)/(|P|²+snr)`，PSF 先 ifftshift 居中对齐相位（避免半核环形位移）。snr 0.005-0.02：越小越激进、振铃越重。比 RL 快一个量级，适合快速扫参数后与 RL 结果对照。

### 5. 墨迹空白列分段与字符节奏 — `segment.py`

`py scripts/segment.py INPUT --out 输出目录 [--bands ...]`

RL(σ=2.0, 400) 后对每个行带输出列墨迹 runs（≥6px 视为字符）及平均宽度，并对第一行带做列自相关——峰位 lag 即字符 pitch，用于校准 final.py 的 `--pitch`。

## 脚本清单

| 脚本 | 作用 |
|---|---|
| scripts/deblur.py | 载入+灰度缓存；RL/Wiener/高反差全图基线 |
| scripts/psf.py | σ 扫描客观指标（bimodality/TV/残差） |
| scripts/spectrum.py | 功率谱拐点估 σ；无反卷积参照渲染 |
| scripts/segment.py | 字符 runs + 自相关 pitch |
| scripts/final.py | 端到端：NLM→RL 扫描→裁块→空白列 gap |

## 关键参数

| 参数 | 默认/范围 | 说明 |
|---|---|---|
| PSF σ | 1.0-4.0 扫描，≈1.7 | 核半径 3σ、归一化；截图 1.7、扫描件 2.0-2.5 |
| RL 迭代 | 400-1200 | 过多放大噪声 |
| NLM h | 0.01 | 配合 estimate_sigma，勿盲目加大 |
| Wiener snr | 0.005-0.02 | 越小越激进 |
| 高反差保留 | σ1.0-1.2，k2.0-3.5 | k 过大出现白边 |
| 放大 | LANCZOS 6-12x + UnsharpMask(6-8, 220-250, 1) | 放大与锐化放最后 |

## 注意事项

- 轻度高反差保留（不反卷积）往往是"最诚实"的参照视图；反卷积可能"看起来更锐"但笔画是幻影——结论以 bimodality/对比度指标 + 肉眼双确认
- 先去噪再反卷积（final.py 已内置）；对带噪原图直接跑 RL 会把噪点增强成墨点
- σ 扫描与 RL 对大图很慢：控制输入尺寸、降迭代数，避免超时
- 输出目录会生成大量小 PNG 与 gray.npy / rl20.npy 中间缓存，属预期；最终交付只挑最清晰的裁块
