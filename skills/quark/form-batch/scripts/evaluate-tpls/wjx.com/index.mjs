import{PERSONAL_CHOICE_LABEL_RUNTIME}from"../../utils/personal-info-labels.mjs";function createWjxOptionFillExpression(actionListName,resultKey){return`((arg) => {
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const makeEvent = type => {
    try {
      if ((type === 'input' || type === 'beforeinput') && typeof window.InputEvent === 'function') {
        return new window.InputEvent(type, { bubbles: true, inputType: 'insertText' })
      }
      if (typeof window.Event === 'function') return new window.Event(type, { bubbles: true, cancelable: true })
    } catch {}
    try {
      const event = document.createEvent('Event')
      event.initEvent(type, true, true)
      return event
    } catch {
      return undefined
    }
  }
  const makeMouseEvent = type => {
    try {
      if (typeof window.MouseEvent === 'function') {
        return new window.MouseEvent(type, { bubbles: true, cancelable: true, view: window })
      }
    } catch {}
    try {
      const event = document.createEvent('MouseEvents')
      event.initMouseEvent(type, true, true, window, 1, 0, 0, 0, 0, false, false, false, false, 0, null)
      return event
    } catch {
      return makeEvent(type)
    }
  }
  const dispatch = el => {
    for (const type of ['beforeinput', 'input', 'change', 'keyup', 'blur']) {
      const event = makeEvent(type)
      if (event) el.dispatchEvent(event)
    }
  }
  const readHead = el => {
    const ownText = norm([...el.childNodes].filter(node => node.nodeType === 3).map(node => node.textContent).join(' '))
    const childHeadText = [...el.children].map(child => norm(child.textContent)).find(text => /^\\*?\\s*\\d{1,3}[.、]\\s*/.test(text))
    const raw = ownText || childHeadText || norm(el.textContent)
    const match = raw.match(/^\\*?\\s*(\\d{1,3})[.、]\\s*.+$/)
    return match ? Number(match[1]) : undefined
  }
  const findQuestionContainer = displayNo => [...document.querySelectorAll('div,li,section,article')].find(el => {
    if (readHead(el) !== Number(displayNo)) return false
    return ![...el.children].some(child => readHead(child) === Number(displayNo))
  })
  const parseOption = value => {
    const match = norm(value).match(/^\\(?([A-Z])\\)?[).、]?\\s*(.+)$/)
    return match ? { label: match[1], text: norm(match[2]) } : undefined
  }
  const findRenderedOption = (container, value) => {
    const normalizedValue = norm(value)
    return [...container.querySelectorAll('label,li,div,span')]
      .filter(el => {
        const option = parseOption(el.textContent)
        if (!option) return false
        if ([...el.children].some(child => parseOption(child.textContent)?.label === option.label)) return false
        return option.label === normalizedValue || option.text === normalizedValue
      })[0]
  }
  const optionKeyFromIndex = index => String.fromCharCode(65 + index)
  const readInputOptionText = input => {
    const root = input.closest('.ui-radio,.ui-checkbox,label,li,.option,.item') || input.parentElement
    return norm(root?.textContent || input.getAttribute('aria-label') || '')
  }
  const optionMatches = (input, index, wanted, options) => {
    const label = optionKeyFromIndex(index)
    const option = (options || []).find(item => norm(item.value) === norm(input.value)) || (options || [])[index] || {}
    const normalizedWanted = norm(wanted)
    const knownValues = new Set((options || []).map(item => norm(item.value)).filter(Boolean))
    const knownLabels = new Set((options || []).map(item => norm(item.label)).filter(Boolean))
    if (knownValues.has(normalizedWanted)) {
      return norm(input.value) === normalizedWanted || norm(option.value) === normalizedWanted
    }
    if (knownLabels.has(normalizedWanted)) {
      return norm(label) === normalizedWanted || norm(option.label) === normalizedWanted
    }
    const optionText = readInputOptionText(input)
      .replace(/^\\(?[A-Z]\\)?[).、]?\\s*/, '')
    const candidates = [
      input.value,
      label,
      option.label,
      option.value,
      option.text,
      optionText,
    ].map(norm).filter(Boolean)
    return candidates.includes(normalizedWanted)
  }
  const fireMouse = el => {
    for (const type of ['mousedown', 'mouseup', 'click']) {
      const event = makeMouseEvent(type)
      if (event) {
        el.dispatchEvent(event)
      } else if (type === 'click') {
        try { el.click?.() } catch {}
      }
    }
  }
  const setVisualSelected = (input, selected) => {
    const optionRoot = input.closest('.ui-radio,.ui-checkbox') || input.parentElement
    const marker = input.nextElementSibling || optionRoot?.querySelector('.jqradio,.jqcheck')
    const targets = [marker, optionRoot].filter(Boolean)
    const setClass = (target, className, enabled) => {
      try {
        if (typeof target.classList?.toggle === 'function') {
          target.classList.toggle(className, enabled)
          return
        }
      } catch {}
      const parts = new Set(String(target.className || '').split(/\\s+/).filter(Boolean))
      if (enabled) parts.add(className)
      else parts.delete(className)
      try { target.className = [...parts].join(' ') } catch {}
    }
    for (const target of targets) {
      for (const className of ['jqchecked', 'checked', 'selected', 'on', 'active']) {
        setClass(target, className, selected)
      }
    }
    try {
      if (typeof input.toggleAttribute === 'function') input.toggleAttribute('checked', selected)
      else if (selected) input.setAttribute('checked', 'checked')
      else input.removeAttribute('checked')
    } catch {}
  }
  const setInputChecked = (input, selected) => {
    try {
      const proto = Object.getPrototypeOf(input)
      const setter = Object.getOwnPropertyDescriptor(proto, 'checked')?.set
      if (setter) setter.call(input, Boolean(selected))
      else input.checked = Boolean(selected)
    } catch {
      try { input.setAttribute('checked', selected ? 'checked' : '') } catch {}
    }
    if (!selected) {
      try { input.removeAttribute('checked') } catch {}
    }
  }
  const setObjectiveControl = (input, selected) => {
    input.scrollIntoView?.({ block: 'center', inline: 'nearest' })
    const root = input.closest('.ui-radio,.ui-checkbox') || input.parentElement
    const marker = input.nextElementSibling || root?.querySelector('.jqradio,.jqcheck')
    const label = root?.querySelector('[for="' + CSS.escape(input.id || '') + '"],.label')
    const clickable = label || root || marker || input
    if (selected) {
      try { clickable?.click?.() } catch {}
      if (!input.checked) {
        if (label) fireMouse(label)
        if (marker) fireMouse(marker)
        fireMouse(input)
      }
    }
    setInputChecked(input, Boolean(selected))
    setVisualSelected(input, Boolean(selected))
    dispatch(input)
  }
  const result = { ${resultKey}: [] }
  for (const action of arg.plan.${actionListName} || []) {
    const values = new Set(action.values.map(String))
    const inputs = [...document.querySelectorAll('input[name="' + CSS.escape(action.domName) + '"]')]
    let clicked = 0
    for (const [index, input] of inputs.entries()) {
      const selected = [...values].some(value => optionMatches(input, index, value, action.options))
      if (!selected && input.type === 'radio') setObjectiveControl(input, false)
      if (!selected && input.type === 'checkbox' && values.size > 0) setObjectiveControl(input, false)
      if (!selected) continue
      setObjectiveControl(input, true)
      clicked += 1
    }
    if (clicked === 0 && action.displayNo) {
      const container = findQuestionContainer(action.displayNo)
      for (const value of values) {
        const option = container ? findRenderedOption(container, value) : undefined
        const target = option?.querySelector('a,input,[role=radio],[role=checkbox]') || option
        if (!target) continue
        fireMouse(target)
        clicked += 1
      }
    }
    result.${resultKey}.push({
      fieldId: action.fieldId,
      clicked,
      selected: [...document.querySelectorAll('input[name="' + CSS.escape(action.domName) + '"]:checked')].map(input => String(input.value)).sort(),
      selectedLabels: [...document.querySelectorAll('input[name="' + CSS.escape(action.domName) + '"]')]
        .map((input, index) => {
          if (!input.checked) return undefined
          const option = (action.options || []).find(item => norm(item.value) === norm(input.value)) || (action.options || [])[index] || {}
          return norm(option.label || optionKeyFromIndex(index))
        })
        .filter(Boolean)
        .sort(),
    })
  }
  return result
})(arg)`}export const WJX_CHOICE_FILL_EXPRESSION=createWjxOptionFillExpression("choiceActions","choice");export const WJX_JUDGE_FILL_EXPRESSION=createWjxOptionFillExpression("judgeActions","judge");function createWjxTextFillExpression(actionListName,resultKey){return`((arg) => {
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const makeEvent = type => {
    try {
      if ((type === 'input' || type === 'beforeinput') && typeof window.InputEvent === 'function') {
        return new window.InputEvent(type, { bubbles: true, inputType: 'insertText' })
      }
      if (typeof window.Event === 'function') return new window.Event(type, { bubbles: true, cancelable: true })
    } catch {}
    try {
      const event = document.createEvent('Event')
      event.initEvent(type, true, true)
      return event
    } catch {
      return undefined
    }
  }
  const dispatch = (el, types = ['beforeinput', 'input', 'change', 'keyup', 'blur']) => {
    for (const type of types) {
      const event = makeEvent(type)
      if (event) el.dispatchEvent(event)
    }
  }
  const setNativeValue = (el, value) => {
    const text = String(value || '')
    const proto = Object.getPrototypeOf(el)
    const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set
    if (setter) setter.call(el, text)
    else el.value = text
    if (el.tagName === 'TEXTAREA') el.textContent = text
    else el.setAttribute('value', text)
    return el.value
  }
  const setControlValue = (el, value) => {
    const text = String(value || '')
    el.scrollIntoView?.({ block: 'center', inline: 'nearest' })
    el.focus?.()
    setNativeValue(el, text)
    if (window.jQuery) {
      try { window.jQuery(el).val(text).trigger('input').trigger('change').trigger('blur') } catch {}
    }
    dispatch(el)
    el.blur?.()
    return el.value
  }
  const findWjxVisibleBlank = el => {
    const direct = el.nextElementSibling
    if (direct?.matches?.('label.textEdit')) {
      const text = direct.querySelector('.textCont[contenteditable],.textCont')
      if (text) return text
    }
    const byFor = el.id ? document.querySelector('label.textEdit[for="' + CSS.escape(el.id) + '"] .textCont') : undefined
    if (byFor) return byFor
    return undefined
  }
  const setVisibleBlankValue = (el, value) => {
    const visible = findWjxVisibleBlank(el)
    if (!visible) return undefined
    const text = String(value || '')
    visible.scrollIntoView?.({ block: 'center', inline: 'nearest' })
    visible.focus?.()
    visible.textContent = text
    dispatch(visible, ['input', 'change', 'keyup'])
    if (window.jQuery) {
      try { window.jQuery(visible).text(text).trigger('input').trigger('change').trigger('keyup') } catch {}
    }
    visible.blur?.()
    setNativeValue(el, text)
    return visible.textContent || ''
  }
  const result = { ${resultKey}: [] }
  for (const action of arg.plan.${actionListName} || []) {
    const values = Array.isArray(action.value) ? action.value : [action.value]
    const blankSelectors = (action.blanks || []).map(blank => 'input[name="' + CSS.escape(blank.name) + '"],textarea[name="' + CSS.escape(blank.name) + '"]')
    const fields = blankSelectors.length ? blankSelectors.flatMap(selector => [...document.querySelectorAll(selector)]) : [...document.querySelectorAll('textarea[name="' + CSS.escape(action.domName) + '"],input[name="' + CSS.escape(action.domName) + '"]')]
    const written = fields.map((el, index) => {
      const expected = values[index] || values[0] || ''
      // WJX gap-fill validation needs both the hidden input and visible contenteditable span.
      const value = setControlValue(el, expected)
      const visibleValue = setVisibleBlankValue(el, expected)
      const finalValue = visibleValue === undefined ? value : setNativeValue(el, expected)
      return {
        name: el.getAttribute('name') || '',
        tag: el.tagName.toLowerCase(),
        actualLength: String(finalValue || '').length,
        ...(visibleValue === undefined ? {} : {
          visibleLength: String(visibleValue || '').length,
          visiblePreview: norm(visibleValue).slice(0, 80),
        }),
      }
    })
    result.${resultKey}.push({
      fieldId: action.fieldId,
      domName: action.domName,
      typed: fields.length,
      ...(fields.length === 0 ? { reason: 'text_control_not_found_by_dom_name' } : {}),
      controls: written,
      actualLength: written.reduce((sum, item) => sum + item.actualLength, 0),
    })
  }
  return result
})(arg)`}export const WJX_FILL_BLANK_EXPRESSION=createWjxTextFillExpression("fillBlankActions","fillBlank");export const WJX_TEXT_ANSWER_FILL_EXPRESSION=createWjxTextFillExpression("textAnswerActions","textAnswer");export const WJX_PAGED_EXAM_STATE_EXPRESSION=`((arg) => {
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const isVisible = el => {
    if (!el) return false
    for (let current = el; current; current = current.parentElement) {
      if (current.hidden) return false
      const inline = current.style || {}
      if (inline.display === 'none' || inline.visibility === 'hidden') return false
      try {
        const style = window.getComputedStyle?.(current)
        if (style?.display === 'none' || style?.visibility === 'hidden') return false
      } catch {}
    }
    return true
  }
  const allPageIds = [...document.querySelectorAll('fieldset[id]')]
    .map(el => String(el.id || ''))
    .filter(Boolean)
  const visibleFieldsets = [...document.querySelectorAll('fieldset[id]')]
    .filter(isVisible)
    .map(el => String(el.id || ''))
    .filter(Boolean)
  const fieldLabel = field => norm(field.title || field.label || field.domName || field.id || field.fieldId)
  const findContainer = field => {
    if (field.selectors?.container) {
      try {
        const bySelector = document.querySelector(field.selectors.container)
        if (bySelector) return bySelector
      } catch {}
    }
    if (field.topic) {
      const byTopic = document.querySelector('.field[topic="' + CSS.escape(String(field.topic)) + '"],.ui-field-contain[topic="' + CSS.escape(String(field.topic)) + '"]')
      if (byTopic) return byTopic
    }
    const domName = norm(field.domName || field.selectors?.inputName)
    if (!domName) return undefined
    const control = document.querySelector('input[name="' + CSS.escape(domName) + '"],textarea[name="' + CSS.escape(domName) + '"],select[name="' + CSS.escape(domName) + '"]')
    return control?.closest?.('.field,.ui-field-contain,.fieldcontain,.field-label') || control
  }
  const readControls = container => [...(container ? container.querySelectorAll('input,textarea,select') : [])]
    .filter(el => {
      const type = norm(el.getAttribute('type')).toLowerCase()
      return !['hidden','button','submit','reset','radio','checkbox'].includes(type)
    })
  const requiredProfileFields = (Array.isArray(arg.profileFields) ? arg.profileFields : (arg.schema?.fields || []))
    .filter(field => ['profile_text','profile_select'].includes(field.type) && field.required)
  const pendingProfile = requiredProfileFields.flatMap(field => {
    const container = findContainer(field)
    const controls = readControls(container)
    const pending = controls.length === 0 || controls.some(el => !norm(el.value || el.textContent))
    return pending ? [{ fieldId: field.fieldId, label: fieldLabel(field) }] : []
  })
  const progressText = /^(?:(?:保存|提交)?(?:并)?(?:进入)?下一(?:页|题|步)|继续(?:答题|考试|填写)?|开始(?:答题|考试|测验|问卷)|进入(?:答题页?|考试|问卷))(?:\\s*[>›»→])?$/
  const nextActions = [...document.querySelectorAll('a,button,input[type="button"],input[type="submit"],[role="button"]')]
    .filter(isVisible)
    .filter(el => progressText.test(norm(el.tagName === 'INPUT'
      ? el.value
      : (el.textContent || el.getAttribute('aria-label') || el.getAttribute('title')))))
    .filter(el => !el.disabled && el.getAttribute('aria-disabled') !== 'true')
  return {
    allPageIds,
    visiblePageIds: visibleFieldsets,
    currentPageId: visibleFieldsets.length === 1 ? visibleFieldsets[0] : '',
    currentPageIndex: visibleFieldsets.length === 1 ? allPageIds.indexOf(visibleFieldsets[0]) : -1,
    visiblePageCount: visibleFieldsets.length,
    requiredProfileCount: requiredProfileFields.length,
    pendingProfileCount: pendingProfile.length,
    pendingProfileLabels: pendingProfile.map(item => item.label).filter(Boolean),
    hasNextPageAction: nextActions.length > 0,
    nextPageActionCount: nextActions.length,
  }
})(arg)`;export const WJX_PROFILE_ENTRY_PROBE_EXPRESSION=`((arg) => {
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const personalChoiceRuntime = ${JSON.stringify(PERSONAL_CHOICE_LABEL_RUNTIME)}
  const isVisible = el => {
    if (!el) return false
    for (let current = el; current; current = current.parentElement) {
      if (current.hidden) return false
      const inline = current.style || {}
      if (inline.display === 'none' || inline.visibility === 'hidden') return false
      try {
        const style = window.getComputedStyle?.(current)
        if (style?.display === 'none' || style?.visibility === 'hidden') return false
      } catch {}
    }
    return true
  }
  const readStaticLabelText = el => {
    if (!el) return ''
    const clone = el.cloneNode?.(true)
    if (!clone?.querySelectorAll) return norm(el.textContent)
    for (const control of clone.querySelectorAll('input[type="radio"],input[type="checkbox"]')) {
      const wrapper = control.closest?.('label,.ui-radio,.ui-checkbox,.option,.item')
      if (wrapper && wrapper !== clone) wrapper.remove()
      else control.remove?.()
    }
    return norm(clone.textContent)
  }
  const readFieldLabel = field => norm(
    readStaticLabelText(field?.querySelector?.('.topichtml'))
      || readStaticLabelText(field?.querySelector?.('.field-label,.ui-field-contain-label'))
      || field?.getAttribute?.('aria-label')
      || field?.getAttribute?.('title'),
  )
  const hasRenderedQuestionNumber = field => {
    const numberText = norm(field?.querySelector?.('.topicnumber')?.textContent)
    const titleText = readFieldLabel(field)
    return /^\\*?\\s*\\d{1,3}\\s*[.、．]\\s*/.test(numberText)
      || /^\\*?\\s*\\d{1,3}\\s*[.、．]\\s*/.test(titleText)
  }
  const questionNumberPattern = new RegExp(personalChoiceRuntime.questionNumberSource)
  const personalChoicePatterns = personalChoiceRuntime.specs.map(spec => ({
    label: spec.label,
    pattern: new RegExp('^' + personalChoiceRuntime.prefixSource + spec.termSource + personalChoiceRuntime.suffixSource + '$', 'i'),
  }))
  const normalizePersonalChoiceLabel = value => {
    const label = norm(value).replace(questionNumberPattern, '')
    return personalChoicePatterns.find(item => item.pattern.test(label))?.label || ''
  }
  const candidateControls = [...document.querySelectorAll('.field input[type="radio"],.field input[type="checkbox"],.ui-field-contain input[type="radio"],.ui-field-contain input[type="checkbox"]')]
  const candidateFields = [...new Set(candidateControls
    .map(control => control.closest('.field,.ui-field-contain'))
    .filter(Boolean))]
  // 精确的个人字段标签优先于题号：WJX 可能给前置个人字段也渲染 topicnumber。
  const answerCandidates = candidateFields.filter(field => !normalizePersonalChoiceLabel(readFieldLabel(field)))
  // WJX 允许整卷不渲染任何题号，此时「有页面题号」不是「这是试题」的必要证据：真实卷子里 63 个
  // 选择组因此全被排除，本页被判 unsupported 并降级 generic，而同一张卷子的 HTML 抽取能拿到
  // 61 道题——两处判据不同源就会出现「probe 说没题、schema 说有题」的撕裂。因此这里按页面整体
  // 判断，阈值 3 与 HTML 层的 pageRendersNoNumbers 一致。
  //
  // 与 HTML 抽取层必须逐字同源的只有题号识别口径（hasRenderedQuestionNumber 与
  // readQuestionDisplayNo）。准入判据不必同源：probe 只回答「本页是否属于 WJX 答题结构」这一个
  // 路由问题，阈值是 answerFieldCount > 0，混合卷上光靠有号题就已成立；HTML 抽取层要逐题决定
  // 每道题的存亡，因此在这条整页证据之外还叠加了 required 与 insideNumberedRun 两条证据。
  const numberedFieldCount = [...document.querySelectorAll('.field,.ui-field-contain')]
    .filter(field => hasRenderedQuestionNumber(field)).length
  const unnumberedChoiceCount = answerCandidates.filter(field => !hasRenderedQuestionNumber(field)).length
  const trustUnnumberedChoices = unnumberedChoiceCount >= 3 && unnumberedChoiceCount > numberedFieldCount
  const answerFields = answerCandidates
    .filter(field => hasRenderedQuestionNumber(field) || trustUnnumberedChoices)
  const answerFieldSet = new Set(answerFields)
  const answerControls = candidateControls.filter(control => answerFieldSet.has(control.closest('.field,.ui-field-contain')))
  const profileChoiceFieldCount = candidateFields.filter(field => !answerFieldSet.has(field)
    && normalizePersonalChoiceLabel(readFieldLabel(field))).length
  return {
    answerFieldCount: answerFields.length,
    answerControlCount: answerControls.length,
    visibleAnswerControlCount: answerControls.filter(isVisible).length,
    hiddenAnswerControlCount: answerControls.filter(el => !isVisible(el)).length,
    profileChoiceFieldCount,
  }
})(arg)`;export const WJX_PAGED_EXAM_ADVANCE_EXPRESSION=`((arg) => {
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const isVisible = el => {
    if (!el) return false
    for (let current = el; current; current = current.parentElement) {
      if (current.hidden) return false
      const inline = current.style || {}
      if (inline.display === 'none' || inline.visibility === 'hidden') return false
      try {
        const style = window.getComputedStyle?.(current)
        if (style?.display === 'none' || style?.visibility === 'hidden') return false
      } catch {}
    }
    return true
  }
  const visiblePageIds = () => [...document.querySelectorAll('fieldset[id]')]
    .filter(isVisible)
    .map(el => String(el.id || ''))
    .filter(Boolean)
  const before = visiblePageIds()
  const progressText = /^(?:(?:保存|提交)?(?:并)?(?:进入)?下一(?:页|题|步)|继续(?:答题|考试|填写)?|开始(?:答题|考试|测验|问卷)|进入(?:答题页?|考试|问卷))(?:\\s*[>›»→])?$/
  const candidates = [...document.querySelectorAll('a,button,input[type="button"],input[type="submit"],[role="button"]')]
    .filter(isVisible)
    .filter(el => progressText.test(norm(el.tagName === 'INPUT'
      ? el.value
      : (el.textContent || el.getAttribute('aria-label') || el.getAttribute('title')))))
    .filter(el => !el.disabled && el.getAttribute('aria-disabled') !== 'true')
  if (candidates.length !== 1) {
    return { clicked: false, reason: candidates.length === 0 ? 'next_page_action_missing' : 'next_page_action_ambiguous', beforePageIds: before, actionCount: candidates.length }
  }
  const target = candidates[0]
  target.scrollIntoView?.({ block: 'center', inline: 'nearest' })
  target.click?.()
  return { clicked: true, beforePageIds: before, actionCount: 1 }
})(arg)`;export const WJX_PROFILE_REMINDER_EXPRESSION=`((arg) => {
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const fieldLabel = field => norm(field.title || field.label || field.domName || field.id || field.fieldId)
  const findContainer = field => {
    if (field.selectors?.container) {
      try {
        const bySelector = document.querySelector(field.selectors.container)
        if (bySelector) return bySelector
      } catch {}
    }
    if (field.topic) {
      const byTopic = document.querySelector('.field[topic="' + CSS.escape(String(field.topic)) + '"],.ui-field-contain[topic="' + CSS.escape(String(field.topic)) + '"]')
      if (byTopic) return byTopic
    }
    const domName = norm(field.domName || field.selectors?.inputName)
    if (domName) {
      const control = document.querySelector('input[name="' + CSS.escape(domName) + '"],textarea[name="' + CSS.escape(domName) + '"],select[name="' + CSS.escape(domName) + '"]')
      if (control) return control.closest('.field,.ui-field-contain,.fieldcontain,.field-label') || control
    }
    const label = fieldLabel(field)
    if (!label) return undefined
    return [...document.querySelectorAll('.field,.ui-field-contain,.fieldcontain,div,li')]
      .find(el => norm(el.textContent).includes(label))
  }
  const readControls = container => [...(container ? container.querySelectorAll('input,textarea,select') : [])]
    .filter(el => {
      const type = norm(el.getAttribute('type')).toLowerCase()
      return !['hidden','button','submit','reset','radio','checkbox'].includes(type)
    })
  const isPending = (field, container) => {
    const controls = readControls(container)
    if (controls.length === 0) return true
    return controls.some(el => {
      if (el.tagName === 'SELECT') return !norm(el.value)
      return !norm(el.value || el.textContent)
    })
  }
  const profileFields = (arg.schema?.fields || []).filter(field => ['profile_text','profile_select'].includes(field.type))
  const located = profileFields.map(field => {
    const container = findContainer(field)
    return {
      field,
      container,
      label: fieldLabel(field),
      pending: isPending(field, container),
    }
  })
  const pending = located.filter(item => item.pending)
  const target = pending[0] || located[0]
  if (target?.container) {
    target.container.scrollIntoView?.({ block: 'center', inline: 'nearest' })
    const focusable = readControls(target.container)[0]
    try { focusable?.focus?.() } catch {}
  }
  return {
    profileFieldCount: profileFields.length,
    pendingCount: pending.length,
    scrolled: Boolean(target?.container),
    labels: located.map(item => item.label).filter(Boolean),
    pendingLabels: pending.map(item => item.label).filter(Boolean),
    firstPendingLabel: pending[0]?.label || '',
  }
})(arg)`;export const WJX_VERIFY_EXPRESSION=`((arg) => {
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const answerByField = new Map((arg.answers.items || []).map(item => [item.fieldId, item]))
  // 卷面本身编排出错的题（题干指向的图示或数据压根不在页面上）已在作答阶段判为异常题丢弃。
  // 它们往往就是必答题，不在这里放行的话，必答覆盖度检查会把它们计成 missing_required_answer，
  // 整份校验 ok:false → 降级，等于因为出题方漏贴了一张图而把整张卷子判失败。
  // 题号那份名单不能省：写入侧的 schema 只含有答案的题，异常题已经不在其中，
  // 按 domName 反查 field 必然落空，只能回退到页面题号对齐。
  const incompleteStemSkips = (arg.answers.skipped || [])
    .filter(item => item && item.reason === 'incomplete_question_stem')
  const incompleteStemFieldIds = new Set(incompleteStemSkips
    .map(item => norm(item.fieldId))
    .filter(Boolean))
  const incompleteStemDisplayNos = new Set(incompleteStemSkips
    .map(item => Number(item.displayNo))
    .filter(value => Number.isSafeInteger(value) && value > 0))
  const mismatches = []
  const textMismatches = []
  const requiredPageMissing = []
  const answerTextValues = answer => {
    if (Array.isArray(answer?.answer)) {
      return answer.answer
        .map((item, index) => typeof item === 'object' && item
          ? { index: Number.isFinite(Number(item.index)) ? Number(item.index) : index, text: item.text }
          : { index, text: item })
        .sort((a, b) => a.index - b.index)
        .map(item => String(item.text || ''))
    }
    return [String(answer?.answer || '')]
  }
  const findWjxVisibleBlank = el => {
    const direct = el.nextElementSibling
    if (direct?.matches?.('label.textEdit')) {
      const text = direct.querySelector('.textCont[contenteditable],.textCont')
      if (text) return text
    }
    const byFor = el.id ? document.querySelector('label.textEdit[for="' + CSS.escape(el.id) + '"] .textCont') : undefined
    if (byFor) return byFor
    const parent = el.closest('.topictext,.topichtml,.field,.ui-field-contain') || el.parentElement
    return parent?.querySelector?.('label.textEdit .textCont[contenteditable],label.textEdit .textCont')
  }
  const readTextControls = (field, answer) => {
    const targetNames = []
    if (field.type === 'fill_blank') {
      if (Array.isArray(field.blanks)) {
        for (const blank of field.blanks) {
          if (blank?.name) targetNames.push(blank.name)
        }
      }
      if (Array.isArray(answer?.domTargets)) {
        for (const target of answer.domTargets) {
          if (target?.kind === 'text' && target.domName) targetNames.push(target.domName)
        }
      }
    }
    if (field.domName) targetNames.push(field.domName)
    const names = [...new Set(targetNames.map(norm).filter(Boolean))]
    return names.flatMap(name => [...document.querySelectorAll('textarea[name="' + CSS.escape(name) + '"],input[name="' + CSS.escape(name) + '"]')]
      .map(el => {
        const visible = field.type === 'fill_blank' ? findWjxVisibleBlank(el) : undefined
        return {
          name,
          el,
          value: el.value,
          visibleValue: visible ? visible.textContent || '' : el.value,
          hasVisibleBlank: Boolean(visible),
        }
      }))
  }
  const isVisualSelected = input => {
    const optionRoot = input.closest('.ui-radio,.ui-checkbox') || input.parentElement
    const marker = input.nextElementSibling || optionRoot?.querySelector('.jqradio,.jqcheck')
    const hasSelectedClass = el => Boolean(el && ['jqchecked', 'checked', 'selected', 'on', 'active'].some(className => el.classList.contains(className)))
    return hasSelectedClass(marker) || hasSelectedClass(optionRoot)
  }
  const hasVisualSurface = input => {
    const optionRoot = input.closest('.ui-radio,.ui-checkbox') || input.parentElement
    const marker = input.nextElementSibling || optionRoot?.querySelector('.jqradio,.jqcheck')
    return Boolean(marker?.matches?.('.jqradio,.jqcheck'))
  }
  const optionKeyFromIndex = index => String.fromCharCode(65 + index)
  const readInputOptionText = input => {
    const root = input.closest('.ui-radio,.ui-checkbox,label,li,.option,.item') || input.parentElement
    return norm(root?.textContent || input.getAttribute('aria-label') || '')
  }
  const expectedOptionLabels = (field, answer) => {
    const values = (Array.isArray(answer.answer) ? answer.answer : [answer.answer]).map(norm)
    return values.map(value => {
      const option = (field.options || []).find((item, index) => [
        item.label,
        item.value,
        item.text,
        optionKeyFromIndex(index),
      ].map(norm).includes(value))
      return norm(option?.label || value)
    }).sort()
  }
  const inputOptionLabel = (field, input, index) => {
    const option = (field.options || []).find(item => norm(item.value) === norm(input.value)) || (field.options || [])[index] || {}
    return norm(option.label || optionKeyFromIndex(index))
  }
  const selectedOptionLabels = (field, inputs) => inputs
    .map((input, index) => {
      if (!input.checked) return undefined
      const label = inputOptionLabel(field, input, index)
      const text = readInputOptionText(input).replace(/^\\(?[A-Z]\\)?[).、]?\\s*/, '')
      return { label, value: norm(input.value), text: norm(text) }
    })
    .filter(Boolean)
  const selectedVisualLabels = (field, inputs) => inputs
    .map((input, index) => isVisualSelected(input) ? inputOptionLabel(field, input, index) : undefined)
    .filter(Boolean)
    .sort()
  for (const field of arg.schema.fields || []) {
    const answer = answerByField.get(field.fieldId)
    if (!answer) continue
    if (['single','multiple','judge'].includes(field.type)) {
      const expectedLabels = expectedOptionLabels(field, answer)
      if (field.domName) {
        const inputs = [...document.querySelectorAll('input[name="' + CSS.escape(field.domName) + '"]')]
        const actualOptions = selectedOptionLabels(field, inputs)
        const actualLabels = actualOptions.map(item => item.label).sort()
        const actualValues = actualOptions.map(item => item.value).sort()
        const shouldVerifyVisual = inputs.some(input => hasVisualSurface(input))
        const visualLabels = shouldVerifyVisual ? selectedVisualLabels(field, inputs) : []
        if (expectedLabels.join('|') !== actualLabels.join('|')) {
          mismatches.push({
            fieldId: field.fieldId,
            displayNo: field.displayNo,
            expected: expectedLabels,
            actual: actualLabels,
            actualValues,
            visual: visualLabels,
            verifySource: 'input',
          })
        }
      }
    }
    if (['fill_blank','short_text','long_text'].includes(field.type)) {
      const expectedValues = answerTextValues(answer)
      const expectedText = expectedValues.join('')
      const controls = readTextControls(field, answer)
      const values = controls.map(item => item.value).join('')
      const visibleValues = controls.map(item => item.visibleValue).join('')
      const visibleBlankMissing = controls.some((item, index) =>
        item.hasVisibleBlank && norm(item.visibleValue) !== norm(expectedValues[index] || ''))
      if (expectedText && (norm(values) !== norm(expectedText) || norm(visibleValues) !== norm(expectedText) || visibleBlankMissing)) {
        textMismatches.push({
          fieldId: field.fieldId,
          displayNo: field.displayNo,
          expectedLength: expectedText.length,
          actualLength: values.length,
          visibleActualLength: visibleValues.length,
          actualPreview: norm(values).slice(0, 80),
          visiblePreview: norm(visibleValues).slice(0, 80),
          controls: controls.map((item, index) => ({
            name: item.name,
            expectedLength: String(expectedValues[index] || '').length,
            actualLength: String(item.value || '').length,
            visibleActualLength: String(item.visibleValue || '').length,
            hasVisibleBlank: item.hasVisibleBlank,
          })),
        })
      }
    }
  }
  if (arg.verifyRequiredPageCoverage !== false) {
    const profileTypes = new Set(['profile_text', 'profile_select'])
    const fieldByDomName = new Map((arg.schema.fields || [])
      .filter(field => field.domName)
      .map(field => [norm(field.domName), field]))
    const readDisplayNo = container => {
      const text = norm(container.querySelector('.topicnumber')?.textContent || '')
      const match = text.match(/(\\d+)/)
      return match ? Number(match[1]) : undefined
    }
    const requiredQuestions = [...document.querySelectorAll('.field[req="1"], .field.req')]
      .map(container => {
        const displayNo = readDisplayNo(container)
        const inputs = [...container.querySelectorAll('input,textarea,select')]
        const objectiveInputs = inputs.filter(input => input.type === 'radio' || input.type === 'checkbox')
        const textInputs = inputs.filter(input => !['radio', 'checkbox', 'hidden', 'button', 'submit', 'reset'].includes(input.type))
        if (!displayNo || (objectiveInputs.length === 0 && textInputs.length === 0)) return undefined
        const domName = norm((objectiveInputs[0] || textInputs[0])?.name)
        if (!domName) return undefined
        const field = fieldByDomName.get(domName)
        if (profileTypes.has(field?.type)) return undefined
        const answered = objectiveInputs.length > 0
          ? objectiveInputs.some(input => input.checked)
          : textInputs.some(input => norm(input.value))
        return { displayNo, domName, objectiveInputs, textInputs, answered }
      })
      .filter(Boolean)
    for (const question of requiredQuestions) {
      if (question.answered) continue
      const field = fieldByDomName.get(question.domName)
      if (field
        ? incompleteStemFieldIds.has(norm(field.fieldId))
        : incompleteStemDisplayNos.has(question.displayNo)) continue
      const answer = field ? answerByField.get(field.fieldId) : undefined
      const fieldId = field?.fieldId || 'page_required:' + question.domName
      const detail = {
        fieldId,
        displayNo: field?.displayNo || question.displayNo,
        domName: question.domName,
        reason: field && !answer ? 'missing_required_answer' : 'required_question_unanswered',
        verifySource: 'page_required_coverage',
      }
      requiredPageMissing.push(detail)
      if (question.objectiveInputs.length > 0) {
        const actualValues = question.objectiveInputs.filter(input => input.checked).map(input => norm(input.value)).sort()
        const expected = field && answer ? expectedOptionLabels(field, answer) : ['已选择']
        mismatches.push({ ...detail, expected, actual: [], actualValues, visual: [] })
      } else {
        textMismatches.push({ ...detail, expectedLength: 1, actualLength: 0, visibleActualLength: 0, actualPreview: '', visiblePreview: '' })
      }
    }
  }
  const uniqueMismatches = entries => {
    const seen = new Set()
    return entries.filter(entry => {
      const key = String(entry.fieldId || '')
      if (!key || seen.has(key)) return false
      seen.add(key)
      return true
    })
  }
  const objectiveMismatches = uniqueMismatches(mismatches)
  const uniqueTextMismatches = uniqueMismatches(textMismatches)
  return {
    ok: objectiveMismatches.length === 0 && uniqueTextMismatches.length === 0,
    objective: { radioGroups: 0, radioEmpty: 0, checkGroups: 0, checkEmpty: 0, mismatches: objectiveMismatches },
    text: { empty: uniqueTextMismatches.length, mismatches: uniqueTextMismatches },
    requiredCoverage: { missing: requiredPageMissing },
    profile: { skipped: [], filled: [], unexpectedFilled: [] },
  }
})(arg)`;