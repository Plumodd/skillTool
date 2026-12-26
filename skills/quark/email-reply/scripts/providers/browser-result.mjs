export function readBrowserResult(result, action) {
  if (result?.protocol !== 'browser_skill_action_result' || result.version !== 1 || result.action !== action) {
    throw Object.assign(new Error('Invalid browser.execute response'), { code: 'BROWSER_PROTOCOL_INVALID' })
  }
  if (result.ok !== true) {
    const error = new Error(result?.error?.message || 'Browser action failed')
    error.code = result?.error?.code || 'browser_action_failed'
    error.details = { resultEnvelope: result, errorCode: error.code }
    throw error
  }
  const text = (result.content ?? []).filter(block => block.type === 'text').map(block => block.text).join('\n')
  return { ...result, resultForAssistant: text }
}
