import { readBrowserResult } from '../browser-result.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'
// QQ 邮箱新版阅读页的底部快捷回复；编辑器 DOM 变动时退回到语义定位。
import { renderEmailBody } from '../../email-rich-text.mjs'
import { SEND_FEEDBACK_PROBE } from '../send-feedback.mjs'
import { SEND_CONFIRM_POLL } from '../send-confirmation.mjs'
import { VISIBLE_DOM_HELPERS } from '../visible-dom.mjs'
import { normalizeBodyVerificationFailureCode } from '../body-verification.mjs'

const RICH_TEXT_WRITER = String.raw`
  const prependRichText = (element, html) => {
    const template = document.createElement('template')
    template.innerHTML = html
    const fragment = template.content
    // 与 QQ 自动添加的签名、原始邮件引用分隔，且始终将本轮回复置顶。
    fragment.append(document.createElement('br'), document.createElement('br'))
    element.insertBefore(fragment, element.firstChild)
  }
`

export async function sendQqReply(ctx, reply, _sourceMessageId = '') {
  const rendered = renderEmailBody(reply)
  await qqAction(ctx, `
${VISIBLE_DOM_HELPERS}
      // 只在可见容器内取回复按钮：QQ 同为多标签阅读结构，旧邮件连带其回复按钮会隐藏留
      // 在 DOM 里，裸 find 会稳定命中最早打开的那封，逐封回复时每封都回错到同一封（163 已实测）。
      const buttons = pickVisibleAll(document, '.mail-detail-reply .xmail-ui-btn, .xmail-ui-btn')
      const label = element => (element.innerText || element.textContent || '').replace(/\s+/g, '')
      const button = buttons.find(element => label(element) === '回复全部')
        || buttons.find(element => label(element) === '回复')
        || buttons.find(element => label(element).startsWith('快捷回复'))
      if (!(button instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'quick_reply_not_found' })
      button.click()
      return JSON.stringify({ ok: true })
    `, 'qq_reply_click_failed')
  await waitForQqComposer(ctx)
  await qqAction(ctx, `
      const editor = [...document.querySelectorAll('.xmail-ui-editor-content[contenteditable="true"], .xmail-ui-editor-content, [contenteditable="true"], textarea')]
        .find(element => { const rect = element.getBoundingClientRect(); return rect.width > 0 && rect.height > 0 })
      if (!(editor instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'composer_not_found' })
      ${RICH_TEXT_WRITER}
      const text = ${JSON.stringify(rendered.text)}
      const html = ${JSON.stringify(rendered.html)}
      const normalize = value => (value || '').replace(/\\s+/g, '')
      // 复检基准取渲染后的纯文本：编辑器里已是富文本，含 Markdown 标记的原始回复比不上。
      const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
      editor.focus()
      if (editor instanceof HTMLTextAreaElement) editor.value = text
      else prependRichText(editor, html)
      editor.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text }))
      // 写入自检：DOM 变更成功不代表编辑器内容就绪（框架可能异步重渲染），读回复核，
      // 避免“写入 ok 但实际发出空正文”。
      const written = normalize(editor instanceof HTMLTextAreaElement ? editor.value : editor.innerText)
      // 首次即时读回失败不退出：发送前会在同一回复框重写一次并作最终裁决。
      return JSON.stringify({ ok: true, needsRetry: Boolean(expectedReply && !written.includes(expectedReply)) })
    `, 'qq_reply_type_failed')
  const sendAction = await qqAction(ctx, `
      const normalize = value => (value || '').replace(/\\s+/g, '')
      // 与写入自检同一基准：比对渲染后的纯文本，不能拿含 Markdown 标记的原始回复。
      const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
      const visible = element => {
        const style = getComputedStyle(element)
        const rect = element.getBoundingClientRect()
        return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0
      }
      // 最后一道防线：点发送前确认正文仍在编辑器中。编辑器框架若不感知 DOM 直改的
      // 正文（163 真机实测发出过空邮件），绝不能点击发送，直接报错转 Browser fallback。
      const editor = [...document.querySelectorAll('.xmail-ui-editor-content[contenteditable="true"], .xmail-ui-editor-content, [contenteditable="true"], textarea')]
        .find(element => { const rect = element.getBoundingClientRect(); return rect.width > 0 && rect.height > 0 })
      let currentBody = normalize(editor instanceof HTMLTextAreaElement ? editor.value : editor?.innerText)
      // 编辑器内容为空或不含回复开头，一律拦截——空编辑器发出就是空邮件。
      // 第一次检查失败时，在同一个回复框内重写一次；没有再次读回目标文字时不发送。
      if (expectedReply && !currentBody.includes(expectedReply)) {
        const retryText = ${JSON.stringify(rendered.text)}
        const retryHtml = ${JSON.stringify(rendered.html)}
        if (editor instanceof HTMLTextAreaElement) editor.value = retryText
        else {
          ${RICH_TEXT_WRITER}
          prependRichText(editor, retryHtml)
        }
        editor.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: retryText }))
        currentBody = normalize(editor instanceof HTMLTextAreaElement ? editor.value : editor.innerText)
        if (!currentBody.includes(expectedReply)) return JSON.stringify({ ok: false, reason: 'body_write_not_verified_after_retry' })
      }
      const button = [...document.querySelectorAll('button, [role="button"], .xmail-ui-btn')]
        .find(element => visible(element) && /^(发送|send)$/i.test((element.innerText || element.textContent || '').trim()))
      if (!(button instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'send_button_not_found' })
      ${SEND_FEEDBACK_PROBE}
      // 验证是独立的 evaluate 调用，点击前的反馈计数随本次结果回传，再注入到验证表达式，
      // 避免跨调用依赖页面状态；邮件正文里的失败词由此被排除在本次发送反馈之外。
      // scopes 必须与验证侧一致地留空：验证是另一次 evaluate，取不到这里的 editor 引用。
      // 一侧带编辑器另一侧不带，会把草稿正文计入点击前基线——草稿或引用原文含失败关键词
      // 时基线被抬高，点击后真实失败提示只是把计数恢复到同值，delta 判不出新增失败，
      // 而发送被拒同样会关闭编辑器，最终误报已发送（探针实证）。
      const feedbackBefore = sendFeedbackCounts([document], [])
      button.click()
      return JSON.stringify({ ok: true, feedbackBefore })
    `, 'qq_send_click_failed')
  return verifyQqSent(ctx, sendAction?.feedbackBefore)
}

async function waitForQqComposer(ctx) {
  const result = await ctx.invoke('browser.execute', {
    action: 'browser_evaluate',
    params: {
      expression: `(() => new Promise(resolve => {
        const startedAt = Date.now()
        const ready = () => [...document.querySelectorAll('.xmail-ui-editor-content[contenteditable="true"], .xmail-ui-editor-content, [contenteditable="true"], textarea')]
          .some(element => { const rect = element.getBoundingClientRect(); return rect.width > 0 && rect.height > 0 })
        const poll = () => {
          if (ready()) return resolve(JSON.stringify({ ok: true }))
          if (Date.now() - startedAt >= 1_000) return resolve(JSON.stringify({ ok: false, reason: 'composer_not_ready' }))
          setTimeout(poll, 100)
        }
        poll()
      }))()`,
      await_promise: true,
      use_main_world: false,
    },
  }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const action = parseAction(result)
  if (action?.ok !== true) throw codedError('qq_composer_not_ready', action?.reason || 'QQ 邮箱回复编辑器未就绪')
}

// 点击发送只代表浏览器接受了 click，不能代表邮件已投递。QQ 成功后通常会关闭当前回复
// 编辑器或显示发送成功反馈。未观察到任一确认时不能当作失败抛错转 Browser fallback——
// 那会让下游在已点击过发送的页面上再次操作，存在重复发信风险；与 Gmail/阿里企业邮箱/
// 企业微信邮箱一致，交回 unknown 状态，由上层提示人工核验且不自动重试。
//
// 判据必须轮询而非单次快照：点击到编辑器关闭要经历一次网络往返，200ms 内编辑器
// 通常还在，单次快照会把正常发送稳定误判成未确认（163 实测连续 6 次）。
async function verifyQqSent(ctx, feedbackBefore) {
  const result = await ctx.invoke('browser.execute', {
    action: 'browser_evaluate',
    params: {
      expression: `(() => {
${SEND_CONFIRM_POLL}
        const visible = element => {
          const style = getComputedStyle(element)
          const rect = element.getBoundingClientRect()
          return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0
        }
        ${SEND_FEEDBACK_PROBE}
        const feedbackBefore = ${JSON.stringify(feedbackBefore || {})}
        const decide = final => {
          const feedback = sendFeedbackDelta(feedbackBefore, sendFeedbackCounts([document], []))
          // 出现失败反馈时不能按“编辑器已关闭”判成功——发送被拒绝也会关闭编辑器。失败立即定论。
          if (feedback.failure) return { status: 'unknown', reason: 'send_failure_feedback' }
          if (feedback.success) return { status: 'sent' }
          const hasVisibleComposer = [...document.querySelectorAll('[contenteditable="true"], textarea')].some(visible)
          if (!hasVisibleComposer) return { status: 'sent' }
          if (!final) return null
          return { status: 'unknown', reason: 'send_not_confirmed' }
        }
        return pollSendConfirmation(decide)
      })()`,
      await_promise: true,
      use_main_world: false,
    },
  }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const action = parseAction(result)
  // 只有页面明确确认发出才算 sent；解析失败、探针异常、轮询超时一律保守报未确认。
  return { status: action?.status === 'sent' ? 'sent' : 'unknown' }
}

async function qqAction(ctx, body, code) {
  const result = await ctx.invoke('browser.execute', { action: 'browser_evaluate', params: { expression: `(() => {${body}})()`, await_promise: true, use_main_world: false } }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const action = parseAction(result)
  if (action?.ok !== true) throw codedError(
    normalizeBodyVerificationFailureCode(code, action?.reason),
    action?.reason || 'QQ 邮箱页面操作未完成',
  )
  return action
}

function parseAction(result) {
  return findBrowserEvaluateJsonObject(result, value => typeof value.ok === 'boolean')
}

function codedError(code, message) { const error = new Error(message); error.code = code; return error }
