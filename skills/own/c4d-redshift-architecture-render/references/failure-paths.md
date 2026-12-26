# 已验证的失败路径（避免重复踩）

## 1. Redshift Z 深度 AOV：配置成功但不输出

- `RSAOV` 的 `GetParameter / SetParameter` **必须用整数 ID**；用 `DescID` 会报
  `SystemError("<method ... of 'c4d.redshift.RSAOV' objects> returned a result with an exception set")`
- 用整数 ID 可正确写入并读回：`type=Depth`、`name=ZDepth`、`enabled=1`、depth mode=Z normalized、
  `multipass=1`、文件输出路径与格式；`RendererSetAOVs` 返回 `True`，`RendererGetAOVs` 返回 1 个
- **但渲染器不输出这个 AOV**：`start_render` 只写 1 个文件；渲染队列也只写出 1 张 PNG；
  导出的 EXR 头部通道只有 `B/G/R`
- 相关常量：`REDSHIFT_AOV_FILE_ENABLED=5001`、`REDSHIFT_AOV_MULTIPASS_ENABLED=5000`、
  `REDSHIFT_AOV_ENABLED=1000`、`REDSHIFT_AOV_TYPE_DEPTH`
- 结论：该 AOV 模块未公开文档，AOV 列表疑似没有真正序列化进渲染设置，**本机不可用**

## 2. Standard 引擎 + 多通道深度：位图里没有深度图层

- 引擎切 Standard、打开 `RDATA_MULTIPASS_SAVEDEPTH`，用 `RenderDocument` 渲进
  `MultipassBitmap(270,480,32)`：渲染成功，但 `GetLayerCount()` 恒为 **1**，三种 flags 结果一致

## 3. 着色器路线：没有「到相机距离」输出

- `Xfalloff`：只有 `Direction / Space / Use Bump / Gradient`
- `Xmgcamera`（MoGraph Camera）：只有 `Camera` 链接与 `H/V Scale`
- `Xgradient`：只有类型 / 空间 / 起止
- 结论：C4D 着色器里没有可直接输出逐像素相机距离的节点 → 只能用物体级深度代理

## 4. 材质顺序坑：深度通道会覆盖 beauty 材质

- 深度通道每帧把所有多边形对象的材质标签改写成 `DONG_DE*`
- 深度之后再渲 beauty（`aon_render.py beauty` 不会重新挂材质）→ beauty 帧渲成深度材质
- 正确顺序：**深度 → `aon_beauty_setup.py color 0` → beauty**

## 5. 重建动画：`CCurve` 没有 `DeleteKey`

- `c4d.CCurve` 只有 `DelKey(index)` 和 `FlushKeys()`
- 第一次应用 v6 不报错（瓦垄上没有轨道，清理分支从未执行）；第二次重跑时瓦垄已有旧关键帧，
  立刻抛 `AttributeError: 'c4d.CCurve' object has no attribute 'DeleteKey'`
- 教训：任何"覆盖写轨"的脚本都要在**已有轨道**的文档上验证一次

## 6. RS Light 对象一启用就整幅黑图

- Redshift 场景里必须用 C4D 标准灯光；RS Light 对象（`1036751`）启用即黑图
- RS 场景只要有灯光，默认灯即失效，必须自己补环境 / 补光

## 7. 屋顶机位做不出爆炸图

- 径向扩张 / 轴向拉开 / 相机后退 / 横向偏移全部失败
- 唯一可行方向：逐层剥离（构件朝相机下沉直至出画）
- 纯轴向下沉会穿镜头 → 外三层必须叠加扇区径向外扩；斗八不能外扩

## 8. 交付的「透明底」视频可能没有 alpha

- 实测 `roof_zaojing_alpha.mov` / `roof_background_alpha.mov` 的 alpha 平面全是 255
  （`-vf extractplanes=a` 取平面验证），等于没有透明底
- 后果：两层无法真正合成，<PROJECT>层完全盖住背景层
- 做法：**交付前先实测 alpha**，不要相信文件名里的 `alpha`

## 9. ffmpeg 本机限制

- 没有 libx264（`-crf` 报 `Unrecognized option`），没有 `drawtext`，没有 `-vsync`
- H.264 用 `h264_mf`；预览视频里不能烧录字幕
- 需要 ProRes 4444 或指定码率时先确认编码路径

## 10. 渲染设置被锁在第 0 帧

- `RenderDocument` 按渲染设置的帧求值；若帧范围被收成只有第 0 帧，拆解动画每帧都停在组装状态
- 表现：预览"没有结构动画"，但文档里动画是好的
- 验证方法：同一机位渲 time=120 与 time=0，像素差应明显（本例 10.9%）
