// 邮箱 SPA 普遍采用「多标签阅读」：点开新邮件时旧邮件的整棵 DOM 仍保留在页面里，
// 只是被隐藏（display:none / 零尺寸）。`document.querySelector` 返回文档顺序第一个
// 匹配，与「哪个标签处于激活态」无关，因此会稳定命中最早打开的那封旧邮件——表现为
// 读到 stale 主题与正文，据此生成的回复内容属于上一封邮件。
//
// 该缺陷与具体平台无关（163 已实测复现，QQ / 企业微信同为多标签结构），所以统一在这里
// 提供注入页面上下文的选择器工具：优先取可见节点，无可见节点时回退首个匹配，
// 使单容器页面的行为与改造前完全一致。
//
// 用法：在 provider 的 browser_evaluate 表达式开头插入 `${VISIBLE_DOM_HELPERS}`，
// 之后用 `pickVisible(root, selector)` / `pickVisibleAll(root, selector)` 取代
// `root.querySelector(selector)` / `root.querySelectorAll(selector)`。
export const VISIBLE_DOM_HELPERS = `
  const isVisibleNode = node => {
    if (!node) return false
    try {
      // Chromium 的 checkVisibility 直接反映 display:none / visibility:hidden /
      // content-visibility，不会因激活容器在某一帧尺寸为 0 而误判，优先使用。
      // 注意：无参数调用不会检查 visibility:hidden 与 opacity:0，必须显式开启，
      // 否则多标签邮箱里被隐藏的旧邮件容器会被误判为可见。
      if (typeof node.checkVisibility === 'function') {
        return node.checkVisibility({ checkVisibilityCSS: true, checkOpacity: true })
      }
      // 兜底：无 checkVisibility 时用尺寸判断（happy-dom / 旧浏览器）。
      return Boolean(node.offsetWidth || node.offsetHeight || node.getClientRects().length)
    } catch {
      return false
    }
  }
  const queryAllSafe = (root, selector) => {
    if (!root || !selector) return []
    try {
      return [...root.querySelectorAll(selector)]
    } catch {
      return []
    }
  }
  // 可见优先。真实浏览器里 checkVisibility 能区分隐藏容器，找不到可见节点时不回退旧节点；
  // 无 checkVisibility 时退回首个匹配，保持旧环境与单测行为一致。
  const pickVisible = (root, selector) => {
    const nodes = queryAllSafe(root, selector)
    const visible = nodes.find(isVisibleNode)
    if (visible) return visible
    const hasCheckVisibility = nodes.some(node => typeof node.checkVisibility === 'function')
    if (hasCheckVisibility) return null
    return nodes[0] || null
  }
  // 全部可见节点；真实浏览器里找不到可见节点时不回退隐藏节点，
  // 无 checkVisibility 时退回全部匹配，避免采集逻辑因隐藏而拿到空集。
  const pickVisibleAll = (root, selector) => {
    const nodes = queryAllSafe(root, selector)
    const visible = nodes.filter(isVisibleNode)
    if (visible.length) return visible
    const hasCheckVisibility = nodes.some(node => typeof node.checkVisibility === 'function')
    if (hasCheckVisibility) return []
    return nodes
  }
`

// 供单测断言 provider 是否已接入，避免新 provider 漏用而静默回到 querySelector。
export const VISIBLE_DOM_HELPER_NAMES = ['isVisibleNode', 'pickVisible', 'pickVisibleAll']
