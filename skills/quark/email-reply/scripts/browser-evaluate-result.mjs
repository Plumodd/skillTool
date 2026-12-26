/**
 * Read the value portion of a BrowserUse `browser_evaluate` Markdown response.
 *
 * BrowserUse returns the executed JavaScript first, then places the page return
 * value in a fenced block below `### Ran code result:`. The code echo is not
 * data and must never participate in JSON extraction.
 */
export function parseBrowserEvaluateMarkdownJson(value) {
  if (typeof value !== 'string') return undefined
  const marker = '### Ran code result:'
  const markerIndex = value.lastIndexOf(marker)
  if (markerIndex < 0) return undefined
  const resultSection = value.slice(markerIndex + marker.length).trim()
  const fenced = /^```[^\n]*\n([\s\S]*?)\n```\s*$/.exec(resultSection)
  if (!fenced) return undefined
  try {
    const parsed = JSON.parse(fenced[1])
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : undefined
  } catch {
    return undefined
  }
}

/**
 * Find the business JSON returned by a BrowserUse `browser_evaluate` call.
 *
 * The Skill IPC result is a `browser_skill_action_result` envelope whose text
 * block contains the Markdown rendered by BrowserUse. Older mocks and hosts may
 * still return the business object directly or as a plain JSON string, so this
 * traversal supports all three shapes without ever treating the echoed
 * JavaScript source as data.
 */
export function findBrowserEvaluateJsonObject(value, predicate) {
  if (typeof predicate !== 'function') throw new TypeError('predicate must be a function')
  const seen = new Set()

  const visit = current => {
    if (typeof current === 'string') {
      const markdownResult = parseBrowserEvaluateMarkdownJson(current)
      if (markdownResult) {
        const match = visit(markdownResult)
        if (match) return match
      }
      try {
        const parsed = JSON.parse(current)
        if (parsed !== current) return visit(parsed)
      } catch {}
      return undefined
    }
    if (!current || typeof current !== 'object' || seen.has(current)) return undefined
    seen.add(current)

    // Quark 的 Script handler 会保留原始 Markdown，同时把 evaluate 的业务值
    // 放到独立字段。优先读取它，避免命中 rawActionOutput 中的传输层 ok。
    if (isBrowserTransportEnvelope(current) && 'evaluationResult' in current) {
      const match = visit(current.evaluationResult)
      if (match) return match
    }
    if (!Array.isArray(current) && !isBrowserTransportEnvelope(current) && predicate(current)) {
      return current
    }
    for (const child of Object.values(current)) {
      const match = visit(child)
      if (match) return match
    }
    return undefined
  }

  return visit(value)
}

function isBrowserTransportEnvelope(value) {
  return value.protocol === 'browser_skill_action_result'
    || value.protocol === 'browser_action_result'
}
