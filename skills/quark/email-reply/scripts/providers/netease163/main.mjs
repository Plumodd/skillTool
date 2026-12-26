import { readNetease163Email } from './read.mjs'
import { sendNetease163Reply } from './send.mjs'

export const netease163Provider = {
  read: ctx => readNetease163Email(ctx),
  send: (ctx, { content, sourceMessageId }) => sendNetease163Reply(ctx, content, sourceMessageId),
}
