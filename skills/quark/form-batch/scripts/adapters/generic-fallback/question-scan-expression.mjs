import{SELECTION_SIGNAL_JS}from"./selection-signal.mjs";import{GENERIC_STATE_SIGNATURE_JS}from"./state-signature.mjs";import{GENERIC_VISIBILITY_PRIMITIVES_JS}from"./visibility-primitives.mjs";export const GENERIC_QUESTION_SNAPSHOT_EXPRESSION=`((arg) => {
${SELECTION_SIGNAL_JS}
${GENERIC_VISIBILITY_PRIMITIVES_JS}
  const STAMP = 'data-fb-scan'
  const MAX_CONTEXT_CHARS = Number.isSafeInteger(arg?.maxContextChars) ? arg.maxContextChars : 600
  // 代码编辑器控件题面另走一条更宽的上限。600 字够判题型、不够写代码：编程题的题面
  // 包含题目描述、输入描述、输出描述和多组示例，600 字只能装下尾部一截，模型拿到的是
  // 没有输入输出约定的残缺题面，只能猬一道形似的题来写（实测 6994f2e0 三道题全部写偏）。
  // 只抬高编辑器控件这一支，不动通用上限：后者还要喂给结构抽取 prompt，抬高会让整卷
  // 客观题的抽取成本与噪声一起膨胀。
  const MAX_CODE_CONTEXT_CHARS = Number.isSafeInteger(arg?.maxCodeContextChars) ? arg.maxCodeContextChars : 6000
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const attrEscape = value => String(value ?? '').replace(/\\\\/g, '\\\\\\\\').replace(/"/g, '\\\\"')
  // 否决词表分两张，因为"这段文字是一个动作"和"这段文字是一个选项正文"是两回事。
  //
  // dangerText 是动作词表，判的是"点下去会发生不可撤销的事"。它只能用在元素**自身语义**上
  // （提交按钮、导航链接的可访问名），绝不能用在选项正文上：考题的选项正文天然会出现这些
  // 动作词——"删除感染病毒的文件"、"订单提交后立即转账"、"在他人计算机上使用自动登录"
  // 都是信息安全题的标准选项。曾经把这张表套在选项 label 上，后果是同一题里合法选项被静默
  // 剔掉，剩下的选项集体改名，模型据正文作答的字母绑到错的选项上——写入"成功"、回读校验
  // 也通过，卷子却答错了。实测一份 16 题的卷子有 12 题被削过选项。
  //
  // settingText 是设置词表，判的是"这个勾选框不是题，是答题器自己的行为开关"。
  // 实测里"答对自动下一题"（jiakaobaodian）和"自动下一题/错题自动显示答案"（希赛网）被
  // 当成选项枚举出来，且扫描时就是已选中态——一旦模型认领并点击，等于替用户把自动跳题行为
  // 关掉，后续整卷推进逻辑全部错位。这类误点无法通过回读发现（页面确实"响应"了），必须否决。
  // 表里刻意只收"自动XX"这一族答题器设置语义：考题正文不会写成"自动下一题"，误伤面接近零。
  // "记住我 / 记住密码 / 隐私政策 / 用户协议"曾经也在表里，现已移除——它们恰恰是信息安全
  // 考题的高频正文（"不要在他人计算机上使用自动登录和记住密码功能"就是标准选项），用包含
  // 匹配筛它必然误删真题。这类孤立勾选框改由分组机制自然排除：groupNatives 只认 ≥2 成员的
  // 选项组，单个协议勾选框压根不会成组，不需要词表兜。
  // 与 pagination-expression 的 FORBIDDEN 同源：那里挡"别把设置开关当推进控件"，
  // 这里挡"别把设置开关当选项"，方向不同但都是不可撤销误操作的防线。
  const dangerText = value => /(提交|下一页|上一页|删除|移除|导航|返回|保存|确认提交|登录|注册|submit|next|prev|delete|remove|nav|back|save|login)/i.test(norm(value))
  const settingText = value => /(自动下一题|自动翻页|自动跳转|自动切换|自动显示答案)/i.test(norm(value))
  // asOption：被判定的元素是一个作答选项（原生 radio/checkbox）。选项的点击语义永远是
  // "选择"而不是"执行"，所以它的可访问名只该过设置词表；结构判据（submit 类型、链接、
  // 页眉页脚导航区）对两者一律适用，不受此开关影响。
  const isDangerous = (el, { asOption = false } = {}) => {
    const tag = String(el?.tagName || '').toLowerCase()
    const type = String(el?.getAttribute?.('type') || '').toLowerCase()
    if (tag === 'input' && ['submit', 'button', 'reset', 'image'].includes(type)) return true
    if (tag === 'a') return true
    // 从源头排除导航：位于带真实 URL 的链接内、或页眉/导航/页脚区域的元素不是答题选项，
    // 一旦被当成选项并在填写时点击，会把页面导航走。与填写侧的导航防线同源。
    const anchor = el?.closest?.('a[href]')
    const href = norm(anchor?.getAttribute?.('href'))
    if (href && !/^(#|javascript:)/i.test(href)) return true
    if (el?.closest?.('nav,header,footer')) return true
    // 站点常把选项正文原样搬进 radio 的 aria-label/title，所以选项走窄表：否则这里会成为
    // 动作词误伤选项的第二条入口，和 natives 那条判据一起把合法选项削掉。
    const accessibleName = el?.getAttribute?.('aria-label') || el?.getAttribute?.('title') || ''
    return asOption ? settingText(accessibleName) : dangerText(accessibleName)
  }
  const view = document.defaultView
  // 自绘选项仍只按共享原语的样式树判可见，不以零尺寸作为拒绝条件；文件控件另走
  // isStrictlyVisible 布局检查。祖先隐藏统一生效，避免未激活模板里的控件进入结果。
  const isVisible = el => hasVisibleStyleTree(el, true)
  const isClickable = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    if (tag === 'button' || tag === 'label' || tag === 'dd' || tag === 'li') return true
    const role = String(el?.getAttribute?.('role') || '').toLowerCase()
    if (['button', 'radio', 'checkbox', 'option', 'menuitemradio'].includes(role)) return true
    try { return view?.getComputedStyle?.(el)?.cursor === 'pointer' } catch { return false }
  }

  // 上一轮句柄必须清掉：SPA 重渲染后残留的标记会让 selector 指向过期节点。
  for (const el of [...document.querySelectorAll('[' + STAMP + ']')]) el.removeAttribute(STAMP)

  // 元素与文本节点共用一套文档顺序序号：题干要靠"两组选项之间的文本"来定位，
  // 这对扁平结构（题干与选项同为兄弟节点）是唯一可靠的办法。
  const orderOf = new Map()
  const textNodes = []
  // 带 aria-label 的元素先收着，走完一轮才能判出它的子树到底有没有取到文本。
  const ariaLabelHosts = []
  // 选择器类控件（下拉框、列表框等）的子树：它们展示的是控件自己的当前值与选项文案，
  // 不是题面正文。语言选择器尤其危险：它的当前值（如 "Python (python3)"）会被误读成
  // "题面指定了这个语言"。判据用 ARIA 角色，不依赖任何组件库的类名。
  const SELECTOR_WIDGET_ROLES = ['combobox', 'listbox', 'spinbutton', 'menu', 'menubar', 'menuitem']
  const roleOf = node => String(node?.getAttribute?.('role') || '').toLowerCase()
  // 选择器组件普遍用一个带 role="combobox" 的 dummy input 做键盘代理，而当前值的展示节点
  // 是它的兄弟（pintia 实测：.select__single-value 与 dummy input 同在 .select__value-container
  // 下，而从展示节点到根整条链上没有任何 role）。
  //
  // 判据只看祖先的**直接子元素自身**的 role，既不能往深层查子树、也不能用 querySelector：
  // 后者一路查到 body 时必然能找到页面上任何一个下拉框（包括包在几层容器里的），
  // 于是整页文本全被判成“选择器内部”而全部丢掉（实测题干直接变空）。
  // 选择器组件的 dummy input 与当前值展示节点是同一个父容器的直接子元素
  //（pintia 实测：.select__value-container 下并列着 .select__single-value 与
  // input[role=combobox]），所以“直接子元素带选择器 role”恰好能把同一个控件框住。
  const hasSelectorWidgetChild = node => {
    for (const child of node?.children || []) {
      if (SELECTOR_WIDGET_ROLES.includes(roleOf(child))) return true
    }
    return false
  }
  const isInsideSelectorWidget = el => {
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      if (SELECTOR_WIDGET_ROLES.includes(roleOf(node))) return true
      if (hasSelectorWidgetChild(node)) return true
    }
    return false
  }
  let order = 0
  const walker = document.createTreeWalker(document.body || document, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT)
  while (walker.nextNode()) {
    const node = walker.currentNode
    order += 1
    orderOf.set(node, order)
    if (node.nodeType === 1) {
      const label = norm(node.getAttribute?.('aria-label'))
      if (label) ariaLabelHosts.push({ node, order, text: label, fromAriaLabel: true })
      // 公式图片的 alt 就是题面正文的一部分。算法题站点常把公式渲染成 <img
      // src="…/equation?tex=n" alt="n">，而取文只走文本节点，<img> 没有文本节点，于是整个
      // 公式凭空消失：题面变成“第一行输入两个整数  和 。”“请对  取模”，变量名、数据范围、
      // 模数全部丢掉，模型拿着这种题面只能如实报“题目信息不完整”而弃答（实测 1243c287
      // 三道编程题全部 decline，理由正是缺少参数定义与模数）。alt 里存的正是 LaTeX 源码。
      //
      // 取 alt 而不是取图片：alt 是无障碍标准属性，对没见过的站点同样成立，与上面拿
      // aria-label 补题面是同一类做法。装饰性图标按无障碍规范 alt 为空，天然不会进来。
      // 可见性必须跟文本节点同口径：分页卷把答完的题卡 display:none 留在文档里，不拦住会把
      // 前几页的公式图全灌进本页第一题的题干。
      if (String(node.tagName || '').toLowerCase() === 'img') {
        const alt = norm(node.getAttribute?.('alt'))
        if (alt && isVisible(node)) textNodes.push({ node, order, text: alt, fromImageAlt: true })
      }
    }
    if (node.nodeType === 3) {
      const text = norm(node.nodeValue)
      // 隐藏子树里的文字不能进：分页卷翻页之后，答完的前几页仍以 display:none 留在文档里，
      // 而题干取文是按"上一组选项到本组选项之间"的区间累积的，每页第一组的区间起点就是文档
      // 起点，于是整整几页的题号和"【多选题】"标记会全灌进本页第一题的题干，把题型带偏。
      // 文本节点自身没有样式载体，可见性完全由 parentElement 决定，所以要从父元素自身开始判——
      // 与原生控件那处"跳过控件自身、只看祖先"（原生 radio 常被 display:none 藏起、由自绘皮肤
      // 代点）形式相同而语义相反，两处不可合并。
      //
      // 选择器类控件的文本也不能进题干：语言选择器展示的是它自己的当前值（如 "Python
      // (python3)"、"C (gcc)"），那是 UI 控件的默认状态、不是题目对语言的要求。把它灌进题干
      // 会让模型误以为"题面指定了这个语言"，于是用户明确要求另一种语言也被忽略
      //（03fcbf7e 实测：用户要求 c++，模型却写了 Python）。判据用 ARIA 角色，与上面排除
      // 非作答控件的那三条同源，对所有站点通用。
      if (text && isVisible(node.parentElement) && !isInsideSelectorWidget(node.parentElement)) {
        textNodes.push({ node, order, text })
      }
    }
  }

  // 题面被 aria-hidden 挡光时，用容器自己的 aria-label 把题干补回来。腾讯问卷的形态：
  //   <h2 class="question-title" aria-label="13， 以下哪些书法家被称为“六朝三杰”？ (多选)， 多选">
  //     <span class="question-seq" aria-hidden="true"><b>13</b></span>
  //     <div class="text" aria-hidden="true">…以下哪些书法家被称为“六朝三杰”？ (多选)</div></h2>
  // 题号、题干、题型标记全在 aria-hidden 子树里，按文本节点取文一个字都收不到，contextText
  // 只剩没标 aria-hidden 的“5分”。模型只能看着选项编题干，把“以下哪些属于六朝三杰”编成
  // “下列哪位不属于六朝三杰”，多选题于是只答一个（实测 3e609d26 有 6 道题这样错掉）。
  // aria-label 是站点自己给读屏软件的题面转述，此时是唯一可读的题干来源，还带着题型标记。
  //
  // 不改可见性判据、只补 aria-label 是刻意的：把 aria-hidden 从取文判据里抽掉看似更直接，
  // 却会让整卷预渲染的隐藏题卡题面进指纹（轮播式分页卡常常只靠 aria-hidden + transform
  // 隐藏，没有 display:none），切卡后指纹纹丝不动，翻页被判成没发生、后半卷整批漏答。
  //
  // 两个条件同时成立才补，缺一不可：
  // - 元素自身可见：分页卷把答完的题卡 display:none 留在文档里，那些题卡的 <h2> 同样带
  //   aria-label，不拦住会把前几页题面全灌进本页第一题的题干。
  // - 子树里一个可见文本节点都没收到：收到了说明题干已经正常取到，再补一遍就是重复。
  // 选项承载体一律不补：站点常把选项正文原样搬进 radio 的 aria-label，而选项正文另有取法，
  // 补进来只会让上一道题的选项混进下一道题的题干。
  const collectedTextNodes = new Set(textNodes.map(entry => entry.node))
  const hasCollectedText = root => {
    // 这里要认元素节点：公式图的 alt 条目挂在 <img> 元素上，只扫文本节点会把
    // “题面已经取到”误判成“一个字没取到”，于是再拿 aria-label 补一遍，题面重复。
    const localWalker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT)
    while (localWalker.nextNode()) if (collectedTextNodes.has(localWalker.currentNode)) return true
    return false
  }
  const withheldLabelEntries = ariaLabelHosts.filter(host => {
    const tag = String(host.node.tagName || '').toLowerCase()
    if (['input', 'textarea', 'select', 'button', 'a'].includes(tag)) return false
    if (host.node.matches?.(SELECTION_BEARER_SELECTOR)) return false
    // 纯图形载体一律不补。装饰性图标普遍写成 <span aria-label="tishi@currentColor"><svg/></span>，
    // 子树里压根没有文本节点，正好落进上面“题干被挡光”的判据，于是图标名被当题面收进 context
    // （牛客实测：编程题题面里混进 tishi@currentColor / Quanping001 / Weishoucang 等 8 个图标名）。
    // 两者形态相同而语义相反，区别在子树里到底有没有文字：被 aria-hidden 藏起的题干（腾讯
    // 问卷那种）文本节点是存在的、只是不可见；图标载体本来就一个字也没有。textContent
    // 正好只看“有没有文字”而不看可见性，与下一条可见性判据互补。
    if (norm(host.node.textContent).length === 0) return false
    return isVisible(host.node) && !hasCollectedText(host.node)
  })
  if (withheldLabelEntries.length) {
    // 元素序号小于它子树里的文本节点，插入后必须重排：区间取文靠二分查找定位，依赖升序。
    textNodes.push(...withheldLabelEntries)
    textNodes.sort((a, b) => a.order - b.order)
  }

  const dropNested = list => {
    const unique = [...new Set(list)]
    const candidates = new Set(unique)
    const containers = new Set()
    for (const el of unique) {
      let ancestor = el?.parentElement
      while (ancestor) {
        if (candidates.has(ancestor)) containers.add(ancestor)
        ancestor = ancestor.parentElement
      }
    }
    return unique.filter(el => !containers.has(el))
  }
  // 与答案状态读取、写入及校验角色共用同一状态指纹口径，各消费角色必须一致。
  // 必须同时覆盖祖先链与子树：句柄可能打在选项行容器上（选中态在内层 <button>，如
  // datawhale），也可能打在最内层 <input> 上（选中态在父级 <label>/<span>，如
  // Ant Design checkbox 的 ant-checkbox-checked）。只读自身两种都会漏，把已选中误判为
  // 未变，触发无谓兜底甚至误判整卷失败。祖先只上溯有限层，避免把无关的页面级变化算进来。
${GENERIC_STATE_SIGNATURE_JS}
  const inDocOrder = list => [...list].sort((a, b) => (orderOf.get(a) || 0) - (orderOf.get(b) || 0))
  const QUESTION_BOUNDARY = /^\\s*(\\d{1,3}\\s*[.．、)）]|[（(【\\[]?\\s*(单选题|多选题|判断题|不定项选择题))/
  const questionBoundaryEntries = textNodes.filter(entry => QUESTION_BOUNDARY.test(entry.text))
  const firstEntryAfter = (entries, minOrder) => {
    let low = 0
    let high = entries.length
    while (low < high) {
      const middle = (low + high) >>> 1
      if (entries[middle].order <= minOrder) low = middle + 1
      else high = middle
    }
    return low
  }
  const entriesBetween = (entries, minOrder, maxOrder) => {
    const result = []
    for (let index = firstEntryAfter(entries, minOrder); index < entries.length; index += 1) {
      const entry = entries[index]
      if (entry.order >= maxOrder) break
      result.push(entry)
    }
    return result
  }
  const someEntryBetween = (entries, minOrder, maxOrder, predicate) => {
    for (let index = firstEntryAfter(entries, minOrder); index < entries.length; index += 1) {
      const entry = entries[index]
      if (entry.order >= maxOrder) break
      if (predicate(entry)) return true
    }
    return false
  }
  const lastEntryBefore = (entries, maxOrder) => {
    const index = firstEntryAfter(entries, maxOrder - 1) - 1
    return index >= 0 ? entries[index] : undefined
  }
  const textEntryByNode = new Map(textNodes.map(entry => [entry.node, entry]))
  const addContainedTextNodes = (root, target) => {
    if (!root) return
    // 先判 root 自身：它可能就是一个公式图或一个文本节点。
    if (textEntryByNode.has(root)) target.add(root)
    if (root.nodeType === 3) return
    // 跟着 textNodes 认元素节点：公式图的 alt 条目挂在 <img> 上，只扫文本节点的话选项
    // 里的公式图、批改区里的公式图都归不了属，会跨过归属过滤重复灌进下一道题的题干。
    const localWalker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT)
    while (localWalker.nextNode()) {
      const node = localWalker.currentNode
      if (textEntryByNode.has(node)) target.add(node)
    }
  }
  // 任意候选集合的祖先计数只构建一次；题目容器、原生重复项和直接正文归属都复用它。
  const ancestorCountCache = new Map()
  const ancestorCountsOf = candidates => {
    if (!Array.isArray(candidates)) return new Map()
    const cached = ancestorCountCache.get(candidates)
    if (cached) return cached
    const counts = new Map()
    for (const candidate of candidates) {
      let current = candidate
      while (current && current !== document.body) {
        counts.set(current, (counts.get(current) || 0) + 1)
        current = current.parentElement
      }
    }
    ancestorCountCache.set(candidates, counts)
    return counts
  }
  const EDITABLE_INPUT_TYPES = ['text', 'search', 'tel', 'url', 'number', 'date', 'time', '']
  const ANSWER_BOUNDARY_INPUT_TYPES = [...EDITABLE_INPUT_TYPES, 'radio', 'checkbox', 'file']
  const associatedLabelsOf = el => {
    const labels = new Set()
    const wrapping = el?.closest?.('label')
    if (wrapping) labels.add(wrapping)
    const id = norm(el?.getAttribute?.('id'))
    if (id) {
      try {
        for (const label of document.querySelectorAll('label[for="' + attrEscape(id) + '"]')) labels.add(label)
      } catch { return [...labels] }
    }
    return [...labels]
  }
  const hasQuestionContainerSemantics = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    const role = String(el?.getAttribute?.('role') || '').toLowerCase()
    const tokens = norm([el?.getAttribute?.('id'), el?.getAttribute?.('class')].join(' ')).split(/\\s+/)
    return tag === 'fieldset' || role === 'group'
      || el?.hasAttribute?.('data-question-id') || el?.hasAttribute?.('data-question')
      || tokens.some(token => (
      /^(question|problem|question[-_]?(item|card|block|container|group)|problem[-_]?(item|card|block|container|group)|exam[-_]item)$/i.test(token)
    ))
  }
  // scanner 内唯一的题目容器事实源。unsupported 控件命中自身最近的明确题目容器；
  // 自绘分组的候选容器映射另以祖先计数一次性构建，避免相邻候选反复全量过滤 peers。
  const questionContainerOf = el => {
    let current = el?.parentElement
    while (current && current !== document.body) {
      if (hasQuestionContainerSemantics(current)) return current
      current = current.parentElement
    }
    return undefined
  }
  const candidateQuestionContainersOf = candidates => {
    const result = new Map()
    const counts = ancestorCountsOf(candidates)
    for (const candidate of candidates) {
      let current = candidate?.parentElement
      while (current && current !== document.body) {
        if (hasQuestionContainerSemantics(current) && (counts.get(current) || 0) >= 2) {
          result.set(candidate, current)
          break
        }
        current = current.parentElement
      }
    }
    return result
  }
  const isEffectivelyVisibleControl = el => {
    if (isVisible(el)) return true
    return associatedLabelsOf(el).some(isVisible)
  }
  const isIndependentAnswerControl = (el, left, right) => {
    if (!el || left?.contains?.(el) || right?.contains?.(el)) return false
    if (isDangerous(el) || el.disabled === true || el.readOnly === true || !isEffectivelyVisibleControl(el)) return false
    const tag = String(el.tagName || '').toLowerCase()
    if (tag === 'textarea' || tag === 'select') return true
    if (el.isContentEditable === true
      || String(el.getAttribute?.('contenteditable') || '').toLowerCase() === 'true') return true
    if (tag !== 'input') return false
    const type = String(el.getAttribute?.('type') || 'text').toLowerCase()
    return ANSWER_BOUNDARY_INPUT_TYPES.includes(type)
  }
  const answerBoundaryEntries = inDocOrder([
    ...document.querySelectorAll('input,textarea,select,[contenteditable="true"]'),
  ]).map(node => ({ node, order: orderOf.get(node) || 0 }))

  // 扫描那一刻该选项是否已选中，三态：'true' / 'false' / 'unknown'。
  // 绝不能用固定类名集合去判"未选中"——自绘控件的选中记号由站点决定、无法枚举，
  // 站点用 current-choice 之类未收录记号时会把已预选项错记成确定的未选中，下游据此
  // 点击把正确答案反选掉，再用无方向差分反判成"仍选中"，静默交付错答。
  // 认不出就必须诚实地报 unknown，由下游按"不可验证"降级，而不是猜成未选中。
  //
  // 权威信号判据来自共享片段（selectedState / isSelectedNow），与 FILL / VERIFY / POINT
  // 完全同一口径：checked/selected、原生 radio/checkbox 的权威 false、三个 ARIA 布尔
  // 属性（'true'/'1' 真、'false'/'0' 假、其余如 'mixed' 方向不明），并在句柄自身没有
  // 信号时查唯一的内层承载控件。扫描、写入、校验与状态读取必须共用，任一角色漂移都会被后续环节放大成静默错答。
  // 自绘控件的静息态只能靠"组内相对比较"识别，不依赖任何具体类名：同一道题的选项在
  // 未作答时 class 记号一致，预选项会多出额外记号。多数派即静息态（确定未选中），
  // 少数派可能是预选（unknown）。分辨不出多数静息模式时全部 unknown。
  const classTokensOf = el => {
    const tokens = new Set()
    const collect = node => {
      for (const token of String(node?.getAttribute?.('class') || '').split(/\\s+/)) {
        if (token) tokens.add(token)
      }
    }
    let ancestor = el?.parentElement
    for (let up = 0; up < 3 && ancestor && ancestor !== document.body; up += 1) {
      collect(ancestor)
      ancestor = ancestor.parentElement
    }
    collect(el)
    const descendants = el?.querySelectorAll ? [...el.querySelectorAll('*')].slice(0, 40) : []
    for (const node of descendants) collect(node)
    return tokens
  }
  const baselineSelectedFor = group => {
    const tokenSets = group.map(classTokensOf)
    let common
    for (const tokens of tokenSets) {
      if (common === undefined) { common = new Set(tokens); continue }
      for (const token of [...common]) if (!tokens.has(token)) common.delete(token)
    }
    const deviates = tokenSets.map(tokens => [...tokens].some(token => !common.has(token)))
    const deviatingCount = deviates.filter(Boolean).length
    // 偏离者是"少数派"才可能是预选：单选题最多预选 1 个，多选题预选也远少于全体。
    //
    // 反过来，**全员都带有组内不共有的 token** 是样式性差异的证据，不是"认不出静息态"：
    // 斑马纹（odd/even 交替）、栅格分栏（col-left/col-right）、首末项特殊样式都会让每个
    // 选项各带一个样式变体，而它们与"是否已选中"无关。这种情形必须判定为"无人预选"，
    // 否则整组报 unknown → VERIFY 读不出选中 → mismatch → 兜底仍失败 → 整卷降级，
    // 把大量正常页面（斑马纹和分栏是最常见的选项列表样式）挡在脚本快速通道之外。
    //
    // 残留风险（组内比较的原理极限，已知不修）：样式性差异与真实预选**共存**时
    // （如斑马纹页面恰好有预选草稿），全员偏离会掩盖那个预选项，把它错记成 'false'。
    // 无法在组内区分"这个额外 token 是样式还是状态"，需要跨组参照才能改善。
    const styleVariation = deviatingCount === group.length
    const restingKnown = deviatingCount === 0 || styleVariation || deviatingCount * 2 <= group.length
    return group.map((el, index) => {
      const authoritative = selectedState(el)
      if (authoritative === true) return 'true'
      if (authoritative === false) return 'false'
      // 'mixed'：有 ARIA 信号但方向不明（三态中间态），直接 unknown，不落回组内比较
      // （组内比较只看 class，看不到 aria 属性，会把 mixed 错判成确定未选中）。
      if (authoritative === 'mixed') return 'unknown'
      if (!restingKnown) return 'unknown'
      return deviates[index] && !styleVariation ? 'unknown' : 'false'
    })
  }

  // 题型的样式旁证：选项的“标记骨架”。自绘卷（没有原生 radio/checkbox、题面也不写
  // 「单选题/多选题」）的题型此刻只能靠模型从题意猜，而站点几乎总用不同的记号元素区分
  // 单选与多选（实测 kaoshi100 前 60 道单选的选项记号是 <b>、后 7 道多选是 <i>+<em>）。
  // 骨架把这个差异采成可比对的字符串，由上层跨题累积成“本卷内哪种骨架对应哪种题型”的经验；
  // 采集侧只负责给事实，不在这里下题型结论。
  // 只取零文本元素：承载图形选中态的记号元素自身不含正文，而正文节点的标签随题目内容变化，
  // 收进来骨架就不再可比。class 按组内交集保留，与 baselineSelectedFor 同一条“组内共有的是
  // 结构、偏离的是状态”判据：选中态 class 只出现在部分选项上，会被交集剔除，于是骨架在作答
  // 前后保持稳定；全组共有的结构 class 则留下，用来区分仅靠标签名分不开的站点。判据不含任何
  // 具体标签名或类名，跨站点通用。
  //
  // 已知边界（组内比较的原理极限，同 baselineSelectedFor，实测已验证影响可控）：一道多选题
  // 被全选时，选中态 class 出现在每个选项上，交集剔不掉，骨架会漂移（kaoshi100 第 61 题答 ABCD，
  // 骨架从 'i' 变成 'em+i.select'）。漂移只会多出一个孤立的经验键、少累一票，不会把两种题型
  // 归到同一键上，因此不会产生错的题型结论（实测同卷剩下 6 道多选仍稳定给出 'i'）。
  const markSkeletonOf = group => {
    const perOption = group.map(el => {
      const byTag = new Map()
      const descendants = el?.querySelectorAll ? [...el.querySelectorAll('*')].slice(0, 40) : []
      for (const node of descendants) {
        if (norm(node.textContent).length > 0) continue
        const tag = String(node.tagName || '').toLowerCase()
        if (!tag) continue
        const tokens = byTag.get(tag) || new Set()
        for (const token of String(node.getAttribute?.('class') || '').split(/\\s+/)) {
          if (token) tokens.add(token)
        }
        byTag.set(tag, tokens)
      }
      return byTag
    })
    if (perOption.length === 0) return ''
    const parts = []
    for (const tag of [...perOption[0].keys()].sort()) {
      // 整组都有这个记号元素才算结构，只有个别选项有的是排版噪声。
      if (!perOption.every(byTag => byTag.has(tag))) continue
      const shared = [...perOption[0].get(tag)]
        .filter(token => perOption.every(byTag => byTag.get(tag).has(token)))
        .sort()
      parts.push(shared.length > 0 ? tag + '.' + shared.join('.') : tag)
    }
    return parts.join('+')
  }

  const nativeLabelText = el => {
    const aria = norm(el.getAttribute?.('aria-label'))
    if (aria) return aria
    const labelledBy = norm(el.getAttribute?.('aria-labelledby'))
    if (labelledBy) {
      const parts = labelledBy.split(' ').map(id => norm(document.getElementById(id)?.textContent)).filter(Boolean)
      if (parts.length) return parts.join(' ')
    }
    const wrapping = norm(el.closest?.('label')?.textContent)
    if (wrapping) return wrapping
    const id = norm(el.getAttribute?.('id'))
    if (id) {
      try {
        // 自绘皮肤的表单不一定用 <label> 承载选项正文：问卷星把原生 input 设为
        // display:none，正文放在 <div class="label" for="qN_M">。只认 <label> 时整卷
        // 正文恒为空，答案生成器只能看到 A/B/C/D 并盲猜。先取原生 label 再退到任意
        // 带 for 的元素。
        const escaped = attrEscape(id)
        const forLabel = norm(document.querySelector('label[for="' + escaped + '"]')?.textContent)
          || norm(document.querySelector('[for="' + escaped + '"]')?.textContent)
        if (forLabel) return forLabel
      } catch {}
    }
    const parent = norm(el.parentElement?.textContent)
    return parent
  }

  const NATIVE_SELECTOR = 'input[type="radio"],input[type="checkbox"],[role="radio"],[role="checkbox"],[role="menuitemradio"]'
  // 原生控件的语义在它的 label 里，不在 aria-label/title 上，所以 isDangerous 那条属性
  // 判据对它们形同虚设——"答对自动下一题" 这种 label 包着 checkbox 的设置开关正是这样
  // 一路混进选项组的。这里补上按可访问名的否决，但只过 settingText 这张窄表：radio /
  // checkbox 的 label 就是选项正文本身，用动作词表筛它等于按题目内容删选项。
  // 只看祖先、不看控件自身：原生 radio 被 display:none 藏起、由自绘皮肤代点是极常见写法，
  // 连它自身一起判会让这类页面的选项数恒为 0。判据与 pagination-expression 的 bearerCount
  // 同源——那边数"本页有多少选项"，这边定"哪些选项进 schema"，两处必须同一口径。
  const isOffPageControl = el => !hasVisibleStyleTree(el?.parentElement, true)
  const nativeCandidates = [...document.querySelectorAll(NATIVE_SELECTOR)]
    .filter(el => !isDangerous(el, { asOption: true }) && !settingText(nativeLabelText(el)))
  // 分页卷常把整卷题目预渲染成一叠题卡、只显示当前那一页。把隐藏页的控件也收进 schema
  // 会引发一条完整的连锁：它们必然被写入预检判成不可写 -> 计入本轮 failed -> 而"本页没
  // 全部写成就不翻页"这道闸门看到 failed>0 就永远不发续作游标 -> 整卷只答得出第一页，
  // 其余各页既没写、又被报成"失败"。隐藏页的题属于后续轮次，不属于本轮 schema。
  // 自绘组与裸文本流两条识别路径本来就带 isVisible 过滤，只有原生控件这条漏了。
  const offPageNatives = nativeCandidates.filter(isOffPageControl)
  const natives = inDocOrder(dropNested(nativeCandidates.filter(el => !isOffPageControl(el))))

  // 只认两种形态：光秃秃一个字母（正文在兄弟节点，如 datawhale 的 <button>A</button>），
  // 或字母后带分隔符再接正文（"A. 目标价值"）。分隔符曾经是可选的，代价是任何以字母
  // 开头的短文本都被读成选项：实测里 "nav" 成了 n + "av"、"angle-down" 成了 a + "ngle-down"，
  // 两者经"标签回到 A"切段后凑成一道幽灵题，而它的两个"选项"正是下一题按钮和答题卡按钮——
  // 模型一旦认领这道题，脚本就会自己点导航控件无声跳题。"APP下载"→A+"PP下载"、
  // "QQ"→Q、"NO CHANGE"→N+"O CHANGE" 都是同一个洞。
  // 收紧的代价是不再认 "A 苦刑" 这种纯空格分隔的形态，但那种写法在元素化选项里几乎不存在
  // （裸文本流那条路由 TEXT_FLOW_LABEL 处理，它一直要求分隔符必填）。
  const BARE_LABEL = /^([A-Za-z])(?:\\s*[.．、)）:：]\\s*(.*)|\\s*)$/
  const bareLabelOf = el => {
    const matched = norm(el.textContent).match(BARE_LABEL)
    if (!matched) return undefined
    const rest = norm(matched[2])
    // 只认"纯字母标签"或"字母+选项正文"，长文本不是选项标签。
    if (rest.length > 120) return undefined
    return { label: matched[1].toUpperCase(), text: rest }
  }
  // 判断题的选项没有字母序号，页面直接把肯定/否定词渲染成选项：233 网校 v.233.com 的
  // <dd class="m-question-option" data-value="0"><i>错</i><span>错</span></dd>，与同页单选题的
  // <dd data-value="A"><i>A</i><span>名义利率</span></dd> 结构完全同构，只是标号位上不是字母。
  // BARE_LABEL 要求首字符 [A-Za-z]，于是 <i>、<span>、<dd> 三个元素全部落选，整题
  // controlCount:0 / no_option_groups（c41f6515 实测：同页前两题单选/多选均正常）。
  const JUDGE_AFFIRM = /^(对|正确|√)$/
  const JUDGE_DENY = /^(错|错误|×)$/
  const judgePolarityOf = el => {
    const text = norm(el?.textContent)
    if (JUDGE_AFFIRM.test(text)) return 'affirm'
    if (JUDGE_DENY.test(text)) return 'deny'
    return undefined
  }
  const isStructuredQuestionTitleElement = el => {
    let current = el?.nodeType === 1 ? el : el?.parentElement
    for (let depth = 0; current && depth < 3; depth += 1) {
      const tag = String(current.tagName || '').toLowerCase()
      const role = String(current.getAttribute?.('role') || '').toLowerCase()
      const tokens = norm([current.getAttribute?.('id'), current.getAttribute?.('class')].join(' ')).split(/\\s+/)
      if (/^h[1-6]$/.test(tag) || tag === 'legend' || role === 'heading'
        || current.hasAttribute?.('data-question-title') || current.hasAttribute?.('data-question-stem')
        || tokens.some(token => /^(question|problem)[-_]?(title|stem|prompt|subject)$/i.test(token))) return true
      current = current.parentElement
    }
    return false
  }
  const STANDALONE_QUESTION_NUMBER = /^\\s*\\d{1,3}\\s*[.．、)）]\\s*$/
  // 纯字母句柄的正文常落在紧邻兄弟元素或裸文本节点中。题号正则不能先于这种
  // 结构归属关系生效，否则 “1.0”“2. 以上皆是”等合法选项会被误当成下一题。
  const directOptionTextOwnerOf = (el, peers) => {
    if (!el || bareLabelOf(el)?.text) return el
    let sibling = el.nextSibling
    while (sibling) {
      if (sibling.nodeType === 3) {
        if (!norm(sibling.nodeValue)) { sibling = sibling.nextSibling; continue }
        return sibling
      }
      if (sibling.nodeType !== 1) { sibling = sibling.nextSibling; continue }
      if (Array.isArray(peers) && (ancestorCountsOf(peers).get(sibling) || 0) > 0) return undefined
      if (isStructuredQuestionTitleElement(sibling)) return undefined
      return sibling
    }
    return undefined
  }
  const isCandidateOwnedText = (entry, candidate, peers) => {
    if (!entry?.node || !candidate) return false
    if (candidate.contains?.(entry.node)) return true
    // 单独渲染的 “2.” 是扁平页面常见题号；它没有选项正文语义，必须保留为边界。
    if (STANDALONE_QUESTION_NUMBER.test(entry.text)) return false
    const owner = directOptionTextOwnerOf(candidate, peers)
    return owner === entry.node || owner?.contains?.(entry.node) === true
  }
  // 上提后的选项容器 -> 它里那个只装序号的元素。取文阶段靠它把序号从正文里减去。
  const liftedLabelElement = new Map()
  // 页面把序号单独放进一个元素时，序号的边界已由 DOM 给出：容器内、序号元素之外的
  // 一切文本都是正文。分隔符若属于排版，页面会把它放进序号元素（<span>A.</span>）或用
  // CSS 伪元素；出现在正文侧的字符就是正文本身。据此取文可避开合并文本后再猜分隔符
  // 的歧义——实测 vi 命令选项 “:q” 会被正则当成 “序号 A + 分隔符 : + 正文 q”，冒号被吃掉。
  const textBeyondLabel = (container, labelElement) => {
    if (!container || !labelElement) return ''
    const parts = []
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT)
    while (walker.nextNode()) {
      const node = walker.currentNode
      if (labelElement === node || labelElement.contains?.(node)) continue
      const text = norm(node.nodeValue)
      if (text) parts.push(text)
    }
    return norm(parts.join(' '))
  }
  // 标号元素的标签白名单。<i> 也必须在内：233 网校 v.233.com 把选项标号单独放进 <i>A</i>、
  // 正文放紧邻的 <span>正文</span>，与 datawhale 的 <button>A</button><span>正文</span> 是同一形态，
  // 只是选了个排版标签来装标号。缺了 <i> 时整卷候选池为空——外层 <dd> 的合并文本是
  // "A 名义利率"（纯空格分隔，BARE_LABEL 不认），内层 <span> 只有正文也不认，于是
  // controlCount:0 / no_option_groups，整卷一题都抽不出来（91e66076 实测）。
  //
  // 正确的修法是补标签，不是放宽 BARE_LABEL 去接受空格分隔：那条路会让任何
  // "字母 + 空格 + 短文本" 都成选项，重新引入 "nav"→n+"av" 这类幽灵题（见 BARE_LABEL 处注释），
  // 后果是脚本自己点导航控件无声跳题，比抽不出题严重得多。
  // 误认风险低：图标 <i> 的 textContent 通常为空或私有区字符，配不上 ^[A-Za-z]$；
  // 单个误认也还要凑成标签递增的一组才会成题。
  const syntheticCandidates = () => {
    const result = []
    for (const el of document.querySelectorAll('button,label,dd,li,span,div,a,p,i')) {
      if (isDangerous(el) || !isClickable(el) || !isVisible(el)) continue
      const parsed = bareLabelOf(el)
      if (!parsed) continue
      result.push(el)
    }
    // 外层容器与内层标签可能同时命中，保留最内层的可点元素。
    const innermost = inDocOrder(dropNested(result))
    // 但"最内层"可能只是个纯标签（<span>A.</span>），选项正文在父元素的文本节点里。
    // 真实浏览器中 cursor:pointer 常从选项容器继承到该 span，使它也成为候选；
    // 若就此把它当选项，正文只能靠扫描后续文本节点找回，会连下一题题干一起吞掉。
    // 因此把纯标签候选上提到"同时含标签与正文、且不包含其他候选"的最近父元素。
    //
    // 上提会把状态句柄一起搬到外层容器，所以只在真正必要时做：正文已在紧邻兄弟元素
    // 里时（datawhale <button>A</button><span>正文</span>、考试宝 <span>A</span><span>:q</span>），
    // 句柄留在原地就能安全取文，不得上提。曾经的判据是拿父元素合并文本去套 BARE_LABEL，
    // 正文首字符恰是分隔符时（":q" 拼成 "A:q"）套得上、不是时（"q!" 拼成 "Dq!"）套不上，
    // 同一组选项于是一半上提一半留在原地。句柄层级一分裂，classTokensOf 的三层祖先窗口
    // 跟着错开，baselineSelectedFor 判定整组静止态不可知，最终 preflight 以
    // SELECTION_STATE_UNVERIFIABLE 拦下整道题。
    const innermostAncestorCounts = ancestorCountsOf(innermost)
    const innermostSet = new Set(innermost)
    const lifted = innermost.map(el => {
      if (bareLabelOf(el)?.text) return el
      const owner = directOptionTextOwnerOf(el, innermost)
      if (owner && owner !== el && owner.nodeType === 1 && !innermostSet.has(owner)
        && norm(owner.textContent)) return el
      let current = el.parentElement
      for (let depth = 0; current && depth < 3; depth += 1) {
        const beyond = textBeyondLabel(current, el)
        // 长度上限沿用 bareLabelOf 对正文的约束，避免把整道题的容器当成单个选项。
        if (beyond && beyond.length <= 120
          && (innermostAncestorCounts.get(current) || 0) === 1) {
          liftedLabelElement.set(current, el)
          return current
        }
        current = current.parentElement
      }
      return el
    })
    return inDocOrder(dropNested([...new Set(lifted)]))
  }

  // 具名组只有在"它覆盖了所在选项容器内的全部原生候选"时才可信。腾讯问卷（wj.qq.com）给
  // 同题的每个 radio 挂了带随机数字前缀的 name（417-q-9-8b4d / 650-q-9-8b4d / 370-q-9-8b4d），
  // 全页 name 因此几乎两两不同，正常都由祖先分组兜住；一旦同题内两个前缀偶然撞上，这两个
  // 控件就被当成一个完整具名组抢走，余下两个退回祖先分组另成一题——一道 4 选项的题裂成两道，
  // 题号从此右移，选项标号又按组内位置重编号，模型按正文答的 D 被绑到隔壁组位置序为 B 的
  // 选项上，页面被点了错答且没有任何信号（b923f465 实测，第 9 题起全卷错位）。
  //
  // 判据只用页面自身事实，不认站点特征：具名组所在的最小选项容器里若还有别的原生候选，
  // 而该容器内候选的标号完整可解析、互不重复、彼此之间又没有题目边界文本，那这个容器装的
  // 就是一道题的选项全集，name 只是被随机化的噪声，整容器退回祖先分组。反过来，扁平页面
  // 把多道题的控件堆在同一个容器下时，题干落在候选之间、各题标号又都从 A 起，两条判据都会
  // 挡住这次退回——那里 name 是唯一可用的分组信号，绝不能丢。
  const minimalNativeContainerOf = el => {
    const counts = ancestorCountsOf(natives)
    let current = el?.parentElement
    while (current && current !== document.body) {
      if ((counts.get(current) || 0) >= 2) return current
      current = current.parentElement
    }
    return undefined
  }
  const nativeOptionLabelOf = el => {
    const matched = norm(nativeLabelText(el)).match(BARE_LABEL)
    return matched ? matched[1].toUpperCase() : ''
  }
  const singleQuestionContainerCache = new Map()
  const holdsExactlyOneQuestion = container => {
    const cached = singleQuestionContainerCache.get(container)
    if (cached !== undefined) return cached
    const members = natives.filter(el => container.contains(el))
    const labels = members.map(nativeOptionLabelOf)
    const verdict = members.length >= 2
      && !labels.some(label => !label)
      && new Set(labels).size === labels.length
      && !someEntryBetween(questionBoundaryEntries,
        orderOf.get(members[0]) || 0,
        orderOf.get(members[members.length - 1]) || 0,
        () => true)
    singleQuestionContainerCache.set(container, verdict)
    return verdict
  }
  const nameSplitsOneQuestion = group => {
    const container = minimalNativeContainerOf(group[0])
    if (!container) return false
    if ((ancestorCountsOf(natives).get(container) || 0) === group.length) return false
    return holdsExactlyOneQuestion(container)
  }

  // 分组：优先用原生控件的 name（最权威），其次按"选项标签回到 A"切分文档顺序序列。
  //
  // 具名组和匿名组必须同时产出并按文档顺序合并。曾经只要存在任意具名组就直接返回，
  // 同页的无 name 控件（Ant Design 等自绘框架很常见）连带整道题一起消失，而 groupCount
  // 也不含这些题，覆盖率闸门同样发现不了，最终在题目未作答的情况下报告完成。
  // 未凑成组的具名控件（同一 name 只有一个）也退回祖先分组，不能直接丢弃。
  const groupNatives = () => {
    const byName = new Map()
    const leftovers = []
    for (const el of natives) {
      const name = norm(el.getAttribute?.('name'))
      if (!name) { leftovers.push(el); continue }
      if (!byName.has(name)) byName.set(name, [])
      byName.get(name).push(el)
    }
    const namedGroups = []
    for (const group of byName.values()) {
      if (group.length >= 2 && !nameSplitsOneQuestion(group)) namedGroups.push(inDocOrder(group))
      else leftovers.push(...group)
    }
    const anonymousGroups = leftovers.length >= 2 ? groupByAncestor(leftovers) : []
    const groups = [...namedGroups, ...anonymousGroups]
      .sort((a, b) => (orderOf.get(a[0]) || 0) - (orderOf.get(b[0]) || 0))
    if (!groups.length) return { groups: [], kind: '' }
    const kind = namedGroups.length && anonymousGroups.length
      ? 'native_mixed'
      : namedGroups.length ? 'native_name' : 'native_ancestor'
    return { groups, kind }
  }
  // 原生控件没有 name 时（如 Ant Design 的 ant-radio-input）按 DOM 结构分组：
  // 取"最小的、包含 ≥2 个候选的祖先"作为一道题的选项容器。若继续向上放大，
  // 整个题区会被当成一组，多道题被合并成一题，模型再也无法拆分。
  const groupByAncestor = candidates => {
    const byContainer = new Map()
    const ancestorCounts = ancestorCountsOf(candidates)
    for (const el of candidates) {
      let container = el.parentElement
      let chosen
      while (container && container !== document.body) {
        if ((ancestorCounts.get(container) || 0) >= 2) {
          chosen = container
          break
        }
        container = container.parentElement
      }
      if (!chosen) continue
      if (!byContainer.has(chosen)) byContainer.set(chosen, [])
      byContainer.get(chosen).push(el)
    }
    return [...byContainer.values()]
      .filter(members => members.length >= 2)
      .map(members => inDocOrder(members))
      .sort((a, b) => (orderOf.get(a[0]) || 0) - (orderOf.get(b[0]) || 0))
  }
  const groupByLabelReset = candidates => {
    const groups = []
    const questionContainerByCandidate = candidateQuestionContainersOf(candidates)
    let current = []
    let previous = ''
    let previousElement
    const finishCurrent = () => {
      if (current.length >= 2 && bareLabelOf(current[0])?.label === 'A') groups.push(current)
      current = []
      previous = ''
      previousElement = undefined
    }
    const crossesQuestionBoundary = (left, right) => {
      if (!left || !right) return false
      const leftOrder = orderOf.get(left) || 0
      const rightOrder = orderOf.get(right) || 0
      const leftContainer = questionContainerByCandidate.get(left)
      const rightContainer = questionContainerByCandidate.get(right)
      if (leftContainer && rightContainer && leftContainer !== rightContainer
        && !leftContainer.contains(rightContainer) && !rightContainer.contains(leftContainer)) return true
      if (someEntryBetween(questionBoundaryEntries, leftOrder, rightOrder,
        entry => !isCandidateOwnedText(entry, left, candidates))) return true
      // 两个候选之间出现独立答题控件，说明已经进入下一题；候选自身的内层控件不算边界。
      return someEntryBetween(answerBoundaryEntries, leftOrder, rightOrder,
        entry => isIndependentAnswerControl(entry.node, left, right))
    }
    for (const el of candidates) {
      const label = bareLabelOf(el)?.label || ''
      if (!label) continue
      const expected = previous ? String.fromCharCode(previous.charCodeAt(0) + 1) : 'A'
      if (current.length && (label !== expected || crossesQuestionBoundary(previousElement, el))) {
        finishCurrent()
      }
      // 新组只能从 A 开始。跳过 GITHUB 等恰好以字母开头的孤立可点文本，不能把它
      // 接在 A-D 后再按数组下标伪装成 E。
      if (current.length === 0 && label !== 'A') continue
      current.push(el)
      previous = label
      previousElement = el
    }
    finishCurrent()
    return groups
  }

  // 结构优先分组：页面渲染选项用的是同一个模板，兄弟容器的标签、class 与子元素结构必然
  // 一致，这个信号来自页面自身，比"序号连号"这种从文本反推的判据强得多。序号独占一个元素时
  // 容器已经把归属划清：容器边界就是选项边界，容器内第一个纯序号候选是序号，其余内容是正文。
  //
  // 靠序号连号切组会被"正文恰好是单个字母"击穿：正文 <span>q</span> 同样满足纯字母判据，
  // 被当成序号 Q 插进 A,B,?,C,D 序列，groupByLabelReset 于是在此切段，而切段后的 C、D
  // 因"新组只能从 A 开始"被整段丢弃——一个假候选吃掉半道题。按容器分组时同一容器只认第一个
  // 序号候选，假序号自然落选。实测 29 站点 141 个同构组，135 组分组正确；连号法处理不了的
  // 15 项选词填空（A~O 共用一个选项区）也能一并接住。
  //
  // 句柄仍留在页面实际接线的那个元素上（datawhale 把 handler 绑在 <button>A</button>），
  // 只有分组依据换成容器；容器只在取文时用来做 DOM 差集。
  const optionBoxByHandle = new Map()
  const optionBoxSignatureOf = box => [
    String(box.tagName || '').toLowerCase(),
    norm(box.getAttribute?.('class') || ''),
    [...(box.children || [])].map(child => String(child.tagName || '').toLowerCase()).join('>'),
  ].join('|')
  // 已上提的候选自身就是"含序号与正文"的容器，取文靠 liftedLabelElement；未上提的候选是
  // 序号元素本身，它的父元素才是选项容器。
  const optionBoxOf = el => (liftedLabelElement.has(el) ? el : el.parentElement)
  const groupByOptionBox = candidates => {
    const handleByBox = new Map()
    const boxesByGroupBox = new Map()
    for (const el of inDocOrder(candidates)) {
      // 序号与正文同处一个元素（"A. 正文"）时 DOM 没给出任何边界，只能走连号法。
      if (bareLabelOf(el)?.text) continue
      const box = optionBoxOf(el)
      if (!box || box === document.body || !box.parentElement) continue
      if (handleByBox.has(box)) continue
      handleByBox.set(box, el)
      const groupBox = box.parentElement
      if (!boxesByGroupBox.has(groupBox)) boxesByGroupBox.set(groupBox, [])
      boxesByGroupBox.get(groupBox).push(box)
    }
    const groups = []
    for (const boxes of boxesByGroupBox.values()) {
      // 同构是本判据的全部依据，一旦兄弟容器形状不一致就说明它们不是同一模板渲染的选项。
      if (boxes.length < 2 || new Set(boxes.map(optionBoxSignatureOf)).size !== 1) continue
      // 一个选项区可能连排两道题的选项，按序号回到 A 切段。噪声进不到这个序列里
      // （同一容器只认第一个序号候选），所以切段只会遇到真正的换题。
      let segment = []
      let previous = ''
      const finishSegment = () => {
        if (segment.length >= 2) groups.push(segment.map(box => handleByBox.get(box)))
        segment = []
        previous = ''
      }
      for (const box of boxes) {
        const label = bareLabelOf(handleByBox.get(box))?.label || ''
        if (!label) { finishSegment(); continue }
        const expected = previous ? String.fromCharCode(previous.charCodeAt(0) + 1) : 'A'
        if (segment.length && label !== expected) finishSegment()
        if (segment.length === 0 && label !== 'A') continue
        segment.push(box)
        previous = label
      }
      finishSegment()
    }
    for (const group of groups) {
      for (const handle of group) {
        const box = optionBoxOf(handle)
        // 上提过的句柄取文已由 liftedLabelElement 负责，不要在这里再记一份容器。
        if (box && box !== handle) optionBoxByHandle.set(handle, box)
      }
    }
    return groups
  }

  // 判断题分组：没有序号可连，走不了连号法，只能靠结构判据 + 三重组约束，缺一不可：
  //   1. 恰好 2 个成员 —— 判断题的选项数由题型本身锁定，比任何文案判据都硬；
  //   2. 一正一反 —— 两个同极性词（统计面板里的"正确"/"正确"）不成题；
  //   3. 同一父容器下的同构选项容器 —— 沿用 optionBoxSignatureOf，与字母路同一判据。
  //
  // 词表刻意不含"是/否"：确认弹窗"确定要提交吗？是 / 否"同样是同构可点兄弟对、同样一正
  // 一反，而 dangerText 词表（提交|删除|保存…）挡不住它，点下去不可撒销。等真实遇到
  // 用"是/否"的判断题页面再单独评估。
  const judgeCandidates = () => {
    const result = []
    for (const el of document.querySelectorAll('button,label,dd,li,span,div,a,p,i')) {
      if (isDangerous(el) || !isClickable(el) || !isVisible(el)) continue
      if (!judgePolarityOf(el)) continue
      result.push(el)
    }
    return inDocOrder(dropNested(result))
  }
  // 两种形态都接，句柄都落在页面实际接线的那个极性元素上：
  //   A. “标号元素 + 独立选项容器”（233 网校 <dd><i>对</i><span>对</span></dd>）：候选的
  //      父元素就是选项容器，每个容器只认文档顺序最早的那个极性元素（<i> 命中、同文本的
  //      <span> 落选），两个同构容器在同一 groupBox 下凑成一组，取文沿用已验证的容器差集路。
  //   B. 裸写法（kaoshi100 <ul><li>对</li><li>错</li></ul>）：候选自身就是选项容器，没有独立
  //      容器可比同构——A 路会把两个 li 的 box 都算成同一个 ul、去重成 1 个而整组落选。这里对
  //      A 路没吃下的候选按“直接父容器”补一遍：同一父下恰好两个候选、同标签、一正一反即成题，
  //      句柄直接落在 li 上，正文改由 bareJudgeHandles 走“取自身 textContent”。
  //      结构判据放宽到同标签（不比子元素序列）：裸选项常带不对称装饰子节点（<b></b><em></em>对
  //      vs <b></b>错），全等签名会误杀；而极性词表窄（对/正确/√ 与 错/错误/×）、又要求恰好两个
  //      同父兄弟一正一反，误报面已经很小。刻意仍不含“是/否”，避免确认弹窗被当成判断题。
  const bareJudgeHandles = new Set()
  const judgeGroupsOf = candidates => {
    const handleByBox = new Map()
    const boxesByGroupBox = new Map()
    for (const el of candidates) {
      const box = el.parentElement
      if (!box || box === document.body || !box.parentElement) continue
      if (handleByBox.has(box)) continue
      handleByBox.set(box, el)
      const groupBox = box.parentElement
      if (!boxesByGroupBox.has(groupBox)) boxesByGroupBox.set(groupBox, [])
      boxesByGroupBox.get(groupBox).push(box)
    }
    const groups = []
    const grouped = new Set()
    for (const boxes of boxesByGroupBox.values()) {
      if (boxes.length !== 2) continue
      if (new Set(boxes.map(optionBoxSignatureOf)).size !== 1) continue
      const group = inDocOrder(boxes.map(box => handleByBox.get(box)))
      if (new Set(group.map(judgePolarityOf)).size !== 2) continue
      for (const handle of group) {
        const box = handle.parentElement
        if (box && box !== handle) optionBoxByHandle.set(handle, box)
        grouped.add(handle)
      }
      groups.push(group)
    }
    // B 路：把 A 路没成组的候选按直接父容器再分一遍（裸 li/span 判断题）。
    const bareByParent = new Map()
    for (const el of candidates) {
      if (grouped.has(el)) continue
      const parent = el.parentElement
      if (!parent || parent === document.body) continue
      if (!bareByParent.has(parent)) bareByParent.set(parent, [])
      bareByParent.get(parent).push(el)
    }
    for (const siblings of bareByParent.values()) {
      if (siblings.length !== 2) continue
      const tag = String(siblings[0].tagName || '').toLowerCase()
      if (!siblings.every(el => String(el.tagName || '').toLowerCase() === tag)) continue
      const group = inDocOrder(siblings)
      if (new Set(group.map(judgePolarityOf)).size !== 2) continue
      for (const handle of group) { bareJudgeHandles.add(handle); grouped.add(handle) }
      groups.push(group)
    }
    return groups
  }

  // 有的站点压根没有"选项元素"：tongzhuo100 的一行是
  // <span class="new_single_n"></span>A. 苦刑(xíng)<br>
  // 字母标签和选项正文都是**裸文本节点**，唯一的元素是个零文本空 span 作点击靶。
  // 页面上没有任何元素的 textContent 等于 "A. 苦刑"，所以 bareLabelOf 那条路一个候选都拿不到，
  // 整道题静默消失——扫描报告里连"漏了几题"都看不出来。
  //
  // 可依赖的不是标签结构，而是人类试卷的编号约定：同一容器的文本流里出现 A/B/C 连续递增的
  // 段落，就是一组选项。点击靶按"行内唯一零文本可点元素"取，这正是自绘选项的通用形态。
  //
  // 这里比 BARE_LABEL 更严：不认"光秃秃一个字母"那种形态。裸文本节点没有元素边界兜着，
  // 单个字母在文本流里太常见（编号、缩写、公式），认它必然凑出假选项组。
  const TEXT_FLOW_LABEL = /^([A-Za-z])\\s*[.．、)）:：]\\s*(.*)$/
  // br/hr 是排版元素，永远不是点击靶。它们同样零文本，不排除就会被当成选项承载体，
  // 于是"行内唯一"这条判据被撑成两个候选，整组选项被丢掉。
  const isBlankBearer = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    if (tag === 'br' || tag === 'hr') return false
    if (isDangerous(el) || !isClickable(el) || !isVisible(el)) return false
    return !norm(el.textContent)
  }
  // 承载体只在标签文本之前的同层节点里找，遇到有文字的节点就停——再往前是题干，
  // 越过它去认元素等于把题干容器当成选项。要求"恰好一个"：找到多个说明这一行的结构
  // 读不准，此时点错的代价（选错答案且无法回读发现）远高于放弃这道题。
  const bearerBefore = node => {
    const found = []
    let cursor = node.previousSibling
    while (cursor) {
      if (cursor.nodeType === 3 && norm(cursor.nodeValue)) break
      if (cursor.nodeType === 1) {
        if (norm(cursor.textContent)) break
        if (isBlankBearer(cursor)) found.push(cursor)
      }
      cursor = cursor.previousSibling
    }
    return found.length === 1 ? found[0] : undefined
  }
  // 返回 [{ bearers: Element[], texts: string[], labelNodes: Node[] }]
  const textFlowRunsOf = () => {
    const labelRows = []
    for (const entry of textNodes) {
      const matched = entry.text.match(TEXT_FLOW_LABEL)
      if (!matched) continue
      // aria-label 补回来的题面挂在元素上，不是扯平文本流里的裸文本节点，不能当选项行。
      if (entry.fromAriaLabel) continue
      const text = norm(matched[2])
      if (!text || text.length > 120) continue
      const container = entry.node.parentElement
      // 只认标签文本是容器直接子节点的扁平文本流：嵌套结构自有元素可依，走 bareLabelOf 那条路。
      if (!container || isDangerous(container) || !isVisible(container)) continue
      labelRows.push({ node: entry.node, label: matched[1].toUpperCase(), text })
    }
    // 连号是跨容器的事实，分组键不能用标签文本的直接父元素：tongzhuo100 给每个选项各自套了
    // 一层排版 <span style="font-size:10.5pt">，于是每个直接父元素里只剩一行，下面
    // segment.length < 2 把每一段都丢掉，5 道选择题连着题干整体静默消失（89c16af0 实测
    // groupCount:0，交付却报"全部写入"）。
    // 分组容器取"最小的、含 ≥2 个标签节点的祖先"：逐项包裹的页面上溯到真正的选项容器，
    // 本就扁平的页面仍落在原来那个直接父元素上，两种结构共用一套判据，不必认站点特征。
    // 放大祖先不会把多道题并成一题——下面"标签回到 A 就切段"正是为同容器多题准备的。
    const labelNodeCounts = ancestorCountsOf(labelRows.map(row => row.node))
    const groupContainerOf = node => {
      let current = node.parentElement
      while (current && current !== document.body) {
        if ((labelNodeCounts.get(current) || 0) >= 2) return current
        current = current.parentElement
      }
      return node.parentElement
    }
    const byContainer = new Map()
    for (const row of labelRows) {
      const container = groupContainerOf(row.node)
      if (!byContainer.has(container)) byContainer.set(container, [])
      byContainer.get(container).push(row)
    }
    const runs = []
    for (const [, rows] of byContainer) {
      // 按"标签回到 A"切段，与自绘选项同一口径：一个容器里可能平铺着多道题。
      const segments = []
      let current = []
      let previous = ''
      for (const row of rows) {
        if (current.length && row.label <= previous) {
          segments.push(current)
          current = []
        }
        current.push(row)
        previous = row.label
      }
      if (current.length) segments.push(current)
      for (const segment of segments) {
        if (segment.length < 2 || segment[0].label !== 'A') continue
        const bearers = segment.map(row => bearerBefore(row.node))
        // 有一行找不到承载体就整段放弃：只点得动一半的选项组会把答案写到错位的选项上，
        // 而错位是回读校验也发现不了的——它读到的确实是"某个选项被选中了"。
        if (bearers.some(el => !el) || new Set(bearers).size !== bearers.length) continue
        runs.push({ bearers, texts: segment.map(row => row.text), labelNodes: segment.map(row => row.node) })
      }
    }
    return runs
  }

  const nativeResult = groupNatives()
  const nativeElements = nativeResult.groups.flat()
  // 无论原生分组是否成功，都要扫自绘选项：混合页面里原生题与自绘题可能并存，
  // 只要一类非空就跳过另一类，会让整道题静默消失（与"具名 vs 匿名"短路同形，只是上移一层）。
  // 但必须剔除与原生控件同属一个选项行的自绘候选，否则原生题的选项正文（常是 input 的
  // 兄弟节点，如 Ant Design 的 label>span[input]+span[text]）会被重复枚举成第二组题。
  //
  // 判据不能用"固定层数祖先含原生"——常见结构里第 4 层就是两题共享的 form/fieldset/卡片，
  // 会把同容器下的独立自绘题整组误删。改用题目边界：从候选向上找"第一个包含原生控件的祖先"，
  // 若它只含 1 个原生 → 这是单个选项行，自绘候选是该原生选项的正文，重复丢弃；
  // 若它含 ≥2 个原生 → 已经越到跨选项/跨题/表单容器，二者是共享容器下的不同题，保留。
  const nativeAncestorCounts = ancestorCountsOf(nativeElements)
  const duplicatesNative = el => {
    let ancestor = el
    while (ancestor && ancestor !== document.body) {
      const count = nativeAncestorCounts.get(ancestor) || 0
      if (count > 0) return count === 1
      ancestor = ancestor.parentElement
    }
    return false
  }
  const syntheticElements = syntheticCandidates()
  // 结构分组先认领：它用页面自己的模板痕迹定选项边界，比连号法可靠。被认领的选项容器内
  // 其余候选（单字母正文这类假序号）一并划走，否则它们会在连号法里另组一队凑成幽灵题。
  const boxGroups = groupByOptionBox(syntheticElements).filter(group => !group.some(duplicatesNative))
  const boxClaimed = new Set()
  for (const group of boxGroups) {
    for (const handle of group) {
      const box = optionBoxByHandle.get(handle) || handle
      for (const el of syntheticElements) if (box === el || box.contains?.(el)) boxClaimed.add(el)
    }
  }
  // 判断题组与字母组的候选池天然不相交（极性词恒不满足 BARE_LABEL，字母标号也恒不满足
  // 极性判据），不需要像 boxClaimed 那样互相划走。
  const judgeElementGroups = judgeGroupsOf(judgeCandidates())
    .filter(group => !group.some(duplicatesNative))
  const judgeGroupSet = new Set(judgeElementGroups)
  const syntheticGroups = [
    ...boxGroups,
    ...judgeElementGroups,
    ...groupByLabelReset(syntheticElements.filter(el => !boxClaimed.has(el)))
      .filter(group => !group.some(duplicatesNative)),
  ]
  // 文本流选项组排在最后认：前两条路都有元素可依，置信度更高。承载体一旦已经被前两类
  // 认领（或与原生选项同属一行），说明这段文本流只是它们的正文，不是独立一道题。
  const claimed = new Set([...nativeElements, ...syntheticGroups.flat()])
  // "已被认领"不能只比对承载体自身：承载体也可能是某个已认领选项**内部**的记号元素。
  // kaoshi100 的 <li><b></b>A.正文</li> 就是这形态——li 带着标号与正文被 bareLabelOf 认成选项，
  // 而零文本的 <b> 恰好是这一行唯一的可点空元素，于是同一道题被 synthetic 和 text_flow 各认
  // 一遍。两组选项正文完全相同，第二组因为身处第一组内部取不到题干（title 留空），一道题
  // 于是变成两道：答案重复输出、题号按 2 倍增长、同一批选项被点两次，一页一题的卷子做到第
  // 28 题就报到第 57 题（cf19805b 实测）。
  // 判据只看 DOM 包含关系，不认标签名：承载体落在任何已认领元素内部，它就是那个选项的记号，
  // 这段文本流是它的正文。反方向不必判——承载体按 isBlankBearer 恒为零文本，而已认领的选项
  // 元素必带标号文本，后者不可能是前者的后代。
  const withinClaimed = el => {
    let current = el
    while (current && current !== document.body) {
      if (claimed.has(current)) return true
      current = current.parentElement
    }
    return false
  }
  const textFlowTexts = new Map()
  const textFlowLabelNodes = new Map()
  const textFlowGroups = []
  for (const run of textFlowRunsOf()) {
    if (run.bearers.some(el => withinClaimed(el) || duplicatesNative(el))) continue
    for (const [index, el] of run.bearers.entries()) {
      textFlowTexts.set(el, run.texts[index])
      textFlowLabelNodes.set(el, run.labelNodes[index])
      claimed.add(el)
    }
    textFlowGroups.push(run.bearers)
  }
  // 每个组记录自己的 kind：题干/选项正文的提取方式因原生/自绘而异，
  // 混合页面不能用单一 groupKind 一刀切，否则自绘题会用原生取文逻辑取错正文。
  const groupKindByGroup = new Map()
  for (const group of nativeResult.groups) groupKindByGroup.set(group, 'native')
  for (const group of syntheticGroups) groupKindByGroup.set(group, 'synthetic')
  for (const group of textFlowGroups) groupKindByGroup.set(group, 'text_flow')
  const allGroups = [...nativeResult.groups, ...syntheticGroups, ...textFlowGroups]
    .sort((a, b) => (orderOf.get(a[0]) || 0) - (orderOf.get(b[0]) || 0))

  // ── 题目作用域收缩 ────────────────────────────────────────────────────
  // 上面三条识别路径都是在**整页**范围内做模式匹配的。一页一题的站点上题目区只占页面
  // 很小一块，其余是推广表单、地区选择器、设置面板、答题卡、页脚，于是误命中是必然的：
  // 实测抽出的"题"里有省份字母索引（驾考宝典 A~O，选项正文全空）、"自动下一题"设置开关
  // （希赛网，扫描时就是选中态）、"APP下载"/"QQ" 这类页脚文案。误答一道题只是浪费，
  // 点中设置开关等于替用户改页面行为、点中导航等于自己乱翻页，后两者不可撤销。
  //
  // 收缩用的锚是人类试卷的题号约定（"第N题" / "1." ），不是任何标签或类名：一道题的选项
  // 必然与它的题号同处一个容器内，而上述噪声不可能落进"含题号锚"的容器。
  // 容器取"从锚往上第一个完整包含某个候选组的祖先"——锚离题目再远也只会一路上溯到共同
  // 祖先（最坏是 body），此时收缩自然退化成不收缩，不会把真题误删。页面压根不编题号时
  // （MS Forms、金数据这类问卷）一个锚都取不到，同样退回整页扫描，保持原有行为。
  const QUESTION_ANCHOR = /^\\s*(第\\s*\\d{1,3}\\s*[题小]|\\d{1,3}\\s*[.．、)）])/
  const anchorContainerOf = node => {
    let container = node.parentElement
    while (container) {
      if (allGroups.some(group => group.every(el => container.contains(el)))) return container
      if (container === document.body) return undefined
      container = container.parentElement
    }
    return undefined
  }
  const scopeContainers = []
  for (const entry of textNodes) {
    if (!QUESTION_ANCHOR.test(entry.text)) continue
    const container = anchorContainerOf(entry.node)
    if (container && !scopeContainers.includes(container)) scopeContainers.push(container)
  }
  const groups = scopeContainers.length
    ? allGroups.filter(group => scopeContainers.some(container => group.every(el => container.contains(el))))
    : allGroups

  const consumed = new Set()
  // 每个选项控件的可见正文（自绘控件常把正文放在标签元素之后的兄弟节点里）。
  const optionTextOf = (group, el, index, nextOrder) => {
    // 文本流选项的正文在分组阶段就从裸文本节点里读出来了，直接用。承载体自己零文本，
    // 那段标签文本必须记进 consumed，否则它不属于任何选项、会被下一道题当成题干收走。
    if (groupKindByGroup.get(group) === 'text_flow') {
      const labelNode = textFlowLabelNodes.get(el)
      if (labelNode) consumed.add(labelNode)
      return textFlowTexts.get(el) || ''
    }
    // 按该组自己的 kind 取文，混合页面里原生题与自绘题各走各的路径。
    if (groupKindByGroup.get(group) !== 'synthetic') {
      const rawText = nativeLabelText(el)
      addContainedTextNodes(el, consumed)
      addContainedTextNodes(el.closest?.('label'), consumed)
      return norm(rawText)
    }
    // 裸判断题（B 路）句柄自身就是选项容器，正文即它自己的可见文本（“对”/“错”）。不能走下面的
    // optionBox/textBeyondLabel：那里 container===labelElement 会把文本节点全跳过、取到空串。
    if (bareJudgeHandles.has(el)) {
      addContainedTextNodes(el, consumed)
      return norm(el.textContent)
    }
    // 序号独占一个元素时按 DOM 边界取正文，不对合并文本做任何分隔符剥离。
    const labelElement = liftedLabelElement.get(el)
    if (labelElement) {
      addContainedTextNodes(el, consumed)
      return textBeyondLabel(el, labelElement)
    }
    // 结构分组认领的选项：句柄是序号元素，正文是它所在容器内序号之外的全部文本。整个容器的
    // 文本节点都要记进 consumed，否则正文会被下一道题当题干收走。
    const optionBox = optionBoxByHandle.get(el)
    if (optionBox) {
      addContainedTextNodes(optionBox, consumed)
      return textBeyondLabel(optionBox, el)
    }
    const parsed = bareLabelOf(el) || { text: '' }
    if (parsed.text) {
      addContainedTextNodes(el, consumed)
      return parsed.text
    }
    const sibling = el.nextElementSibling
    const siblingText = sibling && !group.includes(sibling) ? norm(sibling.textContent) : ''
    if (siblingText) {
      addContainedTextNodes(sibling, consumed)
      return siblingText
    }
    const limit = index + 1 < group.length ? orderOf.get(group[index + 1]) : nextOrder
    const parts = []
    for (const entry of entriesBetween(textNodes, orderOf.get(el) || 0, limit)) {
      if (el.contains(entry.node)) continue
      if (QUESTION_BOUNDARY.test(entry.text)
        && !isCandidateOwnedText(entry, el, syntheticElements)) break
      consumed.add(entry.node)
      parts.push(entry.text)
    }
    return norm(parts.join(' '))
  }

  // 先算好每个选项控件的正文（顺带把选项占用的文本节点记进 consumed），
  // 题干上下文再从"未被任何选项占用"的文本节点里取。
  const optionTexts = groups.map((group, groupIndex) => {
    const nextGroup = groups[groupIndex + 1]
    const nextOrder = nextGroup ? (orderOf.get(nextGroup[0]) || order + 1) : order + 1
    return group.map((el, index) => optionTextOf(group, el, index, nextOrder))
  })
  const optionOwnedText = new Set()
  for (const el of groups.flat()) addContainedTextNodes(el, optionOwnedText)
  const contextTextOf = (group, previousOrder, limit) => {
    const maxChars = Number.isSafeInteger(limit) ? limit : MAX_CONTEXT_CHARS
    const firstOrder = orderOf.get(group[0]) || 0
    const parts = entriesBetween(textNodes, previousOrder, firstOrder)
      .filter(entry => !consumed.has(entry.node)
        && !optionOwnedText.has(entry.node)
        && !gradingOwnedText.has(entry.node))
      .map(entry => entry.text)
    const joined = norm(parts.join(' '))
    return joined.length > maxChars ? joined.slice(joined.length - maxChars) : joined
  }

  // 文本答题控件（填空、简答、案例分析）与选项一样只做枚举 + 打句柄，不做语义判断。
  // 不能按控件类型一刀切排除：页面上的文本框既有答题框，也有姓名/手机号等个人信息字段，
  // 二者靠题号、题型标记、所在题目容器等上下文才能区分，而这属于语义判断，交给模型。
  // 这里只负责把候选连同上下文交出去；模型不认领的控件不会进 schema，也就不会被填写。
  const EDITABLE_SELECTOR = 'input,textarea,[contenteditable="true"]'
  const isContentEditableControl = el => el?.isContentEditable === true
    || String(el?.getAttribute?.('contenteditable') || '').toLowerCase() === 'true'
  const isAnswerableTextControl = el => {
    if (!el || isDangerous(el) || !isVisible(el)) return false
    if (el.hasAttribute(STAMP)) return false
    if (el.disabled === true || el.readOnly === true) return false
    // ARIA 声明的只读与“不接受键盘输入”同样算不可作答，不能只看 DOM 的 readOnly 属性。
    // 下拉框组件普遍用一个 aria-readonly 的 dummy input 做键盘代理（pintia 实测：
    // react-select 的 #react-select-N-input 带 aria-readonly="true" + inputmode="none"，
    // 却没有 readonly 属性），只看 DOM 属性会把它当成作答框收进候选，随后代码被写进
    // 语言选择器、校验又拿它回读到空而降级。这两个属性是 W3C 标准，对所有站点通用。
    if (String(el.getAttribute?.('aria-readonly') || '').toLowerCase() === 'true') return false
    if (String(el.getAttribute?.('inputmode') || '').toLowerCase() === 'none') return false
    // 选择器类角色不是文本作答框：combobox / listbox / spinbutton 的值由选项决定，
    // 往里塞自由文本既无效也会污染控件状态。
    const role = String(el.getAttribute?.('role') || '').toLowerCase()
    if (['combobox', 'listbox', 'spinbutton', 'menu', 'menuitem'].includes(role)) return false
    const tag = String(el.tagName || '').toLowerCase()
    if (tag === 'textarea') return true
    if (tag === 'input') {
      const type = String(el.getAttribute('type') || 'text').toLowerCase()
      // password 一律不收：任何情况下都不该代填密码。
      return EDITABLE_INPUT_TYPES.includes(type)
    }
    return isContentEditableControl(el)
  }
  const textCandidates = inDocOrder(
    dropNested([...document.querySelectorAll(EDITABLE_SELECTOR)].filter(isAnswerableTextControl)),
  )
  const optionAnswerSurfaces = groups.flat()
  const optionAnswerSurfaceSet = new Set(optionAnswerSurfaces)
  const supportedAnswerSurfaces = inDocOrder([...optionAnswerSurfaces, ...textCandidates])
  const supportedAnswerEntries = supportedAnswerSurfaces
    .map(node => ({ node, order: orderOf.get(node) || 0 }))
  // 编程题题面窗口的下界：取文档序在本控件之前的最后一个答题面（选项或文本控件）。
  // 前一道题的答题面之后到本编辑器之间的文字，就是本题自己的题面（描述 + 输入输出 + 示例）。
  // 拿不到前驱答题面才退回 0：那是全卷第一个答题面，头部导航与题面无法再用控件边界区分。
  const codeContextLowerBound = el => (
    lastEntryBefore(supportedAnswerEntries, orderOf.get(el) || 0)?.order || 0
  )
  // 文件上传需要用户选择本地文件，当前写入器不具备安全、明确的自动填写语义。
  // 只枚举为诊断项，不生成可写 selector；密码、支付、验证码等敏感输入不扩展进来。
  // PIN 必须是独立 token；字母、数字、下划线都属于词内字符，不能误杀
  // spinning/pincode/pin2asset/2pin/pin_asset 等普通标识。
  const SENSITIVE_FILE_SEMANTICS = /(验证码|校验码|安全校验|身份验证|支付|付款|收款|银行卡|信用卡|借记卡|转账|交易凭证|密码|动态口令|口令|captcha|verification\\s*code|security\\s*(check|verification)|payment|bank\\s*card|credit\\s*card|debit\\s*card|password|passcode|(?:^|[^a-z0-9_])pin(?:[^a-z0-9_]|$))/i
  const SENSITIVE_FILE_IDENTIFIER = /(?:^|[-_.])(captcha|verification|security|payment|password|passcode|otp)(?:$|[-_.])/i
  const localQuestionTextBefore = (el, previousAnswerOrder, previousAnswerSurface) => {
    const controlOrder = orderOf.get(el) || 0
    const entries = entriesBetween(textNodes, previousAnswerOrder, controlOrder)
    let boundaryIndex = -1
    for (let index = 0; index < entries.length; index += 1) {
      if (QUESTION_BOUNDARY.test(entries[index].text)
        && !(optionAnswerSurfaceSet.has(previousAnswerSurface)
          && isCandidateOwnedText(entries[index], previousAnswerSurface, optionAnswerSurfaces))) {
        boundaryIndex = index
      }
    }
    return norm(entries.slice(Math.max(0, boundaryIndex)).map(entry => entry.text).join(' '))
  }
  const isSensitiveFileControl = (el, previousAnswerOrder, previousAnswerSurface) => {
    const semanticText = norm([
      el?.getAttribute?.('aria-label'),
      el?.getAttribute?.('title'),
      ...associatedLabelsOf(el).map(label => label.textContent),
      localQuestionTextBefore(el, previousAnswerOrder, previousAnswerSurface),
    ].filter(Boolean).join(' '))
    const identifiers = [el?.getAttribute?.('name'), el?.getAttribute?.('id')]
      .map(norm)
      .filter(Boolean)
    return SENSITIVE_FILE_SEMANTICS.test(semanticText)
      || identifiers.some(value => SENSITIVE_FILE_IDENTIFIER.test(value) || /^pin$/i.test(value))
  }
  const explicitUploadProxyOf = el => {
    // Element Plus 等组件会隐藏真实 input，并用包含它的 role=button 容器承接点击。
    // 这里只接受题目容器内、就近且唯一归属当前 file input 的显式按钮代理；不按站点或
    // class 名猜测，避免把整题容器、提交按钮或其它上传控件误当成该 input 的代理。
    const questionContainer = questionContainerOf(el)
    let current = el?.parentElement
    for (let depth = 0; current && current !== document.body && depth < 4; depth += 1) {
      if (current === questionContainer) break
      const fileInputs = current.querySelectorAll
        ? [...current.querySelectorAll('input[type="file"]')]
        : []
      const role = String(current.getAttribute?.('role') || '').toLowerCase()
      const disabled = current.disabled === true
        || String(current.getAttribute?.('aria-disabled') || '').toLowerCase() === 'true'
      if (role === 'button'
        && !disabled
        && fileInputs.length === 1
        && fileInputs[0] === el
        && !isDangerous(current)
        && isStrictlyVisible(current)) return current
      current = current.parentElement
    }
    return undefined
  }
  const isStrictlyExposedFileControl = el => {
    // input 自身可被隐藏并由 label 或显式上传按钮合法代理；但祖先模板一旦隐藏，
    // 任何代理都不能把它复活。
    if (!hasVisibleStyleTree(el?.parentElement, false)) return false
    if (isStrictlyVisible(el)) return true
    return associatedLabelsOf(el).some(isStrictlyVisible) || Boolean(explicitUploadProxyOf(el))
  }
  const hasOwnQuestionHeading = (el, previousAnswerOrder, previousAnswerSurface) => {
    const controlOrder = orderOf.get(el) || 0
    return someEntryBetween(questionBoundaryEntries, previousAnswerOrder, controlOrder,
      entry => !(optionAnswerSurfaceSet.has(previousAnswerSurface)
        && isCandidateOwnedText(entry, previousAnswerSurface, optionAnswerSurfaces)))
  }
  const isExposedFileControl = (el, previousAnswerOrder, previousAnswerSurface) => {
    if (!el || isDangerous(el) || el.disabled === true || el.closest?.('nav,header,footer')) return false
    if (!questionContainerOf(el)
      && !hasOwnQuestionHeading(el, previousAnswerOrder, previousAnswerSurface)) return false
    if (isSensitiveFileControl(el, previousAnswerOrder, previousAnswerSurface)) return false
    return isStrictlyExposedFileControl(el)
  }
  const unsupportedCandidates = []
  const unsupportedPreviousAnswerOrder = new Map()
  let previousFileSurface
  let previousFileOrder = 0
  for (const el of inDocOrder([...document.querySelectorAll('input[type="file"]')])) {
    const controlOrder = orderOf.get(el) || 0
    const previousSupported = lastEntryBefore(supportedAnswerEntries, controlOrder)
    const previousSupportedOrder = previousSupported?.order || 0
    const previousAnswerOrder = Math.max(previousSupportedOrder, previousFileOrder)
    const previousAnswerSurface = previousFileOrder > previousSupportedOrder
      ? previousFileSurface
      : previousSupported?.node
    const exposed = isExposedFileControl(el, previousAnswerOrder, previousAnswerSurface)
    // 无论当前 file 是否因敏感或不可见被过滤，都作为下一 file 的局部上下文起点；
    // 否则前一危险题的语义会跨越它继续污染共享 fieldset 中的普通后题。
    previousFileSurface = el
    previousFileOrder = controlOrder
    if (!exposed) continue
    unsupportedCandidates.push(el)
    unsupportedPreviousAnswerOrder.set(el, previousAnswerOrder)
  }

  // 批改区（"参考答案""解析"面板）里的文字不属于任何题干。有的站点把每题的参考答案面板
  // 排在题与题之间，而 contextText 按文档顺序一路累积到当前控件为止，于是下一题的空位会
  // 把上一题的整段参考答案收进来。除了等于把答案直接喂给模型，更要紧的是它会反噬结构
  // 抽取：抽取 prompt 的判据是"contextText 里出现『参考答案』『解析』说明已越过题干进入
  // 批改区，不要收进 question"，于是一整批控件被判成批改区，连干净的真题空位和阅读题
  // 作答框一起弃答。所以在取文阶段就把面板内的文本节点摘掉，让那条判据只对真正紧邻空位
  // 的批改提示（如"估分为"）生效。必须放在首次调用 contextTextOf 之前。
  const GRADING_PANEL_TITLE = /^\\s*(参考答案|正确答案|标准答案|答案解析|解析)\\s*[：:]?\\s*$/
  const answerControls = [...textCandidates, ...groups.flat()]
  const gradingOwnedText = new Set()
  for (const entry of textNodes) {
    if (!GRADING_PANEL_TITLE.test(entry.text)) continue
    // 从标题元素往上扩到面板容器：父级不含任何作答控件就继续上扩，一旦含了就地停住——
    // 再上一层已经套进题目容器。宁可少排：多排会让空位丢失自己的题面文字，模型无从判断
    // 该填什么（这类漏填还是静默的）；少排最多留下一点批改区文字，判据仍能识别。
    let panel = entry.node.parentElement
    while (panel && panel !== document.body) {
      const parent = panel.parentElement
      if (!parent || parent === document.body) break
      if (answerControls.some(control => parent.contains(control))) break
      panel = parent
    }
    if (!panel) continue
    for (const owned of textNodes) if (panel.contains(owned.node)) gradingOwnedText.add(owned.node)
  }

  // 批改控件（每题末尾"估分为__分"的自评框）的确定性判据：紧贴控件之前的文字就是批改提示。
  // 作用域只有控件自己和它紧邻的前文，不依赖模型划的题目边界——正因如此，模型把一道大题
  // 拆成"每空一题"时判据依然成立，而"同题空位类别取多数派"那类启发在那种粒度下会整体失效
  // （题内只剩一个空，没有多数派可比）。
  // 判据还要求控件是 input：真正的作答空位是 contenteditable 或 textarea，限定 input 之后，
  // 题干里偶然出现"得分为___分"也不会把真空误标——误标一个真空是静默漏填，代价远高于漏标。
  const GRADING_HINT = /(估分|自评分|自评|得分|扣分|评分|教师评语|阅卷)\\s*[为:：]?\\s*$/
  const precedingTextOf = el => {
    const parent = el.parentElement
    if (!parent) return ''
    const parts = []
    for (const child of parent.childNodes) {
      if (child === el || (child.contains && child.contains(el))) break
      parts.push(child.textContent || '')
    }
    return norm(parts.join(' '))
  }
  const gradingFlags = textCandidates.map(el => (
    String(el.tagName || '').toLowerCase() === 'input'
      && !isContentEditableControl(el)
      && GRADING_HINT.test(precedingTextOf(el))
  ))
  // 批改提示本身（"估分为""分"）同样不属于题干。下一个控件的取文窗口会跨过批改控件，
  // 这些字就会落进它的 contextText，让抽取判据误以为它也在批改区。连提示一起摘掉。
  for (const [index, el] of textCandidates.entries()) {
    if (!gradingFlags[index]) continue
    const holder = el.parentElement
    if (!holder) continue
    // 容器里还有别的作答控件就不动：说明这不是批改框专属的小容器，摘文会伤到真题题面。
    if (textCandidates.some((other, otherIndex) => (
      otherIndex !== index && !gradingFlags[otherIndex] && holder.contains(other)
    ))) continue
    for (const owned of textNodes) if (holder.contains(owned.node)) gradingOwnedText.add(owned.node)
  }

  // 选项正文全是空串的组不是题：模型看不到正文就无从作答，而句柄还留着、仍会被点。
  // 驾考宝典侧栏的省份字母索引（A~O 各自只有一个字母、正文在别处的悬浮层里）正是这个形态，
  // 它躲过了作用域收缩（页面上真题一组都没抽到，锚只能上溯到 body），只能靠这条兜住。
  // 只对自绘组生效：原生控件的正文取自 label，空正文另有含义（图片选项），不能一并否决。
  const emptyTextGroups = new Set(groups.filter((group, groupIndex) => (
    groupKindByGroup.get(group) === 'synthetic'
      && optionTexts[groupIndex].filter(text => text).length * 2 <= group.length
  )))

  let controlCount = 0
  // 保留下来的组仍带着收缩前的下标：optionTexts / groups 都按那个下标建的，不能改用输出下标。
  const keptGroups = groups
    .map((group, groupIndex) => ({ group, groupIndex }))
    .filter(entry => !emptyTextGroups.has(entry.group))
  // groupKind 按最终输出的组算，不按收缩前算：它是排障时判断"这页走的哪条识别路径"的唯一
  // 线索，若某条路径的组全被剔掉却还挂在 groupKind 上，日志会指向一条实际没产出的路径。
  const kinds = [
    ...(keptGroups.some(entry => groupKindByGroup.get(entry.group) === 'native') ? [nativeResult.kind] : []),
    ...(keptGroups.some(entry => groupKindByGroup.get(entry.group) === 'synthetic'
      && !judgeGroupSet.has(entry.group)) ? ['bare_label'] : []),
    // 判断题走的是极性词判据而不是字母序号，单独上报：混进 bare_label 会让排障时
    // 看到一条实际没跑的判据。取文与空正文否决仍走 synthetic 那条路，此处只影响上报。
    ...(keptGroups.some(entry => judgeGroupSet.has(entry.group)) ? ['judge_label'] : []),
    ...(keptGroups.some(entry => groupKindByGroup.get(entry.group) === 'text_flow') ? ['text_flow'] : []),
  ]
  const groupKind = kinds.length > 1 ? 'mixed' : (kinds[0] || '')
  const outGroups = keptGroups.map(({ group, groupIndex }, outIndex) => {
    const previousGroup = groups[groupIndex - 1]
    const previousOrder = previousGroup ? (orderOf.get(previousGroup[previousGroup.length - 1]) || 0) : 0
    // 句柄编号按输出后的位置连续给，不留空号：下游按 "组:序号" 生成 selector，跳号只会
    // 让日志难读，而 optionTexts 仍按收缩前的下标取，两者不可混用。
    const stampKey = outIndex + 1
    // 组内相对比较需要整组一起算，不能逐个判。
    const groupBaselineSelected = baselineSelectedFor(group)
    // label 优先沿用选项正文里页面自己的序号（"D.订单提交后立即转账" -> D），不按枚举顺序
    // 重排。重排是错位的根源：只要有一个选项没进这一组（判据挡掉、页面没渲染、或分组算法
    // 漏收），后面的选项就集体改名，而正文里的原始序号还在，模型据正文作答的字母会绑到错的
    // 选项上——写入和回读都"成功"，卷子却答错了，这是比直接失败危险得多的静默错误。
    // 沿用原始序号后，同样的漏选表现为"模型答的字母在选项里不存在"，能被校验明确捕获。
    // 整组都解析出序号、且互不重复才采用：部分解析会让同一组混用两套编号，比重排更糟。
    // 判据只依赖"选项正文以字母加分隔符开头"这一排版惯例，与具体站点无关。
    const groupTexts = optionTexts[groupIndex]
    const nativeLabels = group.map((el, index) => {
      const matched = /^\\s*([A-Za-z])\\s*[.、．,，)）:：]/.exec(String(groupTexts[index] ?? ''))
      return matched ? matched[1].toUpperCase() : ''
    })
    const useNativeLabels = nativeLabels.every(label => label)
      && new Set(nativeLabels).size === nativeLabels.length
    const options = group.map((el, index) => {
      const handle = stampKey + ':' + (index + 1)
      el.setAttribute(STAMP, handle)
      controlCount += 1
      return {
        handle,
        // 页面自带序号优先；没有序号可循时退回顺序字母，此时它仅作参考标签，
        // 真正的选项含义由模型据 text 判断。
        label: useNativeLabels ? nativeLabels[index] : String.fromCharCode(65 + index),
        text: groupTexts[index],
        baseline: stateSignature(el),
        baselineSelected: groupBaselineSelected[index],
      }
    })
    // 题型的确定性事实源：原生 radio/checkbox 以及等价的 ARIA role 就是页面自己声明的
    // 单选/多选，比让模型从 contextText 猜可靠得多。腾讯问卷把题号、题干、题型标记全放进
    // aria-hidden 子树（题面另由 <h2 aria-label> 供读屏软件），contextText 只剩"5分"和
    // 上一题的最后一个选项，模型据此把整卷十道多选全猜成单选，每题只点一个选项。
    // 整组同类才作为事实上抛：混排组说明分组本身就不可信，宁可不给也不能给错。
    const groupControlKinds = group.map(el => {
      const tag = String(el?.tagName || '').toLowerCase()
      const type = tag === 'input' ? String(el.getAttribute('type') || '').toLowerCase() : ''
      if (type === 'radio' || type === 'checkbox') return type
      const role = String(el?.getAttribute?.('role') || '').toLowerCase()
      if (role === 'radio' || role === 'menuitemradio') return 'radio'
      if (role === 'checkbox') return 'checkbox'
      return ''
    })
    const controlKind = groupControlKinds.length > 0
      && groupControlKinds.every(kind => kind && kind === groupControlKinds[0])
      ? groupControlKinds[0]
      : ''
    return {
      groupIndex: stampKey,
      // 该组在页面文档流中的位置，供抽取后按页面真实顺序编题号（跨批次不打乱）。
      docOrder: orderOf.get(group[0]) || 0,
      contextText: contextTextOf(group, previousOrder),
      // 'radio' / 'checkbox' / ''（自绘或混排，无确定性事实）。
      controlKind,
      // 选项记号元素的结构骨架，题型经验的比对键。空串表示这组选项没有零文本记号元素，
      // 此时不参与经验累积。
      markSkeleton: markSkeletonOf(group),
      options,
    }
  })

  const textControls = textCandidates.map((el, index) => {
    // 句柄与选项句柄同一命名空间但前缀区分，避免与 "组:序号" 撞车。
    const handle = 't:' + (index + 1)
    el.setAttribute(STAMP, handle)
    controlCount += 1
    // 取文窗口的起点要跳过批改控件：主观题的作答框往往排在"估分为__分"和参考答案面板之后，
    // 若拿估分框当边界，窗口里只剩一个"分"字，作答框就丢了自己的题面——模型既判不出这是
    // 道题、也无从作答，阅读题和作文正是这样整批弃答的。跳过后窗口回退到上一道题的空位，
    // 正好覆盖整段题面。
    let previousIndex = index - 1
    while (previousIndex >= 0 && gradingFlags[previousIndex]) previousIndex -= 1
    const previous = previousIndex >= 0 ? textCandidates[previousIndex] : undefined
    const previousOrder = previous ? (orderOf.get(previous) || 0) : 0
    // Monaco 类编辑器的无障碍代理输入框：编辑器真身在 .monaco-editor 容器里，这个
    // textarea 只是键盘/读屏代理，对其赋 value + 派发 input 事件不会更新编辑器内容。
    // 这是页面自声明的“代码编辑器”事实，与 controlKind 同级可信：schema 据此把题目判成
    // code，写入与校验走编辑器专用通道，而不是把它当普通 textarea 打字（那会把代码
    // 逐字符打进自动缩进的编辑器里，缩进与换行全部变形）。
    const monacoEditor = Boolean(
      typeof el.closest === 'function'
      && el.closest('.monaco-editor')
      && el.classList?.contains('inputarea')
    )
    // CodeMirror 6 的作答区是 .cm-content（一个 contenteditable 的 div）：真身内容在编辑器
    // 自己的 state 里，赋 textContent 或用 execCommand 都进不去它的 doc（实测两者都只改 DOM、
    // doc 纹丝不动），而合成 beforeinput 也被它忽略（只处理 isTrusted 的事件）。
    //
    // 必须排除 contenteditable="false" 的同类节点：题面里的示例代码块同样是 .cm-content，
    // 一道题的页面上能有 3 个只读示例 + 1 个作答框（中国大学MOOC 实测），不排除就会把答案
    // 写进题目的示例块里。
    const codeMirrorEditor = Boolean(
      typeof el.closest === 'function'
      && el.closest('.cm-editor')
      && el.classList?.contains('cm-content')
      && el.getAttribute?.('contenteditable') === 'true'
    )
    const codeEditor = monacoEditor || codeMirrorEditor
    return {
      handle,
      // 文档流位置：填空/简答题可能穿插在客观题之间，抽取后要按它排回真实题号顺序。
      docOrder: orderOf.get(el) || 0,
      contextText: contextTextOf([el], previousOrder),
      // 编程题的完整题面，只为编辑器控件采。它不进结构抽取 prompt（那里用 600 字的
      // contextText 就够判题型），只随题目带到答案阶段当作写代码的材料。
      //
      // 上界必须用「前一个答题面」而不是「前一个文本控件」：一张卷里编程题排在客观题后面，
      // 第一道编程题前面根本没有文本控件，previousOrder 会退到 0，窗口从文档开头一路扫过来（会话
      // c7352cd7：q16 的 context 以“logo 首页 题库”开头，并把前 15 道客观题的题面全部包进来）。
      // 客观题的选项也是答题面，拿它做上界正好把窗口收到本题题面；这是页面自己的控件事实，
      // 不依赖任何站点 class 枚举。
      ...(codeEditor
        ? { codeContextText: contextTextOf([el], codeContextLowerBound(el), MAX_CODE_CONTEXT_CHARS) }
        : {}),
      // 控件类别：'contenteditable' / 'textarea' / 'input'。同一道填空题的空位由同一模板
      // 渲染、类别一致；每题末尾混进来的自评估分框、教师评分框类别往往与众不同。类别是
      // 控件自身的标准属性，对没见过的站点同样成立，不像 class 名那样需要枚举站点特征。
      // 判据必须与上面的候选筛选同口径：那里认属性也认 isContentEditable，这里若只认后者，
      // 同一个 span 会被收进候选却被归成 input，反而污染"同题空位类别一致"的判断。
      controlKind: isContentEditableControl(el)
        ? 'contenteditable'
        : (String(el.tagName || '').toLowerCase() === 'textarea' ? 'textarea' : 'input'),
      monacoEditor,
      // 页面自声明的“这是个代码编辑器”事实，是 monacoEditor 的超集：Monaco 额外走
      // 它自己的 model API（monacoInput），CodeMirror 则走编辑器通道。两者共用这一个
      // 标记来把题目判成 code，不并列维护两份清单。
      codeEditor,
      // CodeMirror 单独标记：它的写入通道与 Monaco 不同。Monaco 能从 DOM 拿到 model 句柄、
      // 页内脚本一步写完；CM6 的 view 句柄在部分站点上拿不到（pintia 实测），只能靠真实
      // 坐标输入，那必须由 adapter 层用 browser 工具完成，页内脚本做不到。
      codeMirrorEditor,
      // 写入容量上限（maxlength），0 表示无限制。答案比容量长说明这个控件不可能是该答案的
      // 归宿（自评估分框常见 maxlength=2），写入前据此拒绝，避免把答案截断着写进不相干的框。
      maxLength: Number.isSafeInteger(el.maxLength) && el.maxLength > 0 ? el.maxLength : 0,
      // 只上报"是否已有内容"，绝不上报内容本身。文本框里可能是姓名、手机号、身份证等
      // 个人信息，把实时值送进模型 prompt 会让敏感数据越过页面到模型的信任边界。
      // 结构识别只需要"这个框填过没有"来判断它是否已被用户作答，布尔值足矣。
      hasExistingValue: norm('value' in el ? el.value : el.textContent).length > 0,
      // 批改区的自评/评分框，由紧邻前文确定性判出（见 gradingFlags）。抽取器据此跳过，
      // 不必再从 contextText 猜——模型改变分题粒度时，靠"同题空位类别"的启发会整体失效。
      // 仍然上报而不是就地丢弃：留证里能看清判了哪些，误判也还留着人工核查的线索。
      isGrading: gradingFlags[index],
      // placeholder 是控件自身的标准属性，常直接写着"请填写答案"，是判断作答框的权威信号。
      // 主观题作答框的题面可能离得很远，这条属性让它即使 contextText 稀薄也能被认出来。
      // 与 hasExistingValue 的顾虑不同：placeholder 是页面静态提示，不含用户输入。
      placeholder: norm(el.getAttribute && el.getAttribute('placeholder')),
    }
  })

  const unsupportedControls = unsupportedCandidates.map((el, index) => {
    const handle = 'u:' + (index + 1)
    el.setAttribute(STAMP, handle)
    const controlOrder = orderOf.get(el) || 0
    const previousOrder = unsupportedPreviousAnswerOrder.get(el) || 0
    return {
      handle,
      controlType: 'file',
      docOrder: controlOrder,
      contextText: contextTextOf([el], previousOrder),
      reasonCode: 'UNSUPPORTED_CONTROL',
    }
  })

  return {
    ok: outGroups.length > 0 || textControls.length > 0 || unsupportedControls.length > 0,
    groupKind,
    groupCount: outGroups.length,
    textControlCount: textControls.length,
    unsupportedControlCount: unsupportedControls.length,
    controlCount,
    // 枚举到但最终没进任何题组的原生选项控件数。groupCount 只反映"成功分组的题"，
    // 分组一旦漏掉控件，覆盖率闸门用 groupCount 做分母就发现不了漏题，这里单独上报。
    // 只统计原生控件：nativeElements 是已成组的原生元素，未成组的即遗漏数。
    nativeCandidateCount: natives.length,
    ungroupedNativeCount: Math.max(0, natives.length - nativeElements.length),
    // 因所在题卡/分页被隐藏而排除的原生选项控件数。分页卷靠它区分"本页真的只有这么点题"
    // 与"判据误删了真题"，也是上层判定"当前页面之外还有题"的证据来源。
    droppedByHiddenPage: offPageNatives.length,
    // 作用域收缩与空正文剔除各自砍掉了多少组。没有这两个数，日志里只能看到"抽到 N 组"，
    // 分不清 N 小是页面本来就少题、还是判据把真题误删了——上一轮排障正是卡在这里。
    scopedByAnchor: scopeContainers.length > 0,
    droppedByScope: Math.max(0, allGroups.length - groups.length),
    droppedByEmptyText: emptyTextGroups.size,
    title: norm(document.title),
    groups: outGroups,
    textControls,
    unsupportedControls,
    ...(outGroups.length || textControls.length || unsupportedControls.length ? {} : { reason: 'no_option_groups' }),
  }
})(arg)`;