import { readGmailEmail } from './read.mjs'
import { sendGmailReply } from './send.mjs'

// Gmail provider 的唯一对外接口。
export const gmailProvider = {
  read: ctx => readGmailEmail(ctx),
  send: (ctx, { content, sourceMessageId }) => sendGmailReply(ctx, content, sourceMessageId),
}
