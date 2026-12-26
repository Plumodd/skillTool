import { updateStatus } from './progress.mjs'
import { writeResult } from './build-tool-result.mjs'

import { ctx } from './ctx.mjs'
import { sendReplyTraceMessage, withBusinessSpan, withResultEmitTrace } from './trace-context.mjs'
import { readEmail } from './read-email.mjs'
import {
  currentTabUrl,
  resolveEmailPlatform,
} from './email-platform.mjs'
import { isBatchReplyRequest } from './batch-intent.mjs'
import { isCancellationRequest } from './draft-intent.mjs'
import { draftReply } from './draft-reply.mjs'
import { sendReply } from './send-reply.mjs'
import {
  emitBrowserFallbackResult,
  emitCommandFailedResult,
  emitMissingPageContextResult,
  emitReadFailedResult,
  emitSendUnknownResult,
  emitSkippedResult,
  emitSentResult,
  emitUnsupportedResult,
} from './build-tool-result.mjs'

const SEND_REPLY = '发送回复'
const ADJUST_REPLY = '重新调整，告诉我如何修改'
const TIMEOUT_ANSWER = '__timeout__'
// 批量回复意图的判定已下沉到旁路模型（./batch-intent.mjs）。原先是一张约 20 条的正则表，
// 在 CR 评审里连补三轮仍漏否定表达——判据是语义，正则只能匹配字面。理由与失败方向见该模块头注释。
const SEND_ANSWERS = new Set([
  '发送回复',
  '回复',
  '发送邮件',
  '发送',
  '确认发送',
])
// Quark 澄清卡的“跳过”回包是内部 sentinel `__skip__`，不是按钮文案。
const SKIP_ANSWERS = new Set([
  '__skip__',
  '跳过',
  'skip',
  '终止任务',
  '放弃发送',
  '取消发送',
  '不发送',
  '不发了',
  '放弃任务',
  '取消任务',
  '停止任务',
])

// 邮件 provider 在拿到页面上下文后会通过 browser.execute 读取或操作页面；即使
// runtimeContext 已带 URL、无需调用 browser.currentPage()，也会取得浏览器控制权。
// 标记在页面上下文解析入口前置位：所有退出路径都由总入口 finally best-effort
// 释放；browser.release 对尚未持有或已经释放的 workspace 幂等。
let browserControlMayBeAcquired = false

async function releaseBrowserControlBestEffort() {
  if (!browserControlMayBeAcquired) return
  browserControlMayBeAcquired = false
  await ctx.invoke('browser.release', { reason: 'email_reply_cleanup' }).catch((error) => {
    process.exitCode = 1
    ctx.traceLog.warn(
      `email-reply stage=browser_release_failed message=${errorMessage(error).replace(/\s+/g, ' ').slice(0, 240)}`,
    )
  })
}

async function main() {
  await requireCapabilities(['browser.execute', 'browser.release', 'browser.currentPage', 'llm.complete', 'interaction.ask'])
  let requirement = requireText(
    resolveRequirement(Array.isArray(ctx.args) ? ctx.args : (ctx.args ? [ctx.args] : []), ctx.runtime),
    '缺少用户的回复要求',
  )
  const requirements = []

  let browserCtx
  try {
    browserCtx = await resolveBrowserContext()
  } catch (error) {
    await emitMissingPageContextResult(ctx)
    return
  }
  let platform = 'unresolved'
  try {
    platform = resolveEmailPlatform(browserCtx)
  } catch (error) {
    throw error
  }
  // 批量回复意图拦截：脚本只处理当前打开的单封邮件。放在平台判定之后，
  // 让“不在邮箱页”类错误仍按读取失败路径返回；放在读取之前，避免把批量要求
  // 套在残留的单封邮件上下文上起草。
  if (await rejectBatchReplyIntent(requirement, platform)) return
  await updateStatus(ctx, '正在读取邮件内容')
  let email
  try {
    email = await withBusinessSpan(ctx, 'read_email', () => readEmail(browserCtx))
  } catch (error) {
    // Provider 无法稳定读取正文时，不能让脚本猜测内容或继续发送；以成功退出的
    // 结构化失败结果交回主模型，让 Browser Skill 接管当前页面。
    await emitReadFailedResult(ctx, { platform, error })
    return
  }
  if (email.noReplyNeeded) {
    await finishSkipped(email, requirements, 'latest_message_is_ours')
    return
  }
  let finalReply = ''

  // 用户可以在确认卡中持续修改要求，直到确认发送或跳过。
  while (true) {
    let shouldDraft = true
    // 首轮 requirement 就是用户启动邮件回复任务时的指令，尚未出现草稿确认卡，
    // 必须直接起草。只有用户看过草稿并提交下一轮修改要求后，才判断其是否结束任务。
    if (requirements.length > 0) {
      const cancellation = cancellationReason(requirement)
      if (cancellation || (await isCancellationRequest(ctx, requirement))) {
        await finishSkipped(
          email,
          requirements,
          cancellation || 'user_cancelled',
        )
        return
      }

    }
    if (shouldDraft) {
      requirements.push(requirement)
      await updateStatus(ctx, '正在生成回复草稿')
      // 首轮从来信起草；后续轮必须以刚刚展示的草稿为底稿，避免丢失前几轮已确认的修改。
      finalReply = await withBusinessSpan(ctx, 'draft_reply', () => draftReply(
        browserCtx, email, requirement, finalReply, requirements,
      ))
    }

    await updateStatus(ctx, '等待确认是否发送邮件')
    // 让实时进度在确认卡出现前保留一小段时间，便于宿主展示和人工验证。
    await delay(200)
    let decision = await askForConfirmation(finalReply)
    // 旧版宿主可能把“重新调整”当作普通选项直接回传，而不是先展开自由输入框。
    // 这个选项只是进入编辑态的 UI 动作，不能作为下一轮改稿要求交给模型。
    while (normalizeInteractionAnswer(decision) === normalizeInteractionAnswer(ADJUST_REPLY)) {
      await updateStatus(ctx, '等待输入新的回复要求')
      decision = await askForConfirmation(finalReply)
    }
    const confirmation = classifyConfirmationAnswer(decision)
    if (confirmation.status === 'send') break
    if (confirmation.status === 'cancel') {
      await finishSkipped(email, requirements, confirmation.reason)
      return
    }
    // 确认卡的自由输入就是下一轮修改要求，不再额外弹出一张修改卡。
    requirement = requireText(decision, '未收到新的回复要求')
    // 自由输入同样要过批量拦截：只在启动参数处检查会被这条回包绕过。
    if (await rejectBatchReplyIntent(requirement, platform)) return
  }

  await updateStatus(ctx, '正在填写并发送邮件回复')
  let sendResult
  try {
    sendResult = await withBusinessSpan(ctx, 'send_reply', () => sendReply(browserCtx, {
      content: finalReply,
      sourceMessageId: email.messageId,
    }), result => result?.status === 'unknown' ? 'failure' : 'success', sendReplyTraceMessage)
  } catch (error) {
    // 写入两次仍不能在点击前读回正文时，交接给 Browser Skill 的是已审阅过的
    // 最终草稿，而不是让它重新起草或猜测内容。
    attachReplyContent(error, finalReply)
    throw error
  }
  if (await handleUnconfirmedSend(sendResult, platform)) return
  await updateStatus(ctx, '正在生成执行结果')
  await emitSentResult(ctx)
}

async function resolveBrowserContext() {
  browserControlMayBeAcquired = true
  // 每次都从同一 Query 的 BrowserUse workspace 读取 operated tab。runtimeContext
  // 里的 URL 只是前次调用的快照，不能替代此处的可信页面绑定。
  const browserPage = await ctx.invoke('browser.currentPage', {})
  return withCurrentBrowserPage(ctx, browserPage)
}

function withCurrentBrowserPage(baseCtx, page) {
  return {
    invoke: baseCtx.invoke.bind(baseCtx),
    canIUse: baseCtx.canIUse.bind(baseCtx),
    args: baseCtx.args,
    mcp: baseCtx.mcp,
    traceLog: baseCtx.traceLog,
    runtime: {
      ...baseCtx.runtime,
      page: {
        source: 'browser_runtime',
        tabId: page.tabId,
        url: page.url,
        ...(page.title ? { title: page.title } : {}),
        ...(page.snapshotText ? { snapshotText: page.snapshotText } : {}),
      },
    },
  }
}

async function finishSkipped(email, requirements, reason) {
  await emitSkippedResult(ctx, { reason })
}

function errorCode(error) {
  return typeof error?.code === 'string' ? error.code : 'email_reply_failed'
}

function errorMessage(error) {
  return error instanceof Error ? error.message : String(error)
}

async function askForConfirmation(reply) {
  const question = {
    header: '邮件回复',
    question: '是否发送这封回复？如需修改，请直接输入新的回复要求。',
    options: [
      { label: SEND_REPLY, description: '发送回复', preview: reply },
      { label: ADJUST_REPLY, description: ADJUST_REPLY },
    ],
  }
  // 交还浏览器控制权，确认卡等待期间用户可以查看草稿；后续 execute 重新取得控制。
  const release = await ctx.invoke('browser.release', { reason: 'email_reply_confirmation' })
  if (!release?.ok) throw new Error('发送确认前未能释放浏览器控制权')
  const result = await ctx.invoke('interaction.ask', {
    timeoutMs: 300_000,
    questions: [question],
  })
  return readInteractionAnswer(result, question, '未收到发送确认')
}

function cancellationReason(answer) {
  if (answer === TIMEOUT_ANSWER) return 'timeout'
  const normalized = normalizeInteractionAnswer(answer)
  if (SKIP_ANSWERS.has(normalized)) return 'user_skipped'
  return undefined
}

// 确认卡的自由输入是下一轮修改要求，不交给模型分类，避免修改内容在确认阶段被拦截或误判。
function classifyConfirmationAnswer(answer) {
  const cancellation = cancellationReason(answer)
  if (cancellation) return { status: 'cancel', reason: cancellation }
  const normalized = normalizeInteractionAnswer(answer)
  if (SEND_ANSWERS.has(normalized)) return { status: 'send' }
  return { status: 'revise' }
}

function normalizeInteractionAnswer(answer) {
  return answer
    .trim()
    .toLowerCase()
    .replace(/[。！!，,]/g, '')
}

// 当前 Script IPC 回包以 questions[].header 作为 answers 的 key。
function readInteractionAnswer(result, question, errorMessage) {
  const answer = requireText(result?.answers?.[question.header], errorMessage)
  return answer
}

function resolveRequirement(args, runtime) {
  const values = args
    .filter((value) => typeof value === 'string')
    .map((value) => value.trim())
    .filter(Boolean)
  return values[0] ?? runtime?.userQuestion
}


// 批量意图统一拦截：命中即终结并说明边界。每个 requirement 输入点都必须调用——
// 只在入口检查一次会被后续交互回包绕过（CR 评审：澄清卡返回“把收件箱里的邮件
// 都回复掉”曾直接进入起草）。本流程有两个输入点：启动参数，以及确认卡的自由
// 输入（它同时就是下一轮修改要求，不再另弹修改卡）。
async function rejectBatchReplyIntent(requirement, platform) {
  if (!(await isBatchReplyRequest(ctx, requirement))) return false
  await emitUnsupportedResult(ctx, { platform, reason: 'batch_reply_not_supported' })
  return true
}

/**
 * 发送后的状态分派。**完整流程与 `send` 子命令必须共用这一处**：两条路径都会点击发送，
 * 都可能拿到 `{ status: 'unknown' }`（页面未在限定时间内确认发出，见各 provider 的 send）。
 *
 * 点击发送后未观察到页面确认时，不能当作失败再转 Browser fallback——那会让下游再次点击
 * 发送，存在重复发信风险；保留当前页面供后续人工核验。
 *
 * 返回 true 表示状态未确认、已按待核验终结，调用方必须直接返回，**不得**再输出「已发送」。
 * 曾经只有完整流程做这个判断，`send` 子命令丢弃 `sendReply` 的返回值并固定报成功，
 * 于是页面明确失败或无法确认时用户仍被告知邮件已发出（CR 29476956 评审 P1）。
 */
async function handleUnconfirmedSend(sendResult, platform) {
  if (sendResult?.status !== 'unknown') return false
  await updateStatus(ctx, '邮件发送状态待确认')
  await emitSendUnknownResult(ctx, { platform })
  return true
}

function requireText(value, message) {
  if (typeof value !== 'string' || !value.trim())
    throw codedError('invalid_input', message)
  return value.trim()
}

function codedError(code, message) {
  const error = new Error(message)
  error.code = code
  return error
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

async function readCommand() {
  await requireCapabilities(['browser.execute', 'browser.release', 'browser.currentPage'])
  const browserCtx = await resolveBrowserContext()
  const platform = resolveEmailPlatform(browserCtx)
  const email = await withBusinessSpan(ctx, 'read_email', () => readEmail(browserCtx))
  // ToolResult 只支持文本，返回阅读所需字段；send 会自行重新读取最新来信。
  const details = [
    '已读取当前邮件',
    `平台：${platformName(platform)}`,
    `主题：${email.subject}`,
    `发件人：${email.sender}`,
    `正文：${email.body}`,
  ]
  if (email.quotedContent) details.push(`历史引用内容：${email.quotedContent}`)
  const text = details.join('\n')
  await withResultEmitTrace(ctx, 'success', () => writeResult(text, { businessOutcome: 'success' }))
}

function platformName(platform) {
  return (
    {
      gmail: 'Gmail',
      dingding: '阿里企业邮箱',
      qq: 'QQ 邮箱',
      netease163: '网易 163 邮箱',
      wecom: '企业微信邮箱',
    }[platform] || platform
  )
}

async function sendCommand(reply) {
  await requireCapabilities(['browser.execute', 'browser.release', 'browser.currentPage'])
  const content = requireText(reply, '缺少回复正文')
  const browserCtx = await resolveBrowserContext()
  const platform = resolveEmailPlatform(browserCtx)
  // 始终以发送时最新一封来信为目标，CLI 不接受历史 messageId。
  const email = await withBusinessSpan(ctx, 'read_email', () => readEmail(browserCtx))
  if (email.noReplyNeeded)
    throw codedError(
      'no_reply_needed',
      '最新一封邮件为我方已发送邮件，无需回复',
    )
  let sendResult
  try {
    sendResult = await withBusinessSpan(ctx, 'send_reply',
      () => sendReply(browserCtx, { content, sourceMessageId: email.messageId }),
      result => result?.status === 'unknown' ? 'failure' : 'success', sendReplyTraceMessage)
  } catch (error) {
    attachReplyContent(error, content)
    throw error
  }
  // 只有明确不是 unknown 才允许报「已发送」；判据与完整流程同一处，见 handleUnconfirmedSend。
  if (await handleUnconfirmedSend(sendResult, platform)) return
  await withResultEmitTrace(ctx, 'success', () => writeResult('邮件回复已发送', { businessOutcome: 'success' }))
}

async function requireCapabilities(methods) {
  const missing = []
  for (const method of methods) if (!(await ctx.canIUse(method))) missing.push(method)
  if (missing.length) {
    const error = codedError('SKILL_CAPABILITY_UNAVAILABLE', 'Skill 所需方法尚未开放或当前身份无权调用：' + missing.join(', '))
    error.methods = missing
    throw error
  }
}

async function runCommand() {
  try {
    const [command, ...args] = process.argv.slice(2)
    if (command === 'read') {
      if (args.length > 0)
        throw codedError('invalid_input', 'read 命令不接受额外参数')
      await readCommand()
      return
    }
    if (command === 'send') {
      if (args.length !== 1)
        throw codedError('invalid_input', 'send 命令只需要回复正文')
      await sendCommand(args[0])
      return
    }
    await main()
  } finally {
    await releaseBrowserControlBestEffort()
  }
}

void runCommand().catch(
  async (error) => {
    try {
      if (shouldUseBrowserFallback(error)) {
        let platform = 'unresolved'
        try {
          platform = resolveEmailPlatform(ctx)
        } catch {}
        // fallback 是交给主模型继续执行的受控 ToolResult，不作为脚本执行失败。
        await emitBrowserFallbackResult(ctx, { platform, error })
        return
      }
      ctx.traceLog.error(
        `email-reply stage=main_failed code=${errorCode(error)} message=${errorMessage(error).replace(/\s+/g, ' ').slice(0, 240)}`,
      )
      // stdout 只返回稳定业务终态；当前 Bash 会把 stdout/stderr 都放进 ToolResult，
      // 因此原始 error message 只能写 traceLog，不能再写 stderr。
      await emitCommandFailedResult(ctx, error)
    } catch (emitError) {
      process.exitCode = 1
      try {
        ctx.traceLog.error(
          `email-reply stage=terminal_result_failed code=${errorCode(emitError)} message=${errorMessage(emitError).replace(/\s+/g, ' ').slice(0, 240)}`,
        )
      } catch {}
      await writeStderr('邮件回复暂时无法完成，邮件未发送。\n')
    }
  },
)

function shouldUseBrowserFallback(error) {
  return !new Set(['invalid_input', 'no_reply_needed', 'SKILL_CAPABILITY_UNAVAILABLE']).has(errorCode(error))
}

function attachReplyContent(error, content) {
  if (error && typeof error === 'object' && typeof content === 'string' && content.trim()) {
    error.replyContent = content.trim()
  }
}

function writeStderr(text) {
  return new Promise((resolve) => process.stderr.write(text, resolve))
}
