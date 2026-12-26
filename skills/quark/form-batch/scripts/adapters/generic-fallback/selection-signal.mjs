export const SELECTION_SIGNAL_JS=`
  // 承载选中态的元素：原生 radio/checkbox、选项语义 role，以及任何显式带
  // aria-checked / aria-selected 的元素（自绘选项常写成 <button aria-checked="true">
  // 而忘了加 role，这种也要认）。
  //
  // 故意不含 [aria-pressed]：aria-pressed 是**按钮 toggle** 语义，题目容器和选项行里的
  // "收藏本题""标记""展开解析"正是用它表达自身激活态。若把它当成选项选中态的来源，
  // 会把"收藏已激活"读成"这个选项已选中"，进而跳过真正的点击、还把整题报成写入成功
  // ——静默漏答。aria-pressed 只在句柄**自身**上采信（站点用 role=button + aria-pressed
  // 表达选项选中是常见做法），绝不从后代读。
  const SELECTION_BEARER_SELECTOR = 'input[type="radio"],input[type="checkbox"],[role="radio"],[role="checkbox"],[role="option"],[role="menuitemradio"],[role="switch"],[aria-checked],[aria-selected]'
  // ARIA 布尔属性取值：'true'/'1' 为真、'false'/'0' 为假，两种写法都合法。
  // 其余取值（三态控件的 'mixed' 等）方向不明，返回 'mixed' 让上层报"不可验证"，
  // 绝不能猜成未选中。
  const ariaSelectedState = (node, includePressed) => {
    const names = includePressed
      ? ['aria-checked', 'aria-selected', 'aria-pressed']
      : ['aria-checked', 'aria-selected']
    for (const name of names) {
      const raw = String(node?.getAttribute?.(name) || '').trim().toLowerCase()
      if (raw === '') continue
      if (raw === 'true' || raw === '1') return true
      if (raw === 'false' || raw === '0') return false
      return 'mixed'
    }
    return undefined
  }
  // 单个元素自身的选中态：true / false（均为权威定论）、'mixed'（方向不明）、
  // undefined（没有任何权威信号，例如纯自绘的可点 div，只能靠基线差分或组内比较）。
  const ownSelectedState = (node, includePressed) => {
    if (!node) return undefined
    if (node.checked === true || node.selected === true) return true
    const tag = String(node.tagName || '').toLowerCase()
    const type = String(node.getAttribute?.('type') || '').toLowerCase()
    // 原生 radio/checkbox 的 checked 是权威的：不为 true 即确定未选中。
    if (tag === 'input' && (type === 'radio' || type === 'checkbox')) return false
    return ariaSelectedState(node, includePressed)
  }
  // 句柄常打在选项行容器上（扫描要靠它取选项正文），真正带 checked/aria 的是内层控件
  // （如 Ant Design 的 input.ant-radio-input）。只读句柄自身会把已预选项读成未选中。
  // 但"取第一个后代交互元素"是不成立的结构假设：容器里可能有功能按钮，也可能句柄
  // 意外打在整题容器上（含多个选项）。因此只在**唯一**承载元素时才采信，
  // 有 0 个或 ≥2 个都返回 undefined，交给上层按不可验证处理。
  const selectionBearer = el => {
    if (!el || typeof el.querySelectorAll !== 'function') return undefined
    if (el.matches?.(SELECTION_BEARER_SELECTOR)) return undefined
    const found = [...el.querySelectorAll(SELECTION_BEARER_SELECTOR)]
    return found.length === 1 ? found[0] : undefined
  }
  // 句柄的选中态：自身有权威信号就用自身（含 aria-pressed），否则看唯一的内层承载
  // 元素（不含 aria-pressed）。
  const selectedState = el => {
    const own = ownSelectedState(el, true)
    if (own !== undefined) return own
    return ownSelectedState(selectionBearer(el), false)
  }
  // 确定"现在已选中"。'mixed' / undefined 都不算——它们是"不知道"，不是"是"。
  const isSelectedNow = el => selectedState(el) === true
`;