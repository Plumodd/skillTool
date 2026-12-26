export const SIEREDU_PROBE_EXPRESSION=`(() => {
  const validHost = location.hostname === 'sieredu.com' || location.hostname.endsWith('.sieredu.com')
  const ready = document.querySelector('.topicL_List') && document.querySelector('.questionContent') && document.querySelector('.cardList')
  return { pageKind: validHost && ready ? 'sieredu_type_batched_exam' : 'unsupported', title: document.title }
})()`;export const SIEREDU_SCAN_EXPRESSION=`(() => {
  const norm = v => String(v || '').replace(/\\s+/g, ' ').trim()
  const root = document.querySelector('.topicL_List')
  const items = root ? [...root.querySelectorAll('.el-collapse-item')] : []
  const sections = items.map((item, sectionIndex) => {
    const title = norm(item.querySelector('.el-collapse-item__header')?.textContent)
    const cards = [...item.querySelectorAll('.cardList')].map((card, cardIndex) => ({
      cardIndex, displayNo: norm(card.textContent), answered: card.classList.contains('yida') || /yida|answered/.test(card.className),
    })).filter(card => card.displayNo)
    const required = /必答|单项选择题|多项选择题|判断题|不定项/.test(title) && !/选答/.test(title)
    const optional = /选答/.test(title)
    // 选答区同一题型标题可能在多处出现；去掉题号/题数后作为互斥组键，
    // 既不会把每个分区误当独立选择，也不会跨不同选答题型混在一起。
    const optionalGroupKey = norm(title.replace(/[（(].*?[）)]/g, '').replace(/第?d+[题小]?/g, '').replace(/s+/g, ''))
    const kind = /判断/.test(title) ? 'judge' : /多项/.test(title) ? 'multiple' : /不定项/.test(title) ? 'indeterminate' : /案例/.test(title) ? 'case' : 'single'
    return { sectionId: kind + ':' + sectionIndex, sectionIndex, title, kind, required, optional, exclusiveGroup: optional ? 'optional:' + (optionalGroupKey || kind) : undefined, cards }
  }).filter(section => section.cards.length)
  return { platform: 'sieredu', pageKind: 'sieredu_type_batched_exam', title: norm(document.title), url: location.href, sections }
})()`;export const SIEREDU_ACTIVATE_CARD_EXPRESSION=`((arg) => {
  const section = document.querySelectorAll('.topicL_List .el-collapse-item')[arg.sectionIndex]
  const card = section?.querySelectorAll('.cardList')[arg.cardIndex]
  if (!card) return { ok: false, reason: 'card_not_found' }
  // 不能只依赖浏览器当前的历史选中态：每张左侧题号卡都必须显式触发一次真实的点击序列。
  // 部分页面把事件绑定在卡片内部按钮/链接上，优先命中该交互节点，同时保留向卡片冒泡。
  const target = card.querySelector('button,[role="button"],a') || card
  target.scrollIntoView?.({ block: 'nearest', inline: 'nearest' })
  for (const type of ['mousedown', 'mouseup']) {
    const event = typeof MouseEvent === 'function'
      ? new MouseEvent(type, { bubbles: true, cancelable: true })
      : new Event(type, { bubbles: true, cancelable: true })
    target.dispatchEvent(event)
  }
  target.click()
  return { ok: true, sectionIndex: arg.sectionIndex, cardIndex: arg.cardIndex }
})(arg)`;export const SIEREDU_READ_CURRENT_EXPRESSION=`((arg) => {
  const norm = v => String(v || '').replace(/\\s+/g, ' ').trim()
  const content = document.querySelector('.questionContent')
  if (!content) return { ok: false, reason: 'question_not_found' }
  const sectionItems = [...document.querySelectorAll('.topicL_List .el-collapse-item')]
  const activeCards = sectionItems.flatMap((section, sectionIndex) => [...section.querySelectorAll('.cardList')].map((card, cardIndex) => ({
    sectionIndex, cardIndex, displayNo: norm(card.textContent), active: card.classList.contains('isactive') || card.classList.contains('is-active') || card.classList.contains('active') || card.classList.contains('current') || card.getAttribute('aria-current') === 'true',
  }))).filter(card => card.active)
  // 切换题型后页面可能保留上一题型的激活样式。调用方会按目标卡在 activeCards 中精确匹配，
  // 不能把 DOM 最后一个历史选中卡当作本轮当前题。
  const activeCard = activeCards.at(-1)
  const material = norm(content.querySelector('.questionTitle.h100s,.questionTitleBox .questionTitle')?.textContent)
  const tabs = [...content.querySelectorAll('.tabListBox .tabList')]
  const activeTab = Math.max(0, tabs.findIndex(tab => tab.classList.contains('active')))
  const options = [...content.querySelectorAll('.questionOptionMap label.el-radio,.questionOptionMap label.el-checkbox')].map((label, index) => {
    const input = label.querySelector('input'); const key = norm(label.querySelector('.key')?.textContent) || String.fromCharCode(65 + index)
    const text = norm(label.textContent).replace(new RegExp('^' + key), '').trim()
    return { label: key, value: norm(input?.value) || key, text }
  })
  const editor = content.querySelector('[contenteditable="true"].tiptap,.ProseMirror[contenteditable="true"]')
  const titleNodes = [...content.querySelectorAll('.questionTitle')]
  const title = norm((titleNodes.at(-1)?.textContent) || content.querySelector('.questionNum')?.parentElement?.textContent || '')
  const hasImage = Boolean(content.querySelector('img'))
  const type = editor ? 'long_text' : content.querySelector('.questionOptionMap input[type="checkbox"]') ? 'multiple' : 'single'
  return { ok: Boolean(title || options.length || editor), title, material, options, type, tabCount: tabs.length, activeTab, activeCard, activeCards, hasImage, editor: Boolean(editor), fingerprint: norm([activeCard?.sectionIndex, activeCard?.cardIndex, title, material, options.map(o => o.label + ':' + o.text).join('|'), activeTab].join('\\n')) }
})(arg)`;export const SIEREDU_FILL_EXPRESSION=`((arg) => {
  const content = document.querySelector('.questionContent'); if (!content) return { ok: false, reason: 'question_not_found' }
  const values = new Set((Array.isArray(arg.answer) ? arg.answer : [arg.answer]).map(String))
  const controls = [...content.querySelectorAll('.questionOptionMap label.el-radio,.questionOptionMap label.el-checkbox')]
  if (arg.type === 'long_text') {
    const editor = content.querySelector('[contenteditable="true"].tiptap,.ProseMirror[contenteditable="true"]')
    if (!editor) return { ok: false, reason: 'editor_not_found' }
    // 浏览器 evaluate 沙箱不能调用页面原生输入通道，直接设置 textContent 又会绕过
    // Tiptap/ProseMirror 事务，导致 onUpdate 不会向外层 v-model 回传答案。由 adapter
    // 先真实点击选中这一个 contenteditable，再通过 browser_type 输入。输入完成后还要
    // 触发失焦：斯尔考试页只会在 Tiptap 的 blur 回调中把该题标为已答；这不是粘贴行为。
    return { ok: true, mode: 'native_browser_click_and_type_required' }
  }
  let matched = 0
  for (const label of controls) { const input = label.querySelector('input'); const key = String(input?.value || label.querySelector('.key')?.textContent || '').trim(); const desired = values.has(key) || values.has(String(label.querySelector('.key')?.textContent || '').trim()); if (input?.checked !== desired) label.click(); if (desired) matched += 1 }
  return { ok: matched === values.size, matched }
})(arg)`;export const SIEREDU_CLEAR_EXPRESSION=`(() => {
  const content = document.querySelector('.questionContent'); if (!content) return { ok: false, reason: 'question_not_found' }
  const editor = content.querySelector('[contenteditable="true"].tiptap,.ProseMirror[contenteditable="true"]')
  if (editor) return { ok: true, mode: 'native_browser_clear_required' }
  const controls = [...content.querySelectorAll('.questionOptionMap input[type="radio"],.questionOptionMap input[type="checkbox"]')]
  if (controls.length === 0) return { ok: false, reason: 'answer_control_not_found' }
  const dispatch = input => {
    for (const type of ['input', 'change', 'blur']) {
      try { input.dispatchEvent(new Event(type, { bubbles: true })) } catch {}
    }
  }
  for (const input of controls) {
    try {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'checked')?.set
      if (setter) setter.call(input, false)
      else input.checked = false
      input.removeAttribute('checked')
      input.closest('label')?.classList.remove('is-checked', 'checked', 'selected', 'active')
      dispatch(input)
    } catch { return { ok: false, reason: 'answer_clear_failed' } }
  }
  return { ok: controls.every(input => input.checked !== true), mode: 'objective', controlCount: controls.length }
})()`;export const SIEREDU_COMMIT_LONG_TEXT_EXPRESSION=`(() => {
  const content = document.querySelector('.questionContent'); if (!content) return { ok: false, reason: 'question_not_found' }
  const editor = content.querySelector('[contenteditable="true"].tiptap,.ProseMirror[contenteditable="true"]')
  if (!editor) return { ok: false, reason: 'editor_not_found' }
  editor.blur()
  return { ok: document.activeElement !== editor, mode: 'native_editor_blur' }
})()`;export const SIEREDU_VERIFY_EXPRESSION=`((arg) => {
  const norm = value => String(value || '').replace(/\\s+/g, ' ').trim()
  const content = document.querySelector('.questionContent'); if (!content) return { ok: false, reason: 'question_not_found' }
  const card = Number.isInteger(arg.sectionIndex) && Number.isInteger(arg.cardIndex)
    ? document.querySelectorAll('.topicL_List .el-collapse-item')[arg.sectionIndex]?.querySelectorAll('.cardList')[arg.cardIndex]
    : undefined
  const cardAnswered = card ? (card.classList.contains('yida') || /(?:^|\\s)(?:yida|answered)(?:\\s|$)/.test(card.className)) : undefined
  const persisted = !arg.requireCardAnswered || cardAnswered === true
  if (arg.type === 'long_text') {
    const editor = content.querySelector('[contenteditable="true"].tiptap,.ProseMirror[contenteditable="true"]')
    const contentMatches = Boolean(editor && String(editor.textContent || '').trim() === String(arg.answer || '').trim())
    return { ok: contentMatches && persisted, contentMatches, cardAnswered }
  }
  const options = [...content.querySelectorAll('.questionOptionMap label.el-radio,.questionOptionMap label.el-checkbox')].map((label, index) => {
    const input = label.querySelector('input')
    const optionLabel = norm(label.querySelector('.key')?.textContent) || String.fromCharCode(65 + index)
    return { label: optionLabel, value: String(input?.value || optionLabel) }
  })
  // LLM 答案使用 A/B 等显示标签；页面控件可能使用 102 等内部 value。
  // 写入和校验必须走同一映射，否则已正确勾选也会被误报为失败。
  const normalizeExpectedValue = answer => {
    const requested = String(answer).trim()
    const option = options.find(item => item.label === requested || item.value === requested)
    return option ? option.value : requested
  }
  const actual = [...content.querySelectorAll('.questionOptionMap input:checked')].map(input => String(input.value)).sort()
  const expected = (Array.isArray(arg.answer) ? arg.answer : [arg.answer]).map(normalizeExpectedValue).sort()
  const contentMatches = actual.join('|') === expected.join('|')
  return { ok: contentMatches && persisted, contentMatches, cardAnswered, actual, expected }
})(arg)`;