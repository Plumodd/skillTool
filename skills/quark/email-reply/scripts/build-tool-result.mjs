import { updateStatus } from './progress.mjs'
import { withResultEmitTrace } from './trace-context.mjs'
// stdout 只返回稳定业务终态；业务细节写入 trace。
import { EMAIL_REPLY_BODY_VERIFICATION_FAILED } from './providers/body-verification.mjs'

export async function writeResult(text, { businessOutcome = 'success' } = {}) {
  if (businessOutcome !== 'success') process.exitCode = 1
  await new Promise((resolve, reject) => process.stdout.write(String(text) + '\n', error => error ? reject(error) : resolve()))
}

// 普通选信交接的统一措辞：未激活 browser 技能时先调用它，已激活时继续现有 BrowserUse；
// 先按候选集与目标回验规则选信进详情，再回到邮件回复技能并原样传递用户回复要求。
// 只保留“未发送”事实与原始回复要求，不带入邮件正文或原始错误；与 browser 技能元数据、SKILL.md 一致。
const SELECTION_HANDOFF = '若当前请求尚未激活 browser 技能，先调用 browser 技能；已激活时继续用现有 BrowserUse。按候选集与目标回验规则在当前邮箱中定位并打开用户指定的目标邮件详情页，确认详情页已加载且主题、发件人与候选一致后，再重新调用邮件回复技能，并原样传递用户的回复要求。'

export async function emitSentResult(ctx) {
  await emitResult(ctx, '邮件回复已发送', 'success')
}

export async function emitSkippedResult(ctx, { reason }) {
  const timedOut = reason === 'timeout'
  const latestMessageIsOurs = reason === 'latest_message_is_ours'
  const userSkipped = reason === 'user_skipped'
  await emitResult(
    ctx,
    timedOut ? '用户超时未选择，中止任务' : latestMessageIsOurs ? '最新一封邮件为我方已发送邮件，本次无需回复。' : userSkipped ? '用户选择终止回复。只回复用户：任务已结束。' : '直接回复用户：任务已结束。',
    latestMessageIsOurs ? 'success' : 'cancelled',
  )
}

// 读信失败时，Script Skill 不能再安全地起草或发送。以稳定文本交回主模型，
// 由它调用 BrowserUse 在当前页面继续完成原始任务。
export async function emitReadFailedResult(ctx, { platform, error }) {
  ctx.traceLog.info(`email-reply result=failed platform=${platform} provider_error=${typeof error?.code === 'string' ? error.code : 'unknown'}`)
  // Bash ToolResult 只向模型透传文本。这是一个受控 handoff：当前页面不具备
  // email-reply 的详情页前置条件时，必须先让 BrowserUse 完成选信和进详情。
  // 不要改为 JSON 或带入邮件正文等敏感上下文。
  await emitTerminalResult(ctx, `邮件回复技能无法在当前页面稳定读取邮件正文或目标邮件 ID，邮件未发送。下一步必须先选信：${SELECTION_HANDOFF}不得在当前页面直接重试邮件回复技能，也不得直接发送邮件。`, 'failure')
}

// Script Skill 启动时没有收到页面 URL，说明浏览器事实尚未交接到当前执行。
// 这不是“不支持的邮箱”，必须由 BrowserUse 先定位并打开目标详情页，再回到本技能。
export async function emitMissingPageContextResult(ctx) {
  ctx.traceLog.info('email-reply result=needs_browser_page_context')
  await emitTerminalResult(ctx, `邮件回复技能尚未获得当前邮件页面上下文，邮件未发送。下一步必须先选信：${SELECTION_HANDOFF}不得在缺少页面上下文时直接重试邮件回复技能，也不得直接发送邮件。`, 'failure')
}

// 点击发送已发生但页面未在限定时间内给出确定反馈时，绝不能自动重发。
export async function emitSendUnknownResult(ctx, { platform }) {
  ctx.traceLog.info(`email-reply result=send_status_unknown platform=${platform}`)
  await emitTerminalResult(ctx, '已点击发送，但页面暂未确认邮件是否已发出。为避免重复发送，系统不会自动重试；请先在当前线程或“已发送”中核验。', 'failure')
}

export async function emitCommandFailedResult(ctx, error) {
  const code = typeof error?.code === 'string' ? error.code : 'email_reply_failed'
  const text = code === 'no_reply_needed'
    ? '最新一封邮件为我方已发送邮件，本次无需回复。'
    : code === 'invalid_input'
      ? '邮件回复请求格式不正确，邮件未发送。'
      : '邮件回复暂时无法完成，邮件未发送。请稍后重试。'
  await emitTerminalResult(ctx, text, 'failure')
}

/** 详情已就绪但脚本本身不可恢复失败时，交给同一 Query 中的 BrowserUse 继续处理。 */
export async function emitBrowserFallbackResult(ctx, { platform, error }) {
  const code = typeof error?.code === 'string' ? error.code : 'email_reply_failed'
  ctx.traceLog.info(`email-reply result=fallback platform=${platform} provider_error=${code}`)
  const replyContent = typeof error?.replyContent === 'string' ? error.replyContent.trim() : ''
  // 正文两次写入后仍无法在点击前读回，发送按钮尚未点击。这一类失败必须把
  // 已审核的草稿交给 BrowserUse，并强制它在真正发送前重新向用户确认。
  if (replyContent && code === EMAIL_REPLY_BODY_VERIFICATION_FAILED) {
    await emitTerminalResult(ctx, `[EMAIL_REPLY_BROWSER_FALLBACK] 无法确认回复内容已稳定写入编辑区，邮件未发送。要回复的邮件内容如下：\n\n${replyContent}\n\n下一步必须调用 BrowserUse：在当前已打开的邮件详情页，将以上内容写入回复区；写入后检查回复区至少包含这段内容，再向用户展示并征求明确的“发送”确认。只有用户确认后才可点击发送。不得重试邮件回复技能。`, 'failure')
    return
  }
  if (code === 'unsupported_email_provider') {
    await emitTerminalResult(ctx, '邮件回复技能不支持当前邮件场景，邮件未发送。下一步必须调用 BrowserUse，在当前页面根据用户原始回复要求继续执行；不得重试邮件回复技能。', 'failure')
    return
  }
  await emitTerminalResult(ctx, '[EMAIL_REPLY_BROWSER_FALLBACK] 邮件回复技能暂时无法继续处理当前邮件，邮件未发送。必须调用 BrowserUse，在当前已打开的邮件详情页根据用户原始回复要求继续执行；发送前仍须向用户展示草稿并征求明确确认。不得重试邮件回复技能。', 'failure')
}

/**
 * 批量回复：本技能不支持，但**不是死胡同** —— 交回 BrowserUse 按通用邮件场景逐封编排。
 *
 * 职责边界：email-reply 只回复当前打开的一封；「多封」的选信、进详情、维护任务清单、
 * 回到列表由 BrowserUse 负责。本终态因此要把控制权交出去，而不是让模型停手。
 *
 * 旧文案的结尾是「不要调用任何工具继续尝试批量回复」——它让模型停止一切工具调用，等于把
 * 批量请求判成用户的错，与「批量走 BrowserUse」的分工直接冲突。改成交接后仍**不起草、
 * 不发送**：本次没有任何邮件被动过，交出去的只是编排权。
 *
 * 刻意不带 `[EMAIL_REPLY_BROWSER_FALLBACK]` 标记：那个标记专指「详情页已就绪、本技能不可
 * 恢复失败」。批量请求仍由 BrowserUse 逐封编排，两者不能混。
 */
export async function emitUnsupportedResult(ctx, { platform, reason }) {
  ctx.traceLog.info(`email-reply result=unsupported platform=${platform} reason=${reason}`)
  await emitTerminalResult(ctx, '该请求要求回复多封邮件，而邮件回复技能只处理当前打开的一封，本次未起草、未发送任何邮件。下一步先交给 browser 逐封编排：若当前请求尚未激活 browser 技能，先调用 browser 技能；已激活时继续用现有 BrowserUse。按通用邮件场景先总览目标邮件并建立逐封任务清单，再对每一封「按候选集与目标回验规则打开详情页 → 调用邮件回复技能完成该封 → 回到列表推进下一封」。不要把多封要求整段传给邮件回复技能，每次只传该封自己的回复要求。', 'failure')
}

async function emitResult(ctx, summary, businessOutcome) {
  await emitTerminalResult(ctx, summary, businessOutcome)
}

async function emitTerminalResult(ctx, text, businessOutcome) {
  const statusText = businessOutcome === 'success'
    ? '邮件回复处理完成'
    : businessOutcome === 'cancelled'
      ? '邮件回复任务已结束'
      : '邮件回复技能已结束，需进一步处理'
  // 展示通道失败不能改变已确定的邮件业务结果。
  await updateStatus(ctx, statusText, { isEnd: true }).catch(() => {})
  // 对模型可见的终态文案不暴露内部 skill id；日志仍保留原始标识以便排查。
  const userFacingText = text.replaceAll('email-reply', '邮件回复技能')
  await withResultEmitTrace(ctx, businessOutcome, () => writeResult(userFacingText, { businessOutcome }))
}
