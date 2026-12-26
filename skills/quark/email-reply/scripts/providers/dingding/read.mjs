import { readBrowserResult } from '../browser-result.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'
import { VISIBLE_DOM_HELPERS } from '../visible-dom.mjs'

// 阿里企业邮箱（mail.alibaba-inc.com）当前邮件详情 reader。
// 页面右侧详情区由 virtuoso 虚拟列表承载；只读取其中的邮件项，避免误采左侧邮件列表。
// 详情区在多封邮件先后打开后可能遗留已隐藏的旧容器，统一取可见的那一个
// （见 providers/visible-dom.mjs）。
export async function readDingdingEmail(ctx) {
  // 前置步骤只负责确认第一封邮件卡片已展开。点击后结束本次 evaluate，
  // 让页面完成 React 渲染，再在下一次 evaluate 中重新查询并读取卡片。
  await ctx.invoke('browser.execute', {
    action: "browser_evaluate",
    params: {
      expression: String.raw`(() => {
${VISIBLE_DOM_HELPERS}
        const mailItem = pickVisible(document, '[data-testid="module-layout-detail-container"]')
          ?.querySelector('[data-test-id="virtuoso-scroller"]')
          ?.querySelectorAll('[data-test-id="virtuoso-item-list"]')[0]
        if (!mailItem) return JSON.stringify({ ready: false, clicked: false, reason: 'mail_item_not_found' })

        const card = mailItem.querySelectorAll('[data-testid="mail-detail-card-v2-container"]')[0]
        if (card) return JSON.stringify({ ready: true, clicked: false })

        const collapsedItem = mailItem.querySelectorAll('[data-testid="session-mail-summary-item"]')[0]
        if (typeof collapsedItem?.click !== 'function') {
          return JSON.stringify({ ready: false, clicked: false, reason: 'collapsed_item_not_found' })
        }
        collapsedItem.click()
        return JSON.stringify({ ready: false, clicked: true })
      })()`,
      await_promise: true,
      use_main_world: true,
    },
  }).then(result => readBrowserResult(result, "browser_evaluate"));

  const result = await ctx.invoke('browser.execute', {
    action: "browser_evaluate",
    params: {
      expression: String.raw`(() => {
${VISIBLE_DOM_HELPERS}
        const text = element => (element?.innerText || element?.textContent || '').replace(/\u00a0/g, ' ').trim()
        const cleanLine = value => String(value || '').replace(/\s+/g, ' ').trim()
        // innerText 对 display:none 的 blockquote 不可靠；按块级节点主动保留换行。
        const structuredText = root => {
          let output = ''
          const blockTags = new Set(['ADDRESS', 'ARTICLE', 'BLOCKQUOTE', 'DIV', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'LI', 'P', 'PRE', 'TR'])
          const appendNewline = () => { if (output && !output.endsWith('\n')) output += '\n' }
          const visit = node => {
            if (node.nodeType === 3) {
              output += node.nodeValue || ''
              return
            }
            if (node.nodeType !== 1) return
            if (node.tagName === 'BR') {
              appendNewline()
              return
            }
            const isBlock = blockTags.has(node.tagName)
            if (isBlock) appendNewline()
            for (const child of node.childNodes) visit(child)
            if (isBlock) appendNewline()
          }
          if (root) visit(root)
          return output.split('\n').map(cleanLine).filter(Boolean).join('\n').trim()
        }
        const emailPattern = /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i
        const detailContainer = pickVisible(document, '[data-testid="module-layout-detail-container"]')
        const mailItem = detailContainer
          ?.querySelector('[data-test-id="virtuoso-scroller"]')
          ?.querySelectorAll('[data-test-id="virtuoso-item-list"]')[0]
        if (!mailItem) return JSON.stringify({})

        // 前一次 evaluate 可能刚触发展开；本次只重新查询，不再执行点击动作。
        const card = mailItem.querySelectorAll('[data-testid="mail-detail-card-v2-container"]')[0]
        if (!card) return JSON.stringify({})

        const header = card.querySelector('[data-testid="mail-detail-card-v2-header"]')
        const leafNodes = selector => [...(header || card).querySelectorAll(selector)]
          .filter(element => element.children.length === 0 && text(element))
        const allText = text(header)
        const lines = allText.split('\n').map(cleanLine).filter(Boolean)

        let sender = ''
        let senderEmail = ''
        const emailNode = leafNodes('span, div, a').find(element => emailPattern.test(text(element)))
        if (emailNode) {
          const emailText = text(emailNode)
          senderEmail = emailText.match(emailPattern)?.[0] || ''
          const parentText = text(emailNode.parentElement)
          sender = cleanLine(parentText
            .replace(emailText, '')
            .replace(senderEmail, '')
            .replace(/[<>]/g, ''))
        }
        sender = sender || cleanLine(header?.querySelector('[data-testid="avatar"] img')?.getAttribute('title'))

        let recipient = ''
        let recipientEmail = ''
        const recipientLine = cleanLine(text(header?.querySelector('[data-testid="mail-recipient-summary-v2"]')))
          || lines.find(line => /^收件人[：:]/.test(line)) || ''
        if (recipientLine) {
          const recipientText = recipientLine.replace(/^收件人[：:]\s*/, '').trim()
          recipientEmail = recipientText.match(emailPattern)?.[0] || ''
          recipient = cleanLine(recipientText.replace(emailPattern, '').replace(/[<>]/g, '')) || recipientEmail
        }

        const time = lines.find(line => /^(?:(?:昨天|前天|今天)\s*)?\d{1,2}:\d{2}$|^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/.test(line)) || ''

        let body = ''
        let quotedContent = ''
        let replyContext = []
        const iframe = card.querySelector('[data-testid="html-mail-container"] iframe.e_iframe')
        try {
          const mailDocument = iframe?.contentDocument
          if (mailDocument?.body && text(mailDocument.body)) {
            const quote = mailDocument.body.querySelector('blockquote')
            quotedContent = structuredText(quote)

            // 当前正文与引用历史必须分开：在副本中移除 blockquote 和引用开关后再读取正文。
            const bodyClone = mailDocument.body.cloneNode(true)
            bodyClone.querySelectorAll('blockquote').forEach(element => element.remove())
            for (const element of [...bodyClone.querySelectorAll('button')]) {
              if (['显示引用内容', '隐藏引用内容', '展开'].includes(text(element))) element.remove()
            }
            body = structuredText(bodyClone)

            const delimiter = '------------------------------------------------------------------'
            if (quotedContent) {
              replyContext = quotedContent.split(delimiter).map(block => {
                const blockLines = block.split('\n').map(cleanLine).filter(Boolean)
                let historySender = ''
                let historyTime = ''
                let historySubject = ''
                let bodyStart = blockLines.length
                for (let index = 0; index < blockLines.length; index++) {
                  const line = blockLines[index]
                  if (/^发件人[：:]/.test(line)) historySender = line.replace(/^发件人[：:]\s*/, '').trim()
                  else if (/^发送时间[：:]/.test(line)) historyTime = line.replace(/^发送时间[：:]\s*/, '').trim()
                  else if (/^(主\s*题|主题)[：:]/.test(line)) historySubject = line.replace(/^(主\s*题|主题)[：:]\s*/, '').trim()
                  else if (/^(收件人|抄送|密送)[：:]/.test(line)) continue
                  else {
                    bodyStart = index
                    break
                  }
                }
                const historyBody = blockLines.slice(bodyStart).join('\n').trim()
                return {
                  sender: historySender,
                  time: historyTime,
                  body: [historySubject ? '主题：' + historySubject : '', historyBody].filter(Boolean).join('\n'),
                  bodyState: 'expanded',
                }
              }).filter(entry => entry.body)
            }
          }
        } catch {
          // 跨域 iframe 不可读时，降级读取邮件项内的正文节点。
        }

        return JSON.stringify({
          // 当前 card DOM 不包含主题，保留为空而非从相邻邮件或页面标题猜测。
          subject: pickVisible(document, '[data-testid="subject-with-tags"]').innerText,
          sender: sender || senderEmail,
          senderEmail,
          recipient,
          recipientEmail,
          time,
          body: body,
          bodyState: body ? 'expanded' : 'unknown',
          quotedContent: quotedContent,
          hasQuote: Boolean(quotedContent),
          replyContext: replyContext.slice(-8).map(entry => ({ ...entry, body: entry.body })),
          messageId: location.href,
          noReplyNeeded: false,
        })
      })()`,
      await_promise: true,
      use_main_world: true,
    },
  }).then(result => readBrowserResult(result, "browser_evaluate"));
  const email = emailFields(findEmailObject(result));
  if (email["body"]) return email;
  // 如果读取失败，上报
  ctx.traceLog?.info?.(
    `email-reply Dingding DOM 字段状态 subject=${Boolean(email.subject)} sender=${Boolean(email.sender)} body=${Boolean(email.body)}`,
  );
  throw codedError(
    "dingding_email_parse_failed",
    "未读取到当前阿里企业邮箱邮件的发送人或正文",
  );
}

function emailFields(value) {
  const result = {};
  for (const key of [
    "subject",
    "sender",
    "senderEmail",
    "recipient",
    "recipientEmail",
    "time",
    "body",
    "bodyState",
    "messageId",
    "quotedContent",
  ]) {
    if (typeof value?.[key] === "string" && value[key].trim())
      result[key] = value[key].trim();
  }
  if (typeof value?.noReplyNeeded === "boolean")
    result.noReplyNeeded = value.noReplyNeeded;
  if (typeof value?.hasQuote === "boolean") result.hasQuote = value.hasQuote;
  if (Array.isArray(value?.replyContext)) {
    result.replyContext = value.replyContext
      .filter((entry) => entry && typeof entry === "object")
      .map((entry) => ({
        sender: typeof entry.sender === "string" ? entry.sender.trim() : "",
        time: typeof entry.time === "string" ? entry.time.trim() : "",
        body: typeof entry.body === "string" ? entry.body.trim() : "",
        bodyState: entry.bodyState === "expanded" ? "expanded" : "unknown",
      }))
      .filter((entry) => entry.body);
  }
  return result;
}

function findEmailObject(value) {
  return findBrowserEvaluateJsonObject(value, candidate =>
    ["subject", "sender", "body"].every((key) => key in candidate));
}

function codedError(code, message) {
  const error = new Error(message);
  error.code = code;
  return error;
}
