# 操作配方

## 新建与页面

1. 直接打开 lite 入口会进简约版；从“我的作品 → 新建作品 → H5 专业版”进入，确认地址里带 `ui=pro`。
2. 选竖屏尺寸，常用 320×626。填写作品名后创建。
3. 增加页面用页面列表的“+”按钮；每加一页都核对 `.singlePage.pageInstance` 数量。
4. 切页与全局设置通过 `haCanvas.setActivePage(guid)`；页面数据可能在 `aniData.layers[0].units[0].objects`（当前页）或 `aniData.pages[n].layers[0].units[0].objects`（其余页）。

## 图片素材

1. 打开素材库：点 `[title="素材库 (S)"]`。
2. 点图片上传按钮：`.mugeda-resource-upload-btn._image`。
3. 用文件选择器写入本地图片：`.upload_window input[type=file][multiple]`。
4. 点 `.upload_window .upload_save` 确认上传。
5. 从 `.mugeda-resource-be-item` 的背景图样式取 URL，提取 `/c/user/data/<作品目录>/<文件名>` 作为 `imageSrc`。
6. 关闭素材库用可见的 `a.win_close`。
7. 创建图片对象：`haCanvas.createNewObjectHelper({ type: "image", imageSrc, left, top, width, height })`。
8. 半透明蒙版：设置 `param.alpha`，例如 0.22～0.3。

## 等比裁切

1. 确定目标画幅：主图常用 320×626（比例约 0.511），双图拼合的下半幅常用 320×326（比例约 0.98）。
2. 不要改对象 `.width/.height` 去适配原图；按目标比例裁原图。
3. 在浏览器内用 canvas 裁切：计算 `cropW = img.naturalHeight * targetRatio`，居中取 `sx = (img.naturalWidth - cropW) / 2`，用 `drawImage(img, sx, 0, cropW, img.naturalHeight, 0, 0, cropW, img.naturalHeight)`。
4. 导出 JPEG（quality 0.94），保存到工作区，再按“图片素材”流程上传。
5. 替换对象时同时写：`param.imageSrc = 新路径`、`param.rawWidth = 裁切宽`、`param.rawHeight = 裁切高`，矩形保持目标画幅不变。
6. 可用 `scripts/crop_image.py` 在本地离线裁切，参数为目标宽高比与裁剪起点；用带 Pillow 的解释器运行（例如 `py -3`）。

## 文本对象

1. 创建：`haCanvas.createNewObjectHelper({ type: "text", text, left, top, width, height })`。
2. 写 `param.textContent`、`fontSize`、`fontFamily`、`fontWeight`、`textAlign`、`textVAlign`。
3. 颜色写 `fillInfo`：三段同色，`fillColors: [{r,g,b,a,p:0},{r,g,b,a,p:0.8},{r,g,b,a,p:1}]`。
4. 矩形设置函数必须同时写 `left/top/width/height`、`startX/startY/endX/endY`、`right/bottom`。
5. 文本 helper 的坐标有补偿：若传入 `left=x, top=y`，渲染位置约为 `left+width, top+height`；排版后以截图为准微调。
6. 多行标题用 `\n` 分隔，设置足够高度，避免溢出安全边界。

## 动画

1. 持久化数据在 `obj.param.preset`，不是 `obj.preset`。
2. 原生写法：选中对象后 `PresetAnimation.render(null, o.param)`，再 `PresetAnimation.addAnim("fade_in")`。
3. 也可直接写数组：`o.param.preset = [{ delay: "0.35", type: "move_in", duration: "0.9", from: "left" }]`。
4. 推荐节奏：背景 `fade_in` 1.2s（delay 0）；主标题 `move_in` 0.9s（delay 0.35）；其他文字 `fade_in` 0.9s（delay 0.15～0.8 错峰）；导航 `fade_in` 0.7s（delay 0.85）。
5. 禁止 `unit.animated = true` 与 `updateTimeline()`；它们会破坏作品结构。
6. 刷新后核对每个对象的 `param.preset` 长度与内容。

## 翻页导航

1. 打开翻页面板：`a[data-tab-ref="propFlip"]`。
2. 用原生控件设置：`#p_page_transition`（平移）、`#p_page_direction`（上下翻页）、`#p_page_loop`（否）、`#p_page_duration`（700）、`#new_adaptive`（宽度适配垂直滚动）。优先用 `selectOption` / `fill`，不要只派发 change 事件。
3. 创建导航文本按钮，例如“↑ 上一页”和“下一页 ↓”，放在页面底部安全区内。
4. 写行为数据：

```js
o.param.action = "behavior";
o.param.behavior = JSON.stringify([{
  type: "prevPage", // 或 "nextPage"
  id: 唯一ID,
  name: "上一页",
  event: "click",
  needInput: 0,
  param: "",
  mode: 2
}]);
```

5. 首页只放“下一页”；第 2 页起同时放“上一页”与“下一页”。
6. 预览中实测点按钮能切页；只写视觉文字而没有 behavior 数据不会跳转。

## 保存与验证

1. 点软盘保存：`li[id="1003"]`。
2. 在弹窗中点 `#winSave` 确认。
3. 等待 `body.innerText` 不再包含“正在保存...”，再等待约 1 秒。
4. 刷新页面，等编辑器加载完成（有 `haCanvas`、`aniData`、页面实例且无“正在加载”）。
5. 核对：页数、每页对象数、图片 `imageSrc/rawWidth/rawHeight/rect`、导航 `behavior`、所有 `param.preset`。
6. 截图留档，确认文字可读、无溢出。

## 预览

1. 点 `[title="预览"]`，在预览弹窗的 iframe 内操作。
2. 用元素 `getBoundingClientRect()` 换算到外层鼠标坐标后点击。
3. 切页后抽样检查文字与图片的 `opacity` / `transform` 是否变化，确认动画在切页时播放。
4. 关闭预览弹窗后再继续编辑。
