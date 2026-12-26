import{GENERIC_MONACO_MODEL_JS}from"./monaco-model.mjs";export{detectCodeLanguageId}from"../../utils/code-language.mjs";const ELEMENT_UI_SELECT_JS=`
  const langNorm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const resolveLanguageSelect = (el, config) => {
    const scope = config.scopeSelector ? el.closest(config.scopeSelector) : el.ownerDocument
    if (!scope) return undefined
    try { return scope.querySelector(config.selectSelector) || undefined }
    catch { return undefined }
  }
  const readElementUiSelect = select => {
    const vm = select && select.__vue__
    if (!vm) return undefined
    return langNorm(vm.value)
  }
  const applyElementUiSelect = (select, labels) => {
    const vm = select && select.__vue__
    if (!vm || !Array.isArray(vm.options) || typeof vm.handleOptionSelect !== 'function') {
      return { ok: false, reason: 'language_select_driver_unavailable' }
    }
    const wanted = labels.map(langNorm).filter(Boolean)
    const options = vm.options.filter(option => option && typeof option === 'object')
    const option = options.find(item => wanted.includes(langNorm(item.value)))
      || options.find(item => wanted.includes(langNorm(item.currentLabel ?? item.label)))
    if (!option) {
      return { ok: false, reason: 'language_option_not_found', available: options.map(item => langNorm(item.value)).slice(0, 40) }
    }
    const current = langNorm(vm.value)
    const applied = langNorm(option.value)
    if (current && current === applied) return { ok: true, changed: false, current, applied }
    try { vm.handleOptionSelect(option) }
    catch { return { ok: false, reason: 'language_select_apply_failed', current } }
    return { ok: true, changed: true, current, applied }
  }
`;export const GENERIC_REACT_SELECT_PROBE_EXPRESSION=`((arg) => {
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const config = arg && arg.config ? arg.config : {}
  let el
  try { el = document.querySelector(arg?.selector || '') } catch { el = undefined }
  if (!el) return { ok: false, reason: 'target_not_found' }
  const scope = config.scopeSelector ? el.closest(config.scopeSelector) : undefined
  if (!scope) return { ok: false, reason: 'language_scope_not_found' }
  const control = config.selectSelector ? scope.querySelector(config.selectSelector) : undefined
  if (!control) return { ok: false, reason: 'language_select_not_found' }
  const valueNode = config.valueSelector ? control.querySelector(config.valueSelector) : undefined
  const current = valueNode ? norm(valueNode.textContent) : ''
  const rect = control.getBoundingClientRect()
  // 不可见的控件点不中：与其点一个零尺寸的坐标不如如实失败，留给降级去处理。
  if (!rect.width || !rect.height) return { ok: false, reason: 'language_select_not_visible', current }
  return { ok: true, current, ...(() => {
    const width = window.innerWidth || document.documentElement.clientWidth || 1
    const height = window.innerHeight || document.documentElement.clientHeight || 1
    return {
      scaledX: Math.max(0, Math.min(1, (rect.left + rect.width / 2) / width)),
      scaledY: Math.max(0, Math.min(1, (rect.top + rect.height / 2) / height)),
    }
  })() }
})(arg)`;export const GENERIC_REACT_SELECT_OPTIONS_EXPRESSION=`((arg) => {
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const config = arg && arg.config ? arg.config : {}
  const wanted = (Array.isArray(arg?.wanted) ? arg.wanted : []).map(norm).filter(Boolean)
  let nodes
  try { nodes = Array.from(document.querySelectorAll(config.menuOptionSelector || '')) } catch { nodes = [] }
  const width = window.innerWidth || document.documentElement.clientWidth || 1
  const height = window.innerHeight || document.documentElement.clientHeight || 1
  const options = nodes.map(node => {
    const text = norm(node.textContent)
    const rect = node.getBoundingClientRect()
    return {
      text,
      visible: Boolean(rect.width && rect.height),
      scaledX: Math.max(0, Math.min(1, (rect.left + rect.width / 2) / width)),
      scaledY: Math.max(0, Math.min(1, (rect.top + rect.height / 2) / height)),
    }
  }).filter(item => item.text)
  if (options.length === 0) return { ok: false, reason: 'language_menu_not_opened' }
  // 先试全等，再试前缀：站点把语言写成 "Python (python)" / "Python (pypy3)" 这种带后缀的
  // 形式，档案里只给得出前缀时不能因此就放弃。匹配不上则把实际文案回进日志，据此再校准档案。
  const match = options.find(item => item.visible && wanted.includes(item.text))
    || options.find(item => item.visible && wanted.some(label => item.text.indexOf(label) === 0))
  if (!match) return { ok: false, reason: 'language_option_not_found', available: options.map(item => item.text).slice(0, 40) }
  return { ok: true, match, available: options.map(item => item.text).slice(0, 40) }
})(arg)`;const EDITOR_REBIND_JS=`
  const scanAttrsOf = el => {
    const out = {}
    for (const attr of el.attributes || []) {
      if (attr.name.indexOf('data-fb-') === 0 && attr.name !== 'data-fb-rebind') out[attr.name] = attr.value
    }
    return out
  }
  const attrSelectorOf = attrs => Object.keys(attrs)
    .map(name => '[' + name + '="' + String(attrs[name]).replace(/"/g, '\\\\"') + '"]')
    .join('')
  const snapshotScanMarks = (el, scope) => {
    if (!el || !scope) return false
    const attrs = scanAttrsOf(el)
    if (Object.keys(attrs).length === 0) return false
    scope.setAttribute('data-fb-rebind', JSON.stringify(attrs))
    return true
  }
  const dropScanMarkSnapshot = scope => { if (scope) scope.removeAttribute('data-fb-rebind') }
  const rebindScanMarks = () => {
    const rebound = []
    for (const scope of document.querySelectorAll('[data-fb-rebind]')) {
      let attrs
      try { attrs = JSON.parse(scope.getAttribute('data-fb-rebind')) } catch { attrs = undefined }
      const names = attrs && typeof attrs === 'object' ? Object.keys(attrs) : []
      if (names.length === 0) { dropScanMarkSnapshot(scope); continue }
      const selector = attrSelectorOf(attrs)
      // 原节点还活着（没发生重建，或已经补过了）：快照没用了，清掉免得干扰后面的判断。
      let alive
      try { alive = document.querySelector(selector) } catch { alive = undefined }
      if (alive) { dropScanMarkSnapshot(scope); continue }
      const candidate = Array.from(scope.querySelectorAll('textarea, [contenteditable="true"]'))
        .find(node => names.every(name => !node.hasAttribute(name)))
      if (!candidate) continue
      for (const name of names) candidate.setAttribute(name, attrs[name])
      dropScanMarkSnapshot(scope)
      rebound.push(selector)
    }
    return rebound
  }
`;export const GENERIC_EDITOR_MARK_SNAPSHOT_EXPRESSION=`((arg) => {
${EDITOR_REBIND_JS}
  let el
  try { el = document.querySelector(arg?.selector || '') } catch { el = undefined }
  if (!el) return { ok: false, reason: 'target_not_found' }
  const scope = arg?.scopeSelector ? el.closest(arg.scopeSelector) : undefined
  if (!scope) return { ok: false, reason: 'language_scope_not_found' }
  return { ok: true, snapshotted: snapshotScanMarks(el, scope) }
})(arg)`;export const GENERIC_CODE_LANGUAGE_APPLY_EXPRESSION=`((arg) => {
${ELEMENT_UI_SELECT_JS}
${EDITOR_REBIND_JS}
  const config = arg && arg.config ? arg.config : {}
  const targets = Array.isArray(arg?.targets) ? arg.targets : []
  const results = []
  for (const target of targets) {
    let el
    try { el = document.querySelector(target.selector) } catch { el = undefined }
    if (!el) { results.push({ fieldId: target.fieldId, ok: false, reason: 'target_not_found' }); continue }
    const select = resolveLanguageSelect(el, config)
    if (!select) { results.push({ fieldId: target.fieldId, ok: false, reason: 'language_select_not_found' }); continue }
    // 必须在切换之前快照：切下去的那一刻代理框就被换掉了，之后再想读它的标记已经来不及。
    const scope = config.scopeSelector ? el.closest(config.scopeSelector) : undefined
    const snapshotted = snapshotScanMarks(el, scope)
    const applied = applyElementUiSelect(select, Array.isArray(target.labels) ? target.labels : [])
    // 没有真的切换就不会重建，快照留着反而会让后面误绑一个无关的可编辑元素。
    if (snapshotted && applied.changed !== true) dropScanMarkSnapshot(scope)
    results.push({ fieldId: target.fieldId, ...applied })
  }
  return { ok: results.every(item => item.ok !== false), results }
})(arg)`;export const GENERIC_CODE_LANGUAGE_PROBE_EXPRESSION=`((arg) => {
${ELEMENT_UI_SELECT_JS}
${EDITOR_REBIND_JS}
${GENERIC_MONACO_MODEL_JS}
  const config = arg && arg.config ? arg.config : {}
  const targets = Array.isArray(arg?.targets) ? arg.targets : []
  const rebound = rebindScanMarks()
  const results = []
  for (const target of targets) {
    let el
    try { el = document.querySelector(target.selector) } catch { el = undefined }
    const select = el ? resolveLanguageSelect(el, config) : undefined
    const resolved = el ? resolveMonacoModel(el) : undefined
    let codeLength
    if (resolved) {
      try { codeLength = String(resolved.model.getValue() ?? '').length } catch { codeLength = undefined }
    }
    results.push({
      fieldId: target.fieldId,
      current: select ? readElementUiSelect(select) : undefined,
      wanted: (Array.isArray(target.labels) ? target.labels : []).map(langNorm),
      codeLength,
    })
  }
  return { results, rebound }
})(arg)`;