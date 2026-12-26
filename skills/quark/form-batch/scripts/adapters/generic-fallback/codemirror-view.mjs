export const GENERIC_CODEMIRROR_VIEW_JS=`
  const codeMirrorViewShaped = view => Boolean(view
    && typeof view.dispatch === 'function'
    && view.state
    && view.state.doc
    && typeof view.state.doc.toString === 'function'
    && typeof view.state.doc.length === 'number')
  // 认得出这是 CodeMirror 6 的作答区：.cm-content 是它的语义类名，不像 CSS-in-JS 哈希那样
  // 随构建变。这个判据与“能不能拿到 view”必须分开：前者认得、后者拿不到时得如实失败，
  // 而不是静默退回 textContent 把假象当成功。
  const isCodeMirrorContent = el => Boolean(el
    && typeof el.classList?.contains === 'function'
    && el.classList.contains('cm-content'))
  const resolveCodeMirrorView = el => {
    if (!el || typeof el.getAttribute !== 'function') return undefined
    if (el.getAttribute('contenteditable') !== 'true') return undefined
    // contentDOM 与它的祖先 .cm-editor 都挂着 ContentView，其中的 view 字段就是 EditorView。
    // 两条路都试：属性挂载位置在不同打包方式下可能不同，只认一处会在另一个站点上静默失效
    //（会话 7ab81a03：拼题A 的作答框走到了 textContent 兜底，就是只试了 contentDOM 一条路）。
    const holders = [el.cmView]
    if (typeof el.closest === 'function') {
      const root = el.closest('.cm-editor')
      if (root && root.cmView) holders.push(root.cmView)
    }
    for (const holder of holders) {
      if (!holder) continue
      if (codeMirrorViewShaped(holder.view)) return holder.view
      if (codeMirrorViewShaped(holder)) return holder
    }
    return undefined
  }
`;export const GENERIC_CODE_MIRROR_POINT_EXPRESSION=`((arg) => {
  let el
  try { el = document.querySelector(arg?.selector || '') } catch { el = undefined }
  if (!el) return { ok: false, reason: 'target_not_found' }
  // 编辑器可能在视口外：不先滚进来算出的坐标会落在可见区之外，点不中。
  try { el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' }) }
  catch { try { el.scrollIntoView(true) } catch {} }
  const rect = el.getBoundingClientRect()
  const width = window.innerWidth || 0
  const height = window.innerHeight || 0
  if (!width || !height || rect.width <= 0 || rect.height <= 0) return { ok: false, reason: 'no_rect' }
  const x = (rect.left + rect.width / 2) / width
  const y = (rect.top + rect.height / 2) / height
  if (!(x >= 0 && x <= 1 && y >= 0 && y <= 1)) return { ok: false, reason: 'out_of_viewport' }
  return { ok: true, scaledX: x, scaledY: y }
})(arg)`;export const GENERIC_CODE_MIRROR_READ_EXPRESSION=`((arg) => {
${GENERIC_CODEMIRROR_VIEW_JS}
  let el
  try { el = document.querySelector(arg?.selector || '') } catch { el = undefined }
  if (!el) return { ok: false, reason: 'target_not_found' }
  const view = resolveCodeMirrorView(el)
  let text
  if (view) {
    try { text = view.state.doc.toString() } catch { text = undefined }
  } else {
    text = typeof el.innerText === 'string' ? el.innerText : el.textContent
  }
  const value = String(text ?? '')
  return { ok: true, text: value, length: value.length, viaView: Boolean(view) }
})(arg)`;