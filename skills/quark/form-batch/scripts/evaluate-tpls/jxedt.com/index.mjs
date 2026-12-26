export const JXEDT_PROBE_EXPRESSION=`(() => {
  const pathname = location.pathname || ''
  const route = pathname.match(/^\\/([a-z])km([14])\\/([^/]+)(?:\\/\\d+)?\\/?$/i)
  const routeName = route?.[3] || ''
  const subject = route ? 'km' + route[2] : 'unknown'
  const examNavigationCount = document.querySelectorAll('.Qn-wrap .qn[data-order]').length
  const practiceNavigationCount = document.querySelectorAll('.board .list li[data-id]').length
  const examTitle = (document.querySelector('.kstm .name')?.textContent || '').trim()
  const examOptionCount = document.querySelectorAll('.kstm .option p').length
  const practiceTitle = (document.querySelector('.content .title p')?.textContent || '').trim()
  const practiceOptionCount = document.querySelectorAll('.content .options .option').length
  const examReady = routeName === 'mnks' && examNavigationCount > 0 && Boolean(document.querySelector('.Qn-wrap') || document.querySelector('.q-detail'))
  const practiceReady = ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
    && practiceNavigationCount > 0
    && Boolean(document.querySelector('.content .title') && practiceOptionCount >= 2)
  const questionContentEmpty = routeName === 'mnks'
    ? examNavigationCount > 0 && (!examTitle || examOptionCount === 0)
    : ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
      && practiceNavigationCount > 0 && (!practiceTitle || practiceOptionCount === 0)
  const pageKind = subject !== 'unknown' && examReady
    ? 'jxedt_sequential_exam'
    : subject !== 'unknown' && practiceReady
      ? 'jxedt_sequential_practice'
      : 'unsupported'
  const navigationCount = pageKind === 'jxedt_sequential_practice' ? practiceNavigationCount : examNavigationCount
  return {
    pageKind,
    subject,
    title: document.title,
    url: location.href,
    readyState: document.readyState,
    navigationCount,
    questionContentEmpty,
  }
})()`;export const JXEDT_READ_EXAM_META_EXPRESSION=`(() => {
  const pathname = location.pathname || ''
  const route = pathname.match(/^\\/([a-z])km([14])\\/([^/]+)(?:\\/\\d+)?\\/?$/i)
  const routeName = route?.[3] || ''
  const subject = route ? 'km' + route[2] : 'unknown'
  const examNavigationCount = document.querySelectorAll('.Qn-wrap .qn[data-order]').length
  const practiceNavigationCount = document.querySelectorAll('.board .list li[data-id]').length
  const pageKind = ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
    && practiceNavigationCount > 0
    && Boolean(document.querySelector('.content .title') && document.querySelectorAll('.content .options .option').length >= 2)
    ? 'jxedt_sequential_practice'
    : routeName === 'mnks' && examNavigationCount > 0
      ? 'jxedt_sequential_exam'
      : 'unsupported'
  const fullNavigation = pageKind === 'jxedt_sequential_practice'
    ? [...document.querySelectorAll('.board .list li[data-id]')]
    : [...document.querySelectorAll('.Qn-wrap .qn[data-order]')]
  const allOrders = fullNavigation.map((node, index) => pageKind === 'jxedt_sequential_practice'
    ? index
    : Number(node.getAttribute('data-order')))
  const navigationIds = fullNavigation.map((node, index) => pageKind === 'jxedt_sequential_practice'
    ? String(node.getAttribute('data-id') || '').trim()
    : 'exam:' + subject + ':' + String(allOrders[index]))
  const activeNode = pageKind === 'jxedt_sequential_practice'
    ? document.querySelector('.board .list li.current[data-id]')
    : document.querySelector('.Qn-wrap .qn.active[data-order]')
  const activeOrder = activeNode
    ? (pageKind === 'jxedt_sequential_practice'
      ? fullNavigation.indexOf(activeNode)
      : Number(activeNode.getAttribute('data-order')))
    : null
  const orders = allOrders
  const errors = []
  if (subject === 'unknown') errors.push('subject_not_supported')
  if (pageKind === 'unsupported') errors.push('page_mode_not_supported')
  if (orders.length === 0) errors.push('orders_empty')
  if (orders.some(order => !Number.isSafeInteger(order) || order < 0)) errors.push('order_invalid')
  if (navigationIds.some(id => !id) || new Set(navigationIds).size !== navigationIds.length) errors.push('navigation_id_invalid')
  return {
    ok: errors.length === 0,
    errors,
    pageKind,
    subject,
    total: allOrders.length,
    orders,
    allOrders,
    navigationIds,
    activeOrder: Number.isSafeInteger(activeOrder) ? activeOrder : null,
    pathname: (location.pathname || '/').replace(/\\/+$/, '') || '/',
    title: document.title,
  }
})()`;export const JXEDT_ACTIVATE_QUESTION_EXPRESSION=`((arg) => {
  const transitionKey = '__qwenAgentJxedtImageTransition__'
  const order = Number(arg?.order)
  if (!Number.isSafeInteger(order) || order < 0) {
    return { clicked: false, reason: 'order_invalid', order: null }
  }
  const route = (location.pathname || '').match(/^\\/([a-z])km([14])\\/([^/]+)(?:\\/\\d+)?\\/?$/i)
  const routeName = route?.[3] || ''
  const isPractice = ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
    && Boolean(document.querySelector('.content') && document.querySelectorAll('.content .options .option').length >= 1)
  const navigation = isPractice
    ? [...document.querySelectorAll('.board .list li[data-id]')]
    : [...document.querySelectorAll('.Qn-wrap .qn[data-order]')]
  const target = isPractice
    ? navigation[order]
    : navigation.find(node => Number(node.getAttribute('data-order')) === order)
  if (!target) return { clicked: false, reason: 'question_navigation_not_found', order }

  const previousTracker = window[transitionKey]
  try {
    previousTracker?.observer?.disconnect?.()
  } catch {
    if (previousTracker) previousTracker.observer = null
  }
  const sourceNode = isPractice
    ? document.querySelector('.board .list li.current[data-id]')
    : document.querySelector('.Qn-wrap .qn.active[data-order]')
  const sourceOrderValue = sourceNode
    ? (isPractice ? navigation.indexOf(sourceNode) : Number(sourceNode.getAttribute('data-order')))
    : null
  const beforeDetail = isPractice ? document.querySelector('.content') : document.querySelector('.q-detail')
  const imageSelector = isPractice ? 'img.pic' : '.q-img'
  const isVisibleNode = node => {
    const style = node ? getComputedStyle(node) : null
    return Boolean(
      node
      && !node.hidden
      && node.getAttribute('aria-hidden') !== 'true'
      && style?.display !== 'none'
      && style?.visibility !== 'hidden'
      && style?.opacity !== '0'
    )
  }
  const beforeImageNodes = beforeDetail ? [...beforeDetail.querySelectorAll(imageSelector)].filter(isVisibleNode) : []
  const isDetailVisible = node => {
    const style = node ? getComputedStyle(node) : null
    return Boolean(
      node
      && !node.hidden
      && node.getAttribute('aria-hidden') !== 'true'
      && style?.display !== 'none'
      && style?.visibility !== 'hidden'
      && style?.opacity !== '0'
    )
  }
  const tracker = {
    targetOrder: order,
    sourceOrder: Number.isSafeInteger(sourceOrderValue) ? sourceOrderValue : null,
    beforeDetail,
    beforeImageNodes,
    revision: 0,
    sawImageClear: beforeImageNodes.length === 0,
    imageNodeChanged: false,
    detailReplaced: false,
    lastDetailVisible: isDetailVisible(beforeDetail),
    observer: null,
  }
  const touchesImageSemantics = record => {
    const node = record.target
    if (record.type === 'attributes') {
      if (node?.matches?.(imageSelector) && (record.attributeName === 'src' || record.attributeName === 'data-src')) {
        const currentValue = node.getAttribute(record.attributeName)
        if (currentValue === record.oldValue) return false
        if (!currentValue || !record.oldValue) tracker.sawImageClear = true
        return true
      }
      if (node?.matches?.(isPractice ? '.content' : '.q-detail') && ['hidden', 'aria-hidden', 'style', 'class'].includes(record.attributeName)) {
        const visible = isDetailVisible(node)
        if (visible === tracker.lastDetailVisible) return false
        tracker.lastDetailVisible = visible
        if (!visible) tracker.sawImageClear = true
        return true
      }
      return false
    }
    if (record.type !== 'childList') return false
    const contains = (candidate, selector) =>
      candidate?.matches?.(selector) || candidate?.querySelector?.(selector)
    const addedImages = [...record.addedNodes].some(candidate => contains(candidate, imageSelector))
    const removedImages = [...record.removedNodes].some(candidate => contains(candidate, imageSelector))
    const detailChanged = [...record.addedNodes, ...record.removedNodes]
      .some(candidate => contains(candidate, isPractice ? '.content' : '.q-detail'))
    if (removedImages) tracker.sawImageClear = true
    if (addedImages || removedImages) tracker.imageNodeChanged = true
    if (detailChanged) tracker.detailReplaced = true
    return addedImages || removedImages || detailChanged
  }
  if (typeof window.MutationObserver === 'function') {
    tracker.observer = new window.MutationObserver(records => {
      let changed = false
      for (const record of records) {
        if (touchesImageSemantics(record)) changed = true
      }
      if (changed) tracker.revision += 1
    })
    const observeRoot = beforeDetail?.parentElement || document.body || document.documentElement
    if (observeRoot) {
      tracker.observer.observe(observeRoot, {
        subtree: true,
        childList: true,
        attributes: true,
        attributeOldValue: true,
        attributeFilter: ['src', 'data-src', 'hidden', 'aria-hidden', 'style', 'class'],
      })
    }
  }
  window[transitionKey] = tracker
  target.click()
  return { clicked: true, order }
})(arg)`;export const JXEDT_CLEANUP_TRANSITION_EXPRESSION=`(() => {
  const transitionKey = '__qwenAgentJxedtImageTransition__'
  const tracker = window[transitionKey]
  let disconnected = false
  try {
    tracker?.observer?.disconnect?.()
    disconnected = Boolean(tracker?.observer)
  } catch {
    disconnected = false
  }
  try {
    delete window[transitionKey]
  } catch {
    window[transitionKey] = undefined
  }
  return { cleaned: true, disconnected }
})()`;export const JXEDT_READ_CURRENT_EXPRESSION=`(() => {
  const transitionKey = '__qwenAgentJxedtImageTransition__'
  const norm = value => String(value || '').replace(/ /g, ' ').replace(/\\s+/g, ' ').trim()
  const route = (location.pathname || '').match(/^\\/([a-z])km([14])\\/([^/]+)(?:\\/\\d+)?\\/?$/i)
  const routeName = route?.[3] || ''
  const isPractice = ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
    && Boolean(document.querySelector('.content') && document.querySelectorAll('.content .options .option').length >= 1)
  const practiceNavigation = [...document.querySelectorAll('.board .list li[data-id]')]
  const activeNode = isPractice
    ? document.querySelector('.board .list li.current[data-id]')
    : document.querySelector('.Qn-wrap .qn.active[data-order]')
  const activeOrderValue = activeNode
    ? (isPractice ? practiceNavigation.indexOf(activeNode) : Number(activeNode.getAttribute('data-order')))
    : null
  const activeOrder = Number.isSafeInteger(activeOrderValue) && activeOrderValue >= 0 ? activeOrderValue : null
  const subject = route ? 'km' + route[2] : 'unknown'
  const navigationId = activeOrder === null
    ? ''
    : isPractice
      ? String(practiceNavigation[activeOrder]?.getAttribute('data-id') || '').trim()
      : 'exam:' + subject + ':' + String(activeOrder)
  const practiceTypeText = norm(document.querySelector('.content .title span')?.textContent)
  const practiceTitle = norm(document.querySelector('.content .title p')?.textContent)
  const examRawTitle = norm(document.querySelector('.kstm .name')?.textContent)
  const rawTitle = isPractice
    ? (practiceTypeText + (activeOrder !== null ? ' ' + (activeOrder + 1) + '、' : ' ') + practiceTitle).trim()
    : examRawTitle
  const titleMatch = isPractice
    ? null
    : rawTitle.match(/^(?:\\(|（|【|\\[)\\s*(判断题|单选题|多选题)\\s*(?:\\)|）|】|\\])\\s*(\\d+)\\s*[、.．:：]?\\s*(.+)$/)
  const typeText = isPractice ? practiceTypeText : titleMatch?.[1]
  const type = typeText === '判断题'
    ? 'judge'
    : typeText === '单选题'
      ? 'single'
      : typeText === '多选题'
        ? 'multiple'
        : null
  const questionNo = isPractice ? (activeOrder === null ? null : activeOrder + 1) : (titleMatch ? Number(titleMatch[2]) : null)
  const title = isPractice ? practiceTitle : norm(titleMatch?.[3])

  const optionNodes = isPractice
    ? [...document.querySelectorAll('.content .options .option')]
    : [...document.querySelectorAll('.kstm .option p')]
  const labelFromIndex = index => index >= 0 && index < 26 ? String.fromCharCode(65 + index) : ''
  const parseOptionText = (node, optionIndex) => {
    const raw = norm(node.textContent)
    const cleaned = raw.replace(/^[\\s·•○●◯〇]+/, '')
    const match = cleaned.match(/^([A-Z])(?:\\s*[：:、.．)）]|\\s+)(.*)$/i)
      || (!isPractice ? cleaned.match(/^([A-Z])(.+)$/i) : null)
    const fallbackLabel = isPractice ? labelFromIndex(optionIndex) : ''
    const label = (match?.[1] || fallbackLabel).toUpperCase()
    const text = match ? norm(match[2] || cleaned.slice(1)) : cleaned
    return { raw, label, text }
  }
  const parsedOptions = optionNodes.map((node, optionIndex) => {
    const parsed = parseOptionText(node, optionIndex)
    return {
      optionIndex,
      label: parsed.label,
      value: parsed.label,
      text: parsed.text,
      raw: parsed.raw,
    }
  })
  const buttonMapping = isPractice
    ? parsedOptions.map((option, index) => ({ label: option.label, answerIndex: index + 1 }))
    : [...document.querySelectorAll('.tm-answer .aswer > li[anser]')].map(node => {
      const raw = norm(node.textContent)
      const label = raw.match(/^([A-Z])(?:\\s|$)/i)?.[1]?.toUpperCase() || ''
      const answerIndex = Number(node.getAttribute('anser'))
      return { label, answerIndex }
    })
  const answerIndexByLabel = new Map(buttonMapping.map(mapping => [mapping.label, mapping.answerIndex]))
  const options = parsedOptions.map(option => ({
    label: option.label,
    value: option.value,
    text: option.text,
    answerIndex: answerIndexByLabel.get(option.label) ?? null,
  }))

  const detail = isPractice ? document.querySelector('.content') : document.querySelector('.q-detail')
  const detailStyle = detail ? getComputedStyle(detail) : null
  const detailVisible = Boolean(
    detail
    && !detail.hidden
    && detail.getAttribute('aria-hidden') !== 'true'
    && detailStyle?.display !== 'none'
    && detailStyle?.visibility !== 'hidden'
    && detailStyle?.opacity !== '0'
  )
  const invalidImageUrls = []
  const isVisibleNode = node => {
    const style = node ? getComputedStyle(node) : null
    return Boolean(
      node
      && !node.hidden
      && node.getAttribute('aria-hidden') !== 'true'
      && style?.display !== 'none'
      && style?.visibility !== 'hidden'
      && style?.opacity !== '0'
    )
  }
  const visibleImageNodes = detailVisible && detail
    ? [...detail.querySelectorAll(isPractice ? 'img.pic' : '.q-img')].filter(isVisibleNode)
    : []
  const imageCandidates = visibleImageNodes.flatMap((image, imageIndex) => {
      const source = image.currentSrc || image.getAttribute('src') || image.getAttribute('data-src') || ''
      if (!source) return []
      let url
      try {
        const parsed = new URL(source, document.baseURI)
        if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') throw new Error('unsupported_protocol')
        url = parsed.href
      } catch {
        invalidImageUrls.push(imageIndex)
        return []
      }
      return [{
        imageIndex,
        url,
        complete: image.complete === true,
        naturalWidth: Number(image.naturalWidth) || 0,
        naturalHeight: Number(image.naturalHeight) || 0,
      }]
    })
  const imagesReady = imageCandidates.length > 0
    && imageCandidates.every(image => image.complete && image.naturalWidth > 0)
  const imageStatus = imageCandidates.length === 0
    ? 'none'
    : imagesReady
      ? 'ready'
      : 'loading'
  const images = imagesReady
    ? imageCandidates.map(({ complete: _complete, ...image }) => image)
    : []
  const currentImageNodes = visibleImageNodes
  const tracker = window[transitionKey]
  let transition = null
  if (tracker && tracker.targetOrder === activeOrder) {
    const sameImageNodes = tracker.beforeImageNodes.length === currentImageNodes.length
      && tracker.beforeImageNodes.every((node, index) => node === currentImageNodes[index])
    if (!sameImageNodes && !tracker.imageNodeChanged) {
      tracker.imageNodeChanged = true
      tracker.revision += 1
    }
    if (detail !== tracker.beforeDetail && !tracker.detailReplaced) {
      tracker.detailReplaced = true
      tracker.revision += 1
    }
    if (
      tracker.beforeImageNodes.length > 0
      && (!detailVisible || currentImageNodes.length === 0)
      && !tracker.sawImageClear
    ) {
      tracker.sawImageClear = true
      tracker.revision += 1
    }
    transition = {
      targetOrder: tracker.targetOrder,
      sourceOrder: tracker.sourceOrder,
      hadImagesBefore: tracker.beforeImageNodes.length > 0,
      revision: tracker.revision,
      sameImageNodes,
      imageNodeChanged: tracker.imageNodeChanged,
      detailReplaced: tracker.detailReplaced,
      sawImageClear: tracker.sawImageClear,
    }
  }

  const errors = []
  if (activeOrder === null) errors.push('active_order_missing')
  if (!rawTitle) errors.push('raw_title_missing')
  if (!Number.isSafeInteger(questionNo) || questionNo < 1) errors.push('question_no_invalid')
  if (!type) errors.push('question_type_invalid')
  if (!title) errors.push('question_title_missing')
  if (options.length < 2) errors.push('options_incomplete')
  if (options.some(option => !option.label || !option.text)) errors.push('option_invalid')
  if (new Set(options.map(option => option.label)).size !== options.length) errors.push('option_label_duplicate')
  if (buttonMapping.length !== options.length) errors.push('button_mapping_incomplete')
  if (buttonMapping.some(mapping => !mapping.label || !Number.isSafeInteger(mapping.answerIndex) || mapping.answerIndex < 1)) errors.push('button_mapping_invalid')
  if (new Set(buttonMapping.map(mapping => mapping.label)).size !== buttonMapping.length) errors.push('button_label_duplicate')
  if (new Set(buttonMapping.map(mapping => mapping.answerIndex)).size !== buttonMapping.length) errors.push('button_index_duplicate')
  if (options.some(option => !Number.isSafeInteger(option.answerIndex) || option.answerIndex < 1)) errors.push('option_button_unmapped')
  if (invalidImageUrls.length > 0) errors.push('image_url_invalid')

  return {
    ok: errors.length === 0 && imageStatus !== 'loading',
    errors,
    activeOrder,
    navigationId,
    questionNo: Number.isSafeInteger(questionNo) ? questionNo : null,
    type,
    title,
    rawTitle,
    options,
    buttonMapping,
    images,
    imageState: {
      detailVisible,
      status: imageStatus,
      candidateCount: imageCandidates.length,
      invalidCount: invalidImageUrls.length,
      ...(transition ? { transition } : {}),
    },
  }
})()`;export const JXEDT_FILL_CURRENT_EXPRESSION=`((arg) => {
  const norm = value => String(value || '').replace(/\\s+/g, ' ').trim()
  const expected = arg?.expected && typeof arg.expected === 'object' ? arg.expected : null
  const type = norm(expected?.type)
  const rawAnswers = Array.isArray(arg?.answerValues)
    ? arg.answerValues
    : Array.isArray(arg?.answer)
      ? arg.answer
      : [arg?.answer]
  const answerValues = rawAnswers.map(value => norm(value).toUpperCase())
  if (!['judge', 'single', 'multiple'].includes(type)) {
    return { ok: false, clicked: false, reason: 'question_type_invalid', changedLabels: [] }
  }
  if (answerValues.some(label => !/^[A-Z]$/.test(label))) {
    return { ok: false, clicked: false, reason: 'answer_label_invalid', changedLabels: [] }
  }
  if (new Set(answerValues).size !== answerValues.length) {
    return { ok: false, clicked: false, reason: 'answer_label_duplicate', changedLabels: [] }
  }
  if ((type === 'judge' || type === 'single') && answerValues.length !== 1) {
    return { ok: false, clicked: false, reason: 'single_answer_count_invalid', changedLabels: [] }
  }
  if (type === 'multiple' && answerValues.length < 1) {
    return { ok: false, clicked: false, reason: 'multiple_answer_empty', changedLabels: [] }
  }

  const route = (location.pathname || '').match(/^\\/([a-z])km([14])\\/([^/]+)(?:\\/\\d+)?\\/?$/i)
  const routeName = route?.[3] || ''
  const isPractice = ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
    && Boolean(document.querySelector('.content') && document.querySelectorAll('.content .options .option').length >= 1)
  const labelFromIndex = index => index >= 0 && index < 26 ? String.fromCharCode(65 + index) : ''
  const parsePracticeLabel = (node, index) => {
    const raw = norm(node.textContent).replace(/^[\\s·•○●◯〇]+/, '')
    const label = raw.match(/^([A-Z])(?:\\s*[：:、.．)）]|\\s+)/i)?.[1]?.toUpperCase()
    return label || labelFromIndex(index)
  }
  const buttons = isPractice
    ? [...document.querySelectorAll('.content .options .option')].map((node, index) => {
      const label = parsePracticeLabel(node, index)
      return { node, label, answerIndex: index + 1 }
    })
    : [...document.querySelectorAll('.tm-answer .aswer > li[anser]')].map(node => {
      const label = norm(node.textContent).match(/^([A-Z])(?:\\s|$)/i)?.[1]?.toUpperCase() || ''
      const answerIndex = Number(node.getAttribute('anser'))
      return { node, label, answerIndex }
    })
  const navigation = isPractice
    ? [...document.querySelectorAll('.board .list li[data-id]')]
    : [...document.querySelectorAll('.Qn-wrap .qn[data-order]')]
  const activeNode = isPractice
    ? document.querySelector('.board .list li.current[data-id]')
    : document.querySelector('.Qn-wrap .qn.active[data-order]')
  const order = activeNode
    ? (isPractice ? navigation.indexOf(activeNode) : Number(activeNode.getAttribute('data-order')))
    : null
  const subject = route ? 'km' + route[2] : 'unknown'
  const navigationId = Number.isSafeInteger(order) && order >= 0
    ? (isPractice
      ? String(navigation[order]?.getAttribute('data-id') || '').trim()
      : 'exam:' + subject + ':' + String(order))
    : ''
  const practiceTypeText = norm(document.querySelector('.content .title span')?.textContent)
  const practiceTitle = norm(document.querySelector('.content .title p')?.textContent)
  const examRawTitle = norm(document.querySelector('.kstm .name')?.textContent)
  const titleMatch = isPractice
    ? null
    : examRawTitle.match(/^(?:\\(|（|【|\\[)\\s*(判断题|单选题|多选题)\\s*(?:\\)|）|】|\\])\\s*(\\d+)\\s*[、.．:：]?\\s*(.+)$/)
  const currentTypeText = isPractice ? practiceTypeText : titleMatch?.[1]
  const currentType = currentTypeText === '判断题'
    ? 'judge'
    : currentTypeText === '单选题'
      ? 'single'
      : currentTypeText === '多选题'
        ? 'multiple'
        : null
  const questionNo = isPractice ? (Number.isSafeInteger(order) ? order + 1 : null) : Number(titleMatch?.[2])
  const title = isPractice ? practiceTitle : norm(titleMatch?.[3])
  const optionNodes = isPractice
    ? [...document.querySelectorAll('.content .options .option')]
    : [...document.querySelectorAll('.kstm .option p')]
  const options = optionNodes.map((node, index) => {
    const raw = norm(node.textContent).replace(/^[\\s·•○●◯〇]+/, '')
    const match = raw.match(/^([A-Z])(?:\\s*[：:、.．)）]|\\s+)(.*)$/i)
      || (!isPractice ? raw.match(/^([A-Z])(.+)$/i) : null)
    const label = (match?.[1] || (isPractice ? labelFromIndex(index) : '')).toUpperCase()
    return {
      label,
      text: match ? norm(match[2] || raw.slice(1)) : raw,
      answerIndex: buttons.find(button => button.label === label)?.answerIndex ?? null,
    }
  })
  const sensitiveImageKey = key => /(?:^|[-_.])(token|signature|auth|authorization|key|api[-_]?key|expires?|credential|secret)(?:$|[-_.])/.test(String(key || '').toLowerCase())
    || ['_', 't', 'ts', 'timestamp'].includes(String(key || '').toLowerCase())
  const imageIdentity = value => {
    try {
      const url = new URL(value, document.baseURI)
      if (url.protocol !== 'http:' && url.protocol !== 'https:') return ''
      url.username = ''
      url.password = ''
      url.hash = ''
      const entries = [...url.searchParams.entries()]
        .filter(([key]) => !sensitiveImageKey(key))
        .sort(([leftKey, leftValue], [rightKey, rightValue]) => leftKey.localeCompare(rightKey) || leftValue.localeCompare(rightValue))
      url.search = ''
      for (const [key, entryValue] of entries) url.searchParams.append(key, entryValue)
      return url.origin + url.pathname + url.search
    } catch {
      return ''
    }
  }
  const detail = isPractice ? document.querySelector('.content') : document.querySelector('.q-detail')
  const isVisibleNode = node => {
    const style = node ? getComputedStyle(node) : null
    return Boolean(node
      && !node.hidden
      && node.getAttribute('aria-hidden') !== 'true'
      && style?.display !== 'none'
      && style?.visibility !== 'hidden'
      && style?.opacity !== '0')
  }
  const imageIdentities = isVisibleNode(detail)
    ? [...detail.querySelectorAll(isPractice ? 'img.pic' : '.q-img')]
      .filter(isVisibleNode)
      .map(image => imageIdentity(image.currentSrc || image.getAttribute('src') || image.getAttribute('data-src') || ''))
      .filter(Boolean)
    : []
  const sha1 = input => {
    const text = unescape(encodeURIComponent(String(input || '')))
    const words = []
    for (let index = 0; index < text.length; index += 1) {
      words[index >> 2] = (words[index >> 2] || 0)
        | text.charCodeAt(index) << (24 - (index % 4) * 8)
    }
    const bitLength = text.length * 8
    words[bitLength >> 5] = (words[bitLength >> 5] || 0) | 0x80 << (24 - bitLength % 32)
    words[((bitLength + 64 >> 9) << 4) + 15] = bitLength
    let h0 = 0x67452301
    let h1 = 0xefcdab89
    let h2 = 0x98badcfe
    let h3 = 0x10325476
    let h4 = 0xc3d2e1f0
    const rotate = (value, bits) => value << bits | value >>> (32 - bits)
    for (let block = 0; block < words.length; block += 16) {
      const schedule = []
      for (let index = 0; index < 80; index += 1) {
        schedule[index] = index < 16
          ? (words[block + index] || 0)
          : rotate(schedule[index - 3] ^ schedule[index - 8] ^ schedule[index - 14] ^ schedule[index - 16], 1)
      }
      let a = h0
      let b = h1
      let c = h2
      let d = h3
      let e = h4
      for (let index = 0; index < 80; index += 1) {
        const group = Math.floor(index / 20)
        const f = group === 0 ? (b & c) | (~b & d) : group === 2 ? (b & c) | (b & d) | (c & d) : b ^ c ^ d
        const k = [0x5a827999, 0x6ed9eba1, 0x8f1bbcdc, 0xca62c1d6][group]
        const temp = (rotate(a, 5) + f + e + k + schedule[index]) | 0
        e = d
        d = c
        c = rotate(b, 30)
        b = a
        a = temp
      }
      h0 = (h0 + a) | 0
      h1 = (h1 + b) | 0
      h2 = (h2 + c) | 0
      h3 = (h3 + d) | 0
      h4 = (h4 + e) | 0
    }
    return [h0, h1, h2, h3, h4]
      .map(value => (value >>> 0).toString(16).padStart(8, '0')).join('')
  }
  const fingerprint = sha1([
    subject,
    questionNo,
    currentType,
    title,
    options.map(option => option.label + ':' + option.text).join('|'),
    imageIdentities.join('|'),
  ].map(value => norm(value)).join('\\n')).slice(0, 20)
  const fieldId = 'jxedt:' + subject + ':' + String(questionNo) + ':' + fingerprint.slice(0, 12)
  const same = (left, right) => JSON.stringify(left) === JSON.stringify(right)
  if (!expected
    || typeof expected.fieldId !== 'string' || !expected.fieldId
    || typeof expected.fingerprint !== 'string' || !expected.fingerprint
    || fieldId !== expected.fieldId
    || fingerprint !== expected.fingerprint
    || order !== expected.order
    || questionNo !== expected.questionNo
    || navigationId !== expected.navigationId
    || currentType !== expected.type
    || title !== expected.title
    || !same(options, expected.options)
    || !same(imageIdentities, expected.imageIdentities || [])) {
    return { ok: false, clicked: false, reason: 'binding_mismatch', changedLabels: [] }
  }
  if (
    buttons.length < 2
    || buttons.some(button => !button.label || !Number.isSafeInteger(button.answerIndex) || button.answerIndex < 1)
    || new Set(buttons.map(button => button.label)).size !== buttons.length
    || new Set(buttons.map(button => button.answerIndex)).size !== buttons.length
  ) {
    return { ok: false, clicked: false, reason: 'answer_button_mapping_invalid', changedLabels: [] }
  }
  const buttonByLabel = new Map(buttons.map(button => [button.label, button]))
  const unknownLabels = answerValues.filter(label => !buttonByLabel.has(label))
  if (unknownLabels.length > 0) {
    return { ok: false, clicked: false, reason: 'answer_button_not_found', changedLabels: [] }
  }

  const targetLabels = new Set(answerValues)
  const activeLabels = new Set(buttons
    .filter(button => button.node.classList.contains('active') || button.node.classList.contains('selected'))
    .map(button => button.label))
  const changedLabels = type === 'multiple'
    ? buttons
      .filter(button => targetLabels.has(button.label) !== activeLabels.has(button.label))
      .map(button => button.label)
    : activeLabels.has(answerValues[0])
      ? []
      : [answerValues[0]]
  const needsPracticeMultiConfirm = isPractice && type === 'multiple'
  if (changedLabels.length === 0 && !needsPracticeMultiConfirm) {
    return { ok: true, clicked: false, alreadySelected: true, changedLabels: [] }
  }

  const isLocked = node => {
    const className = norm(node.className)
    const style = getComputedStyle(node)
    return node.disabled === true
      || node.hasAttribute('disabled')
      || node.getAttribute('aria-disabled') === 'true'
      || node.getAttribute('data-disabled') === 'true'
      || /(?:^|\\s)(?:disabled|locked?|forbidden|no-click)(?:\\s|$)/i.test(className)
      || style.pointerEvents === 'none'
      || style.display === 'none'
      || style.visibility === 'hidden'
  }
  const changedButtons = changedLabels.map(label => buttonByLabel.get(label))
  const locked = changedButtons.find(button => isLocked(button.node))
  if (locked) {
    return { ok: false, clicked: false, reason: 'answer_button_locked', failedLabel: locked.label, changedLabels: [] }
  }

  const appliedLabels = []
  for (const button of changedButtons) {
    try {
      button.node.click()
      appliedLabels.push(button.label)
    } catch {
      return {
        ok: false,
        clicked: appliedLabels.length > 0,
        reason: 'answer_button_click_failed',
        failedLabel: button.label,
        changedLabels: appliedLabels,
      }
    }
  }
  let confirmClicked = false
  if (needsPracticeMultiConfirm) {
    const confirmButton = document.querySelector('.detail-main .content .button, .content .button')
    if (!confirmButton) {
      return { ok: false, clicked: appliedLabels.length > 0, reason: 'practice_multi_confirm_not_found', changedLabels: appliedLabels }
    }
    if (isLocked(confirmButton)) {
      const active = confirmButton.classList.contains('button-active')
      if (active) {
        return { ok: false, clicked: appliedLabels.length > 0, reason: 'practice_multi_confirm_locked', changedLabels: appliedLabels }
      }
      if (changedLabels.length === 0) {
        return { ok: true, clicked: false, alreadySelected: true, changedLabels: [] }
      }
      return { ok: false, clicked: appliedLabels.length > 0, reason: 'practice_multi_confirm_not_ready', changedLabels: appliedLabels }
    }
    if (!confirmButton.classList.contains('button-active') && answerValues.length >= 2) {
      return { ok: false, clicked: appliedLabels.length > 0, reason: 'practice_multi_confirm_not_ready', changedLabels: appliedLabels }
    }
    try {
      confirmButton.click()
      confirmClicked = true
    } catch {
      return { ok: false, clicked: appliedLabels.length > 0, reason: 'practice_multi_confirm_click_failed', changedLabels: appliedLabels }
    }
  }
  return {
    ok: true,
    clicked: appliedLabels.length > 0 || confirmClicked,
    alreadySelected: appliedLabels.length === 0 && !confirmClicked,
    changedLabels: appliedLabels,
    ...(confirmClicked ? { confirmClicked: true } : {}),
  }
})(arg)`;export const JXEDT_CLEAR_CURRENT_EXPRESSION=`((arg) => {
  const expectedOrder = Number(arg?.order)
  const route = (location.pathname || '').match(/^\\/([a-z])km([14])\\/([^/]+)(?:\\/\\d+)?\\/?$/i)
  const routeName = route?.[3] || ''
  const isPractice = ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
  const activeNode = isPractice
    ? document.querySelector('.board .list li.current[data-id]')
    : document.querySelector('.Qn-wrap .qn.active[data-order]')
  const navigation = isPractice
    ? [...document.querySelectorAll('.board .list li[data-id]')]
    : [...document.querySelectorAll('.Qn-wrap .qn[data-order]')]
  const actualOrder = activeNode
    ? (isPractice ? navigation.indexOf(activeNode) : Number(activeNode.getAttribute('data-order')))
    : -1
  if (!Number.isSafeInteger(expectedOrder) || actualOrder !== expectedOrder) {
    return { ok: false, reason: 'active_question_mismatch' }
  }
  const options = isPractice
    ? [...document.querySelectorAll('.content .options .option')]
    : [...document.querySelectorAll('.tm-answer .aswer > li[anser]')]
  if (options.length === 0) return { ok: false, reason: 'answer_control_not_found' }
  for (const option of options) {
    try {
      option.classList.remove('active', 'selected', 'checked', 'on', 'current')
      const input = option.querySelector('input[type=radio],input[type=checkbox]')
      if (input) {
        const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'checked')?.set
        if (setter) setter.call(input, false)
        else input.checked = false
        input.removeAttribute('checked')
        for (const type of ['input', 'change', 'blur']) input.dispatchEvent(new Event(type, { bubbles: true }))
      }
    } catch { return { ok: false, reason: 'answer_clear_failed' } }
  }
  const selected = options.filter(option => option.classList.contains('active') || option.classList.contains('selected'))
  return { ok: selected.length === 0, reason: selected.length === 0 ? undefined : 'clear_verification_failed', attempted: true }
})(arg)`;export const JXEDT_NEXT_EXPRESSION=`((arg) => {
  const route = (location.pathname || '').match(/^\\/([a-z])km([14])\\/([^/]+)(?:\\/\\d+)?\\/?$/i)
  const routeName = route?.[3] || ''
  const isPractice = ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
    && Boolean(document.querySelector('.content') && document.querySelectorAll('.content .options .option').length >= 1)
  const expectedOrder = Number(arg?.order)
  const targetOrder = Number(arg?.targetOrder)
  if (isPractice && Number.isSafeInteger(expectedOrder)) {
    const navigation = [...document.querySelectorAll('.board .list li[data-id]')]
    const current = document.querySelector('.board .list li.current[data-id]')
    const currentOrder = current ? navigation.indexOf(current) : null
    if (Number.isSafeInteger(currentOrder) && currentOrder > expectedOrder) {
      return {
        moved: !Number.isSafeInteger(targetOrder) || currentOrder === targetOrder,
        autoAdvanced: true,
        activeOrder: currentOrder,
      }
    }
    if (Number.isSafeInteger(currentOrder) && currentOrder !== expectedOrder) {
      return { moved: false, reason: 'current_question_changed', activeOrder: currentOrder }
    }
  }
  const target = isPractice ? document.querySelector('.content .page .next') : document.querySelector('.btn.next')
  if (!target) return { moved: false, reason: 'next_not_found' }
  const className = String(target.className || '').replace(/\\s+/g, ' ').trim()
  const style = getComputedStyle(target)
  const locked = target.disabled === true
    || target.hasAttribute('disabled')
    || target.getAttribute('aria-disabled') === 'true'
    || target.getAttribute('data-disabled') === 'true'
    || /(?:^|\\s)(?:disabled|locked?|forbidden|no-click)(?:\\s|$)/i.test(className)
    || style.pointerEvents === 'none'
    || style.display === 'none'
    || style.visibility === 'hidden'
  if (locked) return { moved: false, reason: 'next_button_locked' }
  try {
    target.click()
    return { moved: true }
  } catch {
    return { moved: false, reason: 'next_button_click_failed' }
  }
})(arg)`;export const JXEDT_GO_FIRST_EXPRESSION=`(() => {
  const route = (location.pathname || '').match(/^\\/([a-z])km([14])\\/([^/]+)(?:\\/\\d+)?\\/?$/i)
  const routeName = route?.[3] || ''
  const isPractice = ['sxlx', 'zxlx', 'zjlx', 'yct', 'wdct'].includes(routeName)
    && Boolean(document.querySelector('.content') && document.querySelectorAll('.content .options .option').length >= 1)
  const target = isPractice
    ? document.querySelector('.board .list li[data-id]')
    : [...document.querySelectorAll('.Qn-wrap .qn[data-order]')]
      .find(node => Number(node.getAttribute('data-order')) === 0)
  if (!target) return { moved: false, reason: 'first_question_not_found' }
  target.click()
  return { moved: true, method: isPractice ? 'practice_list' : 'data_order' }
})()`;