# 编辑器内部结构与踩坑

## 访问路径

- 外层页面嵌一个 iframe；编辑器窗口对象为 `iframe.contentWindow`，文档为 `iframe.contentDocument`。
- 画布句柄：`contentWindow.haCanvas`。
- 作品数据：`contentWindow.aniData`。
- 动画接口：`contentWindow.PresetAnimation`。
- 对象选择：`haCanvas.objSelect`（`clearSelection`、`setObjects`、`getObjectAt`、`getActiveObjectLength`）。
- 按 ID 取完整对象：`contentWindow.getAniObjectById(raw.guid)`。

## 页面数据位置

- 当前页对象：`aniData.layers[0].units[0].objects`。
- 其余页对象：`aniData.pages[n].layers[0].units[0].objects`。
- 页面 GUID：当前页 `aniData.guid`；其余页 `aniData.pages[n].guid`。
- 切换页面：`haCanvas.setActivePage(guid)`。
- 页面实例数：`contentDocument.querySelectorAll(".singlePage.pageInstance").length`。

## 对象类型

- 图片：`type: 2005`。
- 文本：`type: 2010`。

## 矩形设置

```js
function setRect(o, x, y, w, h) {
  const p = o.param;
  p.left = x; p.top = y; p.width = w; p.height = h;
  p.startX = x; p.startY = y;
  p.endX = x + w; p.endY = y + h;
  p.right = x + w; p.bottom = y + h;
}
```

只改 `left/top/width/height` 而不改 `startX/endX/right/bottom`，会导致选中框、动画起点或保存后的数据不一致。

## 文本对象

- 用 `haCanvas.createNewObjectHelper({ type: "text", text, left, top, width, height })` 创建。
- 原生 `addText` 会对中文做 `escape()` 编码，渲染异常，避免使用。
- 常用参数：`textContent`、`fontSize`、`fontFamily`、`fontWeight`、`textAlign`、`textVAlign`、`textDecoration`。
- 颜色格式：

```js
p.fillInfo = {
  fillStyle: 0,
  fillImage: "",
  fillStartPos: { x: p.width / 2, y: 0 },
  fillEndPos: { x: p.width / 2, y: p.height },
  fillColors: [
    { r, g, b, a: 1, p: 0 },
    { r, g, b, a: 1, p: 0.8 },
    { r, g, b, a: 1, p: 1 }
  ]
};
```

- 单段 `fillColors` 在某些版本不渲染；三段同色最稳。
- 文本 helper 坐标补偿：传入 `left=x, top=y` 时，渲染位置约为 `left+width, top+height`；先按补偿写，再用截图微调。

## 图片对象

- 创建：`haCanvas.createNewObjectHelper({ type: "image", imageSrc, left, top, width, height })`。
- 资源路径形状：`/c/user/data/<作品目录>/<文件名>`。
- 半透明蒙版：`param.alpha`，例如 0.22～0.3。
- 裁切后替换时必须同步更新：`imageSrc`、`rawWidth`、`rawHeight`；矩形保持目标画幅。
- base64 / `ImageCache` 注入不渲染，不要走这条路。

## 动画

- 持久化字段：`obj.param.preset`。
- 数组元素形状：`{ delay: "0.35", type: "move_in", duration: "0.9", from: "left" }`。
- 常用类型：`fade_in`、`move_in`.
- 原生调用链：`PresetAnimation.render(null, o.param)` → `PresetAnimation.addAnim(type)`。
- 直接写数组也可持久化，但要写字符串形式的 `delay` / `duration`。
- 不要写 `obj.preset`（那是运行时或旧结构）；不要设置 `unit.animated = true`；不要调用 `updateTimeline()`。

## 行为导航

- `param.action = "behavior"`。
- `param.behavior` 是 JSON 字符串，数组元素关键字段：`type`（`prevPage` / `nextPage`）、`id`、`name`、`event: "click"`、`needInput: 0`、`param: ""`、`mode: 2`。
- 只写可见文字不写 behavior 不会跳转。
- 首页只放“下一页”；第 2 页起同时放“上一页”“下一页”。

## 素材库关键选择器

| 用途 | 选择器 |
|---|---|
| 打开素材库 | `[title="素材库 (S)"]` |
| 图片上传按钮 | `.mugeda-resource-upload-btn._image` |
| 文件输入框 | `.upload_window input[type=file][multiple]` |
| 确认上传 | `.upload_window .upload_save` |
| 素材项 | `.mugeda-resource-be-item` |
| 素材缩略图背景 | `.mugeda-resource-image-view-background` |
| 关闭弹窗 | 可见的 `a.win_close` |

## 保存关键选择器

| 用途 | 选择器 |
|---|---|
| 软盘保存按钮 | `li[id="1003"]` |
| 保存确认 | `#winSave` |
| 作品名输入 | `#save_name` |
| 保存中提示 | `body.innerText` 包含“正在保存...” |

## 翻页关键选择器

| 用途 | 选择器 |
|---|---|
| 面板 tab | `a[data-tab-ref="propFlip"]` |
| 翻页效果 | `#p_page_transition` |
| 方向 | `#p_page_direction` |
| 循环 | `#p_page_loop` |
| 时长 | `#p_page_duration` |
| 适配 | `#new_adaptive` |

## 安全边界

- 编辑器画布上有红色安全边框；所有文字与图片内容必须留在框内。
- 顶部城市名 / 页码、底部导航按钮最容易溢出；排版后用截图复核。
- 屏幕截图坐标与外层鼠标坐标可能不一致，点击预览按钮前先用元素矩形换算。
