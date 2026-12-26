// 发送反馈识别的统一片段，注入各 provider 的 browser_evaluate 表达式。
//
// 不能从整页文本匹配“发送失败”“网络异常”“message not sent”：这些词很可能出现在目标
// 邮件正文里（CR 评审实证），那样本次发送即使成功也会被强制降为 unknown，向用户误报
// “发送状态待确认”。这里两层收紧：
// 1. 优先只读 toast / alert / 状态栏 / aria-live 以及本次 composer 容器，不扫描邮件正文；
//    整页文本仅作为召回兜底（部分站点的提示不带语义角色）。
// 2. 两个来源都记录点击前计数，只有点击后同一来源的计数增加才算本次发送的反馈。正文里
//    天然存在的失败词在点击前后计数相同，不会命中；反之点击后新出现的失败 toast 一定命中。
//    两个来源必须各自与自己的点击前计数比较——用兜底文本对比反馈节点文本会互相抵消，
//    让“正文含失败词 + 点击后新增失败 toast”被误判成功（探针实证）。
export const SEND_FEEDBACK_PROBE = String.raw`
  const SEND_FAILURE_WORDS = 'message not sent|could ?n.t send|发送失败|发送出错|发送未成功|网络异常'
  const SEND_SUCCESS_WORDS = 'message sent|邮件已发送|发送成功|发送完成'
  const SEND_FEEDBACK_SELECTOR = '[role="alert"], [role="status"], [aria-live]:not([aria-live="off"]), [class*="toast" i], [class*="notif" i], [class*="tips" i], [class*="msgbox" i], [class*="snackbar" i]'
  const joinSendTexts = values => values.filter(value => value && value.trim()).join(' ').replace(/\s+/g, ' ')
  // 反馈作用域文本：显式反馈节点 + 本次 composer 容器。
  const scopedSendFeedbackText = (docs, scopes) => {
    const parts = []
    for (const doc of docs || []) {
      if (!doc) continue
      try {
        for (const node of doc.querySelectorAll(SEND_FEEDBACK_SELECTOR)) parts.push(node.innerText || node.textContent)
      } catch { /* 选择器不受支持时该来源为空，判定退回整页来源 */ }
    }
    for (const scope of scopes || []) {
      if (!scope) continue
      try { parts.push(scope.innerText || scope.textContent) } catch {}
    }
    return joinSendTexts(parts)
  }
  const pageSendFeedbackText = docs => {
    const parts = []
    for (const doc of docs || []) {
      if (!doc) continue
      try { parts.push(doc.body ? doc.body.innerText : '') } catch {}
    }
    return joinSendTexts(parts)
  }
  const countSendWords = (text, words) => (text.match(new RegExp(words, 'gi')) || []).length
  const countSendFeedback = text => ({ failure: countSendWords(text, SEND_FAILURE_WORDS), success: countSendWords(text, SEND_SUCCESS_WORDS) })
  // docs：要扫描的文档（顶层 document / iframe contentDocument）；scopes：本次 composer 容器。
  const sendFeedbackCounts = (docs, scopes) => ({
    scoped: countSendFeedback(scopedSendFeedbackText(docs, scopes)),
    page: countSendFeedback(pageSendFeedbackText(docs)),
  })
  // 只承认点击后新增的反馈；同一来源计数持平或减少都不算本次发送的结果。
  const sendFeedbackDelta = (before, after) => {
    const at = (counts, source, key) => ((counts && counts[source] && counts[source][key]) || 0)
    const grew = key => at(after, 'scoped', key) > at(before, 'scoped', key)
      || at(after, 'page', key) > at(before, 'page', key)
    return { failure: grew('failure'), success: grew('success') }
  }
`
