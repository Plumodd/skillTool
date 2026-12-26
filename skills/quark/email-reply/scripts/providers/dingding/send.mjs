import { readBrowserResult } from '../browser-result.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'
// 阿里企业邮箱仅在上层确认发送后才执行：打开回复编辑器、写入正文、发送并确认。
// sourceMessageId 暂无平台提供的稳定 DOM 定位方式，回复动作绑定当前已打开的详情邮件。
import { renderEmailBody } from '../../email-rich-text.mjs'
import { SEND_FEEDBACK_PROBE } from '../send-feedback.mjs'
import { SEND_CONFIRM_POLL } from '../send-confirmation.mjs'
import { normalizeBodyVerificationFailureCode } from '../body-verification.mjs'

export async function sendDingdingReply(ctx, reply, _sourceMessageId = '') {
  await openDingdingReplyComposer(ctx)
  await waitForDingdingComposer(ctx)
  await fillDingdingReplyBody(ctx, reply)
  return sendAndCloseDingdingReply(ctx, reply)
}

// 主题与正文写入保持独立，供后续完成回复按钮、发送按钮与成功确认链路时组合使用。
// 正常回复不改写原邮件主题；后续新邮件等场景可单独调用 setDingdingReplyTopic。
export async function setDingdingReplyTopic(ctx, topicText) {
  const topic = requireText(topicText, '阿里企业邮箱回复主题不能为空')
  const result = await evaluate(ctx, String.raw`(() => {
    const dialogs = document.querySelectorAll('.next-dialog, [class*="dialog"], [class*="modal"]')
    const activeDialog = dialogs[dialogs.length - 1] || document.body
    const subjectInput = activeDialog.querySelector('input[value*="回复"], input[placeholder*="主题"]')
      || [...activeDialog.querySelectorAll('input')].find(input => input?.value?.includes('回复'))
    if (!subjectInput) return JSON.stringify({ ok: false, reason: 'subject_input_not_found' })
    try {
      const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set
      if (!nativeSetter) return JSON.stringify({ ok: false, reason: 'subject_native_setter_not_found' })
      nativeSetter.call(subjectInput, ${JSON.stringify(topic)})
      subjectInput.dispatchEvent(new Event('input', { bubbles: true, composed: true }))
      subjectInput.dispatchEvent(new Event('change', { bubbles: true }))
      return JSON.stringify({ ok: true })
    } catch (error) {
      return JSON.stringify({ ok: false, reason: 'subject_write_failed:' + String(error) })
    }
  })()`)
  ensureOk(result, 'dingding_topic_write_failed', '阿里企业邮箱回复主题写入失败')
}

// 温和地将正文追加到当前光标位置，保留编辑器已有的引用邮件和 DOM 骨架。
export async function fillDingdingReplyBody(ctx, bodyText) {
  const body = requireText(bodyText, '阿里企业邮箱回复正文不能为空')
  const rendered = renderEmailBody(body)
  const result = await evaluate(ctx, String.raw`(() => {
    const iframes = [...document.querySelectorAll('iframe')]
    let editorNode = null
    let editorWindow = null
    for (let index = iframes.length - 1; index >= 0; index--) {
      try {
        const frameWindow = iframes[index].contentWindow
        const frameDocument = iframes[index].contentDocument || frameWindow?.document
        const editable = frameDocument?.querySelector('[contenteditable="true"]')
        if (editable) { editorNode = editable; editorWindow = frameWindow; break }
        if (frameDocument?.body?.isContentEditable) { editorNode = frameDocument.body; editorWindow = frameWindow; break }
      } catch {
        // 跨域 iframe 不可访问时继续寻找同源编辑器。
      }
    }
    if (!editorNode || !editorWindow) return JSON.stringify({ ok: false, reason: 'rich_text_editor_not_found' })
    try {
      const normalize = value => (value || '').replace(/\s+/g, '')
      // 复检基准取渲染后的纯文本：编辑器里已是富文本，含 Markdown 标记的原始回复比不上。
      const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
      editorWindow.focus()
      editorNode.focus()
      const html = ${JSON.stringify(rendered.html)}
      const editorDocument = editorNode.ownerDocument
      if (editorDocument.queryCommandSupported?.('insertHTML')) editorDocument.execCommand('insertHTML', false, html)
      else editorNode.insertAdjacentHTML('beforeend', html)
      editorNode.dispatchEvent(new Event('input', { bubbles: true, composed: true }))
      editorNode.dispatchEvent(new Event('keyup', { bubbles: true, composed: true }))
      // 写入自检：DOM 变更成功不代表框架内容就绪，读回复核，避免发出空正文邮件。
      const written = normalize(editorNode.innerText || editorNode.value || '')
      // 首次即时读回失败不退出：发送前会在同一回复框重写一次并作最终裁决。
      return JSON.stringify({ ok: true, needsRetry: Boolean(expectedReply && !written.includes(expectedReply)) })
    } catch (error) {
      return JSON.stringify({ ok: false, reason: 'body_write_failed:' + String(error) })
    }
  })()`)
  ensureOk(result, 'dingding_body_write_failed', '阿里企业邮箱回复正文写入失败')
}

async function openDingdingReplyComposer(ctx) {
  const result = await evaluate(ctx, String.raw`(() => {
    const visible = element => {
      const rect = element.getBoundingClientRect()
      const style = getComputedStyle(element)
      return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0
    }
    const detailContainer = document.querySelector('.read-email-detail, .mail-detail-main, [class*="detail"]')
      || document.body
    const buttons = [...detailContainer.querySelectorAll('button, a, div, span')]
    const label = element => (element.innerText || element.textContent || '').trim()
    const replyAll = buttons.find(element => visible(element) && label(element) === '回复全部')
    const reply = replyAll || buttons.find(element => visible(element) && label(element) === '回复')
    if (!reply) return JSON.stringify({ ok: false, reason: 'reply_button_not_found' })
    reply.click()
    return JSON.stringify({ ok: true, mode: replyAll ? 'reply_all' : 'reply' })
  })()`)
  ensureOk(result, 'dingding_reply_click_failed', '未找到阿里企业邮箱的回复或回复全部按钮')
}

async function waitForDingdingComposer(ctx) {
  const result = await evaluate(ctx, String.raw`(() => new Promise(resolve => {
    const startedAt = Date.now()
    const ready = () => [...document.querySelectorAll('iframe')].some(iframe => {
      try {
        const frameDocument = iframe.contentDocument || iframe.contentWindow?.document
        return Boolean(frameDocument?.querySelector('[contenteditable="true"]') || frameDocument?.body?.isContentEditable)
      } catch { return false }
    })
    const poll = () => {
      if (ready()) return resolve(JSON.stringify({ ok: true }))
      if (Date.now() - startedAt >= 5_000) return resolve(JSON.stringify({ ok: false, reason: 'composer_not_ready' }))
      setTimeout(poll, 100)
    }
    poll()
  }))()`)
  ensureOk(result, 'dingding_composer_not_ready', '阿里企业邮箱回复编辑器未就绪')
}

async function sendAndCloseDingdingReply(ctx, reply = '') {
  const rendered = renderEmailBody(reply)
  const result = await evaluate(ctx, String.raw`(() => {
${SEND_CONFIRM_POLL}
    const visible = element => {
      const rect = element.getBoundingClientRect()
      const style = getComputedStyle(element)
      return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0
    }
    const sendButton = document.querySelector('[data-autolog*="mailcompose_send"]')
      || document.querySelector('.sc-gtsrHT.ant-btn-primary')
      || [...document.querySelectorAll('button')].find(button => visible(button) && (button.innerText || '').includes('发送'))
    if (!sendButton || !visible(sendButton) || sendButton.disabled || sendButton.getAttribute('aria-disabled') === 'true') {
      return JSON.stringify({ ok: false, reason: 'send_button_not_found' })
    }
    // 发送前防线：正文必须仍在编辑器中（与写入自检同一标准），防止发出空正文邮件。
    const normalize = value => (value || '').replace(/\s+/g, '')
    // 与写入自检同一基准：比对渲染后的纯文本，不能拿含 Markdown 标记的原始回复。
    const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
    const findEditorText = () => {
      const iframes = [...document.querySelectorAll('iframe')]
      for (let index = iframes.length - 1; index >= 0; index--) {
        try {
          const frameDocument = iframes[index].contentDocument || iframes[index].contentWindow?.document
          const editable = frameDocument?.querySelector('[contenteditable="true"]')
          if (editable) return normalize(editable.innerText || editable.value || '')
          if (frameDocument?.body?.isContentEditable) return normalize(frameDocument.body.innerText || '')
        } catch { /* 跨域 iframe 不可访问时继续 */ }
      }
      return ''
    }
    let editorText = findEditorText()
    // 编辑器的 DOM 可能在首次写入后被异步替换。发送前发现目标文字缺失时，
    // 在当前 composer 内再插入一次；二次读回仍失败则绝不点击发送。
    if (expectedReply && !editorText.includes(expectedReply)) {
      const retryHtml = ${JSON.stringify(rendered.html)}
      const retryText = ${JSON.stringify(rendered.text)}
      for (const iframe of [...document.querySelectorAll('iframe')].reverse()) {
        try {
          const frameDocument = iframe.contentDocument || iframe.contentWindow?.document
          const editable = frameDocument?.querySelector('[contenteditable="true"]') || (frameDocument?.body?.isContentEditable ? frameDocument.body : null)
          if (!editable) continue
          if (frameDocument.queryCommandSupported?.('insertHTML')) frameDocument.execCommand('insertHTML', false, retryHtml)
          else editable.insertAdjacentHTML('beforeend', retryHtml)
          editable.dispatchEvent(new Event('input', { bubbles: true, composed: true }))
          break
        } catch { /* 继续寻找同源编辑器 */ }
      }
      editorText = findEditorText()
      if (!editorText.includes(expectedReply)) return JSON.stringify({ ok: false, reason: 'body_write_not_verified_after_retry' })
    }
    ${SEND_FEEDBACK_PROBE}
    // 点击前先记录反馈计数：邮件正文里的失败词必须被排除在本次发送反馈之外。
    const composerDialogBefore = [...document.querySelectorAll('.next-dialog, [class*="dialog"], [class*="modal"]')].at(-1)
    const feedbackBefore = sendFeedbackCounts([document], [composerDialogBefore])
    const options = { bubbles: true, cancelable: true, view: window }
    sendButton.focus()
    sendButton.dispatchEvent(new MouseEvent('mousedown', options))
    sendButton.dispatchEvent(new MouseEvent('mouseup', options))
    sendButton.click()
    // 判据必须轮询而非单次快照：点击到写信弹层关闭要等一次网络往返，200ms 内
    // 编辑器通常还在，单次快照会把正常发送稳定误判成未确认（163 实测连续 6 次）。
    const decide = final => {
      const dialogs = [...document.querySelectorAll('.next-dialog, [class*="dialog"], [class*="modal"]')]
      const activeDialog = dialogs.at(-1)
      const feedback = sendFeedbackDelta(feedbackBefore, sendFeedbackCounts([document], [composerDialogBefore, activeDialog]))
      // 出现失败反馈时不能按“编辑器已关闭”判成功——发送被拒绝也会关闭编辑器。失败立即定论。
      if (feedback.failure) return { status: 'unknown', reason: 'send_failure_feedback' }
      const hasVisibleComposer = [...document.querySelectorAll('iframe')].some(iframe => {
        try {
          const frameDocument = iframe.contentDocument || iframe.contentWindow?.document
          return Boolean((frameDocument?.querySelector('[contenteditable="true"]') || frameDocument?.body?.isContentEditable) && visible(iframe))
        } catch { return false }
      })
      if (!feedback.success && hasVisibleComposer) {
        if (!final) return null
        return { status: 'unknown', reason: 'send_not_confirmed' }
      }
      // 只在确认发出后才关写信弹层：未确认时关掉会让人工核验失去现场。
      const closeButton = activeDialog?.querySelector('[data-autolog*="mailcompose_close"], [class*="close"], [title="关闭"]')
        || [...(activeDialog || document).querySelectorAll('i, span, button, a')]
          .find(element => element.title === '关闭' || element.getAttribute('aria-label') === 'Close')
      if (closeButton && visible(closeButton)) closeButton.click()
      return { status: 'sent' }
    }
    return pollSendConfirmation(decide)
  })()`)
  const action = findAction(result)
  if (action?.ok !== true) throw codedError(
    normalizeBodyVerificationFailureCode('dingding_send_failed', action?.reason),
    action?.reason || '阿里企业邮箱发送操作未完成',
  )
  // 只有页面明确确认发出才算 sent；探针异常与轮询超时都会带回 unknown。
  return { status: action.status === 'sent' ? 'sent' : 'unknown' }
}

async function evaluate(ctx, expression) {
  return ctx.invoke('browser.execute', {
    action: 'browser_evaluate',
    params: { expression, await_promise: true, use_main_world: false },
  }).then(result => readBrowserResult(result, 'browser_evaluate'))
}

function ensureOk(result, code, message) {
  const action = findAction(result)
  if (action?.ok !== true) throw codedError(code, action?.reason || message)
}

function findAction(value) {
  return findBrowserEvaluateJsonObject(value, candidate => typeof candidate.ok === 'boolean')
}

function requireText(value, message) {
  if (typeof value !== 'string' || !value.trim()) throw codedError('invalid_input', message)
  return value.trim()
}

function codedError(code, message) {
  const error = new Error(message)
  error.code = code
  return error
}
