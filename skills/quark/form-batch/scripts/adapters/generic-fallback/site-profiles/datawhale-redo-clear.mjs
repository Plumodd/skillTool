import{readBrowserEvaluateData}from"../../../utils/browser.mjs";import{isAnswerableField}from"../../../utils/schema.mjs";export async function clearDatawhaleRedoAnswers({browser,schema}){const fields=(schema?.fields||[]).filter(isAnswerableField);if(fields.length===0)return{clearedFieldIds:[],failed:[]};const report=readBrowserEvaluateData(await browser.evaluate(DATAWHALE_REDO_CLEAR_EXPRESSION,{fields},{useMainWorld:true,write:true}));const results=Array.isArray(report?.results)?report.results:[];const byFieldId=new Map(results.map((result)=>[result?.fieldId,result]));const failed=fields.flatMap((field)=>{const result=byFieldId.get(field.fieldId);return result?.ok===true?[]:[{fieldId:field.fieldId,displayNo:field.displayNo,reason:result?.reason||"clear_result_missing"}]});return{clearedFieldIds:fields.filter((field)=>byFieldId.get(field.fieldId)?.ok===true).map((field)=>field.fieldId),failed}}export const DATAWHALE_REDO_CLEAR_EXPRESSION=`((arg) => {
  const fields = Array.isArray(arg?.fields) ? arg.fields : []
  const event = type => {
    try { return new Event(type, { bubbles: true }) } catch { return undefined }
  }
  const fireValueChange = element => {
    for (const type of ['input', 'change', 'blur']) {
      const value = event(type)
      if (value) element.dispatchEvent(value)
    }
  }
  const resolve = selector => {
    const handle = typeof selector === 'string'
      ? selector.match(/^\\[data-fb-scan="([^"]+)"\\]$/)?.[1]
      : undefined
    if (!handle) return { reason: 'target_selector_invalid' }
    // 不把扫描句柄的内容当作 CSS selector 的一部分，保证带 ':' 等字符的句柄
    // 仍只能解析到本轮扫描赋予的唯一元素。
    const matches = [...document.querySelectorAll('[data-fb-scan]')]
      .filter(element => element.getAttribute('data-fb-scan') === handle)
    if (matches.length !== 1) return { reason: matches.length === 0 ? 'target_not_found' : 'target_not_unique' }
    return { element: matches[0] }
  }
  const buttonFor = element => element?.matches?.('button.round-button')
    ? element
    : element?.querySelector?.('button.round-button')
  const isSelected = button => ['round-button--picked', 'round-button--selected', 'is-selected']
    .some(name => button?.classList?.contains(name))
  const clearObjective = field => {
    const targets = (field?.domTargets || []).filter(target => target?.kind === 'option')
    if (targets.length === 0) return { fieldId: field?.fieldId, ok: false, reason: 'answer_control_not_found' }
    const options = []
    for (const target of targets) {
      const resolved = resolve(target.selector)
      const button = buttonFor(resolved.element)
      if (!button) return { fieldId: field?.fieldId, ok: false, reason: resolved.reason || 'datawhale_option_target_invalid' }
      options.push({ button, target })
    }
    const selected = options.filter(item => isSelected(item.button))
    if (selected.length === 0 && options.some(item => item.target?.baselineSelected === 'unknown')) {
      return { fieldId: field?.fieldId, ok: false, reason: 'selection_state_unverifiable' }
    }
    for (const item of selected) {
      try { item.button.scrollIntoView?.({ block: 'center', inline: 'nearest' }); item.button.click?.() } catch { return { fieldId: field?.fieldId, ok: false, reason: 'option_clear_failed' } }
    }
    const stillSelected = options.some(item => isSelected(item.button))
    return { fieldId: field?.fieldId, ok: !stillSelected, ...(stillSelected ? { reason: 'clear_verification_failed' } : {}) }
  }
  const clearText = field => {
    const targets = (field?.domTargets || []).filter(target => target?.kind === 'text')
    if (targets.length === 0) return { fieldId: field?.fieldId, ok: false, reason: 'answer_control_not_found' }
    const controls = []
    for (const target of targets) {
      const resolved = resolve(target.selector)
      const element = resolved.element
      if (!element) return { fieldId: field?.fieldId, ok: false, reason: resolved.reason }
      if (element.isContentEditable || element.getAttribute?.('contenteditable') === 'true') controls.push(element)
      else if (['input', 'textarea'].includes(String(element?.tagName || '').toLowerCase())) controls.push(element)
      else return { fieldId: field?.fieldId, ok: false, reason: 'text_control_unsupported' }
    }
    for (const control of controls) {
      if (control.isContentEditable || control.getAttribute?.('contenteditable') === 'true') control.textContent = ''
      else control.value = ''
      fireValueChange(control)
    }
    const ok = controls.every(control => String('value' in control ? control.value : control.textContent || '').trim() === '')
    return { fieldId: field?.fieldId, ok, ...(ok ? {} : { reason: 'clear_verification_failed' }) }
  }
  return { results: fields.map(field => ['single', 'multiple', 'judge'].includes(field?.type) ? clearObjective(field) : clearText(field)) }
})(arg)`;