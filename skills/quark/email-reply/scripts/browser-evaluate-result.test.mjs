import assert from 'node:assert/strict'
import test from 'node:test'

import {
  findBrowserEvaluateJsonObject,
  parseBrowserEvaluateMarkdownJson,
} from './browser-evaluate-result.mjs'
import { readDingdingEmail } from './providers/dingding/read.mjs'
import { sendDingdingReply } from './providers/dingding/send.mjs'
import { readGmailEmail } from './providers/gmail/read.mjs'
import { sendGmailReply } from './providers/gmail/send.mjs'
import { readNetease163Email } from './providers/netease163/read.mjs'
import { sendNetease163Reply } from './providers/netease163/send.mjs'
import { readQqEmail } from './providers/qq/read.mjs'
import { sendQqReply } from './providers/qq/send.mjs'
import { readWecomEmail } from './providers/wecom/read.mjs'
import { sendWecomReply } from './providers/wecom/send.mjs'

const EMAIL_RESULT = {
  subject: 'Re: 测试主题',
  sender: '测试发件人',
  senderEmail: 'sender@example.com',
  recipient: '测试收件人',
  recipientEmail: 'recipient@example.com',
  time: '2026-09-10 12:00',
  body: '测试正文',
  quotedContent: '历史正文',
  hasQuote: true,
  messageId: '#msg-f:123456789',
  noReplyNeeded: false,
  replyCandidates: [],
  replyContext: [],
}

function markdownResult(value, echoedValue = { ok: false, reason: 'code_echo_must_not_win' }) {
  return [
    '### Ran BrowserUse code:',
    '```js',
    `return ${JSON.stringify(echoedValue)}`,
    '```',
    '### Ran code result:',
    '```log',
    JSON.stringify(value),
    '```',
  ].join('\n')
}

function browserEnvelope(action, value) {
  return {
    protocol: 'browser_skill_action_result',
    version: 1,
    action,
    status: 'success',
    ok: true,
    content: [{ type: 'text', text: markdownResult(value) }],
    duration_ms: 1,
  }
}

function browserContext(value, overrides = {}) {
  return {
    args: [],
    runtime: {},
    traceLog: { info() {}, warn() {}, error() {} },
    async invoke(method, input) {
      assert.equal(method, 'browser.execute')
      return browserEnvelope(input.action, value)
    },
    ...overrides,
  }
}

test('parses only the fenced BrowserUse evaluate result', () => {
  const value = { ok: true, result: 'actual' }
  assert.deepEqual(parseBrowserEvaluateMarkdownJson(markdownResult(value)), value)
  assert.equal(parseBrowserEvaluateMarkdownJson('return {"ok":true}'), undefined)
})

test('finds the inner evaluate result before the transport envelope', () => {
  const envelope = browserEnvelope('browser_evaluate', { ok: false, reason: 'business_failure' })
  assert.deepEqual(
    findBrowserEvaluateJsonObject(envelope, value => typeof value.ok === 'boolean'),
    { ok: false, reason: 'business_failure' },
  )
})

test('supports direct objects and plain JSON strings from older hosts and mocks', () => {
  const predicate = value => 'subject' in value && 'sender' in value && 'body' in value
  assert.equal(findBrowserEvaluateJsonObject(EMAIL_RESULT, predicate), EMAIL_RESULT)
  assert.deepEqual(findBrowserEvaluateJsonObject(JSON.stringify(EMAIL_RESULT), predicate), EMAIL_RESULT)
})

for (const [name, read] of [
  ['QQ', readQqEmail],
  ['Gmail', readGmailEmail],
  ['163', readNetease163Email],
  ['企业微信', readWecomEmail],
  ['阿里企业邮箱', readDingdingEmail],
]) {
  test(`${name} reader accepts the BrowserUse Markdown envelope`, async () => {
    const email = await read(browserContext(EMAIL_RESULT))
    assert.equal(email.subject, EMAIL_RESULT.subject)
    assert.equal(email.sender, EMAIL_RESULT.sender)
    assert.equal(email.body, EMAIL_RESULT.body)
  })
}

for (const [name, send] of [
  ['QQ', sendQqReply],
  ['Gmail', sendGmailReply],
  ['163', sendNetease163Reply],
  ['企业微信', sendWecomReply],
  ['阿里企业邮箱', sendDingdingReply],
]) {
  test(`${name} sender reads the business action instead of transport ok`, async () => {
    await assert.rejects(
      send(
        browserContext({ ok: false, reason: 'business_failure' }),
        '测试回复正文',
        EMAIL_RESULT.messageId,
      ),
      error => error?.message === 'business_failure',
    )
  })

  test(`${name} sender accepts a successful business action`, async () => {
    const result = await send(
      browserContext({ ok: true, status: 'sent', feedbackBefore: {} }),
      '测试回复正文',
      EMAIL_RESULT.messageId,
    )
    assert.deepEqual(result, { status: 'sent' })
  })
}
