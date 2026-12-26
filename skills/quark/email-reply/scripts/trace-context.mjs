function safeErrorCode(error) {
  const code = error?.code;
  return typeof code === "string" && /^[a-zA-Z][a-zA-Z0-9_]{0,63}$/.test(code)
    ? code
    : "tool_call_failed";
}

const SEND_UNKNOWN_REASONS = new Set([
  "send_failure_feedback",
  "send_not_confirmed",
  "page_not_healthy_after_send",
  "send_confirm_probe_failed",
]);

export function sendReplyTraceMessage(result) {
  if (result?.status !== "unknown") return undefined;
  const reason = SEND_UNKNOWN_REASONS.has(result.reason) ? result.reason : "send_status_unknown";
  return `error_code=${reason}`;
}

async function report(ctx, input) {
  try {
    if (!(await ctx.canIUse("trace.report"))) return;
    return await ctx.invoke("trace.report", input);
  } catch {
    // Observation must not change the Skill result.
  }
}

// Observation must not hold a completed business operation indefinitely.
async function reportBounded(ctx, input) {
  let timer;
  try {
    return await Promise.race([
      report(ctx, input),
      new Promise((resolve) => { timer = setTimeout(resolve, 500); }),
    ]);
  } finally {
    if (timer) clearTimeout(timer);
  }
}

export async function withBusinessSpan(ctx, operation, work, outcomeOf = () => "success", messageOf = () => undefined) {
  const pendingStart = report(ctx, { action: "start", operation });
  let timer;
  let timedOut = false;
  const start = await Promise.race([
    pendingStart,
    new Promise((resolve) => { timer = setTimeout(() => { timedOut = true; resolve(undefined); }, 500); }),
  ]);
  if (timer) clearTimeout(timer);
  if (timedOut) {
    // A late start must not leave an open span until launch cleanup.
    void pendingStart.then((late) => {
      if (late?.ok === true && typeof late.spanId === "string") {
        void reportBounded(ctx, {
          action: "end", spanId: late.spanId, level: "warn", status: "error",
          message: "error_code=trace_start_timeout",
        });
      }
    });
  }
  const spanId = start?.ok === true && typeof start.spanId === "string" ? start.spanId : undefined;
  try {
    const result = await work();
    if (spanId) {
      const businessOutcome = outcomeOf(result);
      const message = messageOf(result);
      await reportBounded(ctx, {
        action: "end", spanId,
        level: businessOutcome === "success" ? "info" : businessOutcome === "cancelled" ? "warn" : "error",
        status: businessOutcome === "success" ? "ok" : "error",
        businessOutcome,
        ...(message ? { message } : {}),
      });
    }
    return result;
  } catch (error) {
    if (spanId) {
      const cancelled = error?.name === "AbortError" || error?.code === "aborted";
      await reportBounded(ctx, {
        action: "end", spanId, level: cancelled ? "warn" : "error", status: "error",
        businessOutcome: cancelled ? "cancelled" : "failure",
        message: `error_code=${safeErrorCode(error)}`,
      });
    }
    throw error;
  }
}

export async function withResultEmitTrace(ctx, businessOutcome, emit) {
  let result;
  try {
    result = await emit();
  } catch (error) {
    const cancelled = error?.name === "AbortError" || error?.code === "aborted";
    await reportBounded(ctx, {
      operation: "result",
      level: cancelled ? "warn" : "error",
      status: "error",
      businessOutcome: cancelled ? "cancelled" : "failure",
      message: `error_code=${safeErrorCode(error)}`,
    });
    throw error;
  }
  await reportBounded(ctx, {
    operation: "result",
    level: businessOutcome === "failure" ? "error" : businessOutcome === "cancelled" ? "warn" : "info",
    status: businessOutcome === "success" ? "ok" : "error",
    businessOutcome,
  });
  return result;
}
