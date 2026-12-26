import{SELECTION_SIGNAL_JS}from"./selection-signal.mjs";import{GENERIC_VISIBILITY_PRIMITIVES_JS}from"./visibility-primitives.mjs";export const PAGINATION_STAMP="data-fb-page";export const GENERIC_PAGINATION_PROBE_EXPRESSION=`((arg) => {
${SELECTION_SIGNAL_JS}
${GENERIC_VISIBILITY_PRIMITIVES_JS}
  const STAMP = '${PAGINATION_STAMP}'
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  // 题目比对用的归一：去全部空白与零宽字符，全角标点折成半角。只动标点不动汉字与字母，
  // 否则会把"第1字母是A么"与"第2字母是A么"这种只差一个字的真不同题碾成同一道。
  // JS 的 \\s 不覆盖 U+200B 类零宽字符，必须单列。
  const FOLD_MAP = {
    '，': ',', '：': ':', '；': ';', '？': '?', '！': '!', '。': '.', '、': ',',
    '（': '(', '）': ')', '［': '[', '］': ']', '【': '[', '】': ']',
    '．': '.', '－': '-', '～': '~', '％': '%', '＃': '#', '＆': '&',
    '“': '"', '”': '"', '‘': "'", '’': "'",
  }
  const fold = value => {
    const text = String(value ?? '')
      .replace(/[\\u200b-\\u200d\\ufeff\\u00ad\\u2060]/g, '')
      .replace(/\\s+/g, '')
    let out = ''
    for (const ch of text) out += FOLD_MAP[ch] === undefined ? ch : FOLD_MAP[ch]
    return out
  }
  const attrEscape = value => String(value ?? '').replace(/\\\\/g, '\\\\\\\\').replace(/"/g, '\\\\"')
  const styleOf = el => {
    try { return getComputedStyle(el) } catch { return undefined }
  }
  // 可见性统一走 visibility-primitives 的共用事实源：扫描器、静态 IR 与本探测器共用同一判据，
  // 三处各写一份必然逐渐漂移；共用实现还多覆盖了 content-visibility，而预渲染题卡正是
  // 用它隐藏的常见现代写法。不接入布局盒判据（hasRenderedLayoutBox）：那一条对零尺寸元素
  // fail-closed，会把 inline 与被裁剪的可点控件误删成不可用，风险方向是提前收工漏答后半卷。
  //
  // 一律 failOpen：判不出可见性时宁可把控件收成候选多点一次，也不能提前收工。
  // 走完整祖先链是必需的：分页卷常把整卷题目预渲染成一叠题卡、只显示当前那张，于是
  // 隐藏题卡里的"下一题"会被收成候选（点它页面毫无反应），隐藏题卡的题面也会进指纹
  // （切卡后指纹纹丝不动，翻页被判成 page_not_advanced 提前收工）。
  const isVisible = el => hasVisibleStyleTree(el, true)
  // 只看祖先、不看控件自身的变体：原生 radio 被 display:none 藏起来、由自绘标签代点
  // 是极常见的写法，连它一起排掉会让这类页面的选项数恒为 0。parentElement 缺失时
  // 共用原语直接返回可见，正好得出"不在隐藏子树"。
  const isInHiddenSubtree = el => !hasVisibleStyleTree(el?.parentElement, true)
  // 两阶段答题页会把同一个「下一题」控件复用成两个动作：未确认时先展示答案反馈，已确认时
  // 才真正换题。这里只识别反馈区的可见语义，不看类名和站点结构；调用方还会同时验证旧题
  // 仍在页面上，并且只在信号从无到有时允许一次受控重试，避免把普通页面变化当成双击理由。
  const ANSWER_FEEDBACK_PATTERNS = [
    ['answer_key', /(?:^|\\n)\\s*(?:参考答案|正确答案|标准答案|correct\\s+answer)\\s*[:：]?/i],
    ['user_answer', /(?:^|\\n)\\s*(?:您的答案|你的答案|我的答案|所选答案|已选答案|your\\s+answer)\\s*[:：]?/i],
    ['explanation', /(?:^|\\n)\\s*(?:答案解析|题目解析|解析|explanation)\\s*[:：]?/i],
  ]
  // 题面被 aria-hidden 挡光时站点自己给出的转述（腾讯问卷把题号、题干、题型标记全塞进
  // aria-hidden 子树，另在 <h2> 上挂 aria-label）。必须与扫描器的题面取文同口径：存留率的
  // 分母是上一轮扫描器给出的题面文本，扫描器补了 aria-label 而这里不补，这类页面的题面
  // 在 haystack 里永远找不到，存留率恒为 0，原地打转会被当成真翻页直接收工。
  // 条件也与扫描器一致：元素自身可见（预渲染隐藏题卡的 aria-label 不算，否则指纹恒定）、
  // 子树里没有可见文本（有则题面已从文本节点取到，再补就是重复）、选项承载体不补。
  const withheldLabelTexts = () => {
    const result = []
    for (const el of [...document.querySelectorAll('[aria-label]')]) {
      const label = norm(el.getAttribute('aria-label'))
      if (!label) continue
      const tag = String(el.tagName || '').toLowerCase()
      if (['input', 'textarea', 'select', 'button', 'a'].includes(tag)) continue
      if (el.matches?.(SELECTION_BEARER_SELECTOR)) continue
      if (!isVisible(el)) continue
      let hasVisibleText = false
      const localWalker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT)
      while (localWalker.nextNode()) {
        if (!norm(localWalker.currentNode.nodeValue)) continue
        const parent = localWalker.currentNode.parentElement
        if (parent && !isVisible(parent)) continue
        hasVisibleText = true
        break
      }
      if (!hasVisibleText) result.push(label)
    }
    return result
  }
  // 站点用什么标签做"下一题"完全不可预测：v.233 是 cursor:pointer 的 div，
  // kaoshi100 是 li，kaoshibao 是 button。所以 tag/role 命中之外必须保留 cursor 判据。
  const isClickable = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    if (tag === 'button' || tag === 'a' || tag === 'li' || tag === 'dd') return true
    const role = String(el?.getAttribute?.('role') || '').toLowerCase()
    if (['button', 'link', 'listitem', 'tab'].includes(role)) return true
    return styleOf(el)?.cursor === 'pointer'
  }
  // disabled 只认页面给出的权威信号。class 里带 "disabled" 是常见写法但不可靠，
  // 认它会把可用的推进控件误判成到头了，直接导致漏答后半卷——宁可多点一次也不提前收工。
  const isDisabled = el => {
    if (el?.disabled === true) return true
    const aria = String(el?.getAttribute?.('aria-disabled') || '').trim().toLowerCase()
    return aria === 'true' || aria === '1'
  }
  // 否定词表：命中即排除，优先级高于正向词。交卷/提交是不可逆动作，绝不能被当成推进控件；
  // "答对自动下一题" 这类开关文案也在表里——它是设置项而不是推进按钮。
  const FORBIDDEN = /(交卷|提交|结束考试|结束答题|完成考试|保存|评分|查看成绩|成绩单|退出|放弃|重做|重新开始|自动下一题|自动翻页|自动跳转|自动切换|submit|finish|score|exit|quit|restart)/i
  // 正向词表。"继续"单独太宽（继续学习/继续观看），只收窄到明确的答题语境。
  const ADVANCE = /(下一题|下一页|下一小题|下一道|继续答题|继续做题|next\\s*(question|page|item)?|下一步)/i
  // 图标语义词单列：纯图标按钮的可访问名是图标名而不是人话，jsj.top 的下一题就叫 angle-down。
  // 方向必须同时认 down 和 right——横排试卷的下一题在右边，纵向卡片式问卷的下一题在下边；
  // 只认 right 会在纵向布局上一个控件都找不到，只认 down 则反之。整词匹配，避免把
  // "arrow-down 展开全部解析" 这类说明文字当成推进控件。
  const ADVANCE_ICON = /^(icon[-_ ]?)?(angle|chevron|caret|arrow)([-_ ](double|circle|square))?[-_ ](down|right|forward)$/i
  const isNavForward = value => {
    const text = norm(value)
    if (!text) return false
    if (FORBIDDEN.test(text)) return false
    return ADVANCE.test(text) || ADVANCE_ICON.test(text)
  }
  // 推进控件的语义分级。一页一题的卷子配一张分页答题卡时，页面上会同时出现"下一题"和
  // "下一页"，而两者点下去的效果完全不同：前者换题，后者只翻答题卡的页码。实测 kaoshi100
  // 130 题的卷子上两者并存，取靶只按 DOM 顺序等于抛硬币，选中哪个纯属运气。
  // 'question' 明确指向题，最该优先；'page' 的"页"是题页还是卡页无从分辨，排在最后；
  // 'other'（下一步 / next / 图标名）语义弱，但它至少不会指向答题卡，所以居中。
  const QUESTION_ADVANCE = /(下一题|下一小题|下一道|继续答题|继续做题|next\\s*question)/i
  const PAGE_ADVANCE = /(下一页|next\\s*page)/i
  const advanceLevelOf = names => {
    if (names.some(name => QUESTION_ADVANCE.test(norm(name)))) return 'question'
    if (names.some(name => PAGE_ADVANCE.test(norm(name)))) return 'page'
    return 'other'
  }
  // 可访问名的来源不止 textContent。纯图标按钮把语义藏在别处：jsj.top 是
  // <svg><title>angle-down</title></svg>（svg 的 title 文本会计入宿主元素的 textContent），
  // kaoshi100 放在 title 属性，还有站点用 img[alt]。少收一处来源，就把一个本可以按语义识别的
  // 控件降级成"零文案盲试"，代价是多点一次未知元素。
  const accessibleNames = el => {
    const names = []
    const own = norm(el.textContent)
    // 长文本几乎不会是按钮，且外层容器的 textContent 会整段命中——只掐掉这一路，属性名照常参与。
    if (own && own.length <= 16) names.push(own)
    for (const attr of ['aria-label', 'title', 'alt']) {
      const value = norm(el.getAttribute?.(attr) || '')
      if (value) names.push(value)
    }
    try {
      const img = el.querySelector?.('img[alt]')
      const alt = img ? norm(img.getAttribute('alt')) : ''
      if (alt) names.push(alt)
    } catch { /* querySelector 在个别宿主上会抛，可访问名少一路不影响正确性 */ }
    return names
  }
  // 子树里有没有可访问名载体。纯图标按钮常把名字挂在内层 span 上，元素自身一个属性都查不到
  // （牛客富文本工具栏：<button><span aria-label="Zitiyanse001"><svg/></span></button>），
  // 于是 accessibleNames 空手而归，看着像"除了类名没有任何语义"，其实名字明明写着。
  // 名字读得出来却不是方向词，说明它不是翻页控件——站点真想让人和读屏器认出"下一题"时，
  // 不会把名字写成字体颜色。
  //
  // 只查名字载体，不查 svg / img 本身：koolearn 那种真正的裸 div 子树里空无一物，而"有 svg
  // 却没有任何名字"的箭头依然读不出语义，那才是零文案对偶这条兜底该管的情形，不能一起挡掉。
  // 抛错时按"没有名字"退化，与本文件一贯的 failOpen 同向：宁可多点一次也不提前收工。
  const hasNamedDescendant = el => {
    try {
      for (const node of [...el.querySelectorAll('[aria-label],[title],img[alt]')]) {
        for (const attr of ['aria-label', 'title', 'alt']) {
          if (norm(node.getAttribute?.(attr) || '')) return true
        }
      }
      return false
    } catch { return false }
  }
  // 提交语义按结构判定，与文案判据独立：文案说"下一步"、结构却是 submit 的按钮点下去就是交卷。
  // 词表挡不住它——"下一步"是正向词，站点也确实用它做分步表单的推进。而 button 在 form 里
  // 缺省 type 就是 submit，这是 HTML 的默认行为而不是站点写法，任何站点都可能命中。
  // "页面保持草稿、绝不提交"是硬约束，不可逆，所以这里宁可放弃一个可能能用的推进控件：
  // 判不出它是纯导航就不点，用户看到的是"只答了这一页"，而不是一份被提前交掉的卷子。
  const isSubmitControl = el => {
    try {
      const tag = String(el?.tagName || '').toLowerCase()
      const type = String(el?.getAttribute?.('type') || '').trim().toLowerCase()
      if (tag === 'input') return ['submit', 'image', 'reset'].includes(type)
      if (tag !== 'button') return false
      // 显式 type=button 才是纯按钮；其余取值（含缺省、含非法值）一律按缺省的 submit 处理。
      if (type === 'button') return false
      // 不属于任何 form 的 button 点了不会提交。form 关联有两条路：祖先 form 与 form=id 属性。
      return Boolean(el.form || el.closest?.('form') || el.getAttribute?.('form'))
    } catch { return true }
  }
  // 词表挡文案，这里挡结构：jiakaobaodian 的"答对自动下一题"是 label 里包着 checkbox 的说明
  // 文字，点它等于替用户改设置。表单控件及其 label 一律不能当推进控件，改错设置比不翻页更糟。
  const isFormToggle = el => {
    try {
      const tag = String(el?.tagName || '').toLowerCase()
      if (tag === 'input' || tag === 'label' || tag === 'select' || tag === 'textarea') return true
      if (el.querySelector?.('input,select,textarea')) return true
      const label = el.closest?.('label')
      return Boolean(label && label.querySelector('input,select,textarea'))
    } catch { return false }
  }

  for (const el of [...document.querySelectorAll('[' + STAMP + ']')]) el.removeAttribute(STAMP)
  let handleSeq = 0
  const stamp = el => {
    handleSeq += 1
    const handle = 'p' + handleSeq
    try { el.setAttribute(STAMP, handle) } catch { return undefined }
    return '[' + STAMP + '="' + attrEscape(handle) + '"]'
  }

  const all = [...document.querySelectorAll('button,a,li,dd,span,div,i,em,p,[role]')]
  // 推进控件 L1：可访问名命中正向词的可点可见元素。取最内层——外层容器的 textContent 也会
  // 包含"下一题"，点它可能落到容器空白处而不是按钮上。
  const advanceHits = all.filter(el => {
    if (!isVisible(el) || !isClickable(el)) return false
    if (isFormToggle(el)) return false
    if (isSubmitControl(el)) return false
    // 否定词要拿整段文本查，不受可访问名的长度上限影响：漏掉一次"交卷"就是不可撤销的误操作。
    if (FORBIDDEN.test(norm(el.textContent))) return false
    const names = accessibleNames(el)
    if (names.some(name => FORBIDDEN.test(name))) return false
    return names.some(isNavForward)
  })
  const innermostAdvance = advanceHits.filter(el => !advanceHits.some(other => other !== el && el.contains(other)))
  // label 取第一个可访问名：kaoshi100 的下一题是空文本的 div class="next" title="下一题"，
  // 只看 textContent 会得到空串，日志里就成了 advanceLabels:["",""]，排障时完全看不出点了什么。
  const advanceControls = innermostAdvance.slice(0, 8).map(el => ({
    selector: stamp(el),
    label: accessibleNames(el)[0] || '',
    tag: String(el.tagName || '').toLowerCase(),
    disabled: isDisabled(el),
    level: advanceLevelOf(accessibleNames(el)),
  })).filter(item => Boolean(item.selector))

  // 推进控件 L2：零文案对偶。koolearn 的上一题/下一题是同一容器下两个完全空的 div
  // （<div class="prev btn"></div><div class="next btn"></div>）——没有文本、没有属性、没有图标，
  // 除了类名没有任何语义，而类名不可依赖。可依赖的是"对偶"这个结构事实：同一父容器下恰好两个
  // 同标签的零文案可点元素，就是一对上一题/下一题，DOM 顺序里后者是下一题。
  //
  // "恰好两个"是硬条件。三个及以上时顺序含义就不确定了（jsj.top 那组是 上一题/下一题/答题卡），
  // 宁可一个候选都不给，也不能瞎点——零文案元素点下去之前无法用否定词表复核，赌不起。
  // 只在 L1 一无所获时才启用：有语义名可循时，结构推断的置信度远不如它。
  if (!advanceControls.length) {
    const blanks = all.filter(el => {
      if (!isVisible(el) || !isClickable(el)) return false
      if (isFormToggle(el)) return false
      // 零文案控件连否定词都无从复核，提交语义这道结构判据就是它唯一的护栏，更不能省。
      if (isSubmitControl(el)) return false
      if (norm(el.textContent)) return false
      if (accessibleNames(el).length !== 0) return false
      // 名字挂在内层图标上时自身查不到，必须连子树一起查。808facd3 实测：牛客的字体颜色按钮
      // 和它的下拉箭头正好凑成同父两个同标签零文案元素，被推断成"下一题"，于是四道题全部
      // 写入并验证成功的单页卷被判成"还有后续内容"，下一轮翻页翻不动，再弹一次降级询问。
      return !hasNamedDescendant(el)
    })
    const innermostBlanks = blanks.filter(el => !blanks.some(other => other !== el && el.contains(other)))
    const byBlankParent = new Map()
    for (const el of innermostBlanks) {
      const parent = el.parentElement
      if (!parent) continue
      if (!byBlankParent.has(parent)) byBlankParent.set(parent, [])
      byBlankParent.get(parent).push(el)
    }
    for (const [, group] of byBlankParent) {
      if (group.length !== 2) continue
      const next = group[1]
      if (String(group[0].tagName) !== String(next.tagName)) continue
      if (isDisabled(next)) continue
      const selector = stamp(next)
      if (!selector) continue
      // label 写明来源：日志里看到空串会以为探测坏了，看到这个才知道是走了结构兜底那条路。
      advanceControls.push({ selector, label: '(零文案对偶推断的下一题)', tag: String(next.tagName || '').toLowerCase(), disabled: false, inferred: true, level: 'inferred' })
      break
    }
  }

  // 题号面板：一批"纯数字"可点元素，题号从 1 开始连续。
  // 这个判据不依赖类名，对答题卡、题号宫格都成立；页面上零散的数字文本凑不出连续序列。
  //
  // 刻意不要求格子可见。答题卡分页时整卷的格子都在 DOM 里，站点只用 display:none 藏起
  // 当前卡页之外的那些（实测 kaoshi100 130 题的卷子，答题卡一次只显示 50 格）。只数可见的
  // 就永远只数得出当前卡页那一段，题号还不从 1 起，panelSize 判据必然归零——整卷 130 轮
  // 一次都没拿到过题数，末题答完仍要再点一次「下一题」，点不动就被当成翻页失败弹降级询问。
  // 连隐藏格一起数，cardTotal 才是整卷题数，末题那一轮 done 才够得着它。
  //
  // 方向上也是安全的一侧：多数到格子只会让 cardTotal 变大、更倾向于判"还有剩余"，
  // 而漏数才会导致谎报答完——本文件开头最忌惮的那种不可挠回的误导。
  const numberCells = all.filter(el => {
    if (!isClickable(el)) return false
    if (el.children && el.children.length > 0) return false
    const text = norm(el.textContent)
    return /^\\d{1,4}$/.test(text)
  })
  // 分组容器必须往上找，不能直接取 parentElement。koolearn 的答题卡是 ul>li>span>数字，
  // 按 parentElement 分组时每个 li 自成一组、每组恒为一格，30 题的答题卡被读成 1 格，
  // 于是整卷题数、题号导航全部失效。判据是"这一层还管不到第二个题号格就继续往上"，
  // 它对 div>span 那种扁平答题卡同样成立——第一层就管着一批格子，原地停下。
  const cellsWithin = container => numberCells.reduce((count, cell) => count + (container.contains(cell) ? 1 : 0), 0)
  const groupContainerOf = el => {
    let container = el.parentElement
    for (let depth = 0; depth < 4; depth += 1) {
      if (!container || !container.parentElement) break
      if (cellsWithin(container) > 1) break
      container = container.parentElement
    }
    return container
  }
  const byContainer = new Map()
  for (const cell of numberCells) {
    const container = groupContainerOf(cell)
    if (!container) continue
    if (!byContainer.has(container)) byContainer.set(container, [])
    byContainer.get(container).push(cell)
  }
  // 连续升序的题号段。Map 是插入序，段的先后就是文档序。
  const sections = []
  for (const [container, cells] of byContainer) {
    const numbers = cells.map(cell => Number(norm(cell.textContent)))
    const ascending = numbers.every((value, index) => index === 0 || value === numbers[index - 1] + 1)
    if (!ascending) continue
    sections.push({ container, cells, numbers })
  }
  // 相邻题号段要合并成一张答题卡。tongzhuo100 的答题卡按大题分成 5 段、各段自己从 1 编号
  // （5/6/1/2/1），只取最大的一段会把 15 题的卷子读成 6 题，后面三分之二直接漏答。
  // 段与段之间只认两种衔接：重新从 1 编号（分大题的答题卡），或接着上一段往下数
  // （连续编号但按大题分容器）。其余情况说明这些数字压根不是一张答题卡，合起来只会得到假题数。
  // 分组键要往上找到"管得住第二个段容器"的那一层，不能直接取 parentElement。按大题或题型
  // 分区的答题卡里，每一段各有自己的包装容器（实测 kaoshibao 按题型分成两个 qtype-list、
  // 各含一个 span-box），此时段容器的 parentElement 仍然各不相同，两段永远落不进同一个候选，
  // 下面的合并逻辑等于从未生效——10 题的卷子只数出当前题型那 5 题，后半卷直接漏答。
  // 判据与 groupContainerOf 同构（这一层还管不到第二个就继续往上），深度上限也保持一致。
  const sectionContainers = sections.map(section => section.container)
  const containersWithin = el => sectionContainers.reduce((count, item) => count + (el.contains(item) ? 1 : 0), 0)
  const panelKeyOf = section => {
    let key = section.container.parentElement || section.container
    for (let depth = 0; depth < 4; depth += 1) {
      if (!key || !key.parentElement) break
      if (containersWithin(key) > 1) break
      key = key.parentElement
    }
    return key
  }
  const panels = new Map()
  for (const section of sections) {
    const key = panelKeyOf(section)
    if (!panels.has(key)) panels.set(key, [])
    panels.get(key).push(section)
  }
  const panelSize = parts => {
    if (!parts.length || parts[0].numbers[0] !== 1) return 0
    let total = 0
    let last = 0
    for (const part of parts) {
      const first = part.numbers[0]
      if (total && first !== 1 && first !== last + 1) return 0
      total += part.cells.length
      last = part.numbers[part.numbers.length - 1]
    }
    return total >= 5 ? total : 0
  }
  // 先只比大小、不打句柄：合并候选与单段候选共用同一批格子，边比边打会让后打的句柄
  // 覆盖前面的，最终胜出的那张卡拿到一堆已失效的 selector。
  let bestParts = undefined
  let bestSize = 0
  const panelCandidates = [
    ...[...panels.values()].filter(parts => parts.length > 1),
    ...sections.map(section => [section]),
  ]
  for (const candidate of panelCandidates) {
    const size = panelSize(candidate)
    if (size <= bestSize) continue
    bestSize = size
    bestParts = candidate
  }
  let cardPanel = undefined
  if (bestParts) {
    // 重新按整卷顺序编号：游标要的是"整卷第几题"，段内编号对它没有意义。
    // seq 独立于 stamp 成败递增，否则个别格子打不上句柄就会让后面所有题号错位。
    const items = []
    // 数到的格子里有多少可见、多少被藏。两个数各回答一个问题：
    // visibleCells 回答"这张卡真的摆在页面上吗"——一格都不可见时它多半是模板节点或未激活
    // tab 里的残留，拿它当整卷题数会把大卷谎报成几题，答完那几题就收工。
    // hiddenCells 回答"cardTotal 是整卷题数还是当前卡页那一段"——数到了隐藏格，就说明当前
    // 卡页之外的格子也已计入，分页条再指向哪一页都不影响总数的完整性（见 Node 侧 cardPaged）。
    let visibleCells = 0
    let hiddenCells = 0
    let seq = 0
    for (const part of bestParts) {
      for (const cell of part.cells) {
        seq += 1
        if (isVisible(cell)) visibleCells += 1
        else hiddenCells += 1
        const selector = stamp(cell)
        if (selector) items.push({ no: seq, selector })
      }
    }
    if (visibleCells > 0) cardPanel = { total: bestSize, items, ...(hiddenCells ? { hiddenCells } : {}) }
  }

  // 进度指示：读元素 textContent 而非单个文本节点——"1"与"/10"常被拆成相邻兄弟节点，
  // 只看文本节点永远拼不出 1/10。同一个头部条里常常还挂着倒计时（"1/10 剩余 29:58"），
  // 所以不能要求整段文本恰好等于进度，只要求 N/M 两侧是干净边界：紧邻另一个斜杠或冒号的
  // 一律排除，把 2024/12/31 和 29:58 挡在外面。取最内层命中者，避免整页容器被误读。
  let progress = undefined
  const progressHits = []
  const PROGRESS = /(^|[^\\d\\/:])(\\d{1,4})\\s*\\/\\s*(\\d{1,4})([^\\d\\/:]|$)/g
  // "上一页 / 1/3 / 下一页" 这种分页条上的 N/M 是页码，不是题目进度。实测 kaoshi100
  // 130 题的卷子，答题卡底部就是这个结构，读出来的 1/3 是答题卡的页码；拿它当题目进度
  // 会让整卷按 3 收尾，还会污染接管自动跳转时的"只前进了一格"差值判据。
  //
  // 判据取结构而非类名：页码文本与"下一页"控件同在一个分页条容器里，这对任何分页条
  // 都成立；而真正的题目进度印在头部条上，旁边是倒计时，不会与"下一页"同容器。
  //
  // 必须以"同页还存在题级推进控件"为前提，否则会误伤一页多题的卷子：那里只有"下一页"
  // 而没有"下一题"，它翻的就是题目页，旁边那个 N/M 正是唯一可用的真进度，排掉它等于
  // 把自己的终止判据弄丢。反过来，题级推进已由"下一题"承担时，"下一页"就不可能再是换题。
  const questionAdvanceExists = advanceControls.some(item => item.level === 'question' && !item.disabled)
  const pageAdvanceEls = questionAdvanceExists
    ? innermostAdvance.filter(el => advanceLevelOf(accessibleNames(el)) === 'page')
    : []
  const isPagerText = el => {
    if (!pageAdvanceEls.length) return false
    let scope = el.parentElement
    for (let depth = 0; depth < 3; depth += 1) {
      if (!scope) return false
      if (pageAdvanceEls.some(control => scope.contains(control))) return true
      scope = scope.parentElement
    }
    return false
  }
  // 被隐藏起来的选项标号，按父节点归组。hiddenBearerCount 依赖 SELECTION_BEARER_SELECTOR，
  // 它只认原生控件和 role/aria 标注过的自绘承载；裸 <a>/<div> 拼出来的选项一个都数不到
  // （实测 tongzhuo100 把 5 道单选的选项区做成一组 display:none 的 <a>，既不进 bearerCount
  // 也不进 hiddenBearerCount），于是 resolvePaperRemainder 的最后一道防线失效，整卷漏掉的
  // 那 5 道题被渲染成"答案已全部写入"——本文件开头最忌惮的那种不可挠回的谎报。
  //
  // 判据取"同一父节点下成组出现的字母标号"：单独一个 "A." 到处都有，成组才只可能是选项列表。
  // 这里连元素自身的隐藏一起看（不用 isInHiddenSubtree）：站点既可能藏整个选项容器，也可能
  // 逐个藏选项，两种都要认。
  //
  // 标号后面的标点必须可缺省：tongzhuo100 的选项 <a> 里只有一个裸 "A"，选项正文压根在别的
  // 节点上。但"标点可选"会顺带放进"单字母 + 空格 + 正文"，而 KaTeX 把每个数学变量渲染成独立
  // span，题干里的 "r 表示 a 数组…"、"o p ( i ) × (" 全是这个形状（实测 nowcoder 因此虚报 4 组）。
  // 所以两种形态分开收：带正文的必须见到标号标点，只有纯字母节点才允许无标点。
  const hiddenLabelLetters = new Map()
  const OPTION_LABEL = /^([A-Za-z])(?:\\s*[.、．)）:：]|\\s*$)/
  const collectHiddenOptionLabel = el => {
    const text = norm(el.textContent)
    if (!text || text.length > 120) return
    const matched = OPTION_LABEL.exec(text)
    if (!matched) return
    const parent = el.parentElement
    if (!parent) return
    const letters = hiddenLabelLetters.get(parent) || new Set()
    letters.add(matched[1].toUpperCase())
    hiddenLabelLetters.set(parent, letters)
  }
  // 选项标号一定是 A 起的连续序列，而落进来的数学变量是 {I,L,N,O,P,R} 这种散集。要求连续前缀
  // 能把后者整批排掉，代价只是漏掉从 B 开始编号的怪站点——那种站点本就该由答题卡或页面进度兜住。
  const isOptionLetterRun = letters => {
    if (letters.size < 3) return false
    for (let index = 0; index < letters.size; index += 1) {
      if (!letters.has(String.fromCharCode(65 + index))) return false
    }
    return true
  }
  for (const el of all) {
    // 隐藏元素在这条循环里本来就要跳过，顺路收走：全页再走一遍 getComputedStyle 祖先链
    // 是这份表达式里最贵的一步，不值得为一个布尔信号付第二遍。
    if (!isVisible(el)) {
      collectHiddenOptionLabel(el)
      continue
    }
    const text = norm(el.textContent)
    if (!text || text.length > 24) continue
    let best = undefined
    PROGRESS.lastIndex = 0
    let matched
    while ((matched = PROGRESS.exec(text))) {
      const current = Number(matched[2])
      const total = Number(matched[3])
      if (!(total > 1) || !(current >= 1) || current > total) continue
      if (!best || total > best.total) best = { current, total }
    }
    if (best) progressHits.push({ el, ...best })
  }
  // 只数组数、不数选项数：同一组选项在不同层级会被重复命中（<a> 与包住它的容器文本相同），
  // 数值不可比，调用方只拿它判有无。
  let hiddenOptionGroups = 0
  for (const letters of hiddenLabelLetters.values()) {
    if (isOptionLetterRun(letters)) hiddenOptionGroups += 1
  }
  const innermostProgress = progressHits.filter(hit => !progressHits.some(other => other !== hit && hit.el.contains(other.el)))
  // 分页条页码单独上报而不是丢弃：它是"答题卡自己还没翻到末页"的直接证据，
  // Node 侧靠它判定 cardTotal 只数得出当前卡页那一段，不能当整卷题数用。
  let pagerProgress = undefined
  for (const hit of innermostProgress) {
    if (isPagerText(hit.el)) {
      if (!pagerProgress || hit.total > pagerProgress.total) pagerProgress = { current: hit.current, total: hit.total }
      continue
    }
    if (!progress || hit.total > progress.total) progress = { current: hit.current, total: hit.total }
  }

  // 题面指纹来源：较长的可见文本块。数字一律归一化成 #，否则页面上的倒计时每秒都在变，
  // 指纹永远"变化"，就再也判不出"点了下一题但其实没动"。进度数字另有 progress 字段承载，
  // 归一化不会丢掉它。
  const fingerprintParts = []
  // 题面只存在于 aria-label 的站点，文本节点里剩下的都是“A.吴道子”这类短选项，全被
  // 长度门槛滤掉，指纹会空到判不出翻页。题面优先占配额，所以放在文本节点之前。
  const labelTexts = withheldLabelTexts()
  for (const text of labelTexts) {
    if (text.length < 8) continue
    fingerprintParts.push(text.replace(/\\d+/g, '#'))
    if (fingerprintParts.length >= 12) break
  }
  const walker = document.createTreeWalker(document.body || document, NodeFilter.SHOW_TEXT)
  // 配额已被题面占满时不能再进：循环内那条上限判断是“先 push 再判”，开头不拦会多出一格。
  while (fingerprintParts.length < 12 && walker.nextNode()) {
    const text = norm(walker.currentNode.nodeValue)
    if (text.length < 8) continue
    const parent = walker.currentNode.parentElement
    if (parent && !isVisible(parent)) continue
    fingerprintParts.push(text.replace(/\\d+/g, '#'))
    if (fingerprintParts.length >= 12) break
  }
  // 选项数量也进指纹：一屏多题的站点翻页后题干可能相似，但选项规模通常不同。
  // 只数没有被隐藏祖先盖住的：整卷预渲染时全量选项恒定不变，把它们算进去等于让这条判据失效。
  // 这里刻意只看祖先、不看控件自身——原生 radio 被 display:none 藏起来、由自绘标签代点是
  // 极常见的写法，连它一起排掉会让这类页面的选项数恒为 0。
  const allBearers = [...document.querySelectorAll(SELECTION_BEARER_SELECTOR)]
  const bearerCount = allBearers.filter(el => !isInHiddenSubtree(el)).length
  // 隐藏子树里还剩多少选项承载。它是"当前页面之外还有题"的直接证据，且不依赖任何词表
  // 命中：tab 切换、折叠面板、条件联动这类形态一个推进控件都探不到，仅凭 advanceControls
  // 会得出"没有后续"的错误结论。只在首轮可信：后续轮次里隐藏区域同时装着前面几页
  // 已经答完的题，数值不再代表"未处理"（见 resolvePaperRemainder）。
  const hiddenBearerCount = allBearers.length - bearerCount

  // 上一轮确证作答过的题面文本，还有多少留在页面上。这是"确实翻过页了"的主判据。
  // fingerprintParts 取的是全页前 12 段长文本，一页一题的站点上页头页脚、客服电话、备考广告
  // 会把配额占满，题面只剩一两格，翻过页也算不出半数消失（实测 xisaiwang 12 格里 11 格跨页
  // 恒定，存留率 0.917；kaoshi100 的短选项被长度门槛滤掉后只剩标题与题干两格，存留率
  // 恰好等于 0.5 卡在边界）。题面文本由上一轮扫描器给出，天然不含框架文案，翻页必然成批消失。
  //
  // 比对前把空白全部去掉：同一段题面在新旧页面可能被拆进不同数量的文本节点，<pre> 里还带
  // 换行，逐节点比对与保留空白比对都会漏判，而漏判方向是把真翻页当成原地打转直接收工。
  const probeParts = Array.isArray(arg?.questionParts) ? arg.questionParts : []
  const probeQuestions = Array.isArray(arg?.questions) ? arg.questions : []
  const detectAnswerFeedback = arg?.detectAnswerFeedback === true
  let retainedQuestionParts = []
  let questionSurvey
  let answerFeedbackSignals = []
  if (probeParts.length || probeQuestions.length || detectAnswerFeedback) {
    const visibleTexts = []
    // 扫描器把 aria-label 当题面文本收了，这里不收就找不到分母，存留率恒 0。
    visibleTexts.push(...labelTexts)
    const textWalker = document.createTreeWalker(document.body || document, NodeFilter.SHOW_TEXT)
    while (textWalker.nextNode()) {
      const text = norm(textWalker.currentNode.nodeValue)
      if (!text) continue
      const parent = textWalker.currentNode.parentElement
      if (parent && !isVisible(parent)) continue
      visibleTexts.push(text)
    }
    const joined = visibleTexts.join('')
    if (detectAnswerFeedback) {
      // 保留文本节点边界，要求反馈标题出现在某个可见文本块的开头。这样「点击查看解析」不会
      // 预先占掉 explanation 信号，而反馈面板里的「题目解析……」仍可被稳定识别。
      const feedbackText = visibleTexts.join('\\n')
      answerFeedbackSignals = ANSWER_FEEDBACK_PATTERNS
        .filter(([, pattern]) => pattern.test(feedbackText))
        .map(([signal]) => signal)
    }
    if (probeParts.length) {
      const haystack = joined.replace(/\\s+/g, '')
      retainedQuestionParts = probeParts.filter(part => {
        if (typeof part !== 'string') return false
        const needle = part.replace(/\\s+/g, '')
        return needle.length > 0 && haystack.indexOf(needle) >= 0
      })
    }
    // 逐题存留判定。同一道题在两侧的标点渲染并不稳定（实测 www.wjx.cn 同一张卷两次抽取出现
    // 15 处 "," 与 "，"、":" 与 "：" 的差异），而子串包含对内部单字符替换零容忍，不归一就会把同一页
    // 判成不同页。下面用 fold 把全角标点、零宽字符一并碾平后再比。
    if (probeQuestions.length) {
      const hay = fold(joined)
      // 超过这么多道题对不上，"已翻页"就已经成定局，剩下的题比不比都不改变结论。
      // 一页七十题的站点（实测 wj.qq.com、ks.wjx.com）这一步能省下大部分 indexOf。
      const maxDiff = Number.isFinite(arg?.maxDiffQuestions) && arg.maxDiffQuestions >= 0
        ? arg.maxDiffQuestions
        : probeQuestions.length
      let same = 0
      let diff = 0
      let checked = 0
      // 同题的下标。建游标前的本页自校验靠它筛出"此刻确实在本页找得到的题"：清洗过头的题干
      // 留在游标里最危险，下一轮它必然算作"已消失"，把原地打转判成翻页成功。
      const sameIndexes = []
      const diffSamples = []
      for (const question of probeQuestions) {
        if (diff > maxDiff) break
        const index = checked
        checked += 1
        const title = fold(question?.title)
        // 题干与选项分开判：题干极短的站点靠选项认题，选项恒定的判断题靠题干认题。
        // 拆开后两边各自都可能为空（填空题无选项），空的一边不参与判定。
        const titleSame = title.length === 0 || hay.indexOf(title) >= 0
        const options = Array.isArray(question?.options) ? question.options : []
        // 选项逐条找而不是拼成一串找：页面上两个选项之间常夹着"（已选）"、分值、解析展开
        // 这类文本节点，拼串在 haystack 里未必连续出现，而逐条全中与"选项集合相同"等价。
        let optionHits = 0
        for (const option of options) {
          const needle = fold(option)
          if (needle.length > 0 && hay.indexOf(needle) >= 0) optionHits += 1
        }
        const optionsSame = options.length === 0 || optionHits === options.length
        if (titleSame && optionsSame) {
          same += 1
          sameIndexes.push(index)
          continue
        }
        diff += 1
        // 判错时必须能看出是哪一半对不上：题干失配多半是清洗过头，选项失配多半是分组边界错。
        if (diffSamples.length < 3) {
          diffSamples.push({
            title: String(question?.title ?? '').slice(0, 40),
            titleSame,
            optionHits,
            optionCount: options.length,
          })
        }
      }
      questionSurvey = {
        total: probeQuestions.length,
        checked,
        same,
        diff,
        sameIndexes,
        // 提前退出时 same + diff 少于 total，调用方不能拿 same/total 当存留率用。
        stoppedEarly: checked < probeQuestions.length,
        ...(diffSamples.length ? { diffSamples } : {}),
      }
    }
  }

  return {
    ok: true,
    advanceControls,
    ...(cardPanel ? { cardPanel } : {}),
    ...(progress ? { progress } : {}),
    // 分页条页码单独一个字段，与题目进度严格分开：Node 侧以它作为 cardTotal 只数得出当前
    // 卡页那一段的信号，不得混入终止判据（终止只认题级推进能不能真的推下去）。
    ...(pagerProgress ? { pagerProgress } : {}),
    bearerCount,
    hiddenBearerCount,
    ...(hiddenOptionGroups ? { hiddenOptionGroups } : {}),
    ...(questionSurvey ? { questionSurvey } : {}),
    ...(answerFeedbackSignals.length ? { answerFeedbackSignals } : {}),
    // 片段数组要单独给出：整串哈希只能回答"变了没变"，回答不了"是换了题还是只多出答题反馈"。
    // 站点在选中答案后展开对错提示或解析时，原有题面片段全都还在、只是多了几段；真正换题会让
    // 它们成批消失。调用方靠存留率区分二者——分不清就会把"答完弹出解析"误当成站点自动翻页。
    fingerprintParts: fingerprintParts.map(part => part.slice(0, 80)),
    fingerprintSource: (fingerprintParts.join('|') + '#opt=' + bearerCount).slice(0, 1024),
    // 只回传"仍然留着的"那些，调用方拿它与游标里的题面文本总数算存留率。回传原文而不是
    // 计数，是为了让翻页失败时日志能说清到底哪几道题还在页面上。
    retainedQuestionParts,
  }
})(arg)`;export const GENERIC_PAGE_ADVANCE_CLICK_EXPRESSION=`((arg) => {
${GENERIC_VISIBILITY_PRIMITIVES_JS}
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const FORBIDDEN = /(交卷|提交|结束考试|结束答题|完成考试|保存|评分|查看成绩|成绩单|退出|放弃|重做|重新开始|自动下一题|自动翻页|自动跳转|自动切换|submit|finish|score|exit|quit|restart)/i
  // 与探测侧同一判据，两处必须一致：任何一侧放宽都会让提交按钮走到 click()。
  const isSubmitControl = el => {
    try {
      const tag = String(el?.tagName || '').toLowerCase()
      const type = String(el?.getAttribute?.('type') || '').trim().toLowerCase()
      if (tag === 'input') return ['submit', 'image', 'reset'].includes(type)
      if (tag !== 'button') return false
      if (type === 'button') return false
      return Boolean(el.form || el.closest?.('form') || el.getAttribute?.('form'))
    } catch { return true }
  }
  // 与探测侧共用同一事实源，不再各写一份：两处任何一侧放宽都会让隐藏题卡里的同名按钮
  // 走到 click()，点它页面毫无反应却会被上层当成"点过了"去等页面变化。
  const isHidden = el => !hasVisibleStyleTree(el, true)
  let el
  try { el = document.querySelector(String(arg?.selector || '')) || undefined }
  catch { return { ok: false, reason: 'selector_invalid' } }
  if (!el) return { ok: false, reason: 'control_not_found' }
  const text = norm(el.textContent)
  const label = norm(el.getAttribute?.('aria-label') || el.getAttribute?.('title') || '')
  if (FORBIDDEN.test(text) || FORBIDDEN.test(label)) return { ok: false, reason: 'forbidden_control' }
  if (isSubmitControl(el)) return { ok: false, reason: 'submit_control' }
  if (isHidden(el)) return { ok: false, reason: 'control_hidden' }
  if (el.disabled === true) return { ok: false, reason: 'control_disabled' }
  const aria = String(el.getAttribute?.('aria-disabled') || '').trim().toLowerCase()
  if (aria === 'true' || aria === '1') return { ok: false, reason: 'control_disabled' }
  try { el.click() }
  catch (error) { return { ok: false, reason: 'click_failed' } }
  return { ok: true, clicked: text || label }
})(arg)`;