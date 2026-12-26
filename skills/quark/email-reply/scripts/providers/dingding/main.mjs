import { readDingdingEmail } from './read.mjs'
import { sendDingdingReply } from './send.mjs'

// 阿里企业邮箱（mail.alibaba-inc.com）provider 的唯一对外接口。
export const dingdingProvider = {
  read: ctx => readDingdingEmail(ctx),
  send: (ctx, { content, sourceMessageId }) => sendDingdingReply(ctx, content, sourceMessageId),
}
