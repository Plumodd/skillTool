import { readQqEmail } from './read.mjs'
import { sendQqReply } from './send.mjs'

// QQ 邮箱 provider 的唯一对外接口。
export const qqProvider = {
  read: ctx => readQqEmail(ctx),
  send: (ctx, { content, sourceMessageId }) => sendQqReply(ctx, content, sourceMessageId),
}
