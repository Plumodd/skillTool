import assert from 'node:assert/strict'
import test from 'node:test'
import { spawnSync } from 'node:child_process'
import { updateStatus } from '../scripts/progress.mjs'

function recorder() {
  const calls = []
  return { calls, ctx: { async invoke(method, snapshot) { calls.push({ method, snapshot }) } } }
}

test('status snapshots retain earlier stages and repeated draft rounds', async () => {
  const { ctx, calls } = recorder()
  await updateStatus(ctx, 'read')
  await updateStatus(ctx, 'draft')
  await updateStatus(ctx, 'draft')
  await updateStatus(ctx, 'confirm')
  await updateStatus(ctx, 'draft')
  assert.deepEqual(calls[0], { method: 'ui.status_hit', snapshot: { lines: ['read'], isEnd: false } })
  assert.deepEqual(calls.at(-1).snapshot.lines, ['read', 'draft', 'confirm', 'draft'])
})

test('terminal snapshot retains history and clears execution state', async () => {
  const { ctx, calls } = recorder()
  const other = recorder()
  await updateStatus(ctx, 'read')
  await updateStatus(other.ctx, 'independent')
  await updateStatus(ctx, 'done', { isEnd: true })
  assert.deepEqual(calls.at(-1).snapshot, { lines: ['read', 'done'], isEnd: true })
  await updateStatus(ctx, 'next')
  assert.deepEqual(calls.at(-1).snapshot.lines, ['next'])
  assert.deepEqual(other.calls[0].snapshot.lines, ['independent'])
})

test('long executions retain only the latest 100 lines', async () => {
  const { ctx, calls } = recorder()
  for (let i = 0; i < 105; i++) await updateStatus(ctx, String(i))
  assert.equal(calls.at(-1).snapshot.lines.length, 100)
  assert.equal(calls.at(-1).snapshot.lines[0], '5')
})

test('success, cancellation and failure all close the status snapshot', () => {
  const moduleUrl = new URL('../scripts/build-tool-result.mjs', import.meta.url).href
  for (const [name, args, exitCode] of [
    ['emitSentResult', {}, 0],
    ['emitSkippedResult', { reason: 'user_cancelled' }, 1],
    ['emitSkippedResult', { reason: 'user_skipped' }, 1],
    ['emitCommandFailedResult', { code: 'invalid_input' }, 1],
  ]) {
    const result = spawnSync(process.execPath, ['--input-type=module', '-e', `
      const { ${name}: emit } = await import(${JSON.stringify(moduleUrl)});
      await emit({ async invoke(method, snapshot) {
        process.stderr.write(JSON.stringify({ method, snapshot }));
      } }, ${JSON.stringify(args)});
    `], { encoding: 'utf8' })
    assert.equal(result.status, exitCode)
    const event = JSON.parse(result.stderr)
    assert.equal(event.method, 'ui.status_hit')
    assert.equal(event.snapshot.isEnd, true)
    assert.equal(event.snapshot.lines.length, 1)
    assert.ok(result.stdout.trim())
    if (args.reason === 'user_skipped')
      assert.equal(result.stdout, '用户选择终止回复。只回复用户：任务已结束。\n')
  }
})

test('terminal status failure does not turn a sent email into a business failure', () => {
  const moduleUrl = new URL('../scripts/build-tool-result.mjs', import.meta.url).href
  const result = spawnSync(process.execPath, ['--input-type=module', '-e', `
    const { emitSentResult } = await import(${JSON.stringify(moduleUrl)});
    await emitSentResult({ async invoke() { throw new Error('disconnected'); } });
  `], { encoding: 'utf8' })
  assert.equal(result.status, 0)
  assert.equal(result.stdout, '邮件回复已发送\n')
  assert.equal(result.stderr, '')
})
