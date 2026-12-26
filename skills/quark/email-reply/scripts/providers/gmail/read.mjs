import { readBrowserResult } from '../browser-result.mjs'
import { VISIBLE_DOM_HELPERS } from '../visible-dom.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'

// 读取当前 Gmail thread 中尚未被我方回复的来信；发送目标始终是最后一封来信。
export async function readGmailEmail(ctx) {
  let domEmail
  const result = await browser(ctx, 'browser_evaluate', {
    expression: `(() => {
${VISIBLE_DOM_HELPERS}
      const visible = element => {
        const style = getComputedStyle(element)
        const rect = element.getBoundingClientRect()
        return style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0
      }
      const text = element => (element?.innerText || element?.textContent || '').trim()
      const readMessage = container => {
        // .kv 是折叠态、.h7 是展开态；不同 Gmail 版本会在外层 .ads/.adn 上挂 message id。
        const message = container.matches('[data-message-id]')
          ? container
          : container.querySelector('[data-message-id]') || container.closest('[data-message-id]')
        const bodyElement = [...container.querySelectorAll('div.a3s.aiL, div.a3s')]
          .find(element => visible(element) && text(element))
        const senderElement = container.querySelector('.gD[email], .gD, [email]')
        const timeElement = container.querySelector('.g3[title], .g3[alt], .g3')
        const sender = text(senderElement)
        const senderEmail = senderElement?.getAttribute('email') || ''
        const time = timeElement?.getAttribute('title') || timeElement?.getAttribute('alt') || text(timeElement)
        const fullBody = text(bodyElement)
        // expression 本身是外层模板字符串；这里必须双重转义，才能让注入页面的
        // 脚本收到字面量 \\n，而非在单引号字符串中插入真实换行。
        const textParts = text(container).split('\\n').map(part => part.trim()).filter(Boolean)
        const summary = text(container.querySelector('.snippet, .y2'))
          || textParts.find(part => part !== sender && part !== senderEmail && part !== time)
          || ''
        const bodyState = fullBody ? 'expanded' : 'collapsed'
        const timeMillis = Date.parse(time)
        return {
          messageId: message?.getAttribute('data-message-id') || '',
          // browser_evaluate 的结果会经 JSON 序列化；不能返回 DOM 节点，否则会变为 {}。
          sender: sender || senderEmail,
          senderEmail,
          time,
          body: fullBody || (summary ? '[摘要] ' + summary : ''),
          bodyState,
          // Gmail 在 DOM 中为每封邮件提供绝对时间。无法解析时保持 null，后续仅以
          // DOM 顺序兜底，不能伪造时间。
          timeMillis: Number.isFinite(timeMillis) ? timeMillis : null,
        }
      }
      // 读取阶段不得改变 Gmail UI。优先读取 Gmail 原生消息节点；展开态通常直接是
      // .adn.ads[data-message-id]，折叠态再用 .kv/.h7 容器兜底。
      const directMessageNodes = [...document.querySelectorAll('[data-message-id]')]
        .filter(element => visible(element) && /^#msg-[fa]:\\d+$/.test(element.getAttribute('data-message-id') || ''))
      const allContainers = [...document.querySelectorAll('.kv, .h7, .adn[data-message-id], .ads[data-message-id]')]
        .filter(visible)
      const topLevelContainers = allContainers.filter(container => !allContainers.some(other => other !== container && other.contains(container)))
      const seenMessageIds = new Set()
      const messageContainers = [...directMessageNodes, ...topLevelContainers]
      const messages = messageContainers
        .map((container, domIndex) => ({ ...readMessage(container), domIndex }))
        .filter(entry => entry.messageId && !seenMessageIds.has(entry.messageId) && seenMessageIds.add(entry.messageId))
      // 不能假设 Gmail 线程 DOM 顺序就是时间顺序。优先用每封邮件的绝对来信时间
      // 排序；时间缺失或相同才使用 DOM 顺序作为稳定兜底。
      const chronological = messages.slice().sort((left, right) => {
        if (left.timeMillis !== null && right.timeMillis !== null && left.timeMillis !== right.timeMillis) {
          return left.timeMillis - right.timeMillis
        }
        return left.domIndex - right.domIndex
      })
      // 最新一封必须是来信才需要回复。#msg-f: 是对方来信，#msg-a: 是我方发信。
      // 若连续收到多封，则收集最近一次我方发信之后的来信，发送目标为其中时间最新者。
      const lastMessage = chronological.at(-1)
      const lastIsIncoming = lastMessage?.messageId.startsWith('#msg-f:') === true
      const lastOutgoingIndex = chronological.map(entry => entry.messageId.startsWith('#msg-a:')).lastIndexOf(true)
      const pending = lastIsIncoming
        ? chronological.slice(lastOutgoingIndex + 1).filter(entry => entry.messageId.startsWith('#msg-f:'))
        : []
      const selected = pending.at(-1) || lastMessage
      const replyCandidates = pending.map(entry => ({
        sender: entry.sender,
        senderEmail: entry.senderEmail,
        body: entry.body.slice(0, 12_000),
        bodyState: entry.bodyState,
        messageId: entry.messageId,
        time: entry.time,
      })).filter(entry => entry.messageId)
      // 多个 thread 先后打开时旧标题节点可能仍在 DOM 里，取可见的那个，
      // 与上方容器筛选保持同一取向。
      const subject = pickVisible(document, 'h2.hP')
      const replyContext = replyCandidates.map(entry => ({
        sender: entry.sender, senderEmail: entry.senderEmail, time: entry.time, body: entry.body, bodyState: entry.bodyState,
      }))
      return JSON.stringify({
        subject: text(subject),
        sender: selected?.sender || '',
        senderEmail: selected?.senderEmail || '',
        body: selected?.body.slice(0, 12_000) || '',
        bodyState: selected?.bodyState || '',
        messageId: selected?.messageId || '',
        noReplyNeeded: !lastIsIncoming,
        replyCandidates,
        replyContext,
      })
    })()`,
    await_promise: true,
    use_main_world: false,
  })
  try {
    domEmail = emailFields(parseToolJsonObject(result, 'gmail_email_dom_parse_failed'))
  } catch {}
  ctx.traceLog?.info?.(
    `email-reply Gmail DOM 字段状态 subject=${Boolean(domEmail?.subject)} sender=${Boolean(domEmail?.sender)} body=${Boolean(domEmail?.body)} messageId=${Boolean(domEmail?.messageId)} replyCandidates=${domEmail?.replyCandidates?.length || 0}`,
  )
  // 最新一封是我方已发送邮件时，noReplyNeeded 已是完整的业务结论；不应再进入
  // snapshot/LLM 兜底，否则兜底路径只接受来信 ID，可能把“无需回复”误报为目标 ID 缺失。
  if (domEmail?.noReplyNeeded) return domEmail
  if (isCompleteGmailEmail(domEmail)) return domEmail

  const snapshotText = typeof ctx.runtime?.page?.snapshotText === 'string' && ctx.runtime.page.snapshotText.trim()
    ? ctx.runtime.page.snapshotText
    : await snapshot(ctx)
  const fallback = await extractEmailFromSnapshot(ctx, snapshotText, domEmail)
  if (!fallback.messageId) {
    const snapshotMessageId = extractIncomingMessageIdFromSnapshot(snapshotText)
    if (snapshotMessageId) fallback.messageId = snapshotMessageId
  }
  if (isCompleteGmailEmail(fallback)) return fallback
  if (isCompleteEmail(fallback) && !hasGmailMessageId(fallback)) {
    throw codedError('gmail_email_message_id_missing', '已读取到当前 Gmail 邮件内容，但未读取到目标邮件 ID，无法确定回复目标')
  }
  throw codedError('gmail_email_parse_failed', '未读取到当前 Gmail 邮件的主题、发送人和正文')
}

async function extractEmailFromSnapshot(ctx, snapshotText, initial = {}) {
  const email = { ...initial }
  for (const excerpt of splitSnapshot(snapshotText)) {
    try {
      const candidate = parseModelJson(await ctx.invoke('llm.complete', {
        system: '你从浏览器快照片段中提取当前打开邮件的字段。只返回 JSON，不要 markdown；没有明确证据的字段必须为空字符串，绝不补造。',
        prompt: JSON.stringify({
          task: '识别当前正在查看的邮件，而不是侧栏列表或历史邮件。提取主题、发送人、正文；正文保留原文，不要总结。',
          snapshot_excerpt: excerpt,
          output: { subject: 'string', sender: 'string', body: 'string' },
        }),
        maxOutputTokens: 768,
        timeoutMs: 12_000,
      }), 'gmail_snapshot_extract_failed')
      const fields = emailFields(candidate)
      for (const key of ['subject', 'sender', 'body']) if (!email[key] && fields[key]) email[key] = fields[key]
      if (isCompleteEmail(email)) return email
    } catch {
      // 单个片段无法识别时继续；片段数量受限，不会无界重试。
    }
  }
  return email
}

async function browser(ctx, action, params = {}) {
  return ctx.invoke('browser.execute', { action, params }).then(result => readBrowserResult(result, action))
}

async function snapshot(ctx) {
  const text = stableText(await browser(ctx, 'browser_snapshot'))
  if (!text) throw codedError('page_snapshot_empty', '未读取到当前邮件页面内容')
  return text.slice(0, 48_000)
}

function splitSnapshot(value) {
  const source = String(value ?? '').slice(0, 24_000)
  const chunks = []
  for (let start = 0; start < source.length && chunks.length < 3; start += 8_000) {
    const boundary = start === 0 ? 0 : Math.max(source.lastIndexOf('\n', start), start - 400)
    const excerpt = source.slice(boundary, boundary + 8_000).trim()
    if (excerpt && !chunks.includes(excerpt)) chunks.push(excerpt)
  }
  if (!chunks.length) throw codedError('page_snapshot_empty', '未读取到当前邮件页面内容')
  return chunks
}

function emailFields(value) {
  const fields = {}
  for (const key of ['subject', 'sender', 'senderEmail', 'body', 'bodyState', 'messageId']) {
    if (typeof value?.[key] === 'string' && value[key].trim()) fields[key] = value[key].trim()
  }
  if (Array.isArray(value?.replyCandidates)) {
    fields.replyCandidates = value.replyCandidates
      .filter(candidate => candidate && typeof candidate === 'object')
      .map(candidate => ({
        sender: typeof candidate.sender === 'string' ? candidate.sender.trim() : '',
        senderEmail: typeof candidate.senderEmail === 'string' ? candidate.senderEmail.trim() : '',
        body: typeof candidate.body === 'string' ? candidate.body.trim() : '',
        bodyState: typeof candidate.bodyState === 'string' ? candidate.bodyState.trim() : '',
        messageId: typeof candidate.messageId === 'string' ? candidate.messageId.trim() : '',
        time: typeof candidate.time === 'string' ? candidate.time.trim() : '',
      }))
      // 折叠邮件没有正文节点，仍须保留其 messageId、发送人和时间，供调用方识别待回复邮件数。
      .filter(candidate => candidate.messageId)
  }
  if (Array.isArray(value?.replyContext)) {
    fields.replyContext = value.replyContext
      .filter(candidate => candidate && typeof candidate === 'object')
      .map(candidate => ({
        sender: typeof candidate.sender === 'string' ? candidate.sender.trim() : '',
        senderEmail: typeof candidate.senderEmail === 'string' ? candidate.senderEmail.trim() : '',
        body: typeof candidate.body === 'string' ? candidate.body.trim() : '',
        bodyState: typeof candidate.bodyState === 'string' ? candidate.bodyState.trim() : '',
        time: typeof candidate.time === 'string' ? candidate.time.trim() : '',
      }))
      .filter(candidate => candidate.body)
  }
  if (typeof value?.noReplyNeeded === 'boolean') fields.noReplyNeeded = value.noReplyNeeded
  return fields
}

function isCompleteEmail(value) {
  return ['subject', 'sender', 'body'].every(key => typeof value?.[key] === 'string' && value[key].trim())
}

function isCompleteGmailEmail(value) {
  return isCompleteEmail(value) && hasGmailMessageId(value)
}

function hasGmailMessageId(value) {
  return typeof value?.messageId === 'string' && value.messageId.trim().startsWith('#msg-f:')
}

function extractIncomingMessageIdFromSnapshot(snapshotText) {
  const ids = []
  const source = String(snapshotText || '')
  for (const direct of source.matchAll(/#msg-f:\d+/g)) ids.push(direct[0])
  for (const match of source.matchAll(/\b[14]:([A-Za-z0-9_-]{12,})/g)) {
    const decoded = decodeBase64Url(match[1])
    if (!decoded) continue
    for (const id of decoded.matchAll(/#msg-f:\d+/g)) ids.push(id[0])
  }
  return ids.at(-1) || ''
}

function decodeBase64Url(value) {
  try {
    const normalized = value.replace(/-/g, '+').replace(/_/g, '/')
    const padded = normalized + '='.repeat((4 - normalized.length % 4) % 4)
    return Buffer.from(padded, 'base64').toString('utf8')
  } catch {
    return ''
  }
}

function parseModelJson(result, code) {
  const text = typeof result?.text === 'string' ? result.text.trim() : ''
  try {
    const parsed = JSON.parse(text.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, ''))
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed
  } catch {}
  throw codedError(code, '旁路模型未返回预期 JSON')
}

function parseToolJsonObject(result, code) {
  const parsed = findEmailObject(result)
  if (parsed) return parsed
  throw codedError(code, 'Gmail 页面解析未返回预期数据')
}

// BrowserUse 将 page.evaluate 的实际返回值放在 `### Ran code result:`
// 之后的 Markdown 代码块中。不能把外层 action envelope 或前面回显的脚本
// 当作业务 JSON，否则 emailFields 会得到空对象并错误进入 snapshot 兜底。
function findEmailObject(value) {
  return findBrowserEvaluateJsonObject(value, candidate =>
    ['subject', 'sender', 'body'].every(key => key in candidate))
}

function stableText(value) {
  if (typeof value === 'string') return value
  if (value && typeof value === 'object') {
    for (const item of Array.isArray(value.content) ? value.content : []) if (typeof item?.text === 'string' && item.text.trim()) return item.text
    for (const key of ['model_text', 'structuredOutput', 'rawActionOutput', 'output', 'text', 'result', 'data']) {
      const text = stableText(value[key])
      if (text) return text
    }
  }
  return ''
}

function codedError(code, message) {
  const error = new Error(message)
  error.code = code
  return error
}
