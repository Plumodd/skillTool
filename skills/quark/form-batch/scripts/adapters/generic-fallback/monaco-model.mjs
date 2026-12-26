export const GENERIC_MONACO_MODEL_JS=`
  // 代码编辑器的回读口径（Monaco 与 CodeMirror 6 共用）：换行与缩进就是代码本体，
  // 不能沿用 norm() 的空白折叠——那会让“换行全丢的单行代码”与期望值判等。
  // 只统一换行符、去行尾空白与首尾 trim；与写入前的 normalizeCodeAnswerValues 同一口径。
  const codeEditorTextNorm = value => String(value ?? '')
    .replace(/\\r\\n?/g, '\\n')
    .replace(/[ \\t]+\\n/g, '\\n')
    .trim()
  const monacoModelShaped = model => Boolean(model
    && typeof model.getValue === 'function'
    && typeof model.setValue === 'function')
  const monacoEditorShaped = editor => Boolean(editor
    && typeof editor.getModel === 'function'
    && typeof editor.getDomNode === 'function')
  const monacoEditorOwns = (editor, el) => {
    try {
      const dom = editor.getDomNode()
      return Boolean(dom && el && (dom === el || dom.contains(el)))
    } catch { return false }
  }
  // 标准 Monaco 全局（0.32+ 提供 getEditors）。注意不能只看 globalThis.monaco 存在就当真：
  // 牛客页面上 window.monaco 是个同名的无关 DOM 引用，没有 editor 命名空间。
  const monacoEditorsFromGlobal = () => {
    try {
      const api = globalThis.monaco && globalThis.monaco.editor
      const list = api && typeof api.getEditors === 'function' ? api.getEditors() : []
      return Array.isArray(list) ? list : []
    } catch { return [] }
  }
  // 站点把编辑器实例挂在组件实例上（Vue 的 __vue__）。这里只做结构判据——对象上有
  // getModel/getDomNode 形状的 editor 就算候选，不认任何站点专有命名的语义，
  // 随后一律靠 DOM 归属复核，所以猜错也不会写错题。
  const monacoEditorsFromHost = el => {
    const found = []
    const push = value => { if (monacoEditorShaped(value)) found.push(value) }
    for (let node = el, depth = 0; node && node.nodeType === 1 && depth < 12; node = node.parentElement, depth += 1) {
      const vm = node.__vue__
      if (!vm) continue
      push(vm.editor)
      for (const key of ['getEditorApi', 'getEditor', 'getMonacoEditor']) {
        if (typeof vm[key] !== 'function') continue
        try {
          const api = vm[key]()
          push(api)
          push(api && api.editor)
        } catch {}
      }
    }
    return found
  }
  const resolveMonacoModel = el => {
    for (const editor of [...monacoEditorsFromHost(el), ...monacoEditorsFromGlobal()]) {
      if (!monacoEditorOwns(editor, el)) continue
      let model
      try { model = editor.getModel() } catch { model = undefined }
      if (monacoModelShaped(model)) return { editor, model }
    }
    return undefined
  }
`;