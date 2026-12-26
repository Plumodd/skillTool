export const GENERIC_VISIBILITY_PRIMITIVES_JS=`
  const hasVisibleStyleTree = (el, failOpen = false) => {
    try {
      let current = el
      while (current && current.nodeType === 1) {
        if (current.hasAttribute?.('hidden')) return false
        if (String(current.getAttribute?.('aria-hidden') || '').toLowerCase() === 'true') return false
        const ownerView = current.ownerDocument?.defaultView
        const style = ownerView?.getComputedStyle?.(current) || globalThis.getComputedStyle?.(current)
        const contentVisibility = String(
          style?.contentVisibility || style?.getPropertyValue?.('content-visibility') || '',
        ).toLowerCase()
        if (style && (style.display === 'none'
          || ['hidden', 'collapse'].includes(String(style.visibility || '').toLowerCase())
          || contentVisibility === 'hidden')) return false
        current = current.parentElement
      }
      return true
    } catch { return failOpen }
  }
  const hasRenderedLayoutBox = el => {
    try {
      const rect = el?.getBoundingClientRect?.()
      if (rect && rect.width > 0 && rect.height > 0) return true
      const rects = el?.getClientRects?.()
      if (rects && Array.from(rects).some(item => item.width > 0 && item.height > 0)) return true
      // 无布局能力的 DOM 宿主会为整棵文档返回零尺寸；此时退回祖先样式判据。
      // 真实浏览器有非零 viewport/client box，元素零尺寸必须 fail-closed。
      const root = el?.ownerDocument?.documentElement || document.documentElement
      const rootRect = root?.getBoundingClientRect?.()
      const layoutAvailable = Number(root?.clientWidth || 0) > 0
        || Number(root?.clientHeight || 0) > 0
        || Boolean(rootRect && (rootRect.width > 0 || rootRect.height > 0))
      return !layoutAvailable
    } catch { return false }
  }
  // 离屏定位是隐藏代理控件最常见的写法：把真控件缩到 1px 挪出屏幕，靠可见的按钮或 label
  // 承接点击。这类元素样式上完全可见、也有非零布局框，hasRenderedLayoutBox 认不出来。
  //
  // 判据必须落在文档坐标而不是视口坐标：长试卷里已经滚出视口上方的正常题目，视口坐标
  // 同样是负的，按视口坐标判会把它们一并误杀。加回滚动偏移后正常内容恒在文档正区，只有
  // 真被定位到负坐标的元素才会整体留在负侧。position:fixed 不随滚动移动，但它落在视口
  // 内时坐标本就是正值，加偏移只会更正，不会命中。
  //
  // 零尺寸不由这里负责：那是 hasRenderedLayoutBox 的判据，且无布局能力的 DOM 宿主会把整棵
  // 文档报成零尺寸，在这里跟着判会把它的 fail-open 退路堵死。
  const isOffscreenPositioned = el => {
    try {
      const rect = el?.getBoundingClientRect?.()
      if (!rect || !(rect.width > 0) || !(rect.height > 0)) return false
      const view = el?.ownerDocument?.defaultView || globalThis
      const scrollX = Number(view?.scrollX ?? view?.pageXOffset ?? 0) || 0
      const scrollY = Number(view?.scrollY ?? view?.pageYOffset ?? 0) || 0
      return rect.right + scrollX <= 0 || rect.bottom + scrollY <= 0
    } catch { return false }
  }
  const isStrictlyVisible = el => hasVisibleStyleTree(el, false)
    && hasRenderedLayoutBox(el)
    && !isOffscreenPositioned(el)
`;