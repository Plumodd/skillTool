import assert from 'node:assert/strict'
import test from 'node:test'
import { readBrowserResult } from '../scripts/providers/browser-result.mjs'

const envelope = {
  protocol: 'browser_skill_action_result', version: 1,
  action: 'browser_evaluate', ok: true,
  content: [{ type: 'text', text: 'first' }, { type: 'image' }, { type: 'text', text: 'second' }],
  evaluationResult: { sent: true },
}

test('browser result parsing preserves structured data and text', () => {
  const result = readBrowserResult(envelope, 'browser_evaluate')
  assert.deepEqual(result.evaluationResult, { sent: true })
  assert.equal(result.resultForAssistant, 'first\nsecond')
  assert.throws(() => readBrowserResult(envelope, 'browser_snapshot'), { code: 'BROWSER_PROTOCOL_INVALID' })
})

test('business failures remain failures even when invoke resolves', () => {
  const result = { ...envelope, ok: false, error: { code: 'body_not_verified', message: 'not sent' } }
  assert.throws(() => readBrowserResult(result, 'browser_evaluate'), error => {
    assert.equal(error.code, 'body_not_verified')
    assert.equal(error.message, 'not sent')
    assert.equal(error.details.resultEnvelope, result)
    return true
  })
})
