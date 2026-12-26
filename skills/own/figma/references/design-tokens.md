# 设计令牌与规范提取

> 读这份之前：节点样式已取到（见 `read-design.md`）；令牌是高质量代码的基础，杜绝硬编码魔法数字。

## 1. 提取规则

1. **颜色**：收集所有 fills/strokes 中的颜色值，按语义分组（bg / text / border / accent）。
2. **字体**：收集所有 fontFamily/fontSize/fontWeight 组合，建立排版层级。
3. **间距**：从 padding/gap/itemSpacing 中提取，对齐到 4px/8px 刻度。
4. **圆角**：从 cornerRadius 中提取，归类为 sm/md/lg/full。

## 2. 输出格式

按用户选择的技术栈输出对应令牌文件：

- CSS Variables → `tokens.css`
- Tailwind Config → `tailwind.config.js` 扩展配置
- TypeScript → `tokens.ts` 导出常量对象

### 2.1 CSS Variables 模板

```css
:root {
  /* 颜色 */
  --color-bg-surface: #ffffff;
  --color-text-primary: #0a0a0a;
  --color-accent: #7c5cfc;

  /* 排版 */
  --font-sans: 'Inter', system-ui, sans-serif;
  --font-size-sm: 0.875rem;
  --font-size-base: 1rem;
  --font-size-lg: 1.125rem;

  /* 间距 */
  --space-xs: 0.25rem;
  --space-sm: 0.5rem;
  --space-md: 1rem;
  --space-lg: 1.5rem;
  --space-xl: 2rem;

  /* 圆角 */
  --radius-sm: 0.375rem;
  --radius-md: 0.75rem;
  --radius-lg: 1rem;
}
```

### 2.2 Tailwind Config 模板

```js
module.exports = {
  theme: {
    extend: {
      colors: {
        bg: { surface: 'var(--color-bg-surface)' },
        text: { primary: 'var(--color-text-primary)' },
        accent: 'var(--color-accent)',
      },
      spacing: {
        xs: 'var(--space-xs)',
        sm: 'var(--space-sm)',
        md: 'var(--space-md)',
        lg: 'var(--space-lg)',
        xl: 'var(--space-xl)',
      },
      borderRadius: {
        sm: 'var(--radius-sm)',
        md: 'var(--radius-md)',
        lg: 'var(--radius-lg)',
      },
    },
  },
};
```

## 3. 规范一致性检查

- 同一语义只保留一个令牌值；重复出现的相近颜色先归并，再决定是否保留变体。
- 字号、行高、字间距成对提取，避免只搬 fontSize 丢掉 lineHeight。
- 间距必须落在既有刻度上；稿中离群值先标注，不直接写进组件。
- 令牌命名跟随项目既有体系；项目已有令牌时优先复用，不另起一套。
