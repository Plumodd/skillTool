export const GENERIC_STATE_SIGNATURE_JS=`
  const selfSignature = el => [
    norm(el?.getAttribute?.('class')),
    norm(el?.getAttribute?.('aria-checked')),
    norm(el?.getAttribute?.('aria-selected')),
    norm(el?.getAttribute?.('aria-pressed')),
    el?.checked === true ? '1' : '',
    el?.selected === true ? '1' : '',
  ].join('~')
  const stateSignature = el => {
    if (!el) return ''
    const parts = []
    let ancestor = el.parentElement
    for (let up = 0; up < 3 && ancestor && ancestor !== document.body; up += 1) {
      parts.push(selfSignature(ancestor))
      ancestor = ancestor.parentElement
    }
    parts.reverse()
    parts.push(selfSignature(el))
    const descendants = el.querySelectorAll ? [...el.querySelectorAll('*')].slice(0, 40) : []
    for (const node of descendants) parts.push(selfSignature(node))
    return parts.join('|')
  }
`;export const GENERIC_SIGNATURE_CLASS_TOKENS_JS=`
  const signatureClassTokens = signature => {
    const tokens = new Set()
    for (const part of String(signature == null ? '' : signature).split('|')) {
      for (const token of part.split('~')[0].split(/\\s+/)) if (token) tokens.add(token)
    }
    return tokens
  }
`;