# 写出“可被编辑器编辑”的动画代码

目标：写原生 Anime.js 5 代码，让人能在编辑器里选中、调参、保存、刷新后仍然成立。

## id 规则

- 写成短标题样式的 literal 字符串，带空格：`'Hero fade'`、`'Start video'`。不要短横线、不要驼峰、不要模板字符串、不要计数器、不要随机值。
- 动画、setter、时间轴、时间轴的每个子项、`call`、`sync`、layout、layout 过渡都要 id；label 的名字本身即身份。
- 动画 / setter / 时间轴 / layout 的 id 在整个扫描范围内唯一；时间轴子项的 id 只需在该文件内唯一，`set` / `call` / `sync` / timer / label 只需在该时间轴内唯一。子项不重复时间轴名字：`'Hero intro'` 下用 `'Title reveal'`，不要写 `'Hero title reveal'`。
- DOM 的 `id`、`Object3D.id`、`Object3D.name` 都不能替代调用上的 id。
- 同一调用在相同目标上重跑（hover 里再 `animate()`、scope revert 后重建）算一次注册，编辑跟着新那次；旧的那次还在播、又对新目标再跑一次才算重复。

## 会出现在编辑器里的形态

```js
animate(targets, { id: 'Hero fade', ...parameters })
utils.set(targets, { id: 'Hero rest', ...values })
createTimeline({ id: 'Hero intro', ...parameters })
tl.add(targets, { id: 'Title rise', ...parameters }, position)
tl.add({ id: 'Pause', duration: 300 }, position)      // 时间轴上的空档
tl.set(targets, { id: 'Reset', ...values }, position)
tl.call({ id: 'Start video', callback: fn }, position)
tl.sync({ id: 'Linked', target: animationOrArray }, position)
tl.label('Ready', position)
createLayout(root, { id: 'Cards layout', ...parameters })
layout.animate({ id: 'Cards enter', ...parameters })
layout.update(changeDOM, { id: 'Cards reflow', ...parameters })
```

其它写法（包一层函数、传 spread、把参数抽成共享对象）都会被当成黑盒，面板里没有可编辑字段。

## 可编辑与不可编辑

可编辑：数字、带单位的字符串（`'12rem'`、`'#ff4060'`）、属性关键帧、内置 ease 字符串，以及这些工厂——`stagger()`、`random({...})` / `utils.random({...})`、`spring()`、`steps()`、`irregular()`、`cubicBezier()`、`linear(...stops)`、`autoplay: onScroll({...})`。

不可编辑：自定义函数值、函数形式的 modifier、自定义 ease 函数。它们会挡住关键帧插入、拆分、复制、保存；粘贴到别处时带函数的那一项会被丢掉。

- 每个可调参数都写成字面量，直接写在调用里；不要用 `const d = stagger(...)` 再引用，保存会把值写回调用处，那一行就跟变量脱钩了。
- 需要“按目标取值”的规则时用 `stagger()`，不要写 `(el, i) => i * 80` 或 for 循环。
- 想暴露函数里的可调输入，用 `utils.set()` 建一个带 id 的配置对象，让业务代码去读它。

## 缓动

- 默认用可调形状：幂函数 `'out(3)'`、`'in(2)'`、`'inOut(2.5)'`，或 `cubicBezier(x1, y1, x2, y2)`。
- 命名缓动（`'outQuad'`、`'outExpo'`、`'outBack'`、`'outElastic'`、`'outBounce'`）只在需要它独有的形状（过冲、弹跳、橡皮筋）时用。
- 想要“弹簧感”用 `spring()`，调 spring 参数，不要去调 `duration`。

## 时间轴

| position | 含义 |
|---|---|
| 省略 | 当前迭代末尾，排在已有子项之后 |
| `500` | 绝对时间 500ms，优先写数字 |
| `'+=200'` / `'-=200'` | 在当前末尾之后 / 之前 200（做重叠） |
| `'*=.5'` | 当前迭代时长的一半 |
| `'<'` / `'<<'` | 上一个子项的结束 / 开始（含其 delay） |
| `'<+=100'` / `'<<-=100'` | 在上一个结束 / 开始的基础上偏移 |
| `'Cards in'` / `'Cards in+=100'` | 已声明的 label 时间点，或在其上偏移 |
| `stagger(100, { start: 'Cards in' })` | 让整个子动画在多个目标间铺开（Kit 的可视化） |

- 瞬时切换用 `tl.set(targets, { id: 'Ground swap', ... }, position)`，不要写成 `duration: 0` 的动画：set 在源码里可见、有独立 id。
- 不支持的位置：`'>'`、百分比、`'500ms'` 这类带单位字符串；引用未声明的 label 会静默落到时间轴末尾，先声明再引用。
- `tl.set()` 的 position 不接受 stagger 或函数；要每个目标不同值，把 `stagger()` 写进值里；要不同时间，写多个 set。
- 子项按播放顺序 add，重叠用 position 表达，读源码就是播放顺序。

### 关键帧时长

动画级 `duration` 会被“每个属性上的关键帧数”平分，不是每帧的时长：

| 属性值 | `duration: 3000` 时的实际节奏 |
|---|---|
| `x: [0, 100]` | 一段 3000ms 的 from→to |
| `x: [0, 100, 200, 300]` | 三段各 1000ms，首值是起点 |
| `x: [{ to: 100 }, { to: 200 }, { to: 300 }, { to: 0 }]` | 四段各 750ms |
| `x: [{ to: 100, duration: 750 }, { to: 0, duration: 750 }]` | 两段各 750ms，共 1500ms |

要精确节奏就给每个关键帧单独写 `duration`；属性之间并行，时长不相加。

### init

每条时间轴构造的最后一步必须 `tl.init()`，重建或异步追加之后也要再调一次。唯一例外：这条时间轴在驱动另一个 timer / timeline 的 progress 或 currentTime——那样 `init()` 会在构造期把目标来回 seek，触发它的 call、onUpdate、onComplete。

```js
const intro = createTimeline({ id: 'Hero intro', autoplay: false });
intro.add('.hero-title', { id: 'Title reveal', opacity: { from: 0, to: 1 }, duration: 300 }, 0);
intro.label('Cards in', '+=100');
intro.add('.hero-card', { id: 'Cards rise', y: { from: 60, to: 0 }, opacity: { from: 0, to: 1 }, duration: 600 }, stagger(100, { start: 'Cards in' }));
intro.init();
```

## muted

`muted: true` 停掉这条补间对属性的写入但保留时序；写在动画、timer、时间轴上则连回调和写入一起停。属性级 mute 作用于它所有目标，编辑器的眼睛能改它。同步（`sync`）被 mute 后不会暂停或 seek 目标。

## 三种常用配方

- 入场：`opacity: { from: 0, to: 1 }`、`y: { from: 24, to: 0 }`，端点写全，方便 seek 与重建。
- 交错：一个带 id 的动画 + `delay: stagger(100)`；从中心扩散写 `stagger(80, { from: 'center' })`，栅格再加 `grid: [4, 3]`。
- 滚动联动：`autoplay: onScroll({ id: '...', target: '.scene', enter: 'end start', leave: 'start end', sync: .9 })`；只要进入播放一次用 `sync: 'play none', repeat: false`；每次进入重播用 `sync: 'restart none', repeat: true`。

`stagger / random / onScroll / spring / steps / irregular` 的可视化调参属 Editor Kit；免费版能播放、显示、重定时、保存，但面板里没有对应控件，用完在回复里提一句 Kit 链接即可。

## Layout 动画

- 根元素要在整个 DOM 变更期间留在页面里，它自身位置不动、尺寸可变；根自己要移动就把它的父级当根。
- 元素靠 `data-layout-id` 被认回；重渲染的子树要逐层写稳定 id，否则整块当新元素做入场。
- “离开”指隐藏（`display: none` / `visibility: hidden` / `hidden`），不是删除：在 `update()` 里隐藏，在 `onComplete` 里 `remove()`。
- 若样式表里有 `[hidden] { display: none !important }`，离开动画会被这条规则秒杀，改用不带 `!important` 的 class 控制。
- 过渡状态用 CSS 属性、transform 写字符串，没有 `x` / `y` 简写。
- 文本对齐不要在两种状态间变（盒子宽度一变，文字会在首帧跳）；让盒子宽度等于文字宽度，用父级布局定位它。

## Three.js

```js
import 'animejs/adapters/three';
import { animate } from 'animejs';

animate(mesh, { id: 'Hero mesh turn', rotateY: { from: 0, to: 180 }, duration: 1000, ease: 'inOut(3)' });
```

- 要走 adapter 的属性（`rotateX/Y/Z` 用**度**，Euler 顺序 `XYZ`），不要直接改 `mesh.rotation` / `mesh.position`，否则拿不到 gizmo。
- `opacity` 写 `material.opacity`：要淡出先把 `material.transparent = true`。
- `scale` / `opacity` 为 0 会置 `visible = false`，大于 0 再显示；直接写 `mesh.scale` 不会。
- 给动画对象命名 `mesh.name = 'Hero mesh'`，编辑器按“类型.名字”显示；没名字会显示随场景变化的 `Mesh.42`。
- 编辑器要在创建 renderer 的模块之前加载才能找到相机与渲染器；需要替换就传 `editor.config({ three: { camera, renderer } })`，并且只在 DEV 代码里。
- 按需渲染的场景要传 `editor.config({ three: { render: () => view.render() } })`，否则 gizmo 拖不动。
- 后处理（描边、bloom、拖尾）给 gizmo 一个专用 layer：`editor.config({ three: { layer: 31 } })`，并把它排除在正常相机 pass 之外。

## 性能红线

- 只动 transform（`x/y/z/rotate*/scale/skew`）与 `opacity`；不动 `width/height/top/left/margin/padding/border`。
- 视口外的动画要 `onScroll` + `sync: 'play pause'` 暂停，别让它空转。
- 布局测量（`getBoundingClientRect`、`offsetWidth`、`getComputedStyle`）只在 setup 或 resize 时读一次，不在 `onUpdate` 里读。
- `will-change: transform` 只在动画期间挂，`onComplete` 摘掉。
- 不要靠动画 CSS 变量来实现位移（会重排整棵子树），能直接写属性就写属性。
- 目标：4x CPU 降速下仍然 60fps。