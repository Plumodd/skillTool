# 设计稿转代码：布局映射与组件生成

> 读这份之前：技术栈已确认，组件树已经用户确认（见 `design-tokens.md` 与 SKILL.md 流程）。

## 1. Auto Layout → CSS Flexbox 映射

### 1.1 容器属性

| Figma Auto Layout 属性 | CSS Flexbox 等价 |
|---|---|
| Direction: Horizontal | `flex-direction: row` |
| Direction: Vertical | `flex-direction: column` |
| Align items: Start/Center/End（交叉轴） | `align-items: flex-start / center / flex-end` |
| Justify content: Start/Center/End/Space Between（主轴） | `justify-content: flex-start / center / flex-end / space-between` |
| Item Spacing: N | `gap: Npx` |
| Wrap: Enabled | `flex-wrap: wrap` |
| Wrap 布局中的水平/垂直间距 | `gap: [row-gap] [column-gap]` |

### 1.2 子元素尺寸行为

| Figma 子元素尺寸模式 | CSS 等价 |
|---|---|
| Fixed（固定尺寸） | `width: Npx; height: Npx` |
| Hug contents（包裹内容） | `width: fit-content`（或自然宽度，通常无需额外 CSS） |
| Fill container（填充容器） | `flex: 1` / `flex-grow: 1`（注意：不是 `width: 100%`，意为占据剩余空间） |

### 1.3 布局引擎选择

| `layoutMode` 值 | CSS 布局策略 |
|---|---|
| `HORIZONTAL` | `display: flex; flex-direction: row` |
| `VERTICAL` | `display: flex; flex-direction: column` |
| `NONE` | 绝对定位 `position: absolute`（需进一步分析 Constraints） |

### 1.4 Constraints（非 Auto Layout 节点）

| Figma Constraint | CSS 等价 |
|---|---|
| Left/Right/Top/Bottom | `position: absolute; left/right/top/bottom: Npx` |
| Left and Right（两侧固定） | `position: absolute; left: Npx; right: Npx`（水平拉伸） |
| Center | `position: absolute; left: 50%; transform: translateX(-50%)` |
| Scale | 按比例缩放（需计算百分比） |

## 2. Padding 映射

Figma 四个方向独立存储，映射为 CSS padding 简写：

| Figma 属性 | CSS 输出 |
|---|---|
| 左右 16、上下 8 | `padding: 8px 16px` |
| 四个方向相同值 N | `padding: Npx` |
| 上下相同、左右相同 | `padding: Vpx Hpx` |
| 四个方向不同 | `padding: Tpx Rpx Bpx Lpx` |

## 3. 样式属性映射

### 3.1 填充（Fills）

| Figma Fill 类型 | CSS 输出 |
|---|---|
| Solid（纯色） | `background-color: rgba(R, G, B, A)` |
| Gradient Linear | `background: linear-gradient(angle, color1 pos1, color2 pos2)` |
| Gradient Radial | `background: radial-gradient(...)` |
| Image | `background-image: url(...)` |

### 3.2 描边（Strokes）

| Figma Stroke | CSS 输出 |
|---|---|
| Inside | `border: Npx solid color; box-sizing: border-box`（Inside 描边不占外部空间） |
| Center | `border: Npx solid color`（标准行为） |
| Outside | `outline: Npx solid color`，或 `border + 负 margin` 补偿 |

### 3.3 圆角（Corner Radius）

| Figma 属性 | CSS 输出 |
|---|---|
| cornerRadius（统一值） | `border-radius: Npx` |
| 四角独立值 | `border-radius: TLpx TRpx BRpx BLpx` |
| rectangleCornerRadii 数组 | 分别映射 |

### 3.4 效果（Effects）

| Figma Effect | CSS 输出 |
|---|---|
| Drop Shadow | `box-shadow: offsetX offsetY blurRadius spreadRadius color` |
| Inner Shadow | `box-shadow: inset offsetX offsetY blurRadius spreadRadius color` |
| Layer Blur | `filter: blur(Npx)` |
| Background Blur | `backdrop-filter: blur(Npx)` |

## 4. 文本样式映射

| Figma 文本属性 | CSS 属性 |
|---|---|
| fontFamily | `font-family` |
| fontSize | `font-size` |
| fontWeight | `font-weight` |
| lineHeight（percent） | `line-height: N%` |
| lineHeight（pixels） | `line-height: Npx` |
| letterSpacing（percent） | `letter-spacing: N%`（需换算为 em） |
| letterSpacing（pixels） | `letter-spacing: Npx` |
| textAlignHorizontal | `text-align` |
| textDecoration | `text-decoration` |
| textTransform | `text-transform` |

文本节点特殊处理：

- 单行文本 → `<span>` 或直接文本内容。
- 多行文本（含换行符）→ `<p>` 内用 `<br>` 分隔，或拆为多个 `<p>`。
- 文本截断 → `overflow: hidden; text-overflow: ellipsis; white-space: nowrap`。
- Figma 文本自动宽度 → 不设固定 width，让文本自然流。

## 5. 组件拆分决策树

```
该元素是否被复用（出现 ≥ 2 次）？
  ├─ 是 → 提取为独立组件
  └─ 否 → 该元素是否有复杂交互/状态？
        ├─ 是 → 提取为独立组件
        └─ 否 → 该元素是否语义明确（按钮、输入框等）？
              ├─ 是 → 提取为独立组件
              └─ 否 → 内联到父组件
```

不需要提取为组件的情况：纯文本节点（单个字符串）；纯布局容器（仅做 flex 排列的 div）；原子级元素（单个图标、单行文字）且无复杂交互。

命名规范：

- Figma 图层名 → PascalCase 组件名；`Header/Nav Bar` → `HeaderNavBar`，`card-item` → `CardItem`。
- 图层名不规范（如 `Rectangle 123`）时，按语义推断命名。
- 输出组件树先给用户确认，再进入代码生成。

## 6. 代码生成原则

1. **语义化优先**：用 `<button>` 而非 `<div onClick>`，用 `<nav>` 而非 `<div>`，用 `<header>/<main>/<footer>` 划分页面结构。
2. **拒绝绝对定位堆砌**：除非遮挡层（overlay/badge），否则一律用 Flexbox/Grid。
3. **响应式意识**：用相对单位（rem/em/%）、`clamp()`、`max-width` 代替固定 px 值。
4. **可访问性**：按钮有 aria-label，图片有 alt，表单有 label，交互元素可键盘聚焦。
5. **交互状态补充**：即使设计稿只有 default，也要生成 hover/focus/disabled 的样式框架。

### React 组件模板

```tsx
import React from 'react';
import { cn } from '@/lib/utils';

interface ComponentNameProps {
  className?: string;
  children?: React.ReactNode;
}

export const ComponentName: React.FC<ComponentNameProps> = ({
  className,
  children,
}) => {
  return (
    <div className={cn('', className)}>
      {children}
    </div>
  );
};
```

### Vue 组件模板

```vue
<template>
  <div :class="['component-name', className]">
    <slot />
  </div>
</template>

<script setup lang="ts">
interface Props {
  className?: string;
}

withDefaults(defineProps<Props>(), {
  className: '',
});
</script>
```

## 7. 响应式策略速查

| 场景 | 推荐方案 |
|---|---|
| 标题字号适配 | `font-size: clamp(2rem, 5vw + 1rem, 4rem)` |
| 容器内边距适配 | `padding: clamp(1rem, 3vw, 3rem)` |
| 卡片网格自适应 | `grid-template-columns: repeat(auto-fit, minmax(250px, 1fr))` |
| 组件级响应式 | 容器查询 `@container` |
| 触屏 vs 鼠标 | `@media (hover: hover) and (pointer: fine)` |
| 内容最大宽度 | `max-width: 1280px; width: 100%; margin: 0 auto` |

## 8. 常见鸿沟问题速查

| 问题 | 根因 | 解决方案 |
|---|---|---|
| 间距不一致 | 设计师使用“魔法数字” | 建立共享间距刻度与令牌 |
| 组件映射错位 | Figma 组件名 ≠ 代码组件名 | 统一命名规范，图层名 = 代码组件名 |
| 响应式行为未指定 | 设计时只考虑单一尺寸 | 设计多断点变体 + 使用 Auto Layout |
| 交互状态缺失 | 只设计了 Default 状态 | 覆盖 default/hover/focus/active/disabled/loading/error/empty |
| 排版属性偏差 | 行高、字间距被忽略 | 核对 lineHeight、letterSpacing |
| Box Model 差异 | Figma 不区分 content-box/padding-box | 统一 `box-sizing: border-box` |
| 全绝对定位 | 不使用 Auto Layout | 强制 Auto Layout，遮挡层才用绝对定位 |
| 颜色硬编码 | 组件中直接用 hex 值 | Token 化 + lint 禁止原始值 |
| 文本溢出 | 设计时使用理想文本长度 | 测试空状态/超长文本，用 overflow-wrap/text-overflow 处理 |
