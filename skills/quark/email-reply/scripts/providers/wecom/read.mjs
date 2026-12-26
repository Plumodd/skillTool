import { readBrowserResult } from '../browser-result.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'
import { VISIBLE_DOM_HELPERS } from '../visible-dom.mjs'

// 企业微信邮箱将读信页加载到 mainFrame；同源时直接从该 frame 获取当前邮件。
// 多封邮件先后打开时页面可能共存多个 frame 与读信容器，统一取可见的那一套
// （见 providers/visible-dom.mjs），避开读到已隐藏的旧邮件。
export async function readWecomEmail(ctx) {
  const result = await evaluate(ctx, `(() => {
${VISIBLE_DOM_HELPERS}
    const doc = pickVisible(document, '#mainFrame')?.contentDocument || document
    const text = element => (element?.innerText || element?.textContent || '').trim()
    const cleanText = value => String(value || '')
      .replace(/[\u00A0\u1680\u200B\u180E\u2000-\u200A\u202F\u205F\u3000]/g, ' ')
      .trim()
    // 企业微信标准读信页提供稳定的 e/n 属性；宽泛 class 选择器只作为旧版页面兜底。
    const senderElement = pickVisible(doc, 'span[e][n]')
    const subject = cleanText(pickVisible(doc, '#subject, .mail_title, .mail_title_text, [class*="subject"]')?.innerText)
    const sender = cleanText(senderElement?.getAttribute('n'))
      || text(pickVisible(doc, '.mail_from, .mail_sender, .addr_sender, [class*="from"] [email], [class*="from"]'))
    const senderEmail = cleanText(senderElement?.getAttribute('e'))
    const receiverRows = pickVisibleAll(doc, '.receiver-inline-wrap')
    const recipientRow = receiverRows.find(element => /^(收件人|to\b)/i.test(text(element).trim()))
    const recipientElement = recipientRow?.querySelector('[e][n]')
    const recipient = cleanText(recipientElement?.getAttribute('n'))
      || text(recipientRow?.querySelector('.cont, .receiver, .addr'))
    const recipientEmail = cleanText(recipientElement?.getAttribute('e'))
    const timeElement = receiverRows
      .find(element => text(element).includes('时') && text(element).includes('间'))?.querySelector('.cont')
    const time = cleanText(timeElement?.innerText)
    const body = cleanText(pickVisible(doc, '#mailContentContainer, #mailContent, .mail_content, .mailcontent, [class*="mail_content"]')?.innerText)
    return JSON.stringify({ subject, sender, senderEmail, recipient, recipientEmail, time, body: body.slice(0, 12000), messageId: location.href })
  })()`)
  const email = parseEmail(result)
  if (['subject', 'sender', 'body'].every(key => email[key])) return email
  throw codedError('wecom_email_parse_failed', '未读取到当前企业微信邮箱邮件的主题、发送人和正文')
}

async function evaluate(ctx, expression) {
  return ctx.invoke('browser.execute', { action: 'browser_evaluate', params: { expression, await_promise: true, use_main_world: false } }).then(result => readBrowserResult(result, 'browser_evaluate'))
}

function parseEmail(value) {
  const email = findBrowserEvaluateJsonObject(value, candidate =>
    ['subject', 'sender', 'body'].every(key => key in candidate))
  return email ? fields(email) : {}
}

function fields(value) { return Object.fromEntries(['subject', 'sender', 'senderEmail', 'recipient', 'recipientEmail', 'time', 'body', 'messageId'].filter(key => typeof value[key] === 'string' && value[key].trim()).map(key => [key, value[key].trim()])) }
function codedError(code, message) { const error = new Error(message); error.code = code; return error }
