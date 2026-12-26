import{GENERIC_MONACO_MODEL_JS}from"./monaco-model.mjs";import{GENERIC_CODEMIRROR_VIEW_JS}from"./codemirror-view.mjs";import{SELECTION_SIGNAL_JS}from"./selection-signal.mjs";import{GENERIC_SIGNATURE_CLASS_TOKENS_JS,GENERIC_STATE_SIGNATURE_JS}from"./state-signature.mjs";import{GENERIC_VISIBILITY_PRIMITIVES_JS}from"./visibility-primitives.mjs";const GENERIC_TARGET_SAFETY_JS=`
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const qsa = (root, selector) => {
    try { return [...root.querySelectorAll(selector)] }
    catch (error) { return { error: error instanceof Error ? error.message : String(error) } }
  }
  const dangerText = value => /(提交|下一页|上一页|删除|移除|导航|返回|保存|确认提交|登录|注册|submit|next|prev|delete|remove|nav|back|save|login)/i.test(norm(value))
  const isDangerousElement = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    const type = String(el?.getAttribute?.('type') || '').toLowerCase()
    const role = String(el?.getAttribute?.('role') || '').toLowerCase()
    if (tag === 'input' && ['submit', 'button', 'reset', 'image', 'password'].includes(type)) return true
    const anchor = tag === 'a' ? el : el?.closest?.('a[href]')
    const href = norm(anchor?.getAttribute?.('href'))
    if (href && !/^(#|javascript:)/i.test(href)) return true
    if (el?.closest?.('nav,header,footer')) return true
    if (tag === 'button' || role === 'button' || tag === 'a') {
      return dangerText(el.textContent || el.getAttribute?.('aria-label') || el.getAttribute?.('title') || type)
    }
    return dangerText(el?.getAttribute?.('aria-label') || el?.getAttribute?.('title') || '')
  }
  const targetIdentities = target => [target?.value, target?.label, target?.text].map(norm).filter(Boolean)
  const elementIdentities = el => [
    el?.value,
    el?.getAttribute?.('value'),
    el?.getAttribute?.('aria-label'),
    el?.getAttribute?.('title'),
  ].map(norm).filter(Boolean)
  const elementText = el => norm([
    el?.textContent,
    el?.closest?.('label')?.textContent,
    el?.parentElement?.textContent,
  ].filter(Boolean).join(' '))
  const matchesTargetIdentity = (el, target) => {
    const identities = targetIdentities(target)
    if (identities.length === 0) return false
    const direct = elementIdentities(el)
    if (identities.some(value => direct.includes(value))) return true
    const text = elementText(el)
    return Boolean(text && identities.some(value => text === value || text.includes(value)))
  }
  const isOnscreen = el => {
    try {
      const view = el?.ownerDocument?.defaultView
      for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
        if (node.hasAttribute?.('hidden')) return false
        if (String(node.getAttribute?.('aria-hidden') || '') === 'true') return false
        const style = view?.getComputedStyle?.(node)
        if (style && (style.display === 'none' || style.visibility === 'hidden')) return false
      }
      if (typeof el.getClientRects === 'function' && el.getClientRects().length === 0) return false
      return true
    } catch { return true }
  }
  const resolveMatches = (matches, target) => {
    if (matches.length === 1) return { el: matches[0] }
    // 一个都没匹配上与匹配到多份是两件完全不同的事，不能共用 selector_not_unique：
    // 前者是"读不到"（句柄随节点被 SPA 重建而整片消失），后者是"分不清"（预渲染副本）。
    // 混成一个码，上层就无法把"页面已重渲染"和"选择器有歧义"分开处理。
    if (matches.length === 0) return { error: 'target_not_found' }
    const narrowed = matches.filter(el => matchesTargetIdentity(el, target))
    if (narrowed.length === 1) return { el: narrowed[0], narrowed: true }
    for (const pool of [narrowed, matches]) {
      const onscreen = pool.filter(isOnscreen)
      if (onscreen.length === 1) return { el: onscreen[0], narrowed: true }
    }
    return { error: 'selector_not_unique', count: matches.length, narrowedCount: narrowed.length }
  }
  const INTERACTIVE_SELECTOR = 'input,button,select,textarea,[role="radio"],[role="checkbox"],[role="option"],[role="button"],[contenteditable="true"]'
  const interactionCarrier = el => {
    if (!el) return undefined
    if (el.matches?.(INTERACTIVE_SELECTOR)) return el
    const descendants = qsa(el, INTERACTIVE_SELECTOR)
    if (Array.isArray(descendants) && descendants.length === 1) return descendants[0]
    try {
      const style = globalThis.getComputedStyle?.(el)
      const tabIndex = el.hasAttribute?.('tabindex') ? Number(el.getAttribute?.('tabindex')) : -1
      if (style?.cursor === 'pointer' || el.hasAttribute?.('onclick')
        || (Number.isFinite(tabIndex) && tabIndex >= 0)) return el
    } catch { return undefined }
    return undefined
  }
`;export const GENERIC_STATIC_IR_FILL_EXPRESSION=`((arg) => {
${SELECTION_SIGNAL_JS}
${GENERIC_VISIBILITY_PRIMITIVES_JS}
${GENERIC_MONACO_MODEL_JS}
${GENERIC_CODEMIRROR_VIEW_JS}
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
${GENERIC_STATE_SIGNATURE_JS}
  const dispatch = (el, type) => {
    const EventCtor = el?.ownerDocument?.defaultView?.Event || globalThis.Event
    if (!EventCtor) return
    el.dispatchEvent(new EventCtor(type, { bubbles: true }))
  }
  const qsa = (root, selector) => {
    try { return [...root.querySelectorAll(selector)] }
    catch (error) { return { error: error instanceof Error ? error.message : String(error) } }
  }
  const dangerText = value => /(提交|下一页|上一页|删除|移除|导航|返回|保存|确认提交|submit|next|prev|delete|remove|nav|back|save)/i.test(norm(value))
  const isDangerousElement = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    const type = String(el?.getAttribute?.('type') || '').toLowerCase()
    const role = String(el?.getAttribute?.('role') || '').toLowerCase()
    if (tag === 'input' && ['submit', 'button', 'reset', 'image'].includes(type)) return true
    // 站点无关的导航防线：元素本身或其祖先是带真实 URL 的链接就拒绝点击。
    // 答一道选项永远不需要跟随链接；漏掉的扫描噪声（如把导航项当选项）一旦被点会
    // 触发不可逆的页面跳转，宁可判为危险、让本次填写失败并降级，也不点。
    const anchor = tag === 'a' ? el : el?.closest?.('a[href]')
    const href = norm(anchor?.getAttribute?.('href'))
    if (href && !/^(#|javascript:)/i.test(href)) return true
    if (tag === 'button' || role === 'button' || tag === 'a') return dangerText(el.textContent || el.getAttribute?.('aria-label') || el.getAttribute?.('title') || type)
    return dangerText(el.getAttribute?.('aria-label') || el.getAttribute?.('title') || '')
  }
  const targetIdentities = target => [target.value, target.label, target.text].map(norm).filter(Boolean)
  // 文本答案只允许写进真正可编辑的控件。普通 div/span 也能被 textContent 改写，
  // 但那是在破坏页面文案（还会让回读校验因为“写什么读到什么”而假通过），必须拦下。
  const isEditableElement = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    if (tag === 'textarea' || tag === 'select') return true
    if (el?.isContentEditable === true) return true
    if (String(el?.getAttribute?.('contenteditable') || '').toLowerCase() === 'true') return true
    if (tag !== 'input') return false
    const type = String(el?.getAttribute?.('type') || 'text').toLowerCase()
    return ['text', 'search', 'email', 'tel', 'url', 'number', 'password', 'date', 'time', ''].includes(type)
  }
  const elementIdentities = el => [
    el?.value,
    el?.getAttribute?.('value'),
    el?.getAttribute?.('aria-label'),
    el?.getAttribute?.('title'),
  ].map(norm).filter(Boolean)
  const elementText = el => norm([
    el?.textContent,
    el?.closest?.('label')?.textContent,
    el?.parentElement?.textContent,
  ].filter(Boolean).join(' '))
  const matchesTargetIdentity = (el, target) => {
    const identities = targetIdentities(target)
    if (identities.length === 0) return false
    const direct = elementIdentities(el)
    if (identities.some(value => direct.includes(value))) return true
    const text = elementText(el)
    return Boolean(text && identities.some(value => text === value || text.includes(value)))
  }
  // 句柄被页面克隆时的择一判据。扫描时 data-fb-scan 是逐元素打的、必然唯一（打完还立刻
  // 校验过一次），但一页一题的站点普遍用预渲染副本做切题动画（233网校、ACT 实测都是），
  // 等模型想完再回来点，属性已经连同节点被复制成多份，selector_not_unique 于是必然发生——
  // 校验那一刻是好的，点击那一刻不是，中间只隔了模型思考的几十秒。
  // 副本通常没有布局（display:none 或未挂载），可见性足以把真身唯一确定下来。
  // 仍然坚持"恰好一个"：两份都可见时说明分不清，而点错的那一份 VERIFY 会读同一个 selector、
  // 同样缩窄到它、读到"已选中"从而假通过，静默交付错答远比如实失败糟。
  const isOnscreen = el => {
    try {
      const view = el?.ownerDocument?.defaultView
      // 必须沿祖先链问一遍：副本通常是整块挂在隐藏容器里，自己并不带 display:none，
      // 而元素自身的 computed display 反映不了祖先的隐藏。
      for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
        if (node.hasAttribute?.('hidden')) return false
        if (String(node.getAttribute?.('aria-hidden') || '') === 'true') return false
        const style = view?.getComputedStyle?.(node)
        if (style && (style.display === 'none' || style.visibility === 'hidden')) return false
      }
      // 布局盒在真实浏览器里是最权威的判据，但它在没有布局引擎的环境里恒非空，
      // 所以只能当补充信号放在最后，放前面会把上面整段样式判据短路掉。
      if (typeof el.getClientRects === 'function' && el.getClientRects().length === 0) return false
      return true
    } catch { return true }
  }
  const resolveMatches = (matches, target) => {
    if (matches.length === 1) return { el: matches[0] }
    // 一个都没匹配上与匹配到多份是两件完全不同的事，不能共用 selector_not_unique：
    // 前者是"读不到"（句柄随节点被 SPA 重建而整片消失），后者是"分不清"（预渲染副本）。
    // 混成一个码，上层就无法把"页面已重渲染"和"选择器有歧义"分开处理。
    if (matches.length === 0) return { error: 'target_not_found' }
    const narrowed = matches.filter(el => matchesTargetIdentity(el, target))
    if (narrowed.length === 1) return { el: narrowed[0], narrowed: true }
    // 身份缩窄对克隆件无效（副本的文本和属性与真身完全一样），所以再按布局缩一次。
    // 先在身份命中的子集里缩，缩不出唯一再退回全集，避免把身份不符的可见元素选中。
    for (const pool of [narrowed, matches]) {
      const onscreen = pool.filter(isOnscreen)
      if (onscreen.length === 1) return { el: onscreen[0], narrowed: true }
    }
    return { error: 'selector_not_unique', count: matches.length, narrowedCount: narrowed.length }
  }
  const findTarget = target => {
    const root = target.questionSelector ? document.querySelector(target.questionSelector) : document
    if (!root) return { error: 'question_container_not_found' }
    const matches = qsa(root, target.selector)
    if (matches.error) return { error: 'invalid_selector' }
    const resolved = resolveMatches(matches, target)
    if (resolved.error) return resolved
    if (isDangerousElement(resolved.el)) return { error: 'dangerous_target' }
    return resolved
  }
  // 选中态的判定依据必须来自页面自己的反应，绝不能由写入方伪造。
  // 曾经这里会直接 setAttribute('aria-checked') 和 classList.add('selected')，
  // 于是无论页面（React/Vue 等自绘控件）是否真的响应，回读都会看到"已选中"，
  // 造成"报告填写完成、页面其实没有任何选项被选中"的假成功。
  //
  // 事件只向上冒泡、不向下传递。扫描阶段为了拿到选项正文，句柄常常打在整行容器
  // （如 .option-item）上，而真正绑事件的是它内部的 <button>。点容器碰不到子节点
  // 的处理器，必须下沉到最内层可交互元素——浏览器工具按坐标点击天然命中的就是它。
  const INTERACTIVE_SELECTOR = 'input,button,a[href],select,textarea,[role="radio"],[role="checkbox"],[role="option"],[role="button"],[contenteditable="true"]'
  const clickTargetFor = el => {
    if (!el || typeof el.matches !== 'function') return el
    if (el.matches(INTERACTIVE_SELECTOR)) return el
    const inner = el.querySelector?.(INTERACTIVE_SELECTOR)
    return inner && !isDangerousElement(inner) ? inner : el
  }
  // 反方向的同一个问题：原生控件被 display:none 藏起、由兄弟节点自绘皮肤时
  // （问卷星的 <input style="display:none"> + <a class="jqradio"> 就是这么写），直接给隐藏
  // 控件派送点击等于赌站点恰好也在原生控件上绑了 handler：皮肤 handler 挂在可见锚点
  // 上，而事件只向上冒泡，兄弟节点永远收不到。先落到可见承载再点，让站点自己的
  // 逻辑跑起来；选中成败仍然只看控件自己的 checked 回读，不因为换了点击目标而放宽判据。
  const visibleClickCarrier = el => {
    if (!el || isStrictlyVisible(el)) return el
    const wrappingLabel = el.closest?.('label')
    if (isStrictlyVisible(wrappingLabel)) return wrappingLabel
    // 皮肤锚点通常是隐藏控件的兄弟（如 <a class="jqradio">）。它比文本承载更靠近真实
    // 点击点，无论站点把 handler 绑在锚点还是外层容器上都能命中，所以优先于 for 承载。
    const siblings = qsa(el.parentElement || document, INTERACTIVE_SELECTOR)
    const visibleSiblings = Array.isArray(siblings)
      ? siblings.filter(node => node !== el && isStrictlyVisible(node) && !isDangerousElement(node))
      : []
    if (visibleSiblings.length === 1) return visibleSiblings[0]
    const id = norm(el.getAttribute?.('id'))
    if (id) {
      const labeled = qsa(document, '[for]')
      const carriers = Array.isArray(labeled)
        ? labeled.filter(node => (
          norm(node.getAttribute?.('for')) === id && isStrictlyVisible(node) && !isDangerousElement(node)
        ))
        : []
      if (carriers.length === 1) return carriers[0]
    }
    return el
  }
  // el.click() 只派发一个 click 事件。大量自绘控件把逻辑绑在 pointerdown / mousedown
  // 上，只发 click 根本不会被响应；真实鼠标输入发的是完整序列，这里补齐它。
  const simulateMouseClick = el => {
    try { el.focus?.() } catch {}
    // 事件构造器从元素所属文档取，跨 iframe 和不同宿主环境都成立。
    const view = el?.ownerDocument?.defaultView
      || (typeof window !== 'undefined' ? window : globalThis)
    const fire = (Ctor, type, init) => {
      try {
        const event = typeof Ctor === 'function'
          ? new Ctor(type, { bubbles: true, cancelable: true, composed: true, ...init })
          : undefined
        if (event) el.dispatchEvent(event)
      } catch {}
    }
    const MouseCtor = view?.MouseEvent
    const PointerCtor = view?.PointerEvent || MouseCtor
    fire(PointerCtor, 'pointerdown', { isPrimary: true, button: 0, buttons: 1 })
    fire(MouseCtor, 'mousedown', { button: 0, buttons: 1 })
    fire(PointerCtor, 'pointerup', { isPrimary: true, button: 0, buttons: 0 })
    fire(MouseCtor, 'mouseup', { button: 0, buttons: 0 })
    try { el.click?.() } catch { fire(MouseCtor, 'click', { button: 0 }) }
  }
  // 写入目标项前先决定"该不该动手"：'skip'（已是选中态）/ 'click'（确定未选中）/
  // 'unverifiable'（不知道当前是否已选中）。
  //
  // 不可判定时**绝不能点击**：自绘控件几乎都是 toggle 语义，若该项其实是页面预先选好的
  // 正确答案（站点用 current-choice 等未识别记号表达），点一下就把正确答案反选掉，
  // 而点击后指纹变化又会让写入回读误判成功。宁可什么都不做、如实报不可验证，
  // 让上层降级到浏览器工具用真实交互收尾，也不主动破坏页面上已有的正确状态。
  const plannedWriteAction = (el, target) => {
    const authoritative = selectedState(el)
    if (authoritative === true) return 'skip'
    if (authoritative === false) return 'click'
    const baseline = typeof target.baseline === 'string' ? target.baseline : ''
    const changed = baseline !== '' && stateSignature(el) !== baseline
    // 扫描时确定已选中：指纹没变说明还是那个选中态，不必再点；变了就不知道变成什么。
    if (target.baselineSelected === 'true') return changed ? 'unverifiable' : 'skip'
    // 扫描时确定未选中：点击是安全的（幂等选上）。
    if (target.baselineSelected === 'false') return 'click'
    // 'unknown'：可能是预选的正确答案，不能赌。缺该字段的旧数据/站点规则路径维持原行为。
    return target.baselineSelected === 'unknown' ? 'unverifiable' : 'click'
  }
  const writeOption = (el, action, target) => {
    const before = stateSignature(el)
    const isCheckable = 'checked' in el
    const isSelectable = !isCheckable && 'selected' in el
    if (isSelectable) {
      // <option> 点不动，只能写属性。
      el.selected = true
      dispatch(el.parentElement || el, 'input')
      dispatch(el.parentElement || el, 'change')
    } else if (isCheckable) {
      // 绝不能先写 el.checked 再点击。React/Vue 受控组件靠 value tracker 判断"值变没变"，
      // 预写会让随后的真实点击被判定为无变化，onChange 不触发，框架 re-render 时又把
      // checked 还原成 false——页面看起来毫无反应，回读也是未选中。
      // 原生 radio/checkbox 本来就因点击而切换，交给点击即可；已选中的则不要再点，
      // 否则 checkbox 会被反选。
      if (el.checked !== true) simulateMouseClick(visibleClickCarrier(el))
    } else {
      const planned = plannedWriteAction(el, target)
      if (planned === 'unverifiable') {
        return {
          fieldId: action.fieldId,
          target: target.label || target.value || target.selector,
          ok: false,
          reason: 'option_state_unverifiable',
          selector: target.selector,
        }
      }
      // 'skip'：已是选中态，再点会 toggle 反选，目标状态已达成。
      if (planned === 'click') simulateMouseClick(clickTargetFor(el))
    }
    const after = stateSignature(el)
    // 自绘分支的"写入成功"= 页面给出权威选中信号，或指纹相对点击前发生变化。
    // 前者覆盖"跳过点击（本来就选中）"与"点击后 ARIA 立即生效"两种情形。
    const applied = (isCheckable || isSelectable)
      ? (el.checked === true || el.selected === true)
      : (isSelectedNow(el) || after !== before)
    // 自绘控件通常由 React/Vue 在事件处理结束后的微任务或下一次渲染中更新 DOM。
    // 同一个 evaluate 内的即时指纹不变只能说明“尚未观察到”，不能证明点击未被页面接受。
    // 保留该观察供调试，但把最终成败交给紧随其后的只读 phase verifier。
    // 原生 radio/checkbox 同样不能当即时结论：它们被框架接管成受控组件后，checked 由
    // 下一次渲染回写，框架还会在事件末尾把 DOM 恢复成 props 的旧值，同一段同步脚本里
    // 回读到的仍是点击前的未选中（Ant Design 整卷实测：15 个选项全部即时回读为未选中，
    // 而随后的只读校验确认单选题全部已写入）。只有 <option> 的 selected 是本层直接
    // 属性写入、回读即权威，仍保持严格判定。
    const pendingVerification = !applied && !isSelectable
    return {
      fieldId: action.fieldId,
      target: target.label || target.value || target.selector,
      ok: applied,
      ...(pendingVerification ? { pendingVerification: true } : {}),
      ...(applied ? {} : { reason: 'option_state_unchanged', selector: target.selector }),
    }
  }
  // 自绘控件"已选中"的常见 class 记号。注意：这里的用途与 baselineSelected 判据完全不同。
  // baselineSelected 决定"能不能用差分推断选中"，需要确定值，判不出必须报 unknown → 降级。
  // 而 clearOption 的 SELECTED_CLASS_RE 只是"该不该点击取消"的**保守守卫**：
  //   - 命中 → 有理由相信它当前已选中 → 尝试点击取消
  //   - 未命中 → 不确定是否已选中 → 不动手（宁可残留、让 VERIFY 兜住判 mismatch → 降级）
  // 后者是安全退化（残留由全集校验发现），而不是"谎报成功"。
  // 不存在双重标准问题：一个是"下游推断"（必须确定）、一个是"上游行动"（宁漏勿错）。
  const SELECTED_CLASS_RE = /(^|[\\s_-])(selected|checked|active|chosen|picked|is-on)([\\s_-]|$)/i
  // 多选题写入前先取消"不属于答案、但当前已选中"的选项。页面可能预先勾选了别的选项，
  // 只点目标项会让最终答案变成"正确答案 + 多余错答"。取消失败不静默放过：记为错误，
  // 由写入校验按完整选项集合兜住。
  const clearOption = (el, action, target) => {
    const before = stateSignature(el)
    const isCheckable = 'checked' in el
    if (isCheckable) {
      if (el.checked !== true) return { fieldId: action.fieldId, target: target.label || target.value || target.selector, ok: true, cleared: false }
      simulateMouseClick(el)
      const ok = el.checked !== true
      return {
        fieldId: action.fieldId,
        target: target.label || target.value || target.selector,
        ok,
        cleared: ok,
        ...(ok ? {} : { reason: 'option_clear_failed', selector: target.selector }),
      }
    }
    if ('selected' in el) {
      if (el.selected !== true) return { fieldId: action.fieldId, target: target.label || target.value || target.selector, ok: true, cleared: false }
      el.selected = false
      dispatch(el.parentElement || el, 'input')
      dispatch(el.parentElement || el, 'change')
      const ok = el.selected !== true
      return { fieldId: action.fieldId, target: target.label || target.value || target.selector, ok, cleared: ok, ...(ok ? {} : { reason: 'option_clear_failed', selector: target.selector }) }
    }
    // 自绘控件：必须有"确实处于选中"的正面信号才点击取消。
    // 只凭"指纹与基线不同"是不够的——hover/focus 残留、页面重渲染换 class 都会让指纹变化，
    // 那时点一下反而把未选中的选项点成选中，主动制造一个错答（比漏清理更糟）。
    const baseline = typeof target.baseline === 'string' ? target.baseline : ''
    // 权威信号先行（与 VERIFY / 写入同一判据）：确定未选中就不必清理，确定已选中就该清理。
    const authoritative = selectedState(el)
    if (authoritative === false) {
      return { fieldId: action.fieldId, target: target.label || target.value || target.selector, ok: true, cleared: false }
    }
    // 扫描时状态不可判定（站点用未识别记号表达预选）：既不能点（可能把未选中的点成选中），
    // 也**绝不能报成功**。曾经这里静默返回 ok:true，而 VERIFY 又把 unknown 读成"未选中"，
    // 于是多选题里残留的错误预选项被双重放过，最终交付"正确答案 + 多余错答"还判校验通过。
    // 如实报不可验证，让上层降级到浏览器工具收尾。
    if (authoritative !== true && target.baselineSelected === 'unknown') {
      return {
        fieldId: action.fieldId,
        target: target.label || target.value || target.selector,
        ok: false,
        reason: 'option_clear_unverifiable',
        selector: target.selector,
      }
    }
    // 无法正面确认时一律不动：残留会被写入校验按完整选项集合读出来并如实判失败。
    const positiveSignal = authoritative === true || (el.getAttribute
      && (el.getAttribute('aria-checked') === 'true'
        || el.getAttribute('aria-selected') === 'true'
        || el.getAttribute('aria-pressed') === 'true'
        || SELECTED_CLASS_RE.test(String(el.getAttribute('class') || ''))))
    // "指纹与基线相同"的含义取决于扫描时的状态，不能一律当成"无需清理"：
    //   扫描时未选中（'false'）→ 没变 → 仍未选中 → 确实无需清理；
    //   扫描时已选中（'true'）→ 没变 → **仍然选中** → 正是必须清理的那一项。
    // 曾经不加区分地跳过，导致标准 ARIA 预选的多余选项永远不会被取消。
    const unchanged = baseline !== '' && before === baseline
    if (!positiveSignal || baseline === '' || (unchanged && target.baselineSelected !== 'true')) {
      return { fieldId: action.fieldId, target: target.label || target.value || target.selector, ok: true, cleared: false }
    }
    simulateMouseClick(clickTargetFor(el))
    // 清理成功 = 现在确定未选中，或（无权威信号时）状态相对点击前确实变了。
    // 不能用"回到基线态"来判：基线是扫描那一刻的状态，若那时它就是选中的，
    // 清理成功后的指纹本就应该与基线不同。
    const clearedState = selectedState(el)
    const ok = clearedState === false
      || (clearedState !== true && stateSignature(el) !== before)
    return {
      fieldId: action.fieldId,
      target: target.label || target.value || target.selector,
      ok,
      cleared: ok,
      ...(!ok ? { pendingVerification: true } : {}),
      ...(ok ? {} : { reason: 'option_clear_failed', selector: target.selector }),
    }
  }
  // Monaco 类编辑器（编程题）专用写入。代理 inputarea 的 value 注入 + input 事件不会更新
  // 编辑器 model（编辑器随后会把代理框重置回自己的同步值），而 verify 又从同一代理框回读——
  // 整条链路曾经谎报成功，编辑器里仍是代码模板（f4483a01 实测）。
  //
  // 首选通道是编辑器自己的 model.setValue：一步替换全文，写完当场用 getValue 复核（见
  // monaco-model.mjs 的取证）。拿不到 model 时才退回编辑命令 selectAll + insertText——
  // 那条路只在编辑器本来是空的时候等价于替换，编辑器里已有语言模板时它是"插入"，会把
  // 模板留在答案后面（699948ce 实测），所以只能当兜底而不是首选。
  const writeMonacoText = (el, action, target) => {
    const values = Array.isArray(action.value) ? action.value : [action.value]
    const value = target.blankIndex !== undefined ? values[target.blankIndex] : values.join('\\n')
    const text = String(value ?? '')
    if (target.maxLength > 0 && text.length > target.maxLength) {
      return {
        fieldId: action.fieldId,
        target: target.selector,
        ok: false,
        reason: 'text_target_capacity_exceeded',
        selector: target.selector,
      }
    }
    const resolved = resolveMonacoModel(el)
    if (resolved) {
      try {
        resolved.model.setValue(text)
      } catch {
        return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'monaco_model_write_failed', selector: target.selector }
      }
      let after
      try { after = resolved.model.getValue() } catch { after = undefined }
      // model 是权威内容，写完立刻回读一次。这里判不通过说明编辑器把内容改回去了
      // （典型是切语言后模板重置晚于写入），如实失败，不留给后面的校验去猜。
      if (codeEditorTextNorm(after) !== codeEditorTextNorm(text)) {
        return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'monaco_model_write_mismatch', selector: target.selector }
      }
      return { fieldId: action.fieldId, target: target.selector, ok: true, channel: 'monaco_model' }
    }
    if (typeof el.focus !== 'function') {
      return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'monaco_input_unfocusable', selector: target.selector }
    }
    el.focus()
    let replaced = false
    try {
      document.execCommand('selectAll', false, null)
      replaced = document.execCommand('insertText', false, text)
    } catch {
      replaced = false
    }
    // insertText 被拒绝（内核不支持/焦点丢失）时如实失败，绝不能退回 value 注入——
    // 那条路的失败形态是 verify 假通过，比明确失败更危险。
    if (!replaced) {
      return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'monaco_insert_text_unavailable', selector: target.selector }
    }
    return { fieldId: action.fieldId, target: target.selector, ok: true, channel: 'monaco_insert_text' }
  }
  const writeText = (el, action, target) => {
    if (target.monacoInput) return writeMonacoText(el, action, target)
    const values = Array.isArray(action.value) ? action.value : [action.value]
    // 多空题答案不足时，绝不能把缺失的空写成空字符串：写入会"成功"，而校验又把空预期
    // 当成匹配，于是没填完却整题判通过。缺下标一律报错，让上层失败并降级。
    if (target.blankIndex !== undefined && values[target.blankIndex] === undefined) {
      return {
        fieldId: action.fieldId,
        target: target.selector,
        ok: false,
        reason: 'fill_blank_count_mismatch',
        selector: target.selector,
      }
    }
    const value = target.blankIndex !== undefined ? values[target.blankIndex] : values.join('\\n')
    const text = String(value ?? '')
    // 容量守卫：maxLength 来自控件自带的 maxlength，是它能容纳的字数上限。答案比上限还长，
    // 说明这个控件不可能是该答案的归宿（每题末尾的自评估分框常见 maxlength=2）。直接写下去
    // 浏览器会静默截断，页面上留下一个看似填过的错值，宁可在这里明确失败。
    if (target.maxLength > 0 && text.length > target.maxLength) {
      return {
        fieldId: action.fieldId,
        target: target.selector,
        ok: false,
        reason: 'text_target_capacity_exceeded',
        selector: target.selector,
      }
    }
    if ('value' in el) {
      // 受控组件（React / TDesign 等）会覆写元素的 value setter，并用一个 tracker 记住
      // "上一次的已知值"。直接 el.value= 赋值会把 tracker 也同步到新值，随后派发的 input
      // 事件被它判成"值没变"而吞掉，框架 model 始终停在空：DOM 上有字、状态里没有，等下
      // 一次真实交互（如手填个人信息）触发重渲染，框架按空 model 把 textarea 冲回空
      //（腾讯问卷 wj.qq.com 简答题被清空即此形态）。改用原型链上的原生
      // value setter 赋值——它绕过框架覆写、tracker 仍停在旧值，input 事件才会被认成真实
      // 变更并提交 model。原生 setter 拿不到时退回直接赋值，严格不比现状差。
      const tag = String(el.tagName || '').toUpperCase()
      const dview = el.ownerDocument?.defaultView || globalThis
      const ProtoCtor = tag === 'TEXTAREA' ? dview.HTMLTextAreaElement
        : tag === 'INPUT' ? dview.HTMLInputElement : undefined
      let nativeSetter
      try {
        nativeSetter = ProtoCtor ? Object.getOwnPropertyDescriptor(ProtoCtor.prototype, 'value')?.set : undefined
      } catch { nativeSetter = undefined }
      if (typeof nativeSetter === 'function') nativeSetter.call(el, text)
      else el.value = text
      // input 事件用 InputEvent（带 inputType/data）而非裸 Event：部分框架的 onInput 会读
      // event.inputType 区分来源，构造器一律取自本文档 defaultView，跨 document 才不被拒收。
      const InputEventCtor = dview.InputEvent || globalThis.InputEvent
      try {
        if (typeof InputEventCtor === 'function') {
          el.dispatchEvent(new InputEventCtor('input', { bubbles: true, inputType: 'insertText', data: text }))
        } else {
          dispatch(el, 'input')
        }
      } catch { dispatch(el, 'input') }
      dispatch(el, 'change')
      dispatch(el, 'blur')
      return { fieldId: action.fieldId, target: target.selector, ok: true, channel: typeof nativeSetter === 'function' ? 'native_value_setter' : 'value_assign' }
    }
    // CodeMirror 6 优先，且拿到 view 就必须走这条路：它只处理 isTrusted 的 beforeinput，
    // 页内脚本合成的 InputEvent 一律被它忽略（见 codemirror-view.mjs 的实测取证）。所以
    // 下面的 beforeinput 分支对它永远无效，而失败时更不能退回 textContent —— 那条路的
    // 形态是 DOM 上看着有代码、doc 却是空的（ee045582 实测），回读判空之外还会被 CM6
    // 用空 doc 重渲染把答案冲掉。
    const cmView = resolveCodeMirrorView(el)
    if (cmView) {
      try {
        cmView.dispatch({
          changes: { from: 0, to: cmView.state.doc.length, insert: text },
          selection: { anchor: text.length },
        })
      } catch {
        return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'codemirror_dispatch_failed', selector: target.selector }
      }
      let cmAfter
      try { cmAfter = cmView.state.doc.toString() } catch { cmAfter = undefined }
      // doc 是权威内容，写完立刻回读复核。判不通过说明编辑器把内容改回去了
      // （典型是站点在写入后又重置了 doc），如实失败，不留给后面的校验去猜。
      if (codeEditorTextNorm(cmAfter) !== codeEditorTextNorm(text)) {
        return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'codemirror_doc_mismatch', selector: target.selector }
      }
      return { fieldId: action.fieldId, target: target.selector, ok: true, channel: 'codemirror_view' }
    }
    // 认得出这是 CodeMirror 6 的作答区却拿不到 view 句柄：写入已经由 adapter 的真实键盘
    // 输入完成（见 applyCodeMirrorTexts），这里只做回读确认 —— 内容确实已经在编辑器里
    // 就算成功，不在就如实失败，绝不假装写入。
    //
    // 下面的 beforeinput 分支对它永远无效（CM6 只处理 isTrusted 的事件），再往下的
    // textContent 兜底则会制造假象 —— DOM 上看着有代码、doc 却是空的（7ab81a03 实测）。
    //
    // 比对口径必须折叠空白，不能用代码题那套精确口径：IME 输入会把连续空行加倍
    //（2ab94d15 实测：输入 import sys + 两个换行，回读变成三个换行，缩进则完整保留），
    // 用精确口径会把一个空行差异判成“没写入”。这里的职责只是确认“内容确实落地了”，
    // 与下面 VERIFY 的折叠口径保持一致；回读用 innerText，CM6 每行是块级 div，
    // textContent 在行间不留分隔符。
    if (isCodeMirrorContent(el)) {
      const existing = norm(typeof el.innerText === 'string' ? el.innerText : el.textContent)
      if (existing === norm(text)) {
        return { fieldId: action.fieldId, target: target.selector, ok: true, channel: 'codemirror_real_input' }
      }
      return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'codemirror_write_not_confirmed', selector: target.selector }
    }
    // 到这里一定是 contenteditable（上游 FILL 主循环已用 isEditableElement 挡掉不可编辑元素），
    // 而 contenteditable 背后往往是富文本框架而不是纯 DOM 容器：牛客问答题是 Slate.js
    // （<div data-slate-editor contenteditable="true" data-slate-node="value">，正文由框架 model
    // 渲染成 data-slate-node 结构，占位灰字是同级独立的 <div class="nc-e-placeholder">，同样由
    // model 是否为空驱动）。
    //
    // 对这类框架，两条看似"真实"的路都写不进它的 model，症状完全相同 —— 灰字"请输入你的答案"
    // 仍浮在答案上、能继续加字却删不掉字（删除走 model，model 里本来没有内容），继续输入时框架
    // 发现 model 与 DOM 不一致就用空 model 重渲染，把整段答案冲掉重来；而 verify 从同一个 DOM
    // 回读 textContent —— 写什么读到什么，整题假通过：
    // - 赋 textContent：抹平框架结构，model 一字未动。
    // - document.execCommand('insertText')：它走 Chromium 的 legacy editing 路径直改 DOM，实测
    //   **根本不派发 beforeinput**（在编辑器上挂监听器，收到的事件数为 0），于是所有靠 beforeinput
    //   驱动的框架（Slate / ProseMirror / TipTap）一律收不到。8efd324b 实测即此形态：两次
    //   execCommand 都返回 true、DOM 里确实出现了答案，而 model 与选区全程为空。
    //
    // 唯一可行的是自己派发 beforeinput：框架接管时会 preventDefault 并用自己的 model 更新视图，
    // 于是 defaultPrevented 就是"有没有框架在听"的权威判据。没人接管（纯 DOM contenteditable）
    // 时合成事件不触发浏览器默认行为、文本压根不落盘，那种元素没有 model，textContent 才是它
    // 的唯一真相，退回赋值即可 —— 与富文本框架不同，这里不存在假通过。
    if (typeof el.focus !== 'function') {
      return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'text_target_unfocusable', selector: target.selector }
    }
    el.focus()
    const active = el.ownerDocument?.activeElement
    if (active !== el && !(typeof el.contains === 'function' && active && el.contains(active))) {
      return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'text_target_focus_rejected', selector: target.selector }
    }
    // 选区必须落在编辑器自己的内容节点上：框架用 window.getSelection() 反查插入位置，选区不在它
    // 认识的节点里就找不到落点，实测会 preventDefault 之后什么都不做、model 仍为空。顺带拿到
    // "覆盖已有内容"的语义 —— 选中既有内容再插入即替换，不必再发文档级的 selectAll（那是
    // 文档级操作，会把框架自绘的占位节点一并选进去）。
    //
    // 取编辑器的第一个块级子元素而不是靠框架属性名（data-slate-* 之类）：后者只认 Slate，
    // ProseMirror / TipTap / Quill 一律落到编辑器根节点，而选中整个编辑宿主会把框架自绘的
    // 占位节点一并选进去。而"第一个块级子元素就是正文段落"对各家富文本框架都成立（Slate 的
    // p[data-slate-node=element]、ProseMirror / Quill 的 p），这样本层保持站点与框架无关，
    // 不必为任何一个具体站点开专属分支。
    const doc = el.ownerDocument
    const scope = el.firstElementChild || el
    let selected = false
    try {
      const range = doc.createRange()
      range.selectNodeContents(scope)
      const selection = typeof doc.getSelection === 'function' ? doc.getSelection() : null
      if (selection) {
        selection.removeAllRanges()
        selection.addRange(range)
        selected = true
      }
    } catch {
      selected = false
    }
    if (!selected) {
      return { fieldId: action.fieldId, target: target.selector, ok: false, reason: 'text_target_selection_rejected', selector: target.selector }
    }
    // 框架的内部选区靠异步派发的 selectionchange 同步。不等它、在同一个同步块里就派发
    // beforeinput，实测框架会 preventDefault 却因内部选区仍为空而找不到落点，model 一字未动。
    // 手动派发一次即可让它同步，全程保持同步，不必把整条写入改成异步。
    // 构造器一律取自本文档的 defaultView（与上方 dispatch 同一口径），不能用脚本自己的全局：
    // 跨 document 的事件对象派发到本文档的节点上会被拒收。
    const view = doc?.defaultView
    try {
      const SelectionChangeCtor = view?.Event || globalThis.Event
      if (SelectionChangeCtor) doc.dispatchEvent(new SelectionChangeCtor('selectionchange'))
    } catch {
      // 不支持 selectionchange 的环境继续往下走，由 defaultPrevented 判定成败。
    }
    let accepted = false
    try {
      const InputEventCtor = view?.InputEvent || globalThis.InputEvent
      if (InputEventCtor) {
        const event = new InputEventCtor('beforeinput', {
          inputType: 'insertText',
          data: text,
          bubbles: true,
          cancelable: true,
          composed: true,
        })
        el.dispatchEvent(event)
        accepted = event.defaultPrevented
      }
    } catch {
      accepted = false
    }
    if (accepted) {
      // beforeinput 由框架自己消费，这里只补它常听的收尾事件。
      dispatch(el, 'change')
      dispatch(el, 'blur')
      return { fieldId: action.fieldId, target: target.selector, ok: true, channel: 'beforeinput' }
    }
    el.textContent = text
    dispatch(el, 'input')
    dispatch(el, 'change')
    dispatch(el, 'blur')
    return { fieldId: action.fieldId, target: target.selector, ok: true, channel: 'text_content' }
  }
  const results = []
  const errors = []
  for (const action of Array.isArray(arg.actions) ? arg.actions : []) {
    // 先清后写：把不属于答案、当前却处于已选中的选项取消掉，再写目标项。
    // 顺序不能颠倒——先写目标项再清理，中途的页面联动（单选互斥、上限提示）会更难判断。
    for (const target of Array.isArray(action.clearTargets) ? action.clearTargets : []) {
      try {
        const found = findTarget(target)
        if (found.error) {
          errors.push({ fieldId: action.fieldId, selector: target.selector, reason: found.error, ...(found.count !== undefined ? { count: found.count } : {}) })
          continue
        }
        const clearedResult = clearOption(found.el, action, target)
        results.push(clearedResult)
        if (clearedResult.ok === false && clearedResult.pendingVerification !== true) {
          errors.push({
            fieldId: action.fieldId,
            selector: target.selector,
            reason: clearedResult.reason || 'option_clear_failed',
          })
        }
      } catch {
        const failure = {
          fieldId: action.fieldId,
          target: target.label || target.value || target.selector,
          ok: false,
          reason: 'option_clear_exception',
          selector: target.selector,
        }
        results.push(failure)
        errors.push({
          fieldId: action.fieldId,
          selector: target.selector,
          reason: failure.reason,
        })
      }
    }
    // 代码题只写代码编辑器那个 target：代码只可能写进编辑器。同一道题若还挂着别的文本
    // 控件（0be42fc1 实测：一道编程题挂了两个 text target，代码只进 CM6 那个），把代码也
    // 塞进无关控件既污染页面，又会让随后的回读拿那个控件判失败。拿不到编辑器 target 时
    // 保持原行为（写全部），不能因为过滤而一道也不写。
    const allTargets = Array.isArray(action.targets) ? action.targets : []
    const editorTargets = allTargets.filter(target => target.monacoInput || target.codeMirrorInput)
    const writeTargets = action.type === 'code' && editorTargets.length > 0 ? editorTargets : allTargets
    for (const target of writeTargets) {
      try {
        const found = findTarget(target)
        if (found.error) {
          errors.push({ fieldId: action.fieldId, selector: target.selector, reason: found.error, ...(found.count !== undefined ? { count: found.count } : {}) })
          continue
        }
        if (target.kind === 'text' && !isEditableElement(found.el)) {
          errors.push({ fieldId: action.fieldId, selector: target.selector, reason: 'text_target_not_editable' })
          continue
        }
        const written = target.kind === 'text' ? writeText(found.el, action, target) : writeOption(found.el, action, target)
        results.push(written)
        // 自绘控件的框架状态可能异步落到 DOM；即时未变化只记为待校验观察。
        // 真正忽略点击的页面会被本 phase 后必跑的只读 verifier 判为 mismatch。
        if (written.ok === false && written.pendingVerification !== true) {
          errors.push({
            fieldId: action.fieldId,
            selector: target.selector,
            reason: written.reason || 'write_not_applied',
          })
        }
      } catch {
        const failure = {
          fieldId: action.fieldId,
          target: target.label || target.value || target.selector,
          ok: false,
          reason: 'write_exception',
          selector: target.selector,
        }
        results.push(failure)
        errors.push({
          fieldId: action.fieldId,
          selector: target.selector,
          reason: failure.reason,
        })
      }
    }
  }
  return { ok: errors.length === 0, phase: arg.phase, count: results.length, results, errors }
})(arg)`;export const GENERIC_OPTION_POINT_EXPRESSION=`((arg) => {
${SELECTION_SIGNAL_JS}
  const el = document.querySelector(String(arg && arg.selector || ''))
  if (!el) return { ok: false, reason: 'not_found' }
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
${GENERIC_STATE_SIGNATURE_JS}
  const signature = stateSignature(el)
  // 已经选中的绝不能再点：再点一次会被 toggle 反选，把刚写进去的答案抹掉，
  // 而点后 CONFIRM 又因指纹变化（选中→未选中）误判成功，静默交付错误答案。
  // 原生控件看 checked/selected/aria；自绘控件（round-button 等）这些信号全无，
  // 选中态是站点自定义 class，只能与扫描时基线做差分——current !== baseline 即已选中。
  // 注意：这里的无方向差分是刻意为之，与 VERIFY 的方向化判据不同。POINT 只用来决定
  // "要不要再点一次"，"指纹变了就别点"是安全方向（宁可漏点也不重复点导致反选）；
  // 而 VERIFY 判的是"最终选中集合是否等于答案"，必须方向化，否则清理项会被反判为选中。
  // 权威信号部分用共享判据 isSelectedNow（与 scan / FILL / VERIFY 完全同一口径）。
  const selectedSignals = isSelectedNow(el)
  const baseline = typeof (arg && arg.baseline) === 'string' ? arg.baseline : ''
  if (selectedSignals || (baseline !== '' && signature !== baseline)) {
    return { ok: false, reason: 'already_selected' }
  }
  // 必须瞬时滚动。页面若声明 scroll-behavior:smooth，默认滚动是动画，
  // 同步读到的 rect 是动画中途位置；等下一次调用真正点击时元素还在移动，
  // 坐标全部打偏（实测 datawhale 20 次点击的 y 恒为 0.5、无一命中）。
  try { el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' }) }
  catch { try { el.scrollIntoView(true) } catch {} }
  // 坐标要落在真正可点的元素上——这里的选择器是"点击目标"口径（含普通 button/a），
  // 与上面"选中态承载元素"口径不同，两者不可混用：前者要够宽才点得中，
  // 后者必须够窄才不会把"收藏"按钮的 aria-pressed 读成选项已选中。
  const inner = el.matches && el.matches('input,button,a[href],[role="radio"],[role="checkbox"],[role="option"],[role="button"]')
    ? el
    : (el.querySelector && el.querySelector('input,button,a[href],[role="radio"],[role="checkbox"],[role="option"],[role="button"]')) || el
  const rect = inner.getBoundingClientRect()
  const width = window.innerWidth || 0
  const height = window.innerHeight || 0
  if (!width || !height || rect.width <= 0 || rect.height <= 0) return { ok: false, reason: 'no_rect' }
  const x = (rect.left + rect.width / 2) / width
  const y = (rect.top + rect.height / 2) / height
  if (!(x >= 0 && x <= 1 && y >= 0 && y <= 1)) return { ok: false, reason: 'out_of_viewport' }
  // 指纹一并返回，点击后可据此就地确认是否真的选上了。覆盖子树：选中态 class
  // 常标在容器内层的 <button>，只读容器自身会永远等于基线、永远确认失败。
  return { ok: true, scaledX: x, scaledY: y, signature }
})(arg)`;export const GENERIC_OPTION_CONFIRM_EXPRESSION=`((arg) => {
  const el = document.querySelector(String(arg && arg.selector || ''))
  if (!el) return { ok: false, reason: 'not_found' }
  if (el.checked === true || el.selected === true) return { ok: true }
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
${GENERIC_STATE_SIGNATURE_JS}
  const signature = stateSignature(el)
  const before = typeof (arg && arg.signature) === 'string' ? arg.signature : ''
  return { ok: before !== '' && signature !== before, signature }
})(arg)`;export const GENERIC_TEXT_POINT_EXPRESSION=`((arg) => {
  let el
  try { el = document.querySelector(String(arg && arg.selector || '')) } catch { el = undefined }
  if (!el) return { ok: false, reason: 'target_not_found' }
  try { el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' }) }
  catch { try { el.scrollIntoView(true) } catch {} }
  const rect = el.getBoundingClientRect()
  const width = window.innerWidth || 0
  const height = window.innerHeight || 0
  if (!width || !height || rect.width <= 0 || rect.height <= 0) return { ok: false, reason: 'no_rect' }
  const x = (rect.left + rect.width / 2) / width
  const y = (rect.top + rect.height / 2) / height
  if (!(x >= 0 && x <= 1 && y >= 0 && y <= 1)) return { ok: false, reason: 'out_of_viewport' }
  return { ok: true, scaledX: x, scaledY: y }
})(arg)`;export const GENERIC_TEXT_VALUE_EXPRESSION=`((arg) => {
  let el
  try { el = document.querySelector(String(arg && arg.selector || '')) } catch { el = undefined }
  if (!el) return { ok: false, reason: 'target_not_found' }
  const value = typeof el.value === 'string' ? el.value : String(el.textContent ?? '')
  return { ok: true, value, length: value.length }
})(arg)`;export const GENERIC_STATIC_IR_VERIFY_EXPRESSION=`((arg) => {
${SELECTION_SIGNAL_JS}
${GENERIC_MONACO_MODEL_JS}
${GENERIC_CODEMIRROR_VIEW_JS}
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  // code 题的回读口径：换行与缩进就是答案本体，不能沿用 norm() 的空白折叠——那会让
  // "换行全丢的单行代码"与期望值判等，缩进变形也发现不了。只统一换行符、去行尾空白
  // 与首尾 trim；与写入前的 normalizeCodeAnswerValues 同一口径。
  const codeNorm = value => String(value ?? '')
    .replace(/\\r\\n?/g, '\\n')
    .replace(/[ \\t]+\\n/g, '\\n')
    .trim()
  // 与扫描阶段、answer-state 保持同一套指纹口径，否则基线差分会全部失真。
  // 同时覆盖祖先链与子树：选中态 class 可能标在句柄内层（datawhale 的 <button>），
  // 也可能标在父级（Ant Design checkbox 的 label.ant-checkbox-checked）。只读自身会漏判，
  // 把已作答误判为未作答，触发无谓的坐标兜底并最终误判整卷失败。
${GENERIC_STATE_SIGNATURE_JS}
${GENERIC_SIGNATURE_CLASS_TOKENS_JS}
  const targetIdentities = target => [target.value, target.label, target.text].map(norm).filter(Boolean)
  // 文本答案只允许写进真正可编辑的控件。普通 div/span 也能被 textContent 改写，
  // 但那是在破坏页面文案（还会让回读校验因为“写什么读到什么”而假通过），必须拦下。
  const isEditableElement = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    if (tag === 'textarea' || tag === 'select') return true
    if (el?.isContentEditable === true) return true
    if (String(el?.getAttribute?.('contenteditable') || '').toLowerCase() === 'true') return true
    if (tag !== 'input') return false
    const type = String(el?.getAttribute?.('type') || 'text').toLowerCase()
    return ['text', 'search', 'email', 'tel', 'url', 'number', 'password', 'date', 'time', ''].includes(type)
  }
  const elementIdentities = el => [
    el?.value,
    el?.getAttribute?.('value'),
    el?.getAttribute?.('aria-label'),
    el?.getAttribute?.('title'),
  ].map(norm).filter(Boolean)
  const elementText = el => norm([
    el?.textContent,
    el?.closest?.('label')?.textContent,
    el?.parentElement?.textContent,
  ].filter(Boolean).join(' '))
  const matchesTargetIdentity = (el, target) => {
    const identities = targetIdentities(target)
    if (identities.length === 0) return false
    const direct = elementIdentities(el)
    if (identities.some(value => direct.includes(value))) return true
    const text = elementText(el)
    return Boolean(text && identities.some(value => text === value || text.includes(value)))
  }
  // 与 FILL 侧同一口径：句柄被预渲染副本复制成多份时按布局择一。两处必须一致，
  // 否则写入点的是真身、回读读的是副本（或反之），会得出"写了没生效"的假结论。
  const isOnscreen = el => {
    try {
      const view = el?.ownerDocument?.defaultView
      // 必须沿祖先链问一遍：副本通常是整块挂在隐藏容器里，自己并不带 display:none，
      // 而元素自身的 computed display 反映不了祖先的隐藏。
      for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
        if (node.hasAttribute?.('hidden')) return false
        if (String(node.getAttribute?.('aria-hidden') || '') === 'true') return false
        const style = view?.getComputedStyle?.(node)
        if (style && (style.display === 'none' || style.visibility === 'hidden')) return false
      }
      // 布局盒在真实浏览器里是最权威的判据，但它在没有布局引擎的环境里恒非空，
      // 所以只能当补充信号放在最后，放前面会把上面整段样式判据短路掉。
      if (typeof el.getClientRects === 'function' && el.getClientRects().length === 0) return false
      return true
    } catch { return true }
  }
  const resolveMatches = (matches, target) => {
    if (matches.length === 1) return { el: matches[0] }
    // 一个都没匹配上与匹配到多份是两件完全不同的事，不能共用 selector_not_unique：
    // 前者是"读不到"（句柄随节点被 SPA 重建而整片消失），后者是"分不清"（预渲染副本）。
    // 混成一个码，上层就无法把"页面已重渲染"和"选择器有歧义"分开处理。
    if (matches.length === 0) return { error: 'target_not_found' }
    const narrowed = matches.filter(el => matchesTargetIdentity(el, target))
    if (narrowed.length === 1) return { el: narrowed[0], narrowed: true }
    for (const pool of [narrowed, matches]) {
      const onscreen = pool.filter(isOnscreen)
      if (onscreen.length === 1) return { el: onscreen[0], narrowed: true }
    }
    return { error: 'selector_not_unique', count: matches.length, narrowedCount: narrowed.length }
  }
  const readEl = target => {
    const root = target.questionSelector ? document.querySelector(target.questionSelector) : document
    if (!root) return { error: 'question_container_not_found' }
    let matches
    try { matches = [...root.querySelectorAll(target.selector)] }
    catch (error) { return { error: 'invalid_selector', message: error instanceof Error ? error.message : String(error) } }
    return resolveMatches(matches, target)
  }
  const allowedTypes = new Set((arg.schema?.fields || []).map(field => field.type))
  // 单个选项当前的状态，三态：'selected' / 'unselected' / 'unknown'（不可判定）。
  //
  // 绝不能把"不可判定"折叠成"未选中"。曾经如此：站点用 current-choice 之类未识别记号
  // 预选了一个错误选项，扫描记它 baselineSelected='unknown'，清理阶段因认不出而跳过，
  // 这里又把它读成"未选中" —— 于是目标项选上后集合比较"恰好相等"，页面上明明是
  // "正确答案 + 多余错答"却判校验通过，静默交付错答。
  //
  // 方向化规则：有权威信号以权威为准；无权威信号时只有扫描基线能提供方向，
  //   baselineSelected='false'（确定未选中）→ 指纹变了即现已选中；
  //   baselineSelected='true'（确定已选中）→ 指纹未变即仍选中；变了则不知变成什么；
  //   baselineSelected='unknown' 或缺基线 → 不可判定。
  const optionSelectionState = (el, target) => {
    const authoritative = selectedState(el)
    if (authoritative === true) return 'selected'
    if (authoritative === false) return 'unselected'
    const baseline = typeof target.baseline === 'string' ? target.baseline : ''
    if (baseline === '') return 'unknown'
    const changed = stateSignature(el) !== baseline
    if (target.baselineSelected === 'false') return changed ? 'selected' : 'unselected'
    if (target.baselineSelected === 'true') return changed ? 'unknown' : 'selected'
    return 'unknown'
  }
  // 客观题必须按"该题的完整选项集合"回读，不能只看答案命中的那几个。
  // 只读答案 target 时，页面上原先勾选、但不属于答案的多余选项完全不可见，
  // 目标项全部选中就判一致 —— 实际交付的是"正确答案 + 多余错答"，却通过了校验。
  // 取 schema 完整集合与答案 targets 的并集：前者用于发现多余已选项，后者保留原有的
  // "答案绑定到不存在的控件"这条防线（答案 target 解析失败必须报错，不能被完整集合掩盖）。
  const fieldById = new Map((arg.schema?.fields || []).map(field => [field.fieldId, field]))
  const optionTargetsFor = item => {
    const fromItem = (Array.isArray(item.domTargets) ? item.domTargets : []).filter(target => target?.kind === 'option')
    const fromSchema = (fieldById.get(item.fieldId)?.domTargets || []).filter(target => target?.kind === 'option')
    const merged = []
    const seen = new Set()
    for (const target of [...fromItem, ...fromSchema]) {
      const key = norm(target.questionSelector) + '>>' + norm(target.selector) + '>>' + norm(target.domName)
      if (seen.has(key)) continue
      seen.add(key)
      merged.push(target)
    }
    return merged
  }
  // 判据 A：写入后组内是否出现了「差异化的新增记号」。
  //
  // 为什么用横向对照而不是纵向自比：页面必须让人眼看出选了哪一项，所以「选中项与未选项
  // 存在可见差异」是产品需求强制保证成立的；而「基线还新鲜」只是偶然成立，SPA 一重渲染
  // 就不成立。纵向自比踩在偶然性上，一旦失效，方向恒定倒向「谎报未作答」。
  //
  // 只看 delta（写入后新增的 token），不是直接横向比写入后的 token，是为了不再踩一次旧坑：
  // 斑马纹 odd/even、栅格分栏 col-left/col-right、逐项 index class 都让选项天生带独有 token，
  // 直接横向比会把静息页面判成「有人选过」。这些 token 写入前后一样，delta 恒空，不干扰。
  // 组内公共 delta（整块容器换 class，导致每个选项的祖先段一起变）同样要剔除，它不指向
  // 任何单一选项。
  //
  // 成立条件是「净 delta 至少有两种取值」，即页面对组内成员区别对待了。它只能证明这道题
  // 已被页面响应，不能推断选中的是哪一项 —— 页面给正确答案也会打标记（233 网校实测：
  // 点中的错项 error、正确项 correct）。所以它只用于回答「是否已作答」，绝不用于定选中项。
  const groupContrastAfterWrite = entries => {
    const deltas = []
    for (const entry of entries) {
      if (entry.read.error) continue
      // preWriteBaseline 是重扫路径下额外携带的写入前基线；没重扫时 baseline 本身就是写入前的。
      // 两者都没有就没有「写入前」参照，判据不成立，如实返回 false。
      const before = [entry.target.preWriteBaseline, entry.target.baseline]
        .find(value => typeof value === 'string' && value !== '')
      if (before === undefined) return false
      const beforeTokens = signatureClassTokens(before)
      const delta = new Set()
      for (const token of signatureClassTokens(stateSignature(entry.read.el))) {
        if (!beforeTokens.has(token)) delta.add(token)
      }
      deltas.push(delta)
    }
    // 少于两个可读选项就没有对照组，横向判据无从成立。
    if (deltas.length < 2) return false
    let common
    for (const delta of deltas) {
      if (common === undefined) { common = new Set(delta); continue }
      for (const token of [...common]) if (!delta.has(token)) common.delete(token)
    }
    const shapes = new Set(deltas.map(delta => [...delta]
      .filter(token => !common.has(token))
      .sort()
      .join(' ')))
    return shapes.size > 1
  }
  const mismatches = []
  for (const item of Array.isArray(arg.answers?.items) ? arg.answers.items : []) {
    // code 字段可能被答案侧按 long_text/short_text 口径返回（isCompatibleAnswerType 放行），
    // 所以验证口径按 schema 字段题型定，而不是答案题型——否则 code 题会被 allowedTypes
    // 整题跳过，写入是否成功完全失去观测。
    const fieldForItem = fieldById.get(item.fieldId)
    const itemType = fieldForItem?.type || item.type
    if (!allowedTypes.has(itemType)) continue
    const isCodeAnswer = itemType === 'code'
    const expected = (Array.isArray(item.answer) ? item.answer : [item.answer])
      .map(value => isCodeAnswer ? codeNorm(value) : norm(value))
    const targets = Array.isArray(item.domTargets) ? item.domTargets : []
    if (['single', 'multiple', 'judge'].includes(item.type)) {
      const selected = []
      const unverifiable = []
      const unresolved = []
      // 先把整组选项一次读完再逐项判定：判据 A 需要同题其它选项当对照组，边读边判拿不到。
      const entries = optionTargetsFor(item).map(target => ({ target, read: readEl(target) }))
      for (const { target, read } of entries) {
        // 定位失败的选项只能算"这一项读不到"，绝不能当成"这一项未选中"。
        // 一页一题的站点在写入后重建整块 DOM，data-fb-scan 句柄随节点一起消失，
        // 该题的全部选项会同时定位失败；此前这里只把错误记进 mismatches 就继续往下比，
        // selected 恒为空集，于是必然与 expected 不等而报 option_value_mismatch —— 对外
        // 渲染成"答案未成功写入"，把"无法验证"谎报成"确定没写进去"（koolearn 实测必现）。
        if (read.error) { unresolved.push({ target: norm(target.label || target.value), reason: read.error }); continue }
        const state = optionSelectionState(read.el, target)
        if (state === 'selected') selected.push(norm(target.label || target.value))
        else if (state === 'unknown') unverifiable.push(norm(target.label || target.value))
      }
      // 判据 A 的结论随每一条不可读类 mismatch 一起上报：上层需要的不是「认不出所以放行」，
      // 而是「有正面证据说明页面已响应作答」。它不参与 selected 集合，因此不会把任何
      // 能证伪的结论掩盖成通过。
      const pageResponded = groupContrastAfterWrite(entries)
      // 有选项读不到，这道题的选中集合就是不完整的，同样不允许拿去比对答案：
      // 与 option_state_unverifiable 同一层语义，如实报不可验证，让上层降级收尾。
      if (unresolved.length > 0) {
        mismatches.push({
          fieldId: item.fieldId,
          reason: 'option_target_unresolved',
          unresolved,
          selected,
          pageResponded,
        })
        continue
      }
      // 完整选项集合里只要有一个成员状态不可判定，这道题就无法验证——绝不能把它当成
      // "未选中"再去比较集合，那样"目标项已选中"就会让比较恰好通过，把可能残留的
      // 多余预选项静默放行。如实报不可验证，让上层降级到浏览器工具用真实交互收尾。
      if (unverifiable.length > 0) {
        mismatches.push({ fieldId: item.fieldId, reason: 'option_state_unverifiable', unverifiable, selected, pageResponded })
        continue
      }
      // 精确相等：数量一致且互相包含。多一个都算不一致，绝不放行"多选了额外选项"。
      if (expected.length !== selected.length
        || expected.some(value => !selected.includes(value))
        || selected.some(value => !expected.includes(value))) {
        mismatches.push({ fieldId: item.fieldId, reason: 'option_value_mismatch', expected, selected, pageResponded })
      }
    } else {
      const textTargets = targets.filter(target => target.kind === 'text')
      // 代码题只认代码编辑器那个 target，与 FILL 同一口径：代码只可能写进编辑器，同一道题
      // 若还挂着别的文本控件，拿它们回读必然读到空而误判 mismatch（0be42fc1 实测：
      // 代码已完整落进 CM6、adapter 回读到 578 字符，VERIFY 却因另一个空控件报了
      // text_value_mismatch 而降级）。拿不到编辑器 target 时保持原行为，不能因为过滤而漏校。
      const editorTargets = textTargets.filter(target => target.monacoInput || target.codeMirrorInput)
      const verifyTargets = isCodeAnswer && editorTargets.length > 0 ? editorTargets : textTargets
      // 有答案要写、却一个可写入的文本目标都没有：扫描没能把这道题的作答框收进 domTargets
      // （腾讯问卷 wj.qq.com 简答题实测），FILL 因 targets 为空静默不写、答案被丢弃。客观题在
      // 同样情形下靠 selected 空集 != expected 报 option_value_mismatch 兜住；文本题这里过去直接
      // 跳过空循环、不产生任何 mismatch，于是整题假通过、对外谎报“已写入并通过页面校验”。
      // expected 有实际内容时必须如实报 text_target_missing，交回失败收尾去降级，绝不能静默放行。
      if (verifyTargets.length === 0 && expected.some(value => value !== '')) {
        mismatches.push({ fieldId: item.fieldId, reason: 'text_target_missing' })
        continue
      }
      for (const target of verifyTargets) {
        const read = readEl(target)
        if (read.error) { mismatches.push({ fieldId: item.fieldId, reason: read.error }); continue }
        if (!isEditableElement(read.el)) {
          mismatches.push({ fieldId: item.fieldId, reason: 'text_target_not_editable' })
          continue
        }
        // 缺失的预期值不能归一化成空字符串再和空控件比"相等"——那正是多空题少答却判
        // 通过的成因。答案里没有这个下标就直接判基数不符。
        if (target.blankIndex !== undefined && expected[target.blankIndex] === undefined) {
          mismatches.push({ fieldId: item.fieldId, reason: 'fill_blank_count_mismatch', blankIndex: target.blankIndex })
          continue
        }
        if (target.monacoInput) {
          const expectedCode = codeNorm(target.blankIndex !== undefined ? expected[target.blankIndex] : expected.join('\\n'))
          // 编辑器自己的 model 是唯一权威内容源。
          const resolved = resolveMonacoModel(read.el)
          if (resolved) {
            let actualModel
            try { actualModel = resolved.model.getValue() } catch { actualModel = undefined }
            if (codeNorm(actualModel) !== expectedCode) {
              mismatches.push({ fieldId: item.fieldId, reason: 'text_value_mismatch', expected: expectedCode, actual: codeNorm(actualModel), channel: 'monaco_model' })
            }
            continue
          }
          // 拿不到 model 时只能退回代理框：先 focus + selectAll 让编辑器把选区镜像进代理框
          // 再读值。这条路对长代码不可靠——镜像只有光标附近一段（牛客实测 287 字符只读出
          // 194），回读不一致时宁可当失败交给降级，也不能把截断的镜像当成通过。
          try {
            read.el.focus()
            document.execCommand('selectAll', false, null)
          } catch {}
          const actualCode = codeNorm('value' in read.el ? read.el.value : read.el.textContent)
          if (actualCode !== expectedCode) {
            mismatches.push({ fieldId: item.fieldId, reason: 'text_value_mismatch', expected: expectedCode, actual: actualCode, channel: 'monaco_mirror' })
          }
          continue
        }
        // CodeMirror 6 的 doc 同样是唯一权威内容源：它有虚拟滚动，长代码只渲染可见的
        // .cm-line，从 DOM 回读会读到不完整的片段而误判 mismatch（与 Monaco 代理框只留
        // 光标附近一段镜像同构）。口径跟着题型走：代码题保留换行与缩进，其余按 norm 折叠。
        const cmReadView = resolveCodeMirrorView(read.el)
        if (cmReadView) {
          const normalize = isCodeAnswer ? codeNorm : norm
          const expectedCm = normalize(target.blankIndex !== undefined ? expected[target.blankIndex] : expected.join('\\n'))
          let actualDoc
          try { actualDoc = cmReadView.state.doc.toString() } catch { actualDoc = undefined }
          const actualCm = normalize(actualDoc)
          if (actualCm !== expectedCm) {
            mismatches.push({ fieldId: item.fieldId, reason: 'text_value_mismatch', expected: expectedCm, actual: actualCm, channel: 'codemirror_view' })
          }
          continue
        }
        // 富文本编辑器把多行答案渲染成一串块级节点（Slate 每行一个 <p>），textContent 在块之间
        // 不留任何分隔符，于是两行答案回读成首尾相接的一行，norm 折叠后与期望值差一个空格而被判
        // mismatch。innerText 按渲染结果给出块级换行，正是这里需要的口径；happy-dom 等无渲染
        // 环境没有 innerText 时退回 textContent。
        const actual = norm(
          'value' in read.el
            ? read.el.value
            : (typeof read.el.innerText === 'string' ? read.el.innerText : read.el.textContent),
        )
        const expectedValue = norm(target.blankIndex !== undefined ? expected[target.blankIndex] : expected.join('\\n'))
        if (actual !== expectedValue) mismatches.push({ fieldId: item.fieldId, reason: 'text_value_mismatch', expected: expectedValue, actual })
      }
    }
  }
  return { ok: mismatches.length === 0, mismatches }
})(arg)`;export const GENERIC_TARGET_VALIDATE_EXPRESSION=`((arg) => {
${GENERIC_TARGET_SAFETY_JS}
  // 文本答案只允许写进真正可编辑的控件。普通 div/span 也能被 textContent 改写，
  // 但那是在破坏页面文案（还会让回读校验因为“写什么读到什么”而假通过），必须拦下。
  const isEditableElement = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    if (tag === 'textarea' || tag === 'select') return true
    if (el?.isContentEditable === true) return true
    if (String(el?.getAttribute?.('contenteditable') || '').toLowerCase() === 'true') return true
    if (tag !== 'input') return false
    const type = String(el?.getAttribute?.('type') || 'text').toLowerCase()
    return ['text', 'search', 'email', 'tel', 'url', 'number', 'password', 'date', 'time', ''].includes(type)
  }
  const errors = []
  const fields = Array.isArray(arg.schema?.fields) ? arg.schema.fields : []
  const seenFieldIds = new Set()
  for (const field of fields) {
    if (!field?.fieldId || seenFieldIds.has(field.fieldId)) {
      errors.push({ fieldId: field?.fieldId, reason: 'duplicate_or_empty_field_id' })
      continue
    }
    seenFieldIds.add(field.fieldId)
    for (const target of field.domTargets || []) {
      if (!target?.selector) {
        errors.push({ fieldId: field.fieldId, reason: 'missing_selector', target })
        continue
      }
      const root = target.questionSelector ? document.querySelector(target.questionSelector) : document
      if (!root) {
        errors.push({ fieldId: field.fieldId, reason: 'question_container_not_found', target })
        continue
      }
      const localMatches = qsa(root, target.selector)
      if (localMatches.error) {
        errors.push({ fieldId: field.fieldId, reason: 'invalid_selector', message: localMatches.error, target })
        continue
      }
      const globalMatches = qsa(document, target.selector)
      if (globalMatches.error) {
        errors.push({ fieldId: field.fieldId, reason: 'invalid_selector', message: globalMatches.error, target })
        continue
      }
      const matches = target.questionSelector ? localMatches : globalMatches
      const resolved = resolveMatches(matches, target)
      if (resolved.error) {
        errors.push({ fieldId: field.fieldId, reason: resolved.error, count: resolved.count, narrowedCount: resolved.narrowedCount, target })
        continue
      }
      const el = resolved.el
      if (!el || isDangerousElement(el)) {
        errors.push({ fieldId: field.fieldId, reason: 'dangerous_target', target })
        continue
      }
      // 客观题选项被判成文本题（页面用自绘控件、没有原生 input 时很常见）会让答案
      // 被"打字"进普通元素。写入前就否决，让流程快速失败并降级，而不是改坏页面。
      if (target.kind === 'text' && !isEditableElement(el)) {
        errors.push({ fieldId: field.fieldId, reason: 'text_target_not_editable', target })
      }
    }
  }
  return { ok: errors.length === 0, errors }
})(arg)`;export const GENERIC_WRITE_CAPABILITY_EXPRESSION=`((arg) => {
${SELECTION_SIGNAL_JS}
${GENERIC_TARGET_SAFETY_JS}
${GENERIC_VISIBILITY_PRIMITIVES_JS}
  const isDisabled = el => {
    if (!el) return true
    if (el.disabled === true || String(el.getAttribute?.('aria-disabled') || '').toLowerCase() === 'true') return true
    try { return el.matches?.(':disabled') === true } catch { return false }
  }
  const carriersFor = (selector, id) => {
    const candidates = qsa(document, selector)
    return Array.isArray(candidates)
      ? candidates.filter(node => norm(node.getAttribute?.('for')) === id)
      : []
  }
  const visibleCarrier = el => {
    if (isStrictlyVisible(el)) return el
    const carrier = interactionCarrier(el)
    if (carrier !== el && isStrictlyVisible(carrier)) return carrier
    const wrappingLabel = el?.closest?.('label')
    if (isStrictlyVisible(wrappingLabel)) return wrappingLabel
    const id = norm(el?.getAttribute?.('id'))
    if (id) {
      // 原生 input 被 display:none 藏起、由兄弟节点自绘皮肤的写法很常见，而皮肤不一定
      // 是 <label>：问卷星用的是 <div class="label" for="qN_M">。只认 <label> 会把整卷
      // 选项判成 TARGET_DISABLED，零可写字段。先取原生 label 再退到任意带 for 的元素，
      // 两级都要求唯一命中，避免把无关文案当成承载。
      const nativeLabels = carriersFor('label', id)
      const carriers = nativeLabels.length > 0 ? nativeLabels : carriersFor('[for]', id)
      if (carriers.length === 1 && isStrictlyVisible(carriers[0])) return carriers[0]
    }
    return undefined
  }
  const isSupportedTextElement = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    if (tag === 'textarea') return true
    if (el?.isContentEditable === true || String(el?.getAttribute?.('contenteditable') || '').toLowerCase() === 'true') return true
    if (tag !== 'input') return false
    const type = String(el.getAttribute?.('type') || 'text').toLowerCase()
    return ['text', 'search', 'tel', 'url', 'number', 'date', 'time', ''].includes(type)
  }
  const failure = (field, reasonCode, reason) => ({
    ...(typeof field?.fieldId === 'string' && field.fieldId ? { fieldId: field.fieldId } : {}),
    ...(Number.isSafeInteger(field?.displayNo) ? { displayNo: field.displayNo } : {}),
    stage: 'preflight',
    reasonCode,
    reason,
    attempted: false,
    continuation: 'blocked',
  })
  const resolveTarget = target => {
    if (!target?.selector) return { reasonCode: 'TARGET_MISSING', reason: '目标缺少可用 selector' }
    let root = document
    if (target.questionSelector) {
      const roots = qsa(document, target.questionSelector)
      if (!Array.isArray(roots) || roots.length === 0) return { reasonCode: 'TARGET_MISSING', reason: '题目容器不存在' }
      if (roots.length !== 1) return { reasonCode: 'TARGET_AMBIGUOUS', reason: '题目容器无法唯一定位' }
      root = roots[0]
    }
    const matches = qsa(root, target.selector)
    if (!Array.isArray(matches) || matches.length === 0) return { reasonCode: 'TARGET_MISSING', reason: '写入目标不存在' }
    if (matches.length !== 1) return { reasonCode: 'TARGET_AMBIGUOUS', reason: '写入目标无法唯一定位' }
    return { el: matches[0] }
  }

  const writableFieldIds = []
  const failures = []
  for (const field of Array.isArray(arg?.schema?.fields) ? arg.schema.fields : []) {
    const targets = Array.isArray(field?.domTargets) ? field.domTargets : []
    if (!field?.fieldId || targets.length === 0) {
      failures.push(failure(field, 'TARGET_MISSING', '该题没有可定位的写入目标'))
      continue
    }
    const objective = ['single', 'multiple', 'judge'].includes(field.type)
    let blocked
    for (const target of targets) {
      const resolved = resolveTarget(target)
      if (!resolved.el) { blocked = resolved; break }
      const el = resolved.el
      if (isDangerousElement(el)) {
        blocked = { reasonCode: 'WRITE_MECHANISM_UNAVAILABLE', reason: '目标属于危险或导航控件' }
        break
      }
      const visible = visibleCarrier(el)
      if (isDisabled(el) || !visible || isDisabled(visible)) {
        blocked = { reasonCode: 'TARGET_DISABLED', reason: '目标当前不可见、禁用或不可交互' }
        break
      }
      const interaction = interactionCarrier(el)
      // 外层 target、可见代理与实际交互承载可能是三个不同节点。内层承载一旦禁用，
      // 可见外壳或 label 不能把它复活；无承载则留给机制检查，不把 undefined 误报为禁用。
      if (interaction && isDisabled(interaction)) {
        blocked = { reasonCode: 'TARGET_DISABLED', reason: '目标的实际交互控件已禁用' }
        break
      }
      if (objective) {
        if (!interaction) {
          blocked = { reasonCode: 'WRITE_MECHANISM_UNAVAILABLE', reason: '选项没有明确的交互机制' }
          break
        }
        const authoritative = selectedState(el)
        if (authoritative === 'mixed'
          || (authoritative === undefined
            && (target.baselineSelected !== 'false'
              || typeof target.baseline !== 'string' || target.baseline === ''))) {
          blocked = { reasonCode: 'SELECTION_STATE_UNVERIFIABLE', reason: '选项状态无法可靠读取' }
          break
        }
      } else {
        if (target.kind !== 'text' || !isSupportedTextElement(el)) {
          blocked = { reasonCode: 'WRITE_MECHANISM_UNAVAILABLE', reason: '文本控件类型不受支持' }
          break
        }
        if (el.readOnly === true || el.hasAttribute?.('readonly')) {
          blocked = { reasonCode: 'TARGET_DISABLED', reason: '文本控件为只读状态' }
          break
        }
      }
    }
    if (blocked) failures.push(failure(field, blocked.reasonCode, blocked.reason))
    else writableFieldIds.push(field.fieldId)
  }
  return { ok: failures.length === 0, writableFieldIds, failures }
})(arg)`;export const GENERIC_MULTIPLE_COMMIT_PENDING_EXPRESSION=`((arg) => {
${GENERIC_TARGET_SAFETY_JS}
  // 命中「提交答案」类正面词才算单题提交动作。
  const COMMIT_TEXT_RE = /(提交答案|确认答案|确定答案|提交|确认|确定|submit|confirm)/i
  // 整卷交卷 / 翻页 / 导航 / 查看解析类控件绝不能当成单题提交，命中即排除。
  const EXCLUDE_TEXT_RE = /(交卷|试卷|下一|上一|下页|上页|返回|结束|重新|重做|查看|解析|收藏|报错|纠错|全部|清空|next|prev|previous|back|finish|review)/i
  const isClickable = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    const role = String(el?.getAttribute?.('role') || '').toLowerCase()
    if (tag === 'a' || tag === 'button' || role === 'button') return true
    if (tag === 'input') return ['button', 'submit'].includes(String(el.getAttribute?.('type') || '').toLowerCase())
    if (el?.hasAttribute?.('onclick')) return true
    try {
      const style = el?.ownerDocument?.defaultView?.getComputedStyle?.(el)
      if (style?.cursor === 'pointer') return true
    } catch {}
    return false
  }
  const resolveOne = target => {
    if (!target?.selector) return undefined
    let root = document
    if (target.questionSelector) {
      const roots = qsa(document, target.questionSelector)
      if (!Array.isArray(roots) || roots.length !== 1) return undefined
      root = roots[0]
    }
    const matches = qsa(root, target.selector)
    if (!Array.isArray(matches) || matches.length === 0) return undefined
    return matches[0]
  }
  // 一组选项元素的最近公共祖先即选项组（如 dl.sub-answer）；提交按钮通常是该组的兄弟，
  // 挂在再上一层的题目容器里，所以搜索范围取选项组的 parentElement、并排除选项组本身。
  const commonAncestor = els => {
    const list = els.filter(Boolean)
    if (list.length === 0) return undefined
    let ancestor = list[0]
    for (const el of list.slice(1)) {
      const chain = new Set()
      for (let n = ancestor; n; n = n.parentElement) chain.add(n)
      let cur = el
      while (cur && !chain.has(cur)) cur = cur.parentElement
      if (!cur) return undefined
      ancestor = cur
    }
    return ancestor
  }
  const pending = []
  for (const field of Array.isArray(arg?.fields) ? arg.fields : []) {
    const targets = Array.isArray(field?.targets) ? field.targets : []
    const els = targets.map(resolveOne).filter(Boolean)
    if (els.length === 0) continue
    const group = commonAncestor(els)
    const container = group?.parentElement
    if (!container) continue
    const controls = qsa(container, 'a,button,input,[role="button"],[onclick]')
    if (!Array.isArray(controls)) continue
    const hit = controls.some(el => {
      if (group && (el === group || group.contains(el))) return false
      if (!isOnscreen(el) || !isClickable(el)) return false
      const text = norm(el.textContent || el.getAttribute?.('value') || el.getAttribute?.('aria-label') || el.getAttribute?.('title'))
      if (!text || !COMMIT_TEXT_RE.test(text) || EXCLUDE_TEXT_RE.test(text)) return false
      return true
    })
    if (hit && typeof field?.fieldId === 'string' && field.fieldId) pending.push(field.fieldId)
  }
  return { pending }
})(arg)`;