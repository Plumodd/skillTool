import { readBrowserResult } from '../browser-result.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'
import { VISIBLE_DOM_HELPERS } from '../visible-dom.mjs'

// QQ 邮箱新版详情页：使用 account / content 组件读取当前邮件，并分离历史引用。
// 新版同样是多标签阅读，隐藏标签的详情容器仍在 DOM 里，
// 所以从活文档取字段一律走 pickVisible（见 providers/visible-dom.mjs）。
export async function readQqEmail(ctx) {
  const result = await ctx.invoke('browser.execute', {
    action: 'browser_evaluate',
    params: {
      expression: `(() => {
${VISIBLE_DOM_HELPERS}
        const text = element => (element?.innerText || element?.textContent || '').trim()
        const email = value => String(value || '').match(/<?([^<>\\s]+@[^<>\\s]+)>?/)?.[1].toLowerCase() || ''
        // 参考新版 QQ 邮箱已验证的 account / content DOM 解析当前邮件。
        const subjectInput = pickVisible(document, '.subject-input, .mail-compose-subject input')
        const subjectText = pickVisible(document, '.mail-detail-subject, .mail-detail-title')
        const subject = String(subjectInput?.value || text(subjectText)).trim()
        const detailSender = pickVisible(document, '.mail-detail-basic .basic-body-item:first-child .cmp-account-inner')
        const composeSender = pickVisible(document, '.mail-compose-fields .compose-field-sender .cmp-account-nick')
        const sender = text(detailSender) || text(composeSender)
        const senderEmail = email(sender)
        const receiverNodes = pickVisibleAll(document, '.mail-detail-basic .basic-body-item:nth-child(2) .cmp-account-inner, .mail-compose-fields .compose-field-receiver .cmp-account-inner, .xmail-cmp-accounts-ellipsis .cmp-account-inner')
        const receivers = receiverNodes.map(text).filter(value => value && value !== sender)
        const recipient = receivers[0] || ''
        const recipientEmail = receivers.map(email).find(Boolean) || ''
        const time = text(pickVisible(document, '.time-text, .mail-detail-basic .basic-time-wrap')).replace('详细信息', '').trim()
        const editor = pickVisible(document, '.xmail-ui-editor-content, .mail-detail-content, [contenteditable="true"]')
        // copy 是脉络外的克隆体，其内节点尺寸恒为 0，可见性筛选在这里无意义。
        const copy = editor?.cloneNode(true)
        const historyPart = copy?.querySelector('article[data-mail-origin="true"], .gmail_quote, blockquote, [class*="quote"]')
        const quotedContent = text(historyPart)
        historyPart?.remove()
        copy?.querySelector('xm-signature, .signature, [class*="signature"]')?.remove()
        const originTip = copy?.querySelector('[contenteditable="false"]')
        if (originTip && text(originTip).includes('原始邮件')) originTip.remove()
        const body = text(copy).slice(0, 12000)
        return JSON.stringify({
          subject, sender, senderEmail, recipient, recipientEmail, time, body, quotedContent: quotedContent.slice(0, 12000),
          hasQuote: Boolean(quotedContent), messageId: location.href,
        })
      })()`,
      await_promise: true,
      use_main_world: false,
    },
  }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const email = parseEmail(result)
  ctx.traceLog?.info?.('email-reply QQ DOM 字段状态', {
    hasSubject: Boolean(email.subject),
    hasSender: Boolean(email.sender),
    hasBody: Boolean(email.body),
    hasQuotedContent: Boolean(email.quotedContent),
  })
  if (['subject', 'sender', 'body'].every(key => email[key])) return email
  throw codedError('qq_email_parse_failed', '未读取到当前 QQ 邮箱邮件的主题、发送人和正文')
}

function parseEmail(value) {
  const email = findBrowserEvaluateJsonObject(value, candidate =>
    ['subject', 'sender', 'body'].every(key => key in candidate))
  return email ? fields(email) : {}
}

function fields(value) {
  const result = Object.fromEntries(['subject', 'sender', 'senderEmail', 'recipient', 'recipientEmail', 'time', 'body', 'quotedContent', 'messageId']
    .filter(key => typeof value[key] === 'string' && value[key].trim())
    .map(key => [key, value[key].trim()]))
  if (typeof value.hasQuote === 'boolean') result.hasQuote = value.hasQuote
  return result
}

function codedError(code, message) {
  const error = new Error(message)
  error.code = code
  return error
}
