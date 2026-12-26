export const EXAMCOO_PROBE_EXPRESSION=`(() => {
  const count = document.querySelectorAll('#paperContent .singleContainer,.singleContainer').length
  return { pageKind: count > 0 ? 'examcoo_paper' : 'unsupported', questionCount: count, title: document.title }
})()`;export const EXAMCOO_EXTRACT_EXPRESSION=`(() => {
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const cleanNoise = value => norm(value)
    .replace(/我的答案[:：]?\\s*.*$/u, '')
    .replace(/正确答案[:：]?\\s*.*$/u, '')
    .replace(/答案解析\\s*.*$/u, '')
    .replace(/回答(?:正确|错误)|部分答对|\\+\\d+(?:\\.\\d+)?分/g, '')
    .trim()
  const cleanQuestion = value => cleanNoise(value).replace(/\\[[\\d.]+分\\]/g, '').trim()
  const cleanOption = (value, index) => {
    const label = key(index)
    return cleanNoise(value)
      .replace(/\\[[\\d.]+分\\]/g, '')
      .replace(new RegExp('^' + label + '[.、．)）\\\\s]*'), '')
      .trim() || label
  }
  const serialize = (node, inputIndex, marker) => {
    if (!node) return ''
    if (inputIndex.has(node)) return ' ' + marker(inputIndex.get(node)) + ' '
    if (node.nodeType === Node.TEXT_NODE) return node.nodeValue || ''
    if (node.nodeType !== Node.ELEMENT_NODE && node.nodeType !== Node.DOCUMENT_NODE && node.nodeType !== Node.DOCUMENT_FRAGMENT_NODE) return ''
    const tag = String(node.tagName || '').toLowerCase()
    if (['script', 'style', 'link', 'noscript', 'template'].includes(tag)) return ''
    return [...node.childNodes].map(child => serialize(child, inputIndex, marker)).join(' ')
  }
  const betweenMarkers = (serialized, marker, index, count) => {
    const startMarker = marker(index)
    const start = serialized.indexOf(startMarker)
    if (start < 0) return ''
    const bodyStart = start + startMarker.length
    const nextMarker = index + 1 < count ? marker(index + 1) : ''
    const end = nextMarker ? serialized.indexOf(nextMarker, bodyStart) : -1
    return end >= 0 ? serialized.slice(bodyStart, end) : serialized.slice(bodyStart)
  }
  const fallbackOptions = (value, count) => {
    const text = cleanNoise(value).replace(/^.*?\\[[\\d.]+分\\]/, '')
    const labels = Array.from({ length: count }, (_, index) => key(index))
    const positions = labels.map(label => ({ label, index: text.indexOf(label) })).filter(item => item.index >= 0).sort((a, b) => a.index - b.index)
    if (positions.length < count) return []
    return positions.map((item, index) => cleanOption(text.slice(item.index, positions[index + 1]?.index), labels.indexOf(item.label)))
  }
  const readParts = el => {
    const inputs = [...el.querySelectorAll('input[name$="_option"],input[type=radio],input[type=checkbox]')]
    if (inputs.length === 0) return { title: cleanQuestion(el.querySelector('.content,.subject,.question,.title')?.textContent || el.textContent), options: [] }
    const marker = index => '[[EXAMCOO_OPTION_INPUT_' + index + ']]'
    const inputIndex = new Map(inputs.map((input, index) => [input, index]))
    const serialized = norm(serialize(el, inputIndex, marker))
    const firstMarker = marker(0)
    const titleSource = serialized.includes(firstMarker) ? serialized.slice(0, serialized.indexOf(firstMarker)) : el.querySelector('.content,.subject,.question,.title')?.textContent || el.textContent
    let options = inputs.map((input, index) => ({ label: key(index), value: String(input.value || index), text: cleanOption(betweenMarkers(serialized, marker, index, inputs.length), index) }))
    if (options.every(option => !option.text || option.text === option.label)) {
      const fallback = fallbackOptions(el.textContent, inputs.length)
      options = options.map((option, index) => ({ ...option, text: fallback[index] || option.text || option.label }))
    }
    return { title: cleanQuestion(titleSource), options }
  }
  const hash = value => {
    let h = 0
    const s = String(value || '')
    for (let i = 0; i < s.length; i++) h = Math.imul(31, h) + s.charCodeAt(i) | 0
    return Math.abs(h).toString(16)
  }
  const key = i => String.fromCharCode(65 + i)
  const typeOf = code => code === '1' ? 'single' : code === '2' ? 'multiple' : code === '3' ? 'judge' : code === '4' ? 'fill_blank' : code === '5' ? 'long_text' : 'unknown'
  const readBlanks = (el, id) => [...el.querySelectorAll('input[type=text],textarea,.textAnswer[contenteditable=true],[contenteditable=true]')]
    .map((input, index) => ({ name: input.getAttribute('name') || input.id || id, index }))
  const truncateContext = value => {
    const text = String(value || '')
    return text.length > 6000 ? text.slice(0, 6000) + '...' : text
  }
  const readBlockContext = el => truncateContext(cleanNoise([...el.querySelectorAll('.blockBox')]
    .map(item => norm(item.textContent))
    .filter(Boolean)
    .join('\\n') || el.textContent))
  const contextById = new Map()
  let activeContext = ''
  for (const child of [...(document.querySelector('#paperContent') || document.body || document).children]) {
    if (child.matches?.('.blockContainer')) {
      const text = readBlockContext(child)
      if (text) activeContext = text
    } else if (child.matches?.('.singleContainer') && child.id && activeContext) {
      contextById.set(child.id, activeContext)
    }
  }
  const absImgUrl = raw => {
    const v = norm(raw)
    if (!v || /^data:/i.test(v)) return ''
    try {
      const u = new URL(v, location.href)
      return u.protocol === 'http:' || u.protocol === 'https:' ? u.toString() : ''
    } catch (e) { return '' }
  }
  const isDecoImg = url => /\\/themes\\/|getqrcode|favicon/i.test(url)
  const readImages = (el, fieldId) => {
    const stem = el.querySelector('.subjectPane,.subjectBox,.content,.subject,.question,.title') || el
    const seen = {}
    const images = []
    for (const img of stem.querySelectorAll('img,image-ocr')) {
      const url = absImgUrl(img.getAttribute('src') || img.getAttribute('data-src') || '')
      if (!url || seen[url] || isDecoImg(url)) continue
      seen[url] = true
      images.push({ id: fieldId + ':image:' + (images.length + 1), url, referer: location.href })
    }
    return images
  }
  const fields = [...document.querySelectorAll('#paperContent .singleContainer,.singleContainer')].map((el, i) => {
    const id = el.id || 'q' + (i + 1)
    const typeCode = String(id).split('_')[0].slice(1)
    const type = typeOf(typeCode)
    const { title, options } = readParts(el)
    const answerable = ['single', 'multiple', 'judge', 'fill_blank', 'long_text'].indexOf(type) >= 0
    const images = answerable ? readImages(el, 'examcoo:' + id) : []
    return {
      id,
      fieldId: 'examcoo:' + id,
      fingerprint: hash(['examcoo', typeCode, title, options.map(o => o.label + ':' + o.text).join('|')].join('\\n')),
      displayNo: i + 1,
      domName: id,
      type,
      title,
      ...(contextById.get(id) ? { context: contextById.get(id) } : {}),
      ...(options.length ? { options } : {}),
      ...(images.length ? { images } : {}),
      ...(type === 'fill_blank' ? { blanks: readBlanks(el, id) } : {}),
      visible: true,
    }
  })
  return { platform: 'examcoo', title: norm(document.title || document.querySelector('#paperTitle,h1,.paperTitle')?.textContent || ''), url: location.href, fields }
})()`;export const EXAMCOO_FILL_EXPRESSION=`((arg) => {
  const result = { objective: [], text: [] }
  const readText = el => el?.value ?? el?.innerText ?? el?.textContent ?? ''
  const textActions = [
    ...(arg.plan.textActions || []),
    ...(arg.plan.fillBlankActions || []),
    ...(arg.plan.textAnswerActions || []),
  ]
  const objectiveActions = [
    ...(arg.plan.objectiveActions || []),
    ...(arg.plan.choiceActions || []),
    ...(arg.plan.judgeActions || []),
  ]
  const fire = el => {
    for (const type of ['input','change','keyup','compositionend','blur']) {
      let event
      if (type === 'input' && typeof InputEvent !== 'undefined') {
        event = new InputEvent(type, { bubbles: true, inputType: 'insertText', data: readText(el) })
      } else {
        event = new Event(type, { bubbles: true })
      }
      el.dispatchEvent(event)
    }
  }
  const setNativeValue = (el, value) => {
    const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype
    const descriptor = Object.getOwnPropertyDescriptor(proto, 'value')
    if (descriptor?.set) descriptor.set.call(el, value)
    else el.value = value
  }
  const textTargets = (container, action) => {
    const all = [...container.querySelectorAll('.textAnswer[contenteditable=true],[contenteditable=true],textarea,input[type=text]')]
    const blanks = Array.isArray(action.blanks) ? action.blanks : []
    if (!blanks.length) return all.slice(0, 1)
    return blanks.flatMap((blank, index) => {
      const blankIndex = Number.isFinite(Number(blank.index)) ? Number(blank.index) : index
      const name = String(blank.name || '')
      const matched = name && name !== action.domName
        ? [...container.querySelectorAll('textarea[name="' + CSS.escape(name) + '"],input[name="' + CSS.escape(name) + '"],#' + CSS.escape(name))]
        : []
      return matched[0] || all[blankIndex] || []
    })
  }
  const writeText = (target, value) => {
    if (target?.isContentEditable || target?.getAttribute('contenteditable') === 'true') {
      target.focus()
      target.textContent = value
      target.innerText = value
      fire(target)
      return readText(target)
    }
    target.focus()
    setNativeValue(target, value)
    if (target.tagName?.toLowerCase() === 'input') target.setAttribute('value', value)
    fire(target)
    return readText(target)
  }
  for (const action of objectiveActions) {
    const container = document.getElementById(action.domName)
    if (!container) { result.objective.push({ fieldId: action.fieldId, clicked: 0, reason: 'container_not_found' }); continue }
    const inputs = [...container.querySelectorAll('input[name="' + CSS.escape(action.domName + '_option') + '"],input[type=checkbox],input[type=radio]')]
    let clicked = 0
    for (const indexText of action.values || []) {
      const input = inputs[Number(indexText)]
      if (!input) continue
      const target = input.closest('label') || input.nextElementSibling || input
      target.click()
      clicked += 1
    }
    result.objective.push({ fieldId: action.fieldId, clicked })
  }
  for (const action of textActions) {
    const container = document.getElementById(action.domName)
    if (!container) { result.text.push({ fieldId: action.fieldId, typed: 0, reason: 'container_not_found' }); continue }
    const targets = textTargets(container, action)
    const values = Array.isArray(action.value) ? action.value : [action.value]
    if (!targets.length) {
      result.text.push({ fieldId: action.fieldId, typed: 0, reason: 'input_not_found' })
      continue
    }
    const controls = targets.map((target, index) => {
      const value = String(values[index] ?? values[0] ?? '')
      const actual = writeText(target, value)
      return {
        tag: target.tagName?.toLowerCase?.() || '',
        id: target.id || '',
        name: target.getAttribute?.('name') || '',
        actualLength: String(actual || '').length,
      }
    })
    result.text.push({
      fieldId: action.fieldId,
      typed: targets.length,
      controls,
      actualLength: controls.reduce((sum, item) => sum + item.actualLength, 0),
    })
  }
  return result
})(arg)`;export const EXAMCOO_VERIFY_EXPRESSION=`((arg) => {
  const answerByField = new Map((arg.answers.items || []).map(item => [item.fieldId, item]))
  const norm = value => String(value || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const readText = el => el?.value ?? el?.innerText ?? el?.textContent ?? ''
  const answerTextValues = answer => {
    if (Array.isArray(answer?.answer)) {
      return answer.answer
        .map((item, index) => typeof item === 'object' && item
          ? { index: Number.isFinite(Number(item.index)) ? Number(item.index) : index, text: item.text ?? item.value }
          : { index, text: item })
        .sort((a, b) => a.index - b.index)
        .map(item => String(item.text || ''))
    }
    return [String(answer?.answer || '')]
  }
  const readTextTargets = (container, field) => {
    const all = [...container.querySelectorAll('.textAnswer[contenteditable=true],[contenteditable=true],textarea,input[type=text]')]
    if (field.type !== 'fill_blank' || !Array.isArray(field.blanks) || field.blanks.length === 0) return all.slice(0, 1)
    return field.blanks.flatMap((blank, index) => {
      const blankIndex = Number.isFinite(Number(blank.index)) ? Number(blank.index) : index
      const name = String(blank.name || '')
      const matched = name && name !== field.id && name !== field.domName
        ? [...container.querySelectorAll('textarea[name="' + CSS.escape(name) + '"],input[name="' + CSS.escape(name) + '"],#' + CSS.escape(name))]
        : []
      return matched[0] || all[blankIndex] || []
    })
  }
  const mismatches = []
  const textMismatches = []
  for (const field of arg.schema.fields || []) {
    const answer = answerByField.get(field.fieldId)
    if (!answer) continue
    const container = document.getElementById(field.id)
    if (!container) { mismatches.push({ fieldId: field.fieldId, displayNo: field.displayNo, expected: [], actual: ['missing'] }); continue }
    if (['single','multiple','judge'].includes(field.type)) {
      const expectedLabels = (Array.isArray(answer.answer) ? answer.answer : [answer.answer]).map(String)
      const expectedIndexes = expectedLabels.map(value => (field.options || []).findIndex(o => [o.label,o.value,o.text].map(String).includes(value))).filter(i => i >= 0).map(String).sort()
      const inputs = [...container.querySelectorAll('input[name="' + CSS.escape(field.id + '_option') + '"],input[type=checkbox],input[type=radio]')]
      const actual = inputs.map((input, index) => input.checked ? String(index) : '').filter(Boolean).sort()
      if (expectedIndexes.join('|') !== actual.join('|')) mismatches.push({ fieldId: field.fieldId, displayNo: field.displayNo, expected: expectedIndexes, actual })
    } else {
      const expectedValues = answerTextValues(answer)
      const targets = readTextTargets(container, field)
      expectedValues.forEach((expected, index) => {
        const actualText = readText(targets[index])
        if (expected && !actualText) {
          textMismatches.push({ fieldId: field.fieldId, displayNo: field.displayNo, blankIndex: index, expectedLength: expected.length, actualLength: 0, reason: 'empty' })
        } else if (expected && norm(actualText) !== norm(expected)) {
          textMismatches.push({ fieldId: field.fieldId, displayNo: field.displayNo, blankIndex: index, expectedLength: expected.length, actualLength: actualText.length, reason: 'text_mismatch' })
        }
      })
      if (expectedValues.length === 0 && targets.length === 0) {
        textMismatches.push({ fieldId: field.fieldId, displayNo: field.displayNo, expectedLength: 0, actualLength: 0, reason: 'input_not_found' })
      }
    }
  }
  return { ok: mismatches.length === 0 && textMismatches.length === 0, objective: { radioGroups: 0, radioEmpty: 0, checkGroups: 0, checkEmpty: 0, mismatches }, text: { empty: textMismatches.length, mismatches: textMismatches }, profile: { skipped: [], filled: [], unexpectedFilled: [] } }
})(arg)`;