import{readBrowserEvaluateData}from"../utils/browser.mjs";import{isAnswerableField}from"../utils/schema.mjs";export async function clearStandardRedoAnswers({browser,schema}){const fields=(schema?.fields||[]).filter(isAnswerableField);if(fields.length===0)return{clearedFieldIds:[]};const raw=await browser.evaluate(STANDARD_REDO_CLEAR_EXPRESSION,{platform:schema?.platform,fields},{useMainWorld:true,write:true});const report=readBrowserEvaluateData(raw);const results=Array.isArray(report?.results)?report.results:[];const byFieldId=new Map(results.map((result)=>[result?.fieldId,result]));const failed=fields.flatMap((field)=>{const result=byFieldId.get(field.fieldId);return result?.ok===true?[]:[{fieldId:field.fieldId,displayNo:field.displayNo,reason:result?.reason||"clear_result_missing"}]});return{clearedFieldIds:fields.filter((field)=>byFieldId.get(field.fieldId)?.ok===true).map((field)=>field.fieldId),failed}}export const STANDARD_REDO_CLEAR_EXPRESSION=`((arg) => {
  const norm = value => String(value ?? '').replace(/\\s+/g, ' ').trim()
  const fields = Array.isArray(arg?.fields) ? arg.fields : []
  const dangerous = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    const type = String(el?.getAttribute?.('type') || '').toLowerCase()
    if (tag === 'button' || tag === 'a') return true
    return tag === 'input' && ['submit', 'button', 'reset', 'image', 'password'].includes(type)
  }
  const dispatch = el => {
    for (const type of ['input', 'change', 'blur']) {
      try { el.dispatchEvent(new Event(type, { bubbles: true })) } catch {}
    }
  }
  const setNative = (el, key, value) => {
    try {
      const proto = key === 'checked'
        ? HTMLInputElement.prototype
        : String(el?.tagName || '').toLowerCase() === 'textarea'
          ? HTMLTextAreaElement.prototype
          : HTMLInputElement.prototype
      const setter = Object.getOwnPropertyDescriptor(proto, key)?.set
      if (setter) setter.call(el, value)
      else el[key] = value
      return true
    } catch { return false }
  }
  const clearVisualSelection = input => {
    for (const root of [input, input.closest?.('label,.ui-radio,.ui-checkbox,.option-item,.el-radio,.el-checkbox')].filter(Boolean)) {
      for (const name of ['checked', 'selected', 'active', 'on', 'jqchecked', 'is-checked']) {
        try { root.classList.remove(name) } catch {}
      }
    }
    try { input.removeAttribute('checked') } catch {}
  }
  const resolveSelector = target => {
    if (!target?.selector) return { reason: 'target_selector_missing' }
    let root = document
    if (target.questionSelector) {
      const roots = [...document.querySelectorAll(target.questionSelector)]
      if (roots.length !== 1) return { reason: 'question_container_not_unique' }
      root = roots[0]
    }
    let matches
    try { matches = [...root.querySelectorAll(target.selector)] } catch { return { reason: 'target_selector_invalid' } }
    if (matches.length !== 1) return { reason: matches.length ? 'target_not_unique' : 'target_not_found' }
    const element = matches[0]
    if (dangerous(element)) return { reason: 'dangerous_target' }
    return { element }
  }
  const standardControls = field => {
    const platform = String(arg?.platform || '')
    if (platform === 'examcoo') {
      const container = document.getElementById(field.domName)
      if (!container) return { reason: 'question_container_not_found' }
      return { controls: [...container.querySelectorAll('input[type=radio],input[type=checkbox],input[type=text],textarea,[contenteditable=true]')] }
    }
    if (platform === 'samr') {
      const index = Number(String(field.domName || field.id || '').match(/\\d+/)?.[0]) - 1
      const block = [...document.querySelectorAll('.question-block')][index]
      if (!block) return { reason: 'question_container_not_found' }
      return { controls: [...block.querySelectorAll('input[type=radio],input[type=checkbox],input[type=text],textarea,[contenteditable=true]')] }
    }
    const names = [...new Set([
      field.domName,
      ...(Array.isArray(field.domTargets) ? field.domTargets.map(target => target?.domName) : []),
    ].map(name => String(name || '')).filter(Boolean))]
    if (names.length === 0) return { reason: 'field_dom_name_missing' }
    return { controls: names.flatMap(name => {
      const escaped = CSS.escape(name)
      return [
        ...document.querySelectorAll('input[name="' + escaped + '"]'),
        ...document.querySelectorAll('textarea[name="' + escaped + '"],input[type=text][name="' + escaped + '"],[contenteditable=true][name="' + escaped + '"]'),
      ]
    }) }
  }
  const controlsFor = field => {
    if (Array.isArray(field.domTargets) && field.domTargets.some(target => target?.selector)) {
      const controls = []
      for (const target of field.domTargets) {
        const resolved = resolveSelector(target)
        if (!resolved.element) return resolved
        const element = resolved.element
        const input = element.matches?.('input,textarea,[contenteditable=true]')
          ? element
          : target.kind === 'option'
            ? element.querySelector?.('input[type=radio],input[type=checkbox]')
            : element.querySelector?.('input,textarea,[contenteditable=true]')
        if (!input || dangerous(input)) return { reason: 'answer_control_not_found' }
        controls.push(input)
      }
      return { controls: [...new Set(controls)] }
    }
    return standardControls(field)
  }
  const clearField = field => {
    const resolved = controlsFor(field)
    if (!resolved.controls) return { fieldId: field.fieldId, ok: false, reason: resolved.reason }
    const controls = resolved.controls
    if (controls.length === 0) return { fieldId: field.fieldId, ok: false, reason: 'answer_control_not_found' }
    const objective = ['single', 'multiple', 'judge'].includes(field.type)
    for (const control of controls) {
      if (dangerous(control)) return { fieldId: field.fieldId, ok: false, reason: 'dangerous_target' }
      if (objective) {
        if (String(control?.tagName || '').toLowerCase() !== 'input'
          || !['radio', 'checkbox'].includes(String(control.type || '').toLowerCase())) {
          return { fieldId: field.fieldId, ok: false, reason: 'objective_control_unsupported' }
        }
        if (!setNative(control, 'checked', false)) return { fieldId: field.fieldId, ok: false, reason: 'objective_clear_failed' }
        clearVisualSelection(control)
        dispatch(control)
      } else if (control.isContentEditable || control.getAttribute?.('contenteditable') === 'true') {
        control.textContent = ''
        dispatch(control)
      } else if (['input', 'textarea'].includes(String(control?.tagName || '').toLowerCase())) {
        const tag = String(control.tagName || '').toLowerCase()
        const type = String(control.type || 'text').toLowerCase()
        if (tag !== 'textarea' && !['text', 'search', 'email', 'tel', 'url', 'number', 'date', 'time', ''].includes(type)) {
          return { fieldId: field.fieldId, ok: false, reason: 'text_control_unsupported' }
        }
        if (!setNative(control, 'value', '')) return { fieldId: field.fieldId, ok: false, reason: 'text_clear_failed' }
        dispatch(control)
      } else {
        return { fieldId: field.fieldId, ok: false, reason: 'text_control_unsupported' }
      }
    }
    const blank = objective
      ? controls.every(control => control.checked !== true)
      : controls.every(control => norm('value' in control ? control.value : control.textContent) === '')
    return { fieldId: field.fieldId, ok: blank, reason: blank ? undefined : 'clear_verification_failed', attempted: true }
  }
  return { results: fields.map(clearField) }
})(arg)`;