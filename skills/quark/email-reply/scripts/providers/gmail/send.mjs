import { readBrowserResult } from '../browser-result.mjs'
// Gmail provider 内部发送实现。
import { renderEmailBody } from '../../email-rich-text.mjs'
import { SEND_FEEDBACK_PROBE } from '../send-feedback.mjs'
import { SEND_CONFIRM_POLL } from '../send-confirmation.mjs'
import { normalizeBodyVerificationFailureCode } from '../body-verification.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'

// Gmail 会对 innerHTML 等注入点强制 Trusted Types。这里直接构造 DOM 节点，
// 既保留正文分段，也避免为模型生成内容创建宽松的 TrustedHTML policy。
const RICH_TEXT_WRITER = String.raw`
  const writeRichText = (element, text) => {
    const fragment = document.createDocumentFragment()
    const lines = String(text || '').replace(/\r\n?/g, '\n').split('\n')
    for (const line of lines) {
      const block = document.createElement('div')
      block.appendChild(line
        ? document.createTextNode(line)
        : document.createElement('br'))
      fragment.appendChild(block)
    }
    element.replaceChildren(fragment)
  }
`

// 先由当前可见 editor 判定 Gmail 的 composer 模式，再让后续操作只使用该 scope。
// 小窗回复的容器是 role=dialog/.AD；线程内嵌回复的容器是 .aHU.hx 或 .aoI。
const GMAIL_COMPOSER_CONTEXT = String.raw`
  const visible = element => {
    const style = getComputedStyle(element)
    const rect = element.getBoundingClientRect()
    return style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0
  }
  const resolveComposerContext = () => {
    const editors = [...document.querySelectorAll('[role="textbox"][contenteditable="true"], [aria-label^="Message Body"][contenteditable="true"], .Am.Al.editable[contenteditable="true"]')]
      .filter(element => element instanceof HTMLElement && visible(element))
      .reverse()
    const containsTargetMessage = scope => {
      if (!sourceMessageId) return true
      return [...scope.querySelectorAll('[data-message-id]')]
        .some(message => message.getAttribute('data-message-id') === sourceMessageId)
    }
    const repliesToTarget = scope => !sourceMessageId
      || scope.querySelector('input[name="rm"]')?.value?.trim() === sourceMessageId
    for (const editor of editors) {
      const popupScope = editor.closest('[role="dialog"], .AD')
      if (popupScope instanceof HTMLElement && repliesToTarget(popupScope)) return { mode: 'popup', editor, scope: popupScope }
      const inlineScope = editor.closest('.aHU.hx, .aoI[role="region"][data-compose-id]')
      const threadScope = inlineScope?.closest('[role="listitem"]')
      // Gmail 内嵌 composer 与原信是同一 listitem 下的兄弟节点，而非父子节点：
      // 必须同时验证线程块含目标原信、composer 的 rm 又指向该原信。
      if (inlineScope instanceof HTMLElement && threadScope instanceof HTMLElement
        && containsTargetMessage(threadScope) && repliesToTarget(inlineScope)) return { mode: 'inline', editor, scope: inlineScope }
      const editorThreadScope = editor.closest('[role="listitem"]')
      if (editorThreadScope instanceof HTMLElement && containsTargetMessage(editorThreadScope)) return { mode: 'thread-fallback', editor, scope: editorThreadScope }
    }
    return null
  }
`

export async function sendGmailReply(ctx, reply, sourceMessageId = '') {
  // Gmail 的 data-message-id 是 "#msg-f:<decimal id>"。个别调用方可能只保留
  // 数字部分；在所有 DOM 比对前恢复前缀，避免严格相等比较永远找不到原信。
  const normalizedMessageId = normalizeIncomingMessageId(sourceMessageId)
  return sendWithGmailDom(ctx, reply, normalizedMessageId)
}

function normalizeIncomingMessageId(value) {
  const messageId = typeof value === 'string' ? value.trim() : ''
  return /^\d+$/.test(messageId) ? `#msg-f:${messageId}` : messageId
}

async function sendWithGmailDom(ctx, reply, sourceMessageId) {
  const rendered = renderEmailBody(reply)
  // 用户确认期间 Gmail 可能已保留内嵌草稿，但原邮件节点会被虚拟化移出 DOM。
  // 此时不能再强制依赖 sourceMessageId 定位原信，应直接复用当前 composer。
  const hasExistingComposer = await hasVisibleGmailComposer(ctx, sourceMessageId)
  if (!hasExistingComposer) {
    await gmailDomAction(ctx, `
    const sourceMessageId = ${JSON.stringify(sourceMessageId)}
    const findMessage = () => [...document.querySelectorAll('.adn.ads[data-message-id], .adf.ads[data-message-id], [data-message-id]')]
      .find(element => element.getAttribute('data-message-id') === sourceMessageId)
    const sourceMessage = findMessage()
    if (!(sourceMessage instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'source_message_not_found' })
    // 折叠邮件是 adf ads；先展开，块内的 Reply 图标才会出现在 DOM 中。
    if (!sourceMessage.classList.contains('adf')) return JSON.stringify({ ok: true })
    sourceMessage.click()
    return new Promise(resolve => {
      const deadline = Date.now() + 1500
      const waitForExpand = () => {
        const message = findMessage()
        if (message instanceof HTMLElement && message.classList.contains('adn')) return resolve(JSON.stringify({ ok: true }))
        if (Date.now() < deadline) return setTimeout(waitForExpand, 50)
        resolve(JSON.stringify({ ok: false, reason: 'target_message_expand_failed' }))
      }
      waitForExpand()
    })
    `, 'gmail_message_expand_failed')
  }

  await gmailDomAction(ctx, `
    const sourceMessageId = ${JSON.stringify(sourceMessageId)}
    ${GMAIL_COMPOSER_CONTEXT}
    const existingComposer = resolveComposerContext()
    const existingEditor = existingComposer?.editor
    if (existingEditor instanceof HTMLElement) {
      ${RICH_TEXT_WRITER}
      const text = ${JSON.stringify(rendered.text)}
      const expectedText = ${JSON.stringify(rendered.verificationText)}
      existingEditor.focus()
      writeRichText(existingEditor, text)
      existingEditor.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text }))
      const normalizeText = value => value.replace(/\\r\\n?/g, '\\n').replace(/^\\s*(?:[•*-]|\\d+[.)])\\s+/gm, '').replace(/\\s+/g, ' ').trim()
      const actual = existingEditor.innerText || existingEditor.textContent || ''
      // 首次即时读回失败不退出：发送前会在同一 composer 中重写并做最终校验。
      return JSON.stringify({ ok: true, needsRetry: normalizeText(actual) !== normalizeText(expectedText) })
    }
    const sourceMessage = sourceMessageId
      ? [...document.querySelectorAll('.adn.ads[data-message-id], .adf.ads[data-message-id], [data-message-id]')].find(element => element.getAttribute('data-message-id') === sourceMessageId)
      : null
    if (!(sourceMessage instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'source_message_not_found' })
    const scope = sourceMessage.closest('[role="listitem"]') || sourceMessage.parentElement
    if (!(scope instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'reply_scope_not_found' })
    const label = element => [element.getAttribute('aria-label'), element.getAttribute('data-tooltip'), element.innerText, element.textContent].filter(Boolean).join(' ').trim().toLowerCase()
    const replyControls = [...scope.querySelectorAll('[role="link"], button, [role="button"]')]
    const replyControl = replyControls.find(element => /\\breply all\\b/.test(label(element)))
      || replyControls.find(element => /^reply$/i.test(label(element)))
      || [...sourceMessage.querySelectorAll('svg.aoH.aoG')].map(icon => icon.closest('button')).find(element => element instanceof HTMLElement)
    // Gmail 的会话底部 Reply（ams bkH）不属于单条 .adn，且只能代替会话最后一封邮件的回复入口。
    const messageBlocks = [...document.querySelectorAll('.adn.ads[data-message-id], .adf.ads[data-message-id]')]
    const isLastMessage = messageBlocks.at(-1) === sourceMessage
    const bottomReply = [...document.querySelectorAll('span.ams.bkH[role="link"]')]
      .find(element => isLastMessage && /^reply$/i.test(label(element)))
    const selectedReply = replyControl || bottomReply
    if (!(selectedReply instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'target_reply_link_not_found' })
    selectedReply.click()
    // Reply 可能以内嵌编辑器或 .AD > [role=dialog] 小悬浮窗出现；均选择最后打开的可见编辑器。
    return new Promise(resolve => {
      const deadline = Date.now() + 1500
      const waitForComposer = () => {
        const editor = resolveComposerContext()?.editor
        if (!editor && Date.now() < deadline) return setTimeout(waitForComposer, 50)
        if (!(editor instanceof HTMLElement)) return resolve(JSON.stringify({ ok: false, reason: 'target_composer_not_found' }))
        ${RICH_TEXT_WRITER}
        const text = ${JSON.stringify(rendered.text)}
        const expectedText = ${JSON.stringify(rendered.verificationText)}
        editor.focus()
        writeRichText(editor, text)
        editor.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text }))
        const normalizeText = value => value.replace(/\\r\\n?/g, '\\n').replace(/^\\s*(?:[•*-]|\\d+[.)])\\s+/gm, '').replace(/\\s+/g, ' ').trim()
        const actual = editor.innerText || editor.textContent || ''
        // 首次即时读回失败不退出：发送前会在同一 composer 中重写并做最终校验。
        resolve(JSON.stringify({ ok: true, needsRetry: normalizeText(actual) !== normalizeText(expectedText) }))
      }
      waitForComposer()
    })
  `, 'gmail_reply_fill_failed')

  const sendAction = await gmailDomAction(ctx, `
${SEND_CONFIRM_POLL}
    const sourceMessageId = ${JSON.stringify(sourceMessageId)}
    ${GMAIL_COMPOSER_CONTEXT}
    const composer = resolveComposerContext()
    if (!composer) return JSON.stringify({ ok: false, reason: 'target_composer_not_found' })
    const { editor, scope: composerScope } = composer
    const label = element => [element.getAttribute('aria-label'), element.getAttribute('data-tooltip'), element.innerText, element.textContent].filter(Boolean).join(' ').trim().toLowerCase()
    const sendButton = [...composerScope.querySelectorAll('button, [role="button"]')]
      .find(element => visible(element) && /^send(?:\\s|$)/i.test(label(element)) && !/more send/.test(label(element)) && element.getAttribute('aria-haspopup') !== 'true')
    if (!(sendButton instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'target_send_button_not_found' })
    // 发送前防线：正文必须仍在编辑器中（与写入自检同一标准），防止发出空正文邮件。
    const normalize = value => (value || '').replace(/\\s+/g, '')
    // 与写入自检同一基准：比对渲染后的纯文本，不能拿含 Markdown 标记的原始回复。
    const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
    let bodyNow = normalize(editor instanceof HTMLElement ? (editor.innerText || editor.textContent || '') : '')
    // 发送前的最终读回是唯一安全闸门。若 Gmail 异步重渲染抹掉了脚本刚写的
    // 内容，只重写当前这一个 composer；再次读回仍不含本轮回复时绝不点击发送。
    if (expectedReply && !bodyNow.includes(expectedReply)) {
      ${RICH_TEXT_WRITER}
      writeRichText(editor, ${JSON.stringify(rendered.text)})
      editor.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: ${JSON.stringify(rendered.text)} }))
      bodyNow = normalize(editor.innerText || editor.textContent || '')
      if (!bodyNow.includes(expectedReply)) return JSON.stringify({ ok: false, reason: 'body_write_not_verified_after_retry' })
    }
    ${SEND_FEEDBACK_PROBE}
    // 点击前先记录反馈计数：邮件正文里的失败词必须被排除在本次发送反馈之外。
    const feedbackBefore = sendFeedbackCounts([document], [composerScope])
    sendButton.click()
    // 判据必须轮询而非单次快照：Gmail 关闭 composer 要等一次网络往返，200ms 内编辑器
    // 通常还在，单次快照会把正常发送稳定误判成未确认（163 实测连续 6 次）。
    const decide = final => {
      const feedback = sendFeedbackDelta(feedbackBefore, sendFeedbackCounts([document], [composerScope]))
      // 出现失败反馈时不能按“编辑器已关闭”判成功——发送被拒绝也会关闭编辑器。失败立即定论。
      if (feedback.failure) return { status: 'unknown', reason: 'send_failure_feedback' }
      if (feedback.success) return { status: 'sent' }
      // 只检查本次回复的容器。线程页上其他展开的编辑器不能令本次发送被误判失败。
      const hasComposer = [...composerScope.querySelectorAll('[role="textbox"][contenteditable="true"], [aria-label^="Message Body"][contenteditable="true"], .Am.Al.editable[contenteditable="true"]')]
        .some(element => element instanceof HTMLElement && visible(element))
      if (!hasComposer) return { status: 'sent' }
      if (!final) return null
      return { status: 'unknown', reason: 'send_not_confirmed' }
    }
    return pollSendConfirmation(decide)
  `, 'gmail_send_click_failed')
  // 只有页面明确确认发出才算 sent；探针异常与轮询超时都会带回 unknown。
  return { status: sendAction?.status === 'sent' ? 'sent' : 'unknown' }
}

async function hasVisibleGmailComposer(ctx, sourceMessageId = '') {
  const result = await browser(ctx, 'browser_evaluate', {
    expression: `(() => {
      const sourceMessageId = ${JSON.stringify(sourceMessageId)}
      ${GMAIL_COMPOSER_CONTEXT}
      const composer = resolveComposerContext()
      return JSON.stringify({ ok: true, open: Boolean(composer), mode: composer?.mode || '' })
    })()`,
    await_promise: true,
    use_main_world: false,
  })
  return parseAction(result)?.open === true
}

async function gmailDomAction(ctx, body, code) {
  const result = await browser(ctx, 'browser_evaluate', { expression: `(() => {${body}})()`, await_promise: true, use_main_world: false })
  const action = parseAction(result)
  if (action?.ok !== true) throw codedError(
    normalizeBodyVerificationFailureCode(code, action?.reason),
    action?.reason || 'Gmail 页面操作未完成',
  )
  return action
}

async function browser(ctx, action, params = {}) {
  return ctx.invoke('browser.execute', { action, params }).then(result => readBrowserResult(result, action))
}

function parseAction(result) {
  return findBrowserEvaluateJsonObject(result, value => typeof value.ok === 'boolean')
}

function codedError(code, message) {
  const error = new Error(message)
  error.code = code
  return error
}
