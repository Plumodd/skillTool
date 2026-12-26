// 点击发送之后的状态确认骨架，注入各 provider 的 browser_evaluate 表达式。
//
// 为什么必须轮询：点击发送到页面给出可观测结果，要经历一次网络往返，再由 SPA 关闭
// 编辑器、切回列表路由、弹出成功 toast。固定延时的单次快照只要早于这条链路完成就必然
// 判成「未确认」——真机实测 163 上 200ms 快照连续 6 次全部落到 send_status_unknown，
// URL 那时还停在 compose 路由上。这是稳定误判，不是偶发时序。
//
// 轮询带来的代价与边界：观测窗口从 200ms 拉长到秒级，理论上更容易把上一封延迟出现
// 的反馈计成本封的 delta（谎报已发送）。两个条件把它压在可接受范围：一是基线在
// 点击前一瞬才采，上一封已出现的反馈已计入 before，需要真正新增才算；二是本封自己的
// 证据一出现就立即收工，只有本封本就没有任何证据时窗口才会真的拉到上限。批量逐封
// 回复两次发送相隔数十秒（含读信、起草、人工确认），toast 通常在 1-2 秒内就冲出来，
// 两者重叠的窗口极小。取舍：宁可接下这个小概率风险，也不能留着单次快照那个稳定复现的误判。
//
// 用法：provider 在 browser_evaluate 表达式里插入 `${SEND_CONFIRM_POLL}`，然后
// `return pollSendConfirmation(decide)`。
//
// `decide(final)` 的契约：
//   - 返回 `{ status: 'sent' | 'unknown', reason?: string }` 表示已可定论，立即结束轮询；
//   - 返回 null / undefined 表示证据不足，继续等待下一轮；
//   - `final === true` 是最后一次调用，**必须**返回定论对象（此时不允许再返回 null）。
//
// 判定顺序由 provider 自己写，但两条不变式对所有 provider 一致：
//   1. 失败反馈一旦出现立即定论，不再等待——发送被服务端拒绝同样会关闭编辑器，继续
//      等下去只会把一个明确的失败拖成模糊的未确认。
//   2. 证据不足时的兜底一律是 unknown，绝不是 sent。宁可让用户去核验，不能谎报已发送。
export const SEND_CONFIRM_POLL = String.raw`
  const pollSendConfirmation = (decide, options) => new Promise(resolve => {
    const settings = options || {}
    // 6 秒覆盖真机观测到的正常发送链路（含一次网络往返与路由切换）；正常路径远早于此
    // 定论，因此放宽上限不会拖慢成功场景，只影响本就要报 unknown 的坏情况。
    const timeoutMs = settings.timeoutMs || 6000
    const intervalMs = settings.intervalMs || 250
    // 首次探测仍留出一小段，避免在点击的同一帧里读到尚未开始变化的 DOM。
    const firstDelayMs = settings.firstDelayMs || 200
    const startedAt = Date.now()
    const finish = value => resolve(JSON.stringify({ ok: true, status: value.status, reason: value.reason || '' }))
    const attempt = () => {
      const final = Date.now() - startedAt >= timeoutMs
      let decided
      try {
        decided = decide(final)
      } catch {
        // 探针自身异常时不能抛给上层：那会让 provider 走 Browser fallback，在已点击过
        // 发送的页面上再操作一遍，风险高于如实报未确认。
        return finish({ status: 'unknown', reason: 'send_confirm_probe_failed' })
      }
      if (decided && decided.status) return finish(decided)
      // decide 违反契约（final 仍返回空）时同样保守收口，绝不猜成 sent。
      if (final) return finish({ status: 'unknown', reason: 'send_confirm_probe_failed' })
      setTimeout(attempt, intervalMs)
    }
    setTimeout(attempt, firstDelayMs)
  })
`

// 供单测断言 provider 是否已接入，避免新 provider 漏用而静默退回单次快照。
export const SEND_CONFIRM_POLL_HELPER_NAMES = ['pollSendConfirmation']
