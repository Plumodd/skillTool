const statusLines = new WeakMap()

export async function updateStatus(ctx, text, { isEnd = false } = {}) {
  const lines = statusLines.get(ctx) ?? []
  const line = String(text).trim()
  if (line && lines.at(-1) !== line) lines.push(line)
  if (lines.length > 100) lines.splice(0, lines.length - 100)
  statusLines.set(ctx, lines)
  try {
    return await ctx.invoke('ui.status_hit', { lines: [...lines], isEnd })
  } finally {
    if (isEnd) statusLines.delete(ctx)
  }
}
