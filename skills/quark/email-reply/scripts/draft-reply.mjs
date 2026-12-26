import { readFile } from 'node:fs/promises'

// 起草只接收已提取的邮件字段和本轮用户要求，避免把整页快照交给模型。
// 有 previousDraft 时，它是用户刚刚审阅的版本，后续修改必须以它为基础。
const DRAFT_RULES_URL = new URL('../references/draft-reply-system.md', import.meta.url)
const MAX_CONTEXT_CHARS = 2_000
const RECENT_CONTEXT_MESSAGES = 2
const MAX_DRAFT_ATTEMPTS = 2
let draftSystemRules
const draftingReferenceByEmail = new WeakMap()

export async function draftReply(
  ctx,
  email,
  requirement,
  previousDraft = '',
  requirements = [requirement],
) {
  const revisionMode = Boolean(previousDraft)
  // 每一轮都向模型提供同一份原始邮件与身份结论，避免仅靠上一版草稿继续修改时丢失任务背景。
  const { emailContext, identityConclusion } = await loadDraftingReference(ctx, email)
  const prompt = revisionMode
    ? {
        draft_mode: 'revise',
        email_context: emailContext,
        identity_conclusion: identityConclusion,
        previous_draft: previousDraft,
        user_requirements: requirements,
        user_requirement: requirement,
      }
    : {
        draft_mode: 'create',
        email_context: emailContext,
        identity_conclusion: identityConclusion,
        user_requirements: requirements,
        user_requirement: requirement,
      }
  const system = await loadDraftSystemRules()
  for (let attempt = 1; attempt <= MAX_DRAFT_ATTEMPTS; attempt += 1) {
    const { text } = await ctx.invoke('llm.complete', {
      system,
      prompt: JSON.stringify(prompt),
      maxOutputTokens: 4096,
      timeoutMs: 20_000,
    })
    const draft = typeof text === 'string' ? text.trim() : ''
    if (draft) return draft
    ctx.traceLog.warn(
      `email-reply stage=draft_reply_empty attempt=${attempt} max_attempts=${MAX_DRAFT_ATTEMPTS}`,
    )
  }
  throw codedError('draft_reply_empty', '邮件草稿生成结果为空')
}

async function loadDraftingReference(ctx, email) {
  if (!email || typeof email !== 'object') {
    const emailContext = await buildDraftContext(ctx, email)
    return { emailContext, identityConclusion: await analyzeIdentity(ctx, emailContext) }
  }
  let reference = draftingReferenceByEmail.get(email)
  if (!reference) {
    reference = (async () => {
      const emailContext = await buildDraftContext(ctx, email)
      return {
        emailContext,
        identityConclusion: await analyzeIdentity(ctx, emailContext),
      }
    })()
    draftingReferenceByEmail.set(email, reference)
  }
  return reference
}

async function buildDraftContext(ctx, email) {
  const text = value => typeof value === 'string' ? value.trim() : ''
  const message = value => ({
    sender: text(value?.sender),
    sender_email: text(value?.senderEmail),
    recipient: text(value?.recipient),
    recipient_email: text(value?.recipientEmail),
    time: text(value?.time),
    body: text(value?.body),
    body_state: text(value?.bodyState) || 'unknown',
    message_id: text(value?.messageId),
  })
  const targetMessage = message({
    sender: email?.sender,
    senderEmail: email?.senderEmail,
    recipient: email?.recipient,
    recipientEmail: email?.recipientEmail,
    time: email?.time,
    body: email?.body,
    bodyState: email?.bodyState,
    messageId: email?.messageId,
  })
  // replyContext 是读取层的跨 provider 上下文；剔除目标邮件本身，避免模型重复解读同一封。
  const allContextMessages = (Array.isArray(email?.replyContext) ? email.replyContext : [])
    .map(message)
    .filter(item => item.body && (!item.message_id || item.message_id !== targetMessage.message_id))
  let contextMessages = allContextMessages
  if (contextLength(contextMessages) > MAX_CONTEXT_CHARS) {
    contextMessages = contextMessages.slice(-RECENT_CONTEXT_MESSAGES)
    if (contextLength(contextMessages) > MAX_CONTEXT_CHARS) {
      contextMessages = await summarizeContextMessages(ctx, contextMessages)
    }
  }
  const quotedContent = text(email?.quotedContent)
  return {
    subject: text(email?.subject),
    target_message: targetMessage,
    context_messages: contextMessages,
    // 已有线程未回复上下文时，引用历史通常是重复内容；仅在没有上下文时作为兜底。
    ...(!contextMessages.length && quotedContent
      ? { quoted_history: { content: quotedContent } }
      : {}),
  }
}

async function analyzeIdentity(ctx, emailContext) {
  try {
    const { text } = await ctx.invoke('llm.complete', {
      system: `你负责分析邮件线程中的双方身份和写信称呼。只输出不超过 6 行的纯文本结论，不要 JSON、Markdown 或解释。
邮箱地址和页面昵称只能用于判断邮件方向，不能单独作为姓名、称呼或落款。只有正文、引用历史或历史邮件中明确出现过的称呼/署名才能复用。
输出必须包含三项：可用称呼：<称呼或无>；可用落款：<落款或无>；依据：<简短证据或无>。身份不确定时一律写“无”。`,
      prompt: JSON.stringify({ email_context: emailContext }),
      maxOutputTokens: 240,
      timeoutMs: 12_000,
    })
    const conclusion = typeof text === 'string' ? text.trim().slice(0, 1_200) : ''
    return conclusion || '可用称呼：无\n可用落款：无\n依据：无'
  } catch {
    // 身份分析是起草增强而非发送阻断条件；失败时交给起草规则走安全默认值。
    return '可用称呼：无\n可用落款：无\n依据：无'
  }
}

async function summarizeContextMessages(ctx, messages) {
  const { text } = await ctx.invoke('llm.complete', {
    system: `客观压缩邮件上下文。直接提取重点、可核实事实、问题、承诺、日期、待办，以及来信人的情感和明确诉求；不得添加信息。
不得生成回复、润色措辞、改写成更礼貌的语气，或推断未明确表达的意图。
只返回 JSON：{"summaries":[{"message_id":"","summary":""}]}。
summaries 的所有 summary 合计不得超过 ${MAX_CONTEXT_CHARS} 个字符。`,
    prompt: JSON.stringify({ messages }),
    maxOutputTokens: 4096,
    timeoutMs: 20_000,
  })
  let parsed
  try {
    parsed = JSON.parse(String(text || '').trim())
  } catch {
    throw codedError('context_summary_invalid', '邮件上下文压缩结果格式无效')
  }
  const summaries = new Map((Array.isArray(parsed?.summaries) ? parsed.summaries : [])
    .filter(item => typeof item?.message_id === 'string' && typeof item?.summary === 'string' && item.summary.trim())
    .map(item => [item.message_id, item.summary.trim()]))
  if (!summaries.size) throw codedError('context_summary_empty', '邮件上下文压缩结果为空')
  const result = messages.map(item => ({
    ...item,
    body: summaries.get(item.message_id) || '',
    body_state: 'summarized',
  })).filter(item => item.body)
  if (!result.length || contextLength(result) > MAX_CONTEXT_CHARS) {
    throw codedError('context_summary_too_long', '邮件上下文压缩结果超出长度限制')
  }
  return result
}

function contextLength(messages) {
  return messages.reduce((total, item) => total + item.body.length, 0)
}

async function loadDraftSystemRules() {
  if (draftSystemRules) return draftSystemRules
  try {
    draftSystemRules = (await readFile(DRAFT_RULES_URL, 'utf8')).trim()
  } catch {
    throw codedError('draft_rules_load_failed', '未能加载邮件起草规则')
  }
  if (!draftSystemRules) throw codedError('draft_rules_load_failed', '邮件起草规则为空')
  return draftSystemRules
}

function codedError(code, message) {
  const error = new Error(message)
  error.code = code
  return error
}
