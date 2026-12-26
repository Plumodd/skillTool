import { readWecomEmail } from './read.mjs'
import { sendWecomReply } from './send.mjs'

// 企业微信邮箱（exmail.qq.com）provider 的唯一对外接口。
export const wecomProvider = {
  read: ctx => readWecomEmail(ctx),
  send: (ctx, { content, sourceMessageId }) => sendWecomReply(ctx, content, sourceMessageId),
}
