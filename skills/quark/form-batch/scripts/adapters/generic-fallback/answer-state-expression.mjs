import{SELECTION_SIGNAL_JS}from"./selection-signal.mjs";import{GENERIC_STATE_SIGNATURE_JS}from"./state-signature.mjs";export const GENERIC_ANSWER_STATE_EXPRESSION=`((arg) => {
${SELECTION_SIGNAL_JS}
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const qs = selector => {
    if (!selector) return undefined
    try { return document.querySelector(selector) || undefined }
    catch { return undefined }
  }
  // 与扫描阶段 / VERIFY 必须使用同一套指纹口径，否则差分会全部失真。
  // 同时覆盖祖先链与子树：选中态 class 可能标在句柄的内层（datawhale 的 <button>），
  // 也可能标在父级（Ant Design checkbox 的 label.ant-checkbox-checked）。只读自身会漏判。
${GENERIC_STATE_SIGNATURE_JS}
  const hasPositiveState = el => {
    if (!el) return false
    // 选项类控件的选中判据走共享片段（与 scan / FILL / VERIFY / POINT 完全同一口径）。
    if (isSelectedNow(el)) return true
    const tag = String(el.tagName || '').toLowerCase()
    // radio/checkbox 未勾选时 value 仍有默认值（通常是 "on"），只能凭 checked 判断，
    // 否则每道选择题都会被误判为已作答，等于把误报完成又放回来。
    if (tag === 'input') {
      const type = String(el.getAttribute?.('type') || 'text').toLowerCase()
      if (type === 'radio' || type === 'checkbox') return false
      return Boolean(norm(el.value))
    }
    if (tag === 'textarea' || tag === 'select') return Boolean(norm(el.value))
    if (el.isContentEditable === true) return Boolean(norm(el.textContent))
    return false
  }
  const answeredTargets = field => {
    let matched = 0
    let missing = 0
    for (const target of Array.isArray(field?.targets) ? field.targets : []) {
      const el = qs(target?.selector)
      if (!el) { missing += 1; continue }
      if (hasPositiveState(el)) { matched += 1; continue }
      // 基线缺失时不做差分判断，避免把"读不到基线"误当成已作答。
      // 差分只在"确定未选中（baselineSelected === 'false'）"时才允许推断为已作答：
      // 'true'（扫描时已选中，可能随后被清理）和 'unknown'（自绘控件认不出静息态）
      // 都无法建立方向契约，一律不猜，宁可判 pending 触发降级也不谎报完成。
      if (target?.baselineSelected === 'false') {
        const baseline = typeof target?.baseline === 'string' ? target.baseline : undefined
        if (baseline !== undefined && stateSignature(el) !== baseline) matched += 1
      }
    }
    return { matched, missing }
  }

  const pending = []
  const answered = []
  const unresolved = []
  for (const field of Array.isArray(arg?.fields) ? arg.fields : []) {
    const { matched, missing } = answeredTargets(field)
    const total = Array.isArray(field?.targets) ? field.targets.length : 0
    if (total > 0 && missing === total) {
      // 全部控件都定位不到：页面结构已变，本次判断对这道题不可信，单独归类。
      unresolved.push({ fieldId: field.fieldId, displayNo: field.displayNo })
      continue
    }
    if (matched > 0) answered.push({ fieldId: field.fieldId, displayNo: field.displayNo })
    else pending.push({ fieldId: field.fieldId, displayNo: field.displayNo })
  }

  let scrolled = false
  if (arg?.scrollToFirstPending && pending.length > 0) {
    const first = (arg.fields || []).find(field => field.fieldId === pending[0].fieldId)
    for (const target of Array.isArray(first?.targets) ? first.targets : []) {
      const el = qs(target?.selector)
      if (!el) continue
      try {
        (el.closest?.('li,dl,section,article,form,div') || el).scrollIntoView?.({ block: 'center', inline: 'nearest' })
        scrolled = true
      } catch { scrolled = false }
      break
    }
  }

  return {
    ok: true,
    checkedCount: (arg?.fields || []).length,
    answeredCount: answered.length,
    pendingCount: pending.length,
    unresolvedCount: unresolved.length,
    pending: pending.slice(0, 60),
    unresolved: unresolved.slice(0, 60),
    scrolled,
  }
})(arg)`;