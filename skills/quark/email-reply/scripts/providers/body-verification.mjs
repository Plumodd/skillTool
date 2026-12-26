// Provider 在点击发送前无法确认正文完整时，必须统一为同一个可恢复错误码。
// 上层据此只发出一次受控 ToolResult，交接给 Browser Skill 继续处理。
export const EMAIL_REPLY_BODY_VERIFICATION_FAILED = 'email_reply_body_verification_failed'

const BODY_VERIFICATION_REASONS = new Set([
  'body_missing_before_send',
  'body_write_not_verified',
  'body_write_not_verified_after_retry',
])

export function normalizeBodyVerificationFailureCode(defaultCode, reason) {
  return BODY_VERIFICATION_REASONS.has(reason)
    ? EMAIL_REPLY_BODY_VERIFICATION_FAILED
    : defaultCode
}
