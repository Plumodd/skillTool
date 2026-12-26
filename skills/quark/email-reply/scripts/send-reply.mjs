import { currentEmailProvider } from './email-provider.mjs'

// 发信层入口：只调用当前 tab 对应 provider。不同邮箱的 DOM / iframe 层级不同，
// provider 失败必须原样上抛，不能切换到其他站点的定位策略。
export async function sendReply(ctx, request) {
  const content = requireText(request?.content, '缺少回复正文')
  const sourceMessageId = typeof request?.sourceMessageId === 'string' ? request.sourceMessageId.trim() : ''
  const provider = await currentEmailProvider(ctx)
  return provider.send(ctx, { content, sourceMessageId })
}

function requireText(value, message) {
  if (typeof value !== 'string' || !value.trim()) {
    const error = new Error(message)
    error.code = 'invalid_send_request'
    throw error
  }
  return value.trim()
}
