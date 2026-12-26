export const SAMR_PROBE_EXPRESSION=`(() => {
  const count = document.querySelectorAll('.question-block').length
  const title = document.title || document.body.innerText.slice(0, 200)
  return { pageKind: count > 0 || /从业知识测试/.test(title) ? 'samr_survey_question_set' : 'unsupported', questionCount: count, title }
})()`;export const SAMR_EXTRACT_EXPRESSION=`(() => {
  const norm = value => String(value || '').replace(/\\s+/g, ' ').trim()
  const optionKey = value => {
    const normalized = norm(value)
    const match = normalized.match(/^([A-Za-z])(?:[.．、:：)）])?$/)
    return match ? match[1].toUpperCase() : normalized
  }
  const hash = value => {
    let h = 0
    const s = String(value || '')
    for (let i = 0; i < s.length; i++) h = Math.imul(31, h) + s.charCodeAt(i) | 0
    return Math.abs(h).toString(16)
  }
  const key = i => String.fromCharCode(65 + i)
  const fields = [...document.querySelectorAll('.question-block')].map((block, index) => {
    const displayNo = Number(norm(block.querySelector('.q-index')?.textContent).match(/\\d+/)?.[0]) || index + 1
    const title = norm(block.querySelector('.question-header .q-content,.q-content')?.textContent || block.textContent)
    const options = [...block.querySelectorAll('.options-area .option-item,.option-item')].map((item, optionIndex) => {
      const label = optionKey(item.querySelector('.opt-key')?.textContent) || key(optionIndex)
      const text = norm(item.querySelector('.opt-text')?.textContent || item.textContent).replace(new RegExp('^' + label + '[.、\\\\s]*'), '')
      return { label, value: label, text }
    })
    const type = /多选题/.test(title) ? 'multiple' : 'single'
    return { id: 'q' + (index + 1), fieldId: 'samr:q' + (index + 1), fingerprint: hash(['samr', displayNo, type, title, options.map(o => o.label + ':' + o.text).join('|')].join('\\n')), displayNo, domName: 'q' + (index + 1), type, title, options, visible: true }
  })
  return { platform: 'samr', title: norm(document.title || '从业知识测试'), url: location.href, fields }
})()`;export const SAMR_FILL_EXPRESSION=`(async (arg) => {
  const result = { objective: [] }
  // 逐项点选后等一拍 Vue flush：Element UI el-checkbox-group 在同一同步批量点击时，handleChange 都读到未 flush 的旧数组，后点顶掉先点，只落定最后一项
  const settle = () => new Promise(resolve => { const raf = typeof requestAnimationFrame === 'function' ? requestAnimationFrame : (cb => setTimeout(cb, 0)); raf(() => setTimeout(resolve, 40)) })
  const norm = value => String(value || '').replace(/\\s+/g, ' ').trim()
  const optionKey = value => {
    const normalized = norm(value)
    const match = normalized.match(/^([A-Za-z])(?:[.．、:：)）])?$/)
    return match ? match[1].toUpperCase() : normalized
  }
  const isSelected = item => {
    // Element UI 真实渲染含 .el-checkbox__input 包裹层，其 is-checked 由 v-model 驱动，是唯一可信选中态；
    // 原生 input.checked 会被脚本 .click() 污染（多选点第二项时尤甚），仅在无该包裹层时回退
    const uiInput = item.querySelector('.el-checkbox__input,.el-radio__input')
    if (uiInput) {
      const box = item.querySelector('.el-checkbox,.el-radio') || uiInput
      return box.classList.contains('is-checked') || uiInput.classList.contains('is-checked')
    }
    const input = item.querySelector('input[type="radio"],input[type="checkbox"]')
    if (input) return Boolean(input.checked)
    return /selected|active|checked|is-checked/.test(item.className) || Boolean(item.querySelector('.is-checked'))
  }
  const clickControl = item => {
    // 优先点 label（Element UI 正规 toggle 通道，更新 v-model）；直接点隐藏原生 input 只翻转 input.checked，多选场景第二项进不了 model
    const control = item.querySelector('label.el-radio,label.el-checkbox,label')
      || item.querySelector('input[type="radio"],input[type="checkbox"]')
      || item
    control.click()
  }
  const blocks = [...document.querySelectorAll('.question-block')]
  for (const action of arg.plan.objectiveActions || []) {
    const index = Number(String(action.domName).match(/\\d+/)?.[0]) - 1
    const block = blocks[index]
    if (!block) { result.objective.push({ fieldId: action.fieldId, clicked: 0, reason: 'block_not_found' }); continue }
    const options = [...block.querySelectorAll('.options-area .option-item,.option-item')]
    const expected = new Set((action.values || []).map(value => optionKey(value)))
    const optionState = options.map(item => {
      const key = optionKey(item.querySelector('.opt-key')?.textContent)
      const text = norm(item.querySelector('.opt-text')?.textContent || item.textContent)
      return { item, desired: expected.has(key) || expected.has(text), key }
    })
    let clicked = 0
    // 先点选 desired，再清掉多余已选；每次点击后 settle 一拍，避免批量同步点击被只落定最后一项
    for (const state of optionState.filter(state => state.desired)) {
      if (!isSelected(state.item)) { clickControl(state.item); clicked += 1; await settle() }
    }
    for (const state of optionState.filter(state => !state.desired)) {
      if (isSelected(state.item)) { clickControl(state.item); clicked += 1; await settle() }
    }
    // 补点一次：settle 后仍未落定的 desired 再点一次（应对首轮旧数组覆盖）
    for (const state of optionState.filter(state => state.desired)) {
      if (!isSelected(state.item)) { clickControl(state.item); clicked += 1; await settle() }
    }
    const selected = optionState.filter(state => isSelected(state.item)).map(state => state.key).filter(Boolean)
    const unresolved = [...expected].filter(value => !selected.includes(value))
    result.objective.push({ fieldId: action.fieldId, clicked, selected, unresolved })
  }
  return result
})(arg)`;export const SAMR_VERIFY_EXPRESSION=`((arg) => {
  const norm = value => String(value || '').replace(/\\s+/g, ' ').trim()
  const optionKey = value => {
    const normalized = norm(value)
    const match = normalized.match(/^([A-Za-z])(?:[.．、:：)）])?$/)
    return match ? match[1].toUpperCase() : normalized
  }
  const answerByField = new Map((arg.answers.items || []).map(item => [item.fieldId, item]))
  const blocks = [...document.querySelectorAll('.question-block')]
  const mismatches = []
  for (const field of arg.schema.fields || []) {
    const answer = answerByField.get(field.fieldId)
    if (!answer) continue
    const index = Number(String(field.domName || field.id).match(/\\d+/)?.[0]) - 1
    const block = blocks[index]
    if (!block) { mismatches.push({ fieldId: field.fieldId, displayNo: field.displayNo, expected: [], actual: ['missing'] }); continue }
    const expected = (Array.isArray(answer.answer) ? answer.answer : [answer.answer]).map(String)
    const expectedKeys = expected.map(value => {
      const opt = (field.options || []).find(o => [o.label,o.value,o.text].map(String).includes(value))
      return optionKey(opt?.value || value)
    }).sort()
    const actual = [...block.querySelectorAll('.option-item')].filter(item => {
      const uiInput = item.querySelector('.el-checkbox__input,.el-radio__input')
      if (uiInput) {
        const box = item.querySelector('.el-checkbox,.el-radio') || uiInput
        return box.classList.contains('is-checked') || uiInput.classList.contains('is-checked')
      }
      return /selected|active|checked|is-checked/.test(item.className) || Boolean(item.querySelector('.is-checked,input:checked'))
    }).map(item => optionKey(item.querySelector('.opt-key')?.textContent)).filter(Boolean).sort()
    if (expectedKeys.join('|') !== actual.join('|')) mismatches.push({ fieldId: field.fieldId, displayNo: field.displayNo, expected: expectedKeys, actual })
  }
  return { ok: mismatches.length === 0, objective: { radioGroups: 0, radioEmpty: 0, checkGroups: 0, checkEmpty: 0, mismatches }, text: { empty: 0, mismatches: [] }, profile: { skipped: [], filled: [], unexpectedFilled: [] } }
})(arg)`;