import { readBrowserResult } from '../browser-result.mjs'
import { findBrowserEvaluateJsonObject } from '../../browser-evaluate-result.mjs'
// 网易标准版回复按钮和编辑器都依赖其 nui / iframe DOM；实现与已验证的页面脚本保持一致。
import { renderEmailBody } from '../../email-rich-text.mjs'
import { SEND_FEEDBACK_PROBE } from '../send-feedback.mjs'
import { SEND_CONFIRM_POLL } from '../send-confirmation.mjs'
import { VISIBLE_DOM_HELPERS } from '../visible-dom.mjs'
import {
  EMAIL_REPLY_BODY_VERIFICATION_FAILED,
  normalizeBodyVerificationFailureCode,
} from '../body-verification.mjs'

export async function sendNetease163Reply(ctx, reply, _sourceMessageId = '') {
  const rendered = renderEmailBody(reply)
  await action(ctx, `
${VISIBLE_DOM_HELPERS}
    // 必须在可见容器内取回复按钮。163 是多标签阅读页，旧邮件整棵 DOM（连带它自己的
    // 回复按钮）仍留在页面里只是被隐藏，裸 find 按文档顺序会稳定命中**最早打开的那封**，
    // 于是批量逐封回复时每一封都回到同一封邮件上（真机实测：读信读对了三封，三封回复却全挂
    // 在第一封上）。read 侧已用 pickVisible 修掉同一根因，这里是配套的另一半。
    const buttons = pickVisibleAll(document, '.nui-btn, .nui-btn-text, span, [role="button"]')
    const button = buttons.find(element => (element.innerText || '').trim() === '回复全部' || element.getAttribute('title') === '回复全部')
      || buttons.find(element => (element.innerText || '').trim() === '回复' || element.getAttribute('title') === '回复')
    if (!(button instanceof HTMLElement)) return JSON.stringify({ ok: false, reason: 'reply_button_not_found' })
    button.click()
    return JSON.stringify({ ok: true })
  `, 'netease163_reply_click_failed')
  await waitForNetease163Composer(ctx)
  // 回复框创建后，163 可能继续异步回填原邮件引用。不能以“已有引用”为前提：
  // 空白回复框同样要等待 DOM 稳定，避免后续回填把刚插入的回复并入引用内容。
  await waitForNetease163EditorStable(ctx)
  await action(ctx, netease163WriteExpression(reply, false), 'netease163_reply_type_failed')
  // 163 框架在编辑器组件挂载完成时会整体重渲染 iframe body，把写入时尚未挂载的
  // 临时 body 清掉（真机实测：同步自检通过后 1 秒内正文消失）。写入后必须延迟
  // 复检；被清时在框架就绪后重写一次，仍未生效才报错走 fallback——此时尚未点击
  // 发送，重试安全。
  if (!(await confirmNetease163BodyStable(ctx, rendered.verificationText, 200))) {
    await action(ctx, netease163WriteExpression(reply, true), 'netease163_reply_rewrite_failed')
    if (!(await confirmNetease163BodyStable(ctx, rendered.verificationText, 200))) {
      throw codedError(EMAIL_REPLY_BODY_VERIFICATION_FAILED, '163 邮箱编辑器两次写入后正文仍未稳定，已跳过发送')
    }
  }
  // 通过页面的实际“发送”按钮提交。合成 Ctrl/Cmd+Enter 只能说明事件已派发，
  // 不能说明网易邮箱已接收并发送邮件。
  const sendAction = await action(ctx, `
    const normalize = value => (value || '').replace(/\\s+/g, '')
    // 与写入自检同一基准：比对渲染后的纯文本，不能拿含 Markdown 标记的原始回复。
    const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
    const visible = element => {
      const style = getComputedStyle(element)
      const rect = element.getBoundingClientRect()
      return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0
    }
    ${SEND_FEEDBACK_PROBE}
    return new Promise(resolve => {
      const startedAt = Date.now()
      const attempt = () => {
        // 最后一道防线：点发送前确认正文仍在编辑器中（定位逻辑与写入表达式一致），
        // 写入被框架异步清掉或未生效时绝不点击发送，否则会发出空正文邮件。
        const iframe = document.querySelector('iframe.APP-editor-iframe') || document.querySelector('iframe[id*="editor"]')
        if (!iframe) return resolve(JSON.stringify({ ok: false, reason: 'editor_iframe_not_found_before_send' }))
        const editor = iframe.contentDocument?.body
        if (!editor) return resolve(JSON.stringify({ ok: false, reason: 'editor_iframe_body_not_ready_before_send' }))
        const currentBody = normalize(editor.innerText)
        if (expectedReply && !currentBody.includes(expectedReply)) return resolve(JSON.stringify({ ok: false, reason: 'body_missing_before_send' }))
        const buttons = [...document.querySelectorAll('.nui-mainBtn, .nui-btn, .nui-btn-text, button, [role="button"], input[type="button"], input[type="submit"], a, span, b')]
        const button = buttons.find(element => visible(element) && (normalize(element.innerText) === '发送' || normalize(element.getAttribute('title')) === '发送'))
        if (button instanceof HTMLElement) {
          // 验证是独立的 evaluate 调用，点击前的反馈计数随本次结果回传，再注入到验证表达式；
          // 邮件正文里的失败词由此被排除在本次发送反馈之外。
          const feedbackBefore = sendFeedbackCounts([document], [])
          button.click()
          return resolve(JSON.stringify({ ok: true, feedbackBefore }))
        }
        // 全屏回复页的发送按钮渲染有时滞；找不到时轮询最多 2 秒再判失败
        // （真机实测第二次进入回复页即败于该时序）。空白归一化兼容「发 送」等排版。
        if (Date.now() - startedAt >= 2_000) return resolve(JSON.stringify({ ok: false, reason: 'send_button_not_found' }))
        setTimeout(attempt, 200)
      }
      attempt()
    })
  `, 'netease163_send_failed')
  return verifyNetease163Sent(ctx, sendAction?.feedbackBefore)
}

/**
 * 写入表达式：首次写入与框架就绪后的重写共用。
 *
 * `clearFirst`（重写轮）**不清空编辑器**，而是恢复首轮写入前的原始快照。163 会把自动签名和
 * 原邮件引用回填进回复编辑器，`selectAll+delete` / `innerHTML=''` 会把它们一并删掉，发出的
 * 邮件只剩新回复正文（CR 29476956 评审 P2）。恢复快照同时抹掉上一轮写入的残留，
 * 一步解决“内容叠加”与“签名/引用丢失”两件事。
 *
 * 顺带修掉的第二个缺陷：`beforeHtml` 原本在清空**之后**才捕获，于是重写轮里
 * “execCommand 未生效就回滚”只能回滚到空白，回滚机制自身失效。改成先恢复再捕获后，
 * 两轮的 `beforeHtml` 都是含签名与引用的原始态。
 *
 * 快照存在**主文档** window 上（编辑器 iframe 会被框架整体重渲染，存在 iframe 里会丢）。
 * 首轮总是覆盖写入，避免同一页面二次回复时恢复上一封邮件的引用；重写轮消费后即删除，
 * 不在长驻页面上留住这份可能很大的 HTML。
 */
const NETEASE163_PRISTINE_BODY_KEY = '__qwenAgentNetease163PristineBody'

// 导出仅供单测在 happy-dom 里真跑两轮写入，断言签名与引用不被重写轮清掉。
// 生产路径只经 action(ctx, netease163WriteExpression(...)) 使用。
export function netease163WriteExpression(reply, clearFirst) {
  const rendered = renderEmailBody(reply)
  return `
    // 标准版 163 的正文编辑器是 APP-editor-iframe 内的 body；仅扫描主文档会误报找不到编辑器。
    const iframe = document.querySelector('iframe.APP-editor-iframe') || document.querySelector('iframe[id*="editor"]')
    if (!iframe) return JSON.stringify({ ok: false, reason: 'editor_iframe_not_found' })
    const editorDoc = iframe.contentDocument
    const editor = editorDoc?.body
    if (!editor) return JSON.stringify({ ok: false, reason: 'editor_iframe_body_not_ready' })
    const text = ${JSON.stringify(rendered.text)}
    const html = ${JSON.stringify(rendered.html)}
    const normalize = value => (value || '').replace(/\\s+/g, '')
    // 复检基准取剥离过 Markdown 标记与列表符号的文本：编辑器里是渲染后的富文本，
    // 拿原始 Markdown 比对会把「**加粗**」「1. 列表」误判成正文丢失。
    const expectedReply = normalize(${JSON.stringify(rendered.verificationText)})
    const verifyWritten = () => expectedReply === '' || normalize(editor.innerText).includes(expectedReply)
    editor.focus()
    let needsRetry = false
    {
      ${clearFirst ? `
      // 框架挂载后重写：恢复首轮写入前的原始态。它既抹掉上一轮残留的旧正文（避免叠加），
      // 又把 163 回填的自动签名和原邮件引用留住——清空整个 body 会把它们一起删掉。
      const pristineBody = window[${JSON.stringify(NETEASE163_PRISTINE_BODY_KEY)}]
      if (typeof pristineBody === 'string') {
        editor.innerHTML = pristineBody
        delete window[${JSON.stringify(NETEASE163_PRISTINE_BODY_KEY)}]
      } else if (editorDoc.queryCommandSupported?.('selectAll')) {
        // 拿不到快照（首轮没走到写入点、或 iframe 已换 window）才退回清空：
        // 宁可丢引用也不能让正文叠加成两份。
        editorDoc.execCommand('selectAll')
        editorDoc.execCommand('delete')
      } else {
        editor.innerHTML = ''
      }
      ` : `
      // 首轮：先把写入前的编辑器原样存下（含签名与原邮件引用），供重写轮恢复。
      // 总是覆盖，避免同一页面二次回复时恢复上一封的引用。
      window[${JSON.stringify(NETEASE163_PRISTINE_BODY_KEY)}] = editor.innerHTML
      `}
      // 163 的编辑器框架不感知 innerHTML 直改的正文（真机实测：写入 ok 但点发送后发出空邮件）。
      // 首选 execCommand('insertHTML') 走浏览器原生编辑管线，框架才能收到真实 input 事件；
      // 写入内容统一是渲染后的 HTML，加粗与列表在 163 上不降级成纯文本。
      const beforeHtml = editor.innerHTML
      const selection = editorDoc.getSelection()
      if (selection && editorDoc.queryCommandSupported?.('insertHTML')) {
        const range = editorDoc.createRange()
        range.setStart(editor, 0)
        range.collapse(true)
        selection.removeAllRanges()
        selection.addRange(range)
        // 末尾两个空行与 163 回填的签名、引用分隔，排版对齐 innerHTML 方案。
        editorDoc.execCommand('insertHTML', false, html + '<br><br>')
      }
      if (!verifyWritten()) {
        // execCommand 未生效（或部分生效）时回滚到写入前快照，再退回 DOM 直改 + 规范
        // InputEvent（带 inputType/data），与 QQ 邮箱写入策略一致，避免部分写入导致正文重复。
        editor.innerHTML = beforeHtml
        editor.innerHTML = html + '<br><br>' + editor.innerHTML
      }
      // 首次即时读回失败不能直接退出；外层会等待 163 重渲染完成，在同一
      // composer 中恢复快照并重写一次，再由延迟复检作最终裁决。
      needsRetry = !verifyWritten()
      // execCommand('insertHTML') 在部分 163 运行时只改变 iframe 的 DOM，未必让
      // 邮件组件同步其待发送正文；这会造成“编辑器看得到、实际发出空邮件”。无论
      // 首选路径还是 DOM 回退路径，都显式通知编辑器状态已变更，再由后续稳定复检
      // 确认正文没有被异步渲染抹掉。
      editor.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: text }))
      editor.dispatchEvent(new InputEvent('change', { bubbles: true, inputType: 'insertText', data: text }))
      // 163 的 AI 写信占位层有时不会随 input 自动收起，必须在编辑器文档中显式隐藏。
      ;[...editorDoc.querySelectorAll('*')]
        .filter(element => element !== editor && !element.contains(editor) && /AI助理|写信体验/.test(element.innerText || element.textContent || ''))
        .forEach(element => { element.style.display = 'none' })
    }
    return JSON.stringify({ ok: true, needsRetry })
  `
}

// 延迟复检正文是否仍在编辑器中：等待 waitMs 后按与写入一致的定位读回，
// 覆盖“同步自检通过但框架异步重渲染清空”的时序。
// verificationText 必须是渲染后的纯文本（renderEmailBody().verificationText）：
// 编辑器里是富文本，拿原始 Markdown 比对会误判成正文丢失。
async function confirmNetease163BodyStable(ctx, verificationText, waitMs) {
  const result = await ctx.invoke('browser.execute', {
    action: 'browser_evaluate',
    params: {
      expression: `(() => new Promise(resolve => setTimeout(() => {
        const iframe = document.querySelector('iframe.APP-editor-iframe') || document.querySelector('iframe[id*="editor"]')
        const editor = iframe?.contentDocument?.body
        const normalize = value => (value || '').replace(/\\s+/g, '')
        const expectedReply = normalize(${JSON.stringify(verificationText)})
        const currentBody = normalize(editor?.innerText)
        resolve(JSON.stringify({ ok: expectedReply === '' || currentBody.includes(expectedReply), reason: currentBody.includes(expectedReply) ? undefined : 'body_missing_before_send' }))
      }, ${waitMs})))()`,
      await_promise: true,
      use_main_world: false,
    },
  }).then(result => readBrowserResult(result, 'browser_evaluate'))
  return parseAction(result)?.ok === true
}

async function waitForNetease163Composer(ctx) {
  const result = await ctx.invoke('browser.execute', {
    action: 'browser_evaluate',
    params: {
      expression: `(() => new Promise(resolve => {
        const startedAt = Date.now()
        const ready = () => Boolean((document.querySelector('iframe.APP-editor-iframe') || document.querySelector('iframe[id*="editor"]'))?.contentDocument?.body)
        const poll = () => {
          if (ready()) return resolve(JSON.stringify({ ok: true }))
          // iframe 骨架先于编辑器框架组件出现，过早 ready 会把正文写进随后被整体
          // 重渲染清掉的临时 body；这里只放宽等待，真正的挂载判定交给写入后复检。
          if (Date.now() - startedAt >= 1_200) return resolve(JSON.stringify({ ok: false, reason: 'composer_not_ready' }))
          setTimeout(poll, 100)
        }
        // 点击回复后网易会先创建 iframe；首轮检查也延后 100ms，避免读取旧阅读页 DOM。
        setTimeout(poll, 100)
      }))()`,
      await_promise: true,
      use_main_world: false,
    },
  }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const action = parseAction(result)
  if (action?.ok !== true) throw codedError('netease163_composer_not_ready', action?.reason || '163 邮箱回复编辑器未就绪')
}

async function waitForNetease163EditorStable(ctx) {
  const result = await ctx.invoke('browser.execute', {
    action: 'browser_evaluate',
    params: {
      expression: `(() => new Promise(resolve => {
        const startedAt = Date.now()
        const timeout = 1_500
        const settleDelay = 200
        const stableFor = 180
        const getEditor = () => {
          const iframe = document.querySelector('iframe.APP-editor-iframe') || document.querySelector('iframe[id*="editor"]')
          const frameBody = iframe?.contentDocument?.body
          return frameBody || null
        }
        const signature = editor => editor instanceof HTMLTextAreaElement ? editor.value : editor?.innerHTML || ''
        let previous = ''
        let stableSince = 0
        let hasObservation = false
        const poll = () => {
          const editor = getEditor()
          if (!editor) {
            if (Date.now() - startedAt >= timeout) return resolve(JSON.stringify({ ok: false, reason: 'composer_not_ready' }))
            return setTimeout(poll, 50)
          }
          const now = Date.now()
          const current = signature(editor)
          if (!hasObservation || current !== previous) {
            hasObservation = true
            previous = current
            stableSince = now
          } else if (now - stableSince >= stableFor) {
            return resolve(JSON.stringify({ ok: true }))
          }
          if (now - startedAt >= timeout) return resolve(JSON.stringify({ ok: true, timedOut: true }))
          setTimeout(poll, 50)
        }
        // 无论是否存在引用，都先留出 163 初始化/回填窗口，再判断编辑器是否稳定。
        setTimeout(poll, settleDelay)
      }))()`,
      await_promise: true,
      use_main_world: false,
    },
  }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const action = parseAction(result)
  if (action?.ok !== true) throw codedError('netease163_composer_not_stable', action?.reason || '163 邮箱回复编辑器未完成初始化')
}

// 白屏路由会让编辑器消失，因此不能只以“编辑器已关闭”判断成功；必须同时存在
// 发送成功反馈，或已回到仍有正文的健康邮件页。未确认时不能当作失败抛错转
// Browser fallback——那会让下游在已点击过发送的页面上再次操作，存在重复发信风险；
// 与 Gmail/阿里企业邮箱/企业微信邮箱一致，交回 unknown 状态，由上层提示人工核验。
//
// 判据必须轮询而非单次快照：163 点发送后要等网络往返再退出 compose 路由，200ms 内
// 编辑器一定还在（真机实测连续 6 次全部误判未确认，URL 那时还停在 compose）。
async function verifyNetease163Sent(ctx, feedbackBefore) {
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
          // 出现失败反馈时不能按「编辑器已关闭 + 页面健康」判成功——发送被服务端拒绝
          // 也会关闭编辑器（真机实测发出空邮件仍被误判 sent 的教训）。失败立即定论。
          if (feedback.failure) return { status: 'unknown', reason: 'send_failure_feedback' }
          if (feedback.success) return { status: 'sent' }
          const pageText = (document.body?.innerText || '').replace(/\\s+/g, '')
          const hasHealthyMailPage = pageText.length > 20 && /收件箱|写信|邮件|回复|主题/.test(pageText)
          const hasVisibleComposer = [...document.querySelectorAll('iframe.APP-editor-iframe, iframe[id*="editor"]')]
            .some(element => visible(element))
          if (!hasVisibleComposer && hasHealthyMailPage) return { status: 'sent' }
          if (!final) return null
          return { status: 'unknown', reason: hasHealthyMailPage ? 'send_not_confirmed' : 'page_not_healthy_after_send' }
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

async function action(ctx, body, code) {
  const result = await ctx.invoke('browser.execute', { action: 'browser_evaluate', params: { expression: `(() => {${body}})()`, await_promise: true, use_main_world: false } }).then(result => readBrowserResult(result, 'browser_evaluate'))
  const parsed = parseAction(result)
  if (parsed?.ok !== true) throw codedError(
    normalizeBodyVerificationFailureCode(code, parsed?.reason),
    parsed?.reason || '163 邮箱页面操作未完成',
  )
  return parsed
}

function parseAction(result) {
  return findBrowserEvaluateJsonObject(result, value => typeof value.ok === 'boolean')
}

function codedError(code, message) { const error = new Error(message); error.code = code; return error }
