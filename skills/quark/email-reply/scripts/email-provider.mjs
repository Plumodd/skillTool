import { resolveEmailPlatform } from './email-platform.mjs'

// 按当前 tab 的站点懒加载 provider。任一未选中 provider 的语法或依赖问题，不能
// 阻断当前站点的邮件处理。
export async function currentEmailProvider(ctx) {
  const platform = resolveEmailPlatform(ctx)
  if (platform === 'dingding') return (await import('./providers/dingding/main.mjs')).dingdingProvider
  if (platform === 'qq') return (await import('./providers/qq/main.mjs')).qqProvider
  if (platform === 'netease163') return (await import('./providers/netease163/main.mjs')).netease163Provider
  if (platform === 'wecom') return (await import('./providers/wecom/main.mjs')).wecomProvider
  return (await import('./providers/gmail/main.mjs')).gmailProvider
}
