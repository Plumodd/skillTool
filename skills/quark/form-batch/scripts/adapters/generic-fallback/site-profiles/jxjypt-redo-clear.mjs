import{readBrowserEvaluateData}from"../../../utils/browser.mjs";import{isAnswerableField}from"../../../utils/schema.mjs";export async function clearJxjyptRedoAnswers({browser,schema}){const fields=(schema?.fields||[]).filter(isAnswerableField);if(fields.length===0)return{clearedFieldIds:[],failed:[]};const report=readBrowserEvaluateData(await browser.evaluate(JXJYPT_REDO_CLEAR_EXPRESSION,{fields},{useMainWorld:true,write:true}));const results=Array.isArray(report?.results)?report.results:[];const byFieldId=new Map(results.map((result)=>[result?.fieldId,result]));const failed=fields.flatMap((field)=>{const result=byFieldId.get(field.fieldId);return result?.ok===true?[]:[{fieldId:field.fieldId,displayNo:field.displayNo,reason:result?.reason||"clear_result_missing"}]});return{clearedFieldIds:fields.filter((field)=>byFieldId.get(field.fieldId)?.ok===true).map((field)=>field.fieldId),failed}}export const JXJYPT_REDO_CLEAR_EXPRESSION=`((arg) => {
  const fields = Array.isArray(arg?.fields) ? arg.fields : []
  const resolve = (selector, option = false) => {
    const handle = typeof selector === 'string'
      ? selector.match(/^\\[data-fb-scan="([^"]+)"\\]$/)?.[1]
      : undefined
    if (!handle) {
      return { reason: 'target_selector_invalid' }
    }
    // 扫描器给出的 data-fb-scan 是本轮页面快照中唯一的安全句柄。直接按属性值匹配，
    // 避免把句柄中的 ':'、'.' 等字符重新交给 CSS selector 解析器。
    const matches = [...document.querySelectorAll('[data-fb-scan]')]
      .filter(element => element.getAttribute('data-fb-scan') === handle)
    if (matches.length !== 1) return { reason: matches.length === 0 ? 'target_not_found' : 'target_not_unique' }
    const element = matches[0]
    if (option && (String(element.tagName || '').toLowerCase() !== 'dd' || !element.hasAttribute('data-value'))) {
      return { reason: 'jxjypt_option_target_invalid' }
    }
    return { element }
  }
  const click = element => {
    try { element.scrollIntoView?.({ block: 'center', inline: 'nearest' }) } catch {}
    try { element.click?.() } catch { return false }
    return true
  }
  const clearObjective = field => {
    const targets = (Array.isArray(field?.domTargets) ? field.domTargets : [])
      .filter(target => target?.kind === 'option')
    if (targets.length === 0) return { fieldId: field?.fieldId, ok: false, reason: 'answer_control_not_found' }
    const options = []
    for (const target of targets) {
      const resolved = resolve(target?.selector, true)
      if (!resolved.element) return { fieldId: field?.fieldId, ok: false, reason: resolved.reason }
      options.push(resolved.element)
    }
    const selected = options.filter(option => option.classList?.contains('cho-this'))
    for (const option of selected) {
      if (!click(option)) return { fieldId: field?.fieldId, ok: false, reason: 'option_clear_failed' }
    }
    const stillSelected = options.some(option => option.classList?.contains('cho-this'))
    return {
      fieldId: field?.fieldId,
      ok: !stillSelected,
      ...(stillSelected ? { reason: 'clear_verification_failed' } : {}),
    }
  }
  const clearText = field => {
    const targets = (Array.isArray(field?.domTargets) ? field.domTargets : [])
      .filter(target => target?.kind === 'text')
    if (targets.length === 0) return { fieldId: field?.fieldId, ok: false, reason: 'answer_control_not_found' }
    const controls = []
    for (const target of targets) {
      const resolved = resolve(target?.selector)
      const control = resolved.element
      if (!control) return { fieldId: field?.fieldId, ok: false, reason: resolved.reason }
      if (control.isContentEditable || control.getAttribute?.('contenteditable') === 'true') controls.push(control)
      else if (['input', 'textarea'].includes(String(control?.tagName || '').toLowerCase())) controls.push(control)
      else return { fieldId: field?.fieldId, ok: false, reason: 'text_control_unsupported' }
    }
    for (const control of controls) {
      if (control.isContentEditable || control.getAttribute?.('contenteditable') === 'true') control.textContent = ''
      else control.value = ''
      for (const type of ['input', 'change', 'blur']) {
        try { control.dispatchEvent(new Event(type, { bubbles: true })) } catch {}
      }
    }
    const ok = controls.every(control => String('value' in control ? control.value : control.textContent || '').trim() === '')
    return { fieldId: field?.fieldId, ok, ...(ok ? {} : { reason: 'clear_verification_failed' }) }
  }
  return { results: fields.map(field => ['single', 'multiple', 'judge'].includes(field?.type) ? clearObjective(field) : clearText(field)) }
})(arg)`;