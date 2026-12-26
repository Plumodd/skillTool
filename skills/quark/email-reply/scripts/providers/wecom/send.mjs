import { readBrowserResult } from '../browser-result.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'
// 企业微信邮箱的实际操作 DOM 在 mainFrame 中；始终先找“回复全部”。
import { renderEmailBody } from '../../email-rich-text.mjs'
import { SEND_FEEDBACK_PROBE } from '../send-feedback.mjs'
import { SEND_CONFIRM_POLL } from '../send-confirmation.mjs'
import { VISIBLE_DOM_HELPERS } from '../visible-dom.mjs'
import { normalizeBodyVerificationFailureCode } from '../body-verification.mjs'

const RICH_TEXT_WRITER = String.raw`
  const prependRichText = (element, html) => {
    const doc = element.ownerDocument
    const template = doc.createElement('template')
    template.innerHTML = html
    const fragment = template.content
    fragment.append(doc.createElement('br'), doc.createElement('br'))
    element.prepend(fragment)
  }
`

export async function sendWecomReply(ctx, reply, _sourceMessageId = '') {
  const rendered = renderEmailBody(reply)
  await action(ctx, `
${VISIBLE_DOM_HELPERS}
    const doc = document.querySelector('#mainFrame')?.contentDocument || document
    const buttons = pickVisibleAll(doc, 'button, a, [role="button"], input[type="button"]')
    const label = element => [element.value, element.title, element.innerText, element.textContent].filter(Boolean).join('').replace(/\s+/g, '')
    // 企业微信邮箱读信页的回复控件是 <a ck="optMail" opt="reply(_all)">，
    // 不是语义 button；优先使用其稳定的业务属性，避免依赖可见文本。
    // 全部改用 pickVisible：企业微信同为多标签阅读结构，旧邮件的 tb_reply_all1 依旧在 DOM 里，
    // querySelector 取文档顺序第一个，会稳定命中最早打开的那封（163 已实测批量回错）。
    const button = pickVisible(doc, 'a#tb_reply_all1[ck="optMail"][opt="reply_all"]')
      || pickVisible(doc, 'a[ck="optMail"][opt="reply_all"]')
      || pickVisible(doc, 'a[ck="optMail"][opt="reply"]')
      || buttons.find(element => label(element) === '回复全部')
      || buttons.find(element => label(element) === '回复')
    // button 来自 mainFrame 的 document，不能使用顶层窗口的 HTMLElement
    // 做 instanceof 判断：跨 iframe 时会错误返回 false。
    if (!button || button.nodeType !== 1) return JSON.stringify({ ok: false, reason: 'reply_button_not_found' })
    button.click()
    return JSON.stringify({ ok: true })
  `, 'wecom_reply_click_failed')
  await waitForWecomComposer(ctx)
  await action(ctx, `
    const mainDoc = document.querySelector('#mainFrame')?.contentDocument || document
    // 企业邮箱的实际富文本编辑器位于 mainFrame 下的 QMEditorIfrmEditArea。
    if (!mainDoc.querySelector('#frm')) return JSON.stringify({ ok: false, reason: 'composer_form_not_found' })
    const editorIframe = mainDoc.querySelector('#QMEditorIfrmEditArea[loaded="true"][cbi_inited="true"]')
    const editorDoc = editorIframe?.contentDocument
    const iframeBody = editorDoc?.body
    const fallbackEditor = [...mainDoc.querySelectorAll('textarea, [contenteditable="true"]')]
      .find(element => element?.nodeType === 1 && element.offsetParent !== null)
    const target = iframeBody?.isContentEditable ? iframeBody : fallbackEditor
    if (!target) return JSON.stringify({ ok: false, reason: 'composer_not_found' })
    ${RICH_TEXT_WRITER}
    const text = ${JSON.stringify(rendered.text)}
    const html = ${JSON.stringify(rendered.html)}
    const normalize = value => (value || '').replace(/\\s+/g, '')
    // 复检基准取渲染后的纯文本：编辑器里已是富文本，含 Markdown 标记的原始回复比不上。
    const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
    try {
      if (iframeBody && editorDoc?.defaultView) {
        // 回复正文必须插在引用邮件之前；明确设置选区，不能依赖页面默认焦点位置。
        target.focus()
        const selection = editorDoc.getSelection()
        const range = editorDoc.createRange()
        range.selectNodeContents(target)
        range.collapse(true)
        selection?.removeAllRanges()
        selection?.addRange(range)
        // execCommand 会走企业邮箱编辑器自己的输入链路；部分 iframe / 隔离世界
        // 不支持该调用时，退回到直接写入，不能因此中断发送流程。
        const insertHtml = html + '<br><br>'
        editorDoc.defaultView.focus()
        if (!editorDoc.execCommand?.('insertHTML', false, insertHtml)) prependRichText(target, html)
      } else if (target.tagName === 'TEXTAREA') target.value = text
      else prependRichText(target, html)
    } catch {
      if (target.tagName === 'TEXTAREA') target.value = text
      else prependRichText(target, html)
    }
    const view = target.ownerDocument.defaultView
    try {
      const Input = view?.InputEvent || view?.Event
      if (Input) target.dispatchEvent(new Input('input', { bubbles: true, inputType: 'insertText', data: text }))
    } catch {
      target.dispatchEvent(new Event('input', { bubbles: true }))
    }
    // 写入自检：DOM 变更成功不代表编辑器内容就绪（跨 iframe 写入尤其如此），读回复核。
    const written = normalize(target.tagName === 'TEXTAREA' ? target.value : target.innerText)
    // 首次即时读回失败不退出：发送前会在同一回复框重写一次并作最终裁决。
    return JSON.stringify({ ok: true, needsRetry: Boolean(expectedReply && !written.includes(expectedReply)) })
  `, 'wecom_reply_type_failed')
  const sendAction = await action(ctx, `
${SEND_CONFIRM_POLL}
    const mainDoc = document.querySelector('#mainFrame')?.contentDocument || document
    // 发送工具栏直接位于 mainFrame 文档中；企业微信有上下两个镜像控件，优先底部的真实发送控件。
    const primary = mainDoc.querySelector('#toolbar_bottom input[name="sendbtn"][value="发送"]')
    const buttons = [...mainDoc.querySelectorAll('button, a, [role="button"], input[type="button"], input[type="submit"]')]
    const label = element => [element.value, element.title, element.innerText, element.textContent].filter(Boolean).join('').replace(/\s+/g, '')
    const button = primary?.nodeType === 1 && !primary.disabled && primary.getAttribute('aria-disabled') !== 'true'
      ? primary
      : buttons.find(element => element?.nodeType === 1 && /^(发送|send)$/i.test(label(element)) && !element.disabled && element.getAttribute('aria-disabled') !== 'true')
    if (!button || button.nodeType !== 1) return JSON.stringify({ ok: false, reason: 'send_button_not_found' })
    // 发送前防线：正文必须仍在编辑器中（与写入自检同一标准），防止发出空正文邮件。
    const normalize = value => (value || '').replace(/\\s+/g, '')
    // 与写入自检同一基准：比对渲染后的纯文本，不能拿含 Markdown 标记的原始回复。
    const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
    const editFrame = mainDoc.querySelector('#QMEditorIfrmEditArea[loaded="true"][cbi_inited="true"]')
    const editBody = editFrame?.contentDocument?.body
    const fallbackEditor = [...mainDoc.querySelectorAll('textarea, [contenteditable="true"]')]
      .find(element => element?.nodeType === 1 && element.offsetParent !== null)
    let currentBody = normalize(editBody?.isContentEditable ? editBody.innerText
      : fallbackEditor ? (fallbackEditor.tagName === 'TEXTAREA' ? fallbackEditor.value : fallbackEditor.innerText) : '')
    // mainFrame/QMEditor 有时会在写入后重建正文。先读回；若回复已丢失，只在
    // 当前回复框重写一次。二次读回仍失败时绝不点击发送。
    if (expectedReply && !currentBody.includes(expectedReply)) {
      const retryText = ${JSON.stringify(rendered.text)}
      const retryHtml = ${JSON.stringify(rendered.html)}
      const retryTarget = editBody?.isContentEditable ? editBody : fallbackEditor
      if (retryTarget) {
        if (retryTarget.tagName === 'TEXTAREA') retryTarget.value = retryText
        else {
          ${RICH_TEXT_WRITER}
          prependRichText(retryTarget, retryHtml)
        }
        retryTarget.dispatchEvent(new Event('input', { bubbles: true, composed: true }))
      }
      currentBody = normalize(editBody?.isContentEditable ? editBody.innerText
        : fallbackEditor ? (fallbackEditor.tagName === 'TEXTAREA' ? fallbackEditor.value : fallbackEditor.innerText) : '')
      if (!currentBody.includes(expectedReply)) return JSON.stringify({ ok: false, reason: 'body_write_not_verified_after_retry' })
    }
    ${SEND_FEEDBACK_PROBE}
    // 点击前先记录反馈计数：邮件正文里的失败词必须被排除在本次发送反馈之外。
    const feedbackBefore = sendFeedbackCounts([mainDoc, document], [editFrame])
    button.click()
    // 判据必须轮询而非单次快照：点击到回复框关闭要等一次网络往返，200ms 内编辑器
    // 通常还在，单次快照会把正常发送稳定误判成未确认（163 实测连续 6 次）。
    const decide = final => {
      const feedback = sendFeedbackDelta(feedbackBefore, sendFeedbackCounts([mainDoc, document], [editFrame]))
      // 出现失败反馈时不能按“编辑器已关闭”判成功——发送被拒绝也会关闭编辑器。失败立即定论。
      if (feedback.failure) return { status: 'unknown', reason: 'send_failure_feedback' }
      if (feedback.success) return { status: 'sent' }
      const hasVisibleComposer = [...mainDoc.querySelectorAll('#frm, #QMEditorIfrmEditArea, textarea, [contenteditable="true"]')]
        .some(element => element?.nodeType === 1 && element.offsetParent !== null)
      if (!hasVisibleComposer) return { status: 'sent' }
      if (!final) return null
      return { status: 'unknown', reason: 'send_not_confirmed' }
    }
    return pollSendConfirmation(decide)
  `, 'wecom_send_failed')
  // 只有页面明确确认发出才算 sent；探针异常与轮询超时都会带回 unknown。
  return { status: sendAction?.status === 'sent' ? 'sent' : 'unknown' }
}

async function waitForWecomComposer(ctx) {
  const result = await ctx.invoke('browser.execute', {
    action: 'browser_evaluate',
    params: {
      expression: `(() => new Promise(resolve => {
        const startedAt = Date.now()
        const ready = () => {
          const mainDoc = document.querySelector('#mainFrame')?.contentDocument || document
          if (!mainDoc.querySelector('#frm')) return false
          const editorIframe = mainDoc.querySelector('#QMEditorIfrmEditArea[loaded="true"][cbi_inited="true"]')
          return Boolean(editorIframe?.contentDocument?.body?.isContentEditable)
            || [...mainDoc.querySelectorAll('textarea, [contenteditable="true"]')]
              .some(element => element?.nodeType === 1 && element.offsetParent !== null)
        }
        const poll = () => {
          if (ready()) return resolve(JSON.stringify({ ok: true }))
          if (Date.now() - startedAt >= 5_000) return resolve(JSON.stringify({ ok: false, reason: 'composer_not_ready' }))
          setTimeout(poll, 100)
        }
        poll()
      }))()`,
      await_promise: true,
      use_main_world: false,
    },
  }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const action = parseAction(result)
  if (action?.ok !== true) throw codedError('wecom_composer_not_ready', action?.reason || '企业微信邮箱回复编辑器未就绪')
}

async function action(ctx, body, code) {
  const expression = `(() => {
    try {${body}}
    catch (error) {
      return JSON.stringify({
        ok: false,
        reason: 'evaluate_exception:' + (error instanceof Error ? error.message : String(error)),
      })
    }
  })()`
  const result = await ctx.invoke('browser.execute', { action: 'browser_evaluate', params: { expression, await_promise: true, use_main_world: false } }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const parsed = parseAction(result)
  if (parsed?.ok !== true) throw codedError(
    normalizeBodyVerificationFailureCode(code, parsed?.reason),
    parsed?.reason || '企业微信邮箱页面操作未完成',
  )
  return parsed
}

function parseAction(result) {
  return findBrowserEvaluateJsonObject(result, value => typeof value.ok === 'boolean')
}

function codedError(code, message) { const error = new Error(message); error.code = code; return error }
