/**
 * 将模型常见的轻量 Markdown 转成可安全写入邮件编辑器的 HTML。
 *
 * 原始 HTML 永远按文本转义；只开放邮件正文真正需要的标题、列表、强调、
 * 行内代码和 http(s)/mailto 链接，避免把模型输出直接当作任意 HTML 执行。
 */
export function renderEmailBody(markdown) {
  const source = String(markdown ?? '').replace(/\r\n?/g, '\n').trim()
  return {
    html: renderBlocks(source),
    text: renderPlainText(source),
    verificationText: renderVerificationText(source),
  }
}

function renderBlocks(source) {
  if (!source) return ''
  const lines = source.split('\n')
  const blocks = []
  let list

  const closeList = () => {
    if (!list) return
    blocks.push(`<${list.tag}>${list.items.map(item => `<li>${renderInline(item)}</li>`).join('')}</${list.tag}>`)
    list = undefined
  }

  for (const line of lines) {
    const unordered = line.match(/^\s*[-+*]\s+(.+)$/)
    const ordered = line.match(/^\s*\d+[.)]\s+(.+)$/)
    if (unordered || ordered) {
      const tag = unordered ? 'ul' : 'ol'
      if (list?.tag !== tag) {
        closeList()
        list = { tag, items: [] }
      }
      list.items.push((unordered || ordered)[1])
      continue
    }

    closeList()
    if (!line.trim()) {
      blocks.push('<div><br></div>')
      continue
    }
    const heading = line.match(/^\s{0,3}#{1,6}\s+(.+)$/)
    if (heading) {
      blocks.push(`<div><strong>${renderInline(heading[1])}</strong></div>`)
      continue
    }
    const quote = line.match(/^\s*>\s?(.*)$/)
    if (quote) {
      blocks.push(`<blockquote>${renderInline(quote[1])}</blockquote>`)
      continue
    }
    blocks.push(`<div>${renderInline(line)}</div>`)
  }
  closeList()
  return blocks.join('')
}

function renderPlainText(source) {
  return source.split('\n').map(line => {
    const heading = line.match(/^\s{0,3}#{1,6}\s+(.+)$/)
    const unordered = line.match(/^(\s*)[-+*]\s+(.+)$/)
    const ordered = line.match(/^(\s*\d+[.)])\s+(.+)$/)
    const quote = line.match(/^\s*>\s?(.*)$/)
    if (heading) return inlineText(heading[1])
    if (unordered) return `${unordered[1]}• ${inlineText(unordered[2])}`
    if (ordered) return `${ordered[1]} ${inlineText(ordered[2])}`
    if (quote) return `> ${inlineText(quote[1])}`
    return inlineText(line)
  }).join('\n')
}

function renderVerificationText(source) {
  return source.split('\n').map(line => {
    const block = line.match(/^\s{0,3}#{1,6}\s+(.+)$/)
      || line.match(/^\s*[-+*]\s+(.+)$/)
      || line.match(/^\s*\d+[.)]\s+(.+)$/)
      || line.match(/^\s*>\s?(.*)$/)
    return inlineVerificationText(block ? block[1] : line)
  }).join('\n')
}

function renderInline(source) {
  return transformInline(source, {
    text: escapeHtml,
    strong: value => `<strong>${escapeHtml(value)}</strong>`,
    emphasis: value => `<em>${escapeHtml(value)}</em>`,
    code: value => `<code>${escapeHtml(value)}</code>`,
    link: (label, url) => isSafeLink(url)
      ? `<a href="${escapeHtml(url)}">${escapeHtml(label)}</a>`
      : escapeHtml(label),
  })
}

function inlineText(source) {
  return transformInline(source, {
    text: value => value,
    strong: value => value,
    emphasis: value => value,
    code: value => value,
    link: (label, url) => isSafeLink(url) && label !== url ? `${label} (${url})` : label,
  })
}

function inlineVerificationText(source) {
  return transformInline(source, {
    text: value => value,
    strong: value => value,
    emphasis: value => value,
    code: value => value,
    link: label => label,
  })
}

function transformInline(source, renderer) {
  let output = ''
  let cursor = 0
  while (cursor < source.length) {
    const rest = source.slice(cursor)
    const link = readLink(rest)
    if (link) {
      output += renderer.link(link.label, link.url)
      cursor += link.length
      continue
    }
    const token = readDelimited(rest, '**') || readDelimited(rest, '__')
    if (token) {
      output += renderer.strong(token.value)
      cursor += token.length
      continue
    }
    const code = readDelimited(rest, '`')
    if (code) {
      output += renderer.code(code.value)
      cursor += code.length
      continue
    }
    const emphasis = readDelimited(rest, '*')
      || ((cursor === 0 || /\W/.test(source[cursor - 1])) ? readDelimited(rest, '_') : undefined)
    if (emphasis) {
      output += renderer.emphasis(emphasis.value)
      cursor += emphasis.length
      continue
    }
    output += renderer.text(source[cursor])
    cursor += 1
  }
  return output
}

function readLink(source) {
  if (!source.startsWith('[')) return undefined

  let label = ''
  let cursor = 1
  for (; cursor < source.length; cursor += 1) {
    const character = source[cursor]
    if (character === '\n') return undefined
    if (character === '\\' && isEscapablePunctuation(source[cursor + 1])) {
      label += source[cursor + 1]
      cursor += 1
      continue
    }
    if (character === ']') break
    label += character
  }
  if (!label || source[cursor] !== ']' || source[cursor + 1] !== '(') return undefined

  let url = ''
  let parenthesisDepth = 0
  cursor += 2
  for (; cursor < source.length; cursor += 1) {
    const character = source[cursor]
    if (/\s/.test(character)) return undefined
    if (character === '\\' && isEscapablePunctuation(source[cursor + 1])) {
      url += source[cursor + 1]
      cursor += 1
      continue
    }
    if (character === '(') {
      parenthesisDepth += 1
      url += character
      continue
    }
    if (character === ')') {
      if (parenthesisDepth === 0) {
        return url ? { label, url, length: cursor + 1 } : undefined
      }
      parenthesisDepth -= 1
    }
    url += character
  }
  return undefined
}

function isEscapablePunctuation(character) {
  if (!character) return false
  const code = character.charCodeAt(0)
  return (code >= 0x21 && code <= 0x2f)
    || (code >= 0x3a && code <= 0x40)
    || (code >= 0x5b && code <= 0x60)
    || (code >= 0x7b && code <= 0x7e)
}

function readDelimited(source, marker) {
  if (!source.startsWith(marker)) return undefined
  const end = source.indexOf(marker, marker.length)
  if (end <= marker.length) return undefined
  return { value: source.slice(marker.length, end), length: end + marker.length }
}

function isSafeLink(value) {
  return /^(?:https?:|mailto:)/i.test(value)
}

function escapeHtml(value) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}
