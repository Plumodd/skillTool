import { readBrowserResult } from '../browser-result.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'
import { VISIBLE_DOM_HELPERS } from '../visible-dom.mjs'

// 163 标准版正文在阅读 iframe 中，标题和发件人留在父页面。
// 163 采用多标签阅读：旧邮件容器会被隐藏但不销毁，所以必须取可见容器
// （见 providers/visible-dom.mjs），否则永远读到最早打开的那封。
// 取对容器后正常路径只需两次读取（首读 + 稳定确认）；上限作为 iframe 渲染
// 滞后的兜底保留，主题与正文校验仍是最后一道正确性防线。
const MAX_READ_ATTEMPTS = 6
const READ_RETRY_DELAY_MS = 800

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms))
}

function looksLikeEmailSubject(value) {
  if (!value || value.length < 2) return false
  // 过滤掉明显不是主题的占位词
  const filler = /^(邮件|该邮件|这封邮件|此邮件|回复|关于|主题|正文|事宜|相关事宜)$/i
  return !filler.test(value.trim())
}

// ctx.args 是数组（见 main.mjs 的 resolveRequirement），不是字符串；早期版本按
// string 判断导致主题校验静默失效，必须统一归一化后再匹配。
function resolveRequirementText(ctx) {
  const args = Array.isArray(ctx?.args) ? ctx.args : typeof ctx?.args === 'string' ? [ctx.args] : []
  const fromArgs = args.find(value => typeof value === 'string' && value.trim())
  if (fromArgs) return fromArgs.trim()
  const fromRuntime = ctx?.runtime?.userQuestion
  return typeof fromRuntime === 'string' ? fromRuntime.trim() : ''
}

function extractExpectedSubjectHint(ctx) {
  const raw = resolveRequirementText(ctx)
  if (!raw) return ''

  // 1. 书名号《》是中文标题/主题的强标识，直接提取。
  const bookQuoteMatch = raw.match(/《([^》]+)》/)
  const bookCandidate = bookQuoteMatch?.[1]?.trim()
  if (bookCandidate && looksLikeEmailSubject(bookCandidate)) return bookCandidate

  // 2. 其他引号必须伴随明确的“主题/标题/关于”等上下文，否则容易把回复正文误判为主题。
  //    例如“请回复当前邮件：'收到，谢谢'”中的单引号内容是回复正文，不是主题。
  const explicitQuotePatterns = [
    /(?:主题|标题|关于)[是为:]?\s*"([^"]+)"/,
    /(?:主题|标题|关于)[是为:]?\s*“([^”]+)”/,
    /(?:主题|标题|关于)[是为:]?\s*'([^']+)'/,
    /(?:主题|标题|关于)[是为:]?\s*‘([^’]+)’/,
  ]
  for (const pattern of explicitQuotePatterns) {
    const match = raw.match(pattern)
    const candidate = match?.[1]?.trim()
    if (candidate && looksLikeEmailSubject(candidate)) return candidate
  }

  // 3. 无引号场景：模型可能把主题直接接在“邮件”后面，或写在“关于...相关事宜”里。
  //    捕获段要排除各类引号，避免把紧跟的回复正文收进来。
  const unquotedPatterns = [
    /关于\s*(.+?)\s*相关事宜/,
    /回复第[一二三四五六七八九十\d]+封(?:未读)?邮件\s*([^（(：:，,。.\s"'“”‘’][^（(：:，,。.\s"'“”‘’]*)/,
    /(?:该|这|此)?封(?:未读)?邮件\s*([^（(：:，,。.\s"'“”‘’][^（(：:，,。.\s"'“”‘’]*)/,
    /邮件(?:主题|标题)[是为:]?\s*([^（(：:，,。.\s"'“”‘’][^（(：:，,。.\s"'“”‘’]*)/,
    /主题(?:是|为)[:：]\s*"?([^"\n《》]+?)"?(?:[。，]|$)/,
  ]
  for (const pattern of unquotedPatterns) {
    const match = raw.match(pattern)
    const candidate = match?.[1]?.trim()
    if (candidate && looksLikeEmailSubject(candidate)) return candidate
  }

  return ''
}

function normalizeSubject(value) {
  return value
    .replace(/^\s*(re|fw|fwd)\s*[:：]\s*/i, '')
    .replace(/\s+/g, '')
    .toLowerCase()
    .trim()
}

function subjectMatchesHint(subject, hint) {
  const normalizedSubject = normalizeSubject(subject)
  const normalizedHint = normalizeSubject(hint)
  if (!normalizedSubject || !normalizedHint) return false
  // 双向包含：允许 "Re: 0903测试1" 与 "0903测试1" 互相匹配
  return normalizedSubject.includes(normalizedHint) || normalizedHint.includes(normalizedSubject)
}

export async function readNetease163Email(ctx) {
  const expectedSubjectHint = extractExpectedSubjectHint(ctx)
  let lastEmail = null
  let lastMismatchedSubject = ''
  let lastBody = ''
  let bodyBecameStable = false

  const requirementText = resolveRequirementText(ctx)
  ctx.traceLog?.info?.(
    `email-reply stage=netease163_read_start expected_hint="${expectedSubjectHint}" requirement_len=${requirementText.length} args_kind=${Array.isArray(ctx?.args) ? `array[${ctx.args.length}]` : typeof ctx?.args}`
  )

  for (let attempt = 1; attempt <= MAX_READ_ATTEMPTS; attempt += 1) {
    if (attempt > 1) await sleep(READ_RETRY_DELAY_MS)

    const result = await ctx.invoke('browser.execute', {
      action: 'browser_evaluate',
      params: {
        expression: `(() => {
${VISIBLE_DOM_HELPERS}
          const text = element => (element?.innerText || element?.textContent || '').trim()
          const topDoc = (() => {
            try { return window.top?.document || document } catch { return document }
          })()
          const find = selector => pickVisible(topDoc, selector) || pickVisible(document, selector)
          const cleanText = value => text(value)
            .replace(/显示引用文字/g, '')
            .replace(/-?\\s*原始邮件\\s*-?/g, '')
            .replace(/^[ \\t]*[-_]+[ \\t]*$/gm, '')
            .replace(/\\n\\s*\\n/g, '\\n')
            .trim()
          // 多标签共存时隐藏标签的 iframe 仍在 DOM 里，必须取可见的那个，
          // 才能保证正文与上方按同一规则取到的主题、发件人属于同一封邮件。
          const frame = pickVisible(topDoc, 'iframe[id*="_frameBody"]')
          const bodyDoc = frame?.contentDocument || document
          const bodyClone = bodyDoc.body?.cloneNode(true)
          let quotedContent = ''
          if (bodyClone) {
            bodyClone.querySelectorAll('script, style, link, meta, template').forEach(element => element.remove())
            const quotes = []
            const quoteTrigger = bodyClone.querySelector('.nds-quote-trigger')
            if (quoteTrigger) {
              let quoteContent = ''
              let current = quoteTrigger
              while (current) {
                quoteContent += text(current) + '\\n'
                const next = current.nextElementSibling
                current.remove()
                current = next
              }
              if (quoteContent.trim()) quotes.push(quoteContent.trim())
            } else {
              bodyClone.querySelectorAll('blockquote').forEach(element => {
                quotes.push(text(element))
                element.remove()
              })
            }
            quotedContent = [...new Set(quotes.map(value => cleanText(value)).filter(Boolean))].join('\\n\\n')
          }
          const senderEmail = text(find('.ig0.ew0 .nui-addr-email, .nui-addr-email')).replace(/[<>]/g, '')
          // 163 的 ew0 为发件人行，ev0 为收件人行；只从邮件头读取我方身份。
          const recipient = text(find('.ig0.ev0 .nui-addr-name, .ev0 .nui-addr-name'))
          const recipientEmail = text(find('.ig0.ev0 .nui-addr-email, .ev0 .nui-addr-email')).replace(/[<>]/g, '')
          const body = cleanText(bodyClone)
          return JSON.stringify({
            subject: text(find('h1[id*="_h1Subject"], [id$="_h1Subject"]')),
            sender: text(find('.ig0.ew0 .nui-addr-name, .nui-addr-name')),
            senderEmail,
            recipient,
            recipientEmail,
            time: text(find('li.eu0 .hX0, .ig0.eu0 .hX0')),
            body: body.slice(0, 12000),
            quotedContent: quotedContent.slice(0, 12000),
            hasQuote: Boolean(quotedContent),
            messageId: location.href,
          })
        })()`,
        await_promise: true,
        use_main_world: false,
      },
    }).then(result => readBrowserResult(result, 'browser_evaluate'))

    const email = parseEmail(result)
    lastEmail = email

    ctx.traceLog?.info?.(
      `email-reply stage=netease163_read_attempt attempt=${attempt}/${MAX_READ_ATTEMPTS} subject="${email.subject}" sender="${email.sender}" body_len=${email.body?.length || 0}`
    )

    if (!['subject', 'sender', 'body'].every(key => email[key])) {
      ctx.traceLog?.warn?.(`email-reply stage=netease163_read_incomplete attempt=${attempt}/${MAX_READ_ATTEMPTS}`)
      continue
    }

    // 正文稳定性校验：连续两次读取正文一致，才说明 iframe 已切换完成。
    // 父页面主题可能已更新，但 iframe 正文仍是上一封的残留，单靠主题校验会漏过。
    if (lastBody && email.body !== lastBody) {
      ctx.traceLog?.warn?.(
        `email-reply stage=netease163_read_body_unstable attempt=${attempt}/${MAX_READ_ATTEMPTS} prev_len=${lastBody.length} curr_len=${email.body.length}`
      )
      lastBody = email.body
      bodyBecameStable = false
      continue
    }
    if (!lastBody) {
      // 首次读取：先记下正文，再用下一轮确认它已稳定，避免在 iframe 仍在刷新时 optimistic 返回。
      lastBody = email.body
      bodyBecameStable = false
      ctx.traceLog?.info?.(`email-reply stage=netease163_read_first_body attempt=${attempt}/${MAX_READ_ATTEMPTS} body_len=${email.body.length}`)
      continue
    }
    // 连续两次正文一致，认为 iframe 已稳定。
    bodyBecameStable = true

    if (expectedSubjectHint && !subjectMatchesHint(email.subject, expectedSubjectHint)) {
      lastMismatchedSubject = email.subject
      ctx.traceLog?.warn?.(
        `email-reply stage=netease163_read_subject_mismatch attempt=${attempt}/${MAX_READ_ATTEMPTS} expected="${expectedSubjectHint}" actual="${email.subject}"`
      )
      continue
    }

    ctx.traceLog?.info?.(
      `email-reply stage=netease163_read_success attempt=${attempt}/${MAX_READ_ATTEMPTS} subject="${email.subject}"`
    )
    return email
  }

  // 错误优先级：正文不稳定说明页面/iframe 尚未切换完成，此时主题是否匹配都不可信，
  // 必须先报 body_unstable；只有正文已稳定但主题始终不匹配，才报 subject_mismatch。
  if (lastEmail && !bodyBecameStable) {
    throw codedError(
      'netease163_email_body_unstable',
      '邮件正文在多次读取中仍未稳定，页面可能尚未切换完成，请重新定位目标邮件',
    )
  }

  if (lastEmail && expectedSubjectHint && lastMismatchedSubject) {
    throw codedError(
      'netease163_email_subject_mismatch',
      `读取到的邮件主题与目标不一致（期望包含：${expectedSubjectHint}，实际：${lastMismatchedSubject}），页面可能尚未切换完成，请重新定位目标邮件`,
    )
  }

  throw codedError('netease163_email_parse_failed', '未读取到当前 163 邮箱邮件的主题、发送人和正文')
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
function codedError(code, message) { const error = new Error(message); error.code = code; return error }
