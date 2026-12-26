import { currentEmailProvider } from './email-provider.mjs'

// 读信层唯一出口。Provider 可以按各平台 DOM 特征采集字段，但后续起草、确认和发送
// 只消费这里定义的统一邮件结构，不能感知 Gmail / QQ 等平台差异。
export async function readEmail(ctx) {
  const provider = await currentEmailProvider(ctx)
  return normalizeEmail(await provider.read(ctx))
}

function normalizeEmail(value) {
  const text = field => typeof field === 'string' ? field.trim() : ''
  const normalizeCandidate = candidate => {
    const quotedContent = text(candidate?.quotedContent)
    return {
      sender: text(candidate?.sender),
      senderEmail: text(candidate?.senderEmail),
      recipient: text(candidate?.recipient),
      recipientEmail: text(candidate?.recipientEmail),
      time: text(candidate?.time),
      body: text(candidate?.body),
      bodyState: ['expanded', 'collapsed'].includes(candidate?.bodyState) ? candidate.bodyState : 'unknown',
      quotedContent,
      hasQuote: typeof candidate?.hasQuote === 'boolean' ? candidate.hasQuote : Boolean(quotedContent),
      messageId: text(candidate?.messageId),
    }
  }
  const quotedContent = text(value?.quotedContent)
  const replyCandidates = Array.isArray(value?.replyCandidates) ? value.replyCandidates.map(normalizeCandidate) : []
  const replyContext = Array.isArray(value?.replyContext)
    ? value.replyContext.map(normalizeCandidate)
    : replyCandidates.map(candidate => ({ ...candidate }))
  return {
    subject: text(value?.subject),
    sender: text(value?.sender),
    senderEmail: text(value?.senderEmail),
    recipient: text(value?.recipient),
    recipientEmail: text(value?.recipientEmail),
    time: text(value?.time),
    body: text(value?.body),
    bodyState: ['expanded', 'collapsed'].includes(value?.bodyState) ? value.bodyState : 'unknown',
    quotedContent,
    hasQuote: typeof value?.hasQuote === 'boolean' ? value.hasQuote : Boolean(quotedContent),
    messageId: text(value?.messageId),
    noReplyNeeded: value?.noReplyNeeded === true,
    replyCandidates,
    replyContext,
  }
}
