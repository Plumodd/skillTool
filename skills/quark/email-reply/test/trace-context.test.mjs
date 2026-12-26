import assert from 'node:assert/strict'
import test from 'node:test'
import { sendReplyTraceMessage, withBusinessSpan, withResultEmitTrace } from '../scripts/trace-context.mjs'

test('business interval reports a paired span without exposing business inputs', async () => {
  const calls = []
  const ctx = {
    async canIUse() { return true },
    async invoke(method, input) {
      calls.push(input)
      return input.action === 'start' ? { ok: true, spanId: 'opaque-id' } : { ok: true }
    },
  }
  assert.equal(await withBusinessSpan(ctx, 'draft_reply', () => 'private draft'), 'private draft')
  assert.deepEqual(calls, [
    { action: 'start', operation: 'draft_reply' },
    { action: 'end', spanId: 'opaque-id', level: 'info', status: 'ok', businessOutcome: 'success' },
  ])
})

test('business interval preserves errors and unconfirmed send outcome', async () => {
  const calls = []
  const ctx = {
    async canIUse() { return true },
    async invoke(method, input) {
      calls.push(input)
      return input.action === 'start' ? { ok: true, spanId: 'opaque-id' } : { ok: true }
    },
  }
  const error = Object.assign(new Error('private failure'), { code: 'send_failed' })
  await assert.rejects(withBusinessSpan(ctx, 'send_reply', () => { throw error }), value => value === error)
  assert.deepEqual(calls.at(-1), {
    action: 'end', spanId: 'opaque-id', level: 'error', status: 'error',
    businessOutcome: 'failure', message: 'error_code=send_failed',
  })
  assert.deepEqual(await withBusinessSpan(ctx, 'send_reply', () => ({ status: 'unknown', reason: 'send_failure_feedback' }),
    result => result.status === 'unknown' ? 'failure' : 'success', sendReplyTraceMessage),
    { status: 'unknown', reason: 'send_failure_feedback' })
  assert.deepEqual(calls.at(-1), {
    action: 'end', spanId: 'opaque-id', level: 'error', status: 'error', businessOutcome: 'failure',
    message: 'error_code=send_failure_feedback',
  })
  assert.equal(sendReplyTraceMessage({ status: 'unknown', reason: 'private provider detail' }), 'error_code=send_status_unknown')
  assert.doesNotMatch(JSON.stringify(calls), /private failure/)
})

test('missing interval support does not change business execution', async () => {
  const calls = []
  const ctx = {
    async canIUse() { return true },
    async invoke(method, input) { calls.push(input); return { ok: false, reason: 'unsupported' } },
  }
  assert.equal(await withBusinessSpan(ctx, 'draft_reply', () => 42), 42)
  assert.deepEqual(calls, [{ action: 'start', operation: 'draft_reply' }])
})

test('a late start is closed without delaying the business step', async () => {
  let completeStart
  const calls = []
  const ctx = {
    async canIUse() { return true },
    async invoke(method, input) {
      calls.push(input)
      if (input.action === 'start') return new Promise(resolve => { completeStart = resolve })
      return { ok: true }
    },
  }
  assert.equal(await withBusinessSpan(ctx, 'draft_reply', () => 42), 42)
  completeStart({ ok: true, spanId: 'late-id' })
  await new Promise(resolve => setImmediate(resolve))
  assert.deepEqual(calls.at(-1), {
    action: 'end', spanId: 'late-id', level: 'warn', status: 'error',
    message: 'error_code=trace_start_timeout',
  })
})

test('result events preserve business outcome without duplicate message fields', async () => {
  for (const businessOutcome of ['success', 'failure', 'cancelled']) {
    const calls = []
    let emitted = false
    const ctx = {
      async canIUse() { return true },
      async invoke(method, input) {
        assert.equal(emitted, true)
        calls.push([method, input])
      },
    }
    assert.equal(await withResultEmitTrace(ctx, businessOutcome, () => { emitted = true; return 42 }), 42)
    assert.deepEqual(calls, [['trace.report', {
      operation: 'result',
      level: businessOutcome === 'success' ? 'info' : businessOutcome === 'failure' ? 'error' : 'warn',
      status: businessOutcome === 'success' ? 'ok' : 'error',
      businessOutcome,
    }]])
  }
})

test('emit errors and cancellation retain the original error', async () => {
  for (const cancelled of [false, true]) {
    const error = Object.assign(new Error('emit failed'), { name: cancelled ? 'AbortError' : 'Error' })
    let event
    const ctx = { async canIUse() { return true }, async invoke(method, input) { event = input } }
    await assert.rejects(withResultEmitTrace(ctx, 'success', () => { throw error }), value => value === error)
    assert.equal(event.operation, 'result')
    assert.equal(event.status, 'error')
    assert.equal(event.businessOutcome, cancelled ? 'cancelled' : 'failure')
    assert.equal(event.message, 'error_code=tool_call_failed')
  }
})

test('report failures never change the emitted result', async () => {
  for (const stage of ['canIUse', 'invoke']) {
    const ctx = {
      async canIUse() { if (stage === 'canIUse') throw new Error('offline'); return true },
      async invoke() { throw new Error('offline') },
    }
    assert.equal(await withResultEmitTrace(ctx, 'success', () => 42), 42)
  }
})
