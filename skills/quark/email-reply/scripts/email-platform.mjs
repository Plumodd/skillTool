// 每个业务层都从这里按当前 tab URL 选择站点实现，避免把站点判断泄漏到调用方。
export function resolveEmailPlatform(ctx) {
  const url = currentTabUrl(ctx)
  let host = ''
  try { host = new URL(url).hostname.toLowerCase() } catch {}
  if (host === 'mail.google.com') return 'gmail'
  if (host === 'mail.alibaba-inc.com') return 'dingding'
  if (host === 'exmail.qq.com' || host.endsWith('.exmail.qq.com')) return 'wecom'
  if (host === 'mail.qq.com' || host === 'wx.mail.qq.com' || host.endsWith('.mail.qq.com')) return 'qq'
  if (host === 'mail.163.com' || host === 'email.163.com' || host.endsWith('.163.com')) return 'netease163'
  throw codedError('unsupported_email_provider', `当前页面不支持邮件回复：${url || '未获取到当前 tab URL'}`)
}

export function currentTabUrl(ctx) {
  const runtime = ctx?.runtime ?? {}
  const candidates = [
    runtime?.page?.url,
    runtime?.page?.currentUrl,
    runtime?.currentUrl,
    runtime?.url,
  ]
  return candidates.find(value => typeof value === 'string' && value.trim())?.trim() ?? ''
}

/** 仅用于 Script Skill 调试日志：保留站点归属，不泄露邮件路径、查询串或正文。 */
export function describeEmailPage(ctx) {
  const url = currentTabUrl(ctx)
  try {
    return { hasUrl: Boolean(url), host: new URL(url).hostname.toLowerCase() || 'unknown' }
  } catch {
    return { hasUrl: Boolean(url), host: 'invalid_or_missing' }
  }
}

function codedError(code, message) {
  const error = new Error(message)
  error.code = code
  return error
}
