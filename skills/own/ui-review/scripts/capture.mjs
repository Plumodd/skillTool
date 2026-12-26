#!/usr/bin/env node
/**
 * 实现侧采集：线上 URL / 本地 HTML → 多视口 DOM 快照 + 截图
 *             图片文件（用户发来的实现效果截图）→ 无 DOM 的合成视口，仅供图像层对照
 *
 * 产出 capture.json，结构是后续所有检测的唯一数据源：
 *   { meta, views: { "1440": { width,height,docWidth,docHeight,shot,full,elements[] } } }
 *
 * element 统一中间表示（设计侧经 normalize 后也归一到此结构）：
 *   { id, selector, tag, type, text, rect:{x,y,w,h}, styles:{...}, flags:{...}, estimated }
 *
 * 用法:
 *   node capture.mjs --target https://example.com --out .uireview/capture.json
 *   node capture.mjs --target ./impl.html --out .uireview/capture.json --viewports 1440,768,375
 *   node capture.mjs --target <url> --cookie "a=1; b=2" --wait 2000
 */

import { mkdirSync, writeFileSync, readFileSync, existsSync, copyFileSync } from 'node:fs';
import path from 'node:path';
import { launch, toFileUrl, isUrl } from './lib/browser.mjs';

/** 实现侧允许直接给「截图」：没有 DOM，只能做图像层对照（见 lib/pixdiff.mjs） */
const IMG_EXT = new Set(['.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.avif']);

/**
 * 抓到的其实是登录页？
 * 没登录 → 浏览器把登录页交给你 → 报出来的「元素级问题」全是登录页的，等于假结论。
 * 判据：正文出现登录/注册类文案，且输入框存在或页面元素异常少。
 * 所有采集通道共用（capture.mjs / capture-browser.mjs）。
 */
const LOGIN_TEXT_RE = /(登录|注册|获取验证码|忘记密码|单点登录)/;
/** 「退出登录 / 已登录 / 登录记录」是正常运维文案，先剔掉再判，避免把设置页误判成登录页 */
const LOGOUT_TEXT_RE = /退出登录|已登录|上次登录|登录记录|登录设备|登录日志|登录密码/g;
export function loginWall(view) {
  const els = (view && view.elements) || [];
  if (!els.length) return null;
  const texts = els.map((e) => String(e.text || '')).join(' ').replace(LOGOUT_TEXT_RE, ' ');
  const hits = texts.match(new RegExp(LOGIN_TEXT_RE.source, 'g')) || [];
  if (!hits.length) return null;
  const distinct = new Set(hits).size;
  const inputs = els.filter((e) => e.type === 'input').length;
  // 两类信号任一成立才判登录页：文案多样（登录/注册/验证码同时出现），或「有输入框 + 页面很小」
  const strong = distinct >= 2 || (inputs >= 1 && els.length < 150);
  if (!strong) return null;
  return `正文出现登录/注册类文案 ${distinct} 种、输入框 ${inputs} 个、元素仅 ${els.length} 个`;
}

/** 图片直链：扩展名像图，或 HEAD 回来是 image/* */
const IMG_URL_RE = /\.(png|jpe?g|webp|bmp|gif|avif)(?:[?#]|$)/i;

async function urlIsImage(u) {
  if (IMG_URL_RE.test(u)) return true;
  try {
    const r = await fetch(u, { method: 'HEAD', redirect: 'follow', signal: AbortSignal.timeout(8000) });
    return /^image\//i.test(String(r.headers.get('content-type') || ''));
  } catch { return false; }
}

async function downloadTo(u, dest) {
  const r = await fetch(u, { redirect: 'follow', signal: AbortSignal.timeout(30000) });
  if (!r.ok) throw new Error(`下载实现截图失败：HTTP ${r.status} ${u}`);
  writeFileSync(dest, Buffer.from(await r.arrayBuffer()));
  return dest;
}

/** 从 URL 里取一个可用的图片扩展名，取不到按 png */
function urlImageExt(u) {
  const m = IMG_URL_RE.exec(u);
  if (!m) return '.png';
  const e = m[1].toLowerCase();
  return '.' + (e === 'jpeg' ? 'jpg' : e);
}

/** 免依赖读图片尺寸（PNG / GIF / BMP / JPEG），读不出返回 null */
function readImageSize(file) {
  let b;
  try { b = readFileSync(file); } catch { return null; }
  if (!b || b.length < 24) return null;
  if (b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47) {
    return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };          // PNG
  }
  if (b[0] === 0x47 && b[1] === 0x49 && b[2] === 0x46) {
    return { w: b.readUInt16LE(6), h: b.readUInt16LE(8) };            // GIF
  }
  if (b[0] === 0x42 && b[1] === 0x4d) {
    return { w: Math.abs(b.readInt32LE(18)), h: Math.abs(b.readInt32LE(22)) }; // BMP
  }
  if (b[0] === 0xff && b[1] === 0xd8) {                               // JPEG
    let off = 2;
    while (off + 9 < b.length) {
      if (b[off] !== 0xff) { off++; continue; }
      const marker = b[off + 1];
      const len = b.readUInt16BE(off + 2);
      if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
        return { h: b.readUInt16BE(off + 5), w: b.readUInt16BE(off + 7) };
      }
      if (len < 2) break;
      off += 2 + len;
    }
  }
  return null;
}

/* ---------------- 浏览器内采集脚本（字符串，跨环境执行） ---------------- */

const FREEZE_CSS = '*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important;scroll-behavior:auto!important}';

const COLLECT_JS = `(function(){
  var vw = document.documentElement.clientWidth;
  var MAX = 1200;
  var SKIP = {SCRIPT:1,STYLE:1,HEAD:1,META:1,LINK:1,TITLE:1,NOSCRIPT:1,TEMPLATE:1,SOURCE:1,TRACK:1,BR:1};
  var out = [], seq = 0, stopped = false;

  function clsOf(el){
    var c = el.getAttribute && el.getAttribute('class');
    return (typeof c === 'string' && c.trim()) ? c.trim().split(/\\s+/).filter(function(x){return x && x.length < 28;}) : [];
  }
  function textOf(el){
    var s = '';
    for (var i=0;i<el.childNodes.length;i++){
      var n = el.childNodes[i];
      if (n.nodeType === 3) s += n.nodeValue;
    }
    return s.replace(/\\s+/g,' ').trim();
  }
  function sel(el){
    if (!el || el.nodeType !== 1) return '';
    if (el.id && !/^[0-9]/.test(el.id)) return '#' + el.id;
    var parts = [], p = el, guard = 0;
    while (p && p.nodeType === 1 && guard++ < 5){
      var s = p.tagName.toLowerCase();
      if (p.id && !/^[0-9]/.test(p.id)){ parts.unshift('#' + p.id); break; }
      var cl = clsOf(p).slice(0,2);
      if (cl.length) s += '.' + cl.join('.');
      var par = p.parentElement;
      if (par){
        var idx = 1, c2 = par.firstElementChild;
        while (c2 && c2 !== p){ if (c2.tagName === p.tagName) idx++; c2 = c2.nextElementSibling; }
        s += ':nth-of-type(' + idx + ')';
      }
      parts.unshift(s);
      p = p.parentElement;
    }
    return parts.join(' > ');
  }
  function typeOf(el, t){
    var tag = el.tagName.toLowerCase();
    var cl = clsOf(el).join(' ').toLowerCase();
    if (tag === 'button' || tag === 'a' && /btn|button/.test(cl)) return 'button';
    if (tag === 'img' || tag === 'svg' || tag === 'canvas' || tag === 'picture' || tag === 'video') return 'image';
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return 'input';
    if (/^h[1-6]$/.test(tag)) return 'heading';
    if (tag === 'nav' || tag === 'header' || tag === 'footer' || tag === 'aside' || tag === 'main' || tag === 'section') return 'region';
    if (tag === 'li' || tag === 'td' || tag === 'th' || tag === 'tr') return 'item';
    return t ? 'text' : 'container';
  }
  function num(v){ var n = parseFloat(v); return isNaN(n) ? 0 : n; }
  function isVisible(cs, r, csParent){
    if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    if (num(cs.opacity) === 0) return false;
    if (r.width < 1 || r.height < 1) return false;
    return true;
  }
  function meaningful(el, cs, t){
    if (t) return true;
    var tag = el.tagName.toLowerCase();
    if (tag === 'img' || tag === 'svg' || tag === 'canvas' || tag === 'input' || tag === 'button' || tag === 'select' || tag === 'textarea' || tag === 'video') return true;
    if (cs.backgroundColor && cs.backgroundColor !== 'rgba(0, 0, 0, 0)' && cs.backgroundColor !== 'transparent') return true;
    if (num(cs.borderTopWidth) > 0 || num(cs.borderLeftWidth) > 0 || num(cs.borderRightWidth) > 0 || num(cs.borderBottomWidth) > 0) return true;
    if (cs.boxShadow && cs.boxShadow !== 'none') return true;
    if (cs.backgroundImage && cs.backgroundImage !== 'none') return true;
    return false;
  }

  function snap(el, pid){
    var cs = getComputedStyle(el);
    var r = el.getBoundingClientRect();
    var t = textOf(el);
    var rect = {
      x: Math.round(r.left + (window.scrollX||0)),
      y: Math.round(r.top + (window.scrollY||0)),
      w: Math.round(r.width),
      h: Math.round(r.height)
    };
    var vis = isVisible(cs, r);
    var sw = el.scrollWidth, sh = el.scrollHeight, cw = el.clientWidth, ch = el.clientHeight;
    var tag = el.tagName.toLowerCase();
    var brokenImg = (tag === 'img') ? (el.complete && el.naturalWidth === 0) : false;

    out.push({
      id: 'e' + (++seq),
      pid: pid || null,
      selector: sel(el),
      tag: tag,
      type: typeOf(el, t),
      text: t.slice(0, 160),
      rect: rect,
      styles: {
        color: cs.color,
        backgroundColor: cs.backgroundColor,
        fontSize: Math.round(num(cs.fontSize) * 100) / 100,
        fontWeight: cs.fontWeight,
        fontFamily: (cs.fontFamily || '').split(',')[0].replace(/["']/g,''),
        lineHeight: cs.lineHeight,
        letterSpacing: cs.letterSpacing,
        textAlign: cs.textAlign,
        textDecoration: cs.textDecorationLine,
        radiusTL: num(cs.borderTopLeftRadius), radiusTR: num(cs.borderTopRightRadius),
        radiusBR: num(cs.borderBottomRightRadius), radiusBL: num(cs.borderBottomLeftRadius),
        borderTopWidth: num(cs.borderTopWidth), borderRightWidth: num(cs.borderRightWidth),
        borderBottomWidth: num(cs.borderBottomWidth), borderLeftWidth: num(cs.borderLeftWidth),
        borderTopColor: cs.borderTopColor, borderTopStyle: cs.borderTopStyle,
        paddingTop: num(cs.paddingTop), paddingRight: num(cs.paddingRight),
        paddingBottom: num(cs.paddingBottom), paddingLeft: num(cs.paddingLeft),
        marginTop: num(cs.marginTop), marginRight: num(cs.marginRight),
        marginBottom: num(cs.marginBottom), marginLeft: num(cs.marginLeft),
        gap: num(cs.rowGap) || num(cs.columnGap),
        boxShadow: cs.boxShadow,
        opacity: num(cs.opacity),
        display: cs.display,
        position: cs.position,
        overflowX: cs.overflowX,
        overflowY: cs.overflowY,
        zIndex: cs.zIndex
      },
      flags: {
        visible: vis,
        hidden: !vis,
        clippedX: sw > cw + 1,
        clippedY: sh > ch + 1,
        scrollW: sw, clientW: cw, scrollH: sh, clientH: ch,
        ellipsis: cs.textOverflow === 'ellipsis' && sw > cw + 1,
        clamp: (cs.webkitLineClamp && cs.webkitLineClamp !== 'none') ? cs.webkitLineClamp : null,
        imgBroken: brokenImg,
        outOfViewX: Math.round(r.right) > vw + 1,
        offLeft: Math.round(r.left) < -1
      }
    });
  }

  function walk(el, depth, pid){
    if (stopped || depth > 26) return;
    var kids = el.children;
    for (var i=0;i<kids.length;i++){
      if (stopped) return;
      var c = kids[i];
      if (SKIP[c.tagName]) continue;
      var cs = getComputedStyle(c);
      if (cs.display === 'none') continue;
      var r = c.getBoundingClientRect();
      var t = textOf(c);
      if (meaningful(c, cs, t) && r.width >= 2 && r.height >= 2){
        var selfId = 'e' + (seq + 1);
        snap(c, pid);
        if (out.length >= MAX){ stopped = true; return; }
        walk(c, depth + 1, selfId);
      } else {
        walk(c, depth + 1, pid);
      }
    }
  }

  var root = document.body || document.documentElement;
  snap(root, null);
  walk(root, 1, out.length ? out[0].id : null);

  return {
    viewportWidth: vw,
    // 导航后的最终地址：设计源 URL 若被重定向到登录页，靠它判定，比猜 DOM 可靠
    href: location.href,
    title: (document.title || '').slice(0, 120),
    docWidth: document.documentElement.scrollWidth,
    docHeight: document.documentElement.scrollHeight,
    hasHScroll: document.documentElement.scrollWidth > vw + 1,
    elements: out,
    truncated: stopped
  };
})()`;

const SCROLL_JS = `(async function(){
  var h = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
  for (var y = 0; y < h; y += 600){
    window.scrollTo(0, y);
    await new Promise(function(r){ setTimeout(r, 50); });
  }
  window.scrollTo(0, 0);
  await new Promise(function(r){ setTimeout(r, 120); });
  return true;
})()`;

/* ---------------- CLI ---------------- */

function parseArgs(argv) {
  const a = {};
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith('--')) continue;
    const key = k.slice(2);
    const next = argv[i + 1];
    let val;
    if (next == null || next.startsWith('--')) val = true;
    else { val = next; i++; }
    // 可重复参数：重复出现时收敛成数组（用于 --click 的「先点 A 再点 B」链）
    const REPEATABLE = new Set(['click']);
    if (REPEATABLE.has(key) && key in a) a[key] = [].concat(a[key], val);
    else a[key] = val;
  }
  return a;
}

/** 把 --click / manifest 里的 click 归一化成选择器数组，支持单个、数组、或 "a >> b" 链式写法 */
function toSelectorChain(v) {
  if (v == null || v === true) return [];
  const arr = Array.isArray(v) ? v : [v];
  return arr
    .flatMap((s) => String(s).split(/\s*>>\s*/))       // "sel1 >> sel2" 也接受
    .map((s) => s.trim())
    .filter(Boolean);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function injectCookies(page, cookieStr, url) {
  if (!cookieStr) return;
  const host = (() => { try { return new URL(url).hostname; } catch { return null; } })();
  if (!host) return;
  const cookies = String(cookieStr).split(';').map((s) => s.trim()).filter(Boolean).map((s) => {
    const idx = s.indexOf('=');
    return { name: s.slice(0, idx).trim(), value: s.slice(idx + 1).trim(), domain: host, path: '/' };
  });
  for (const c of cookies) {
    try {
      if (page.send) await page.send('Network.setCookie', c);
      else await page.evaluate(`document.cookie=${JSON.stringify(c.name + '=' + c.value + '; path=/')}`);
    } catch {}
  }
}

async function collectAt(target, width, height, { scale, wait, outdir, shotName, cookie, full, click, clickWait, browserOpts = {} }) {
  const browser = await launch({ width, height, scale, ...browserOpts });
  try {
    const page = await browser.open(target);
    await injectCookies(page, cookie, target);
    try { await page.evaluate(`(function(){var s=document.createElement('style');s.textContent=${JSON.stringify(FREEZE_CSS)};(document.head||document.documentElement).appendChild(s);return 1})()`); } catch {}
    await sleep(wait);

    // 交互驱动：SPA 的视图切换 / 弹窗都需要先点一下再快照。
    // 支持「链式点击」（先开弹窗、再切弹窗内的 tab）：--click A --click B 或 --click "A >> B"。
    // 用合成事件而不是原生 CDP 鼠标事件，是为了在 CDP 与 Playwright 两条通道下行为一致。
    const chain = toSelectorChain(click);
    for (let ci = 0; ci < chain.length; ci++) {
      const sel = chain[ci];
      const r = await page.evaluate(`(function(){
        var el = document.querySelector(${JSON.stringify(sel)});
        if (!el) return { ok: false, reason: 'not-found' };
        try { el.scrollIntoView({ block: 'center' }); } catch (e) {}
        var b = el.getBoundingClientRect();
        var opt = { bubbles: true, cancelable: true, view: window, button: 0,
                    clientX: b.left + b.width / 2, clientY: b.top + b.height / 2 };
        ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'].forEach(function (t) {
          var C = t.indexOf('pointer') === 0 ? (window.PointerEvent || MouseEvent) : MouseEvent;
          el.dispatchEvent(new C(t, opt));
        });
        return { ok: true, tag: el.tagName, text: (el.textContent || '').trim().slice(0, 40) };
      })()`);
      if (!r || !r.ok) {
        throw new Error(`--click 选择器未命中：${sel}（第 ${ci + 1}/${chain.length} 步；该元素不存在，无法切换到目标页面）`);
      }
      await sleep(Number(clickWait) || 400);
    }

    if (full) { try { await page.evaluate(SCROLL_JS); } catch {} }
    const shotFile = path.join(outdir, shotName);
    await page.screenshot(shotFile, false);
    const data = await page.evaluate(COLLECT_JS);
    let fullFile = null;
    if (full) {
      fullFile = path.join(outdir, shotName.replace(/\.png$/, '') + '-full.png');
      try { await page.screenshot(fullFile, true); } catch { fullFile = null; }
    }
    await page.close();
    return { width, height, ...data, shot: shotFile, full: fullFile };
  } finally {
    await browser.close();
  }
}

/**
 * 实现侧 = 用户提供的截图（不是 URL / HTML）：没有 DOM，elements 为空。
 * 下游会用「图像层对照」（设计图 ↔ 实现截图），不能给出元素级结论 —— 这点会在报告里显式标注。
 */
function collectFromImage(imgPath, { out, outdir, a, originalSource = null }) {
  const size = readImageSize(imgPath) || { w: Number(a.width) || 1440, h: Number(a.height) || 900 };
  const ext = path.extname(imgPath).toLowerCase();
  const shot = path.join(outdir, `shot-impl${ext}`);
  try { if (path.resolve(shot) !== imgPath) copyFileSync(imgPath, shot); } catch {}
  const vpKey = String(size.w);
  const result = {
    meta: {
      target: originalSource || imgPath,
      localFile: imgPath,
      resolved: originalSource || imgPath,
      generatedAt: new Date().toISOString(),
      label: a.label && a.label !== true ? String(a.label) : null,
      click: null,
      clickChain: [],
      viewports: [size.w],
      primary: vpKey,
      scale: 1,
      kind: 'image',
      note: '实现侧为截图，无 DOM：元素级（rect / 圆角 / 内边距 / 字号）结论不可得，只有图像层对照结论有效',
    },
    views: {
      [vpKey]: {
        width: size.w, height: size.h, docWidth: size.w, docHeight: size.h,
        shot, full: shot, elements: [], truncated: false, hasHScroll: false, kind: 'image',
      },
    },
  };
  writeFileSync(out, JSON.stringify(result, null, 2));
  console.error(`  ✓ 实现侧截图：${size.w}×${size.h}（无 DOM，仅图像层对照）`);
  console.log(out);
}

async function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.target) {
    console.error('用法: node capture.mjs --target <url|html|图片|图片直链> [--out capture.json] [--viewports 1440,768,375] [--width 1440] [--height 900] [--wait 800] [--click <选择器>]... [--label <页面名>] [--cookie "a=1;b=2"] [--outdir .uireview] [--no-full]\n  --click 可重复或写 "A >> B" 表示按顺序点击（先开弹窗再切弹窗内 tab）\n  --target 传图片（png/jpg/webp/bmp/gif）或图片直链时按「实现侧截图」处理：无 DOM，只能做图像层对照');
    process.exit(1);
  }
  const out = path.resolve(a.out || path.join(a.outdir || '.uireview', 'capture.json'));
  const outdir = path.dirname(out);
  mkdirSync(outdir, { recursive: true });

  // 实现侧直接给截图（用户发来的实现效果图）→ 不走浏览器，合成一个无 DOM 的视口
  const imgPath = !isUrl(a.target) ? path.resolve(a.target) : null;
  const asImage = imgPath && existsSync(imgPath) && IMG_EXT.has(path.extname(imgPath).toLowerCase());
  if (asImage) {
    return collectFromImage(imgPath, { out, outdir, a });
  }
  // 实现侧给的是「图片直链」（如 CDN 上的效果图）→ 同样按截图处理。
  // 不拦这一步的话，浏览器会把图片渲染成一个 <img> 页面，采到 2 个元素，
  // 于是图像层对照被跳过、报出「0 个问题」——把「没比对」说成「没问题」。
  if (isUrl(a.target) && await urlIsImage(a.target)) {
    const dest = path.join(outdir, 'impl-url' + urlImageExt(a.target));
    await downloadTo(a.target, dest);
    console.error(`  ✓ 实现侧截图直链：已下载 → ${path.basename(dest)}`);
    return collectFromImage(dest, { out, outdir, a, originalSource: a.target });
  }

  const target = isUrl(a.target) ? a.target : toFileUrl(path.resolve(a.target));
  const baseW = Number(a.width) || 1440;
  const height = Number(a.height) || 900;
  const vpRaw = a.viewports;
  const viewports = (!vpRaw || vpRaw === true || vpRaw === 'false' || vpRaw === 'none')
    ? [baseW]
    : String(vpRaw).split(',').map((s) => Number(s.trim())).filter(Boolean);
  const wait = Number(a.wait) || 800;
  const full = a['no-full'] !== true && a['no-full'] !== 'true';
  const scale = Number(a.scale) || 1;
  const clickChain = toSelectorChain(a.click);

  const views = {};
  for (const w of viewports) {
    const name = `shot-${w}.png`;
    const v = await collectAt(target, w, w === baseW ? height : Math.round(height * 0.9), {
      scale, wait, outdir, shotName: name, cookie: a.cookie, full,
      click: a.click, clickWait: a['click-wait'],
    });
    views[String(w)] = v;
    console.error(`  ✓ 视口 ${w}px 采集完成：${v.elements.length} 个元素${v.truncated ? '（已达上限被截断）' : ''}${v.hasHScroll ? ' ⚠ 存在横向滚动' : ''}`);
  }

  // 抓到登录页 = 根本没验到目标页，必须中止而不是把登录页的问题报成实现页的问题
  const primaryView = views[String(baseW)] || Object.values(views)[0];
  const lw = loginWall(primaryView);
  if (lw) {
    throw new Error(`目标页落到了登录页（${lw}），不是你要验的实现页。请改用带登录态的通道：\n` +
      '  · `--via-browser`（review.mjs）/ `capture-browser.mjs`（自动选通道）\n' +
      '  · `--channel chrome`：复用本机 Chrome 登录态（会一并复制 Local Storage 等站点存储）\n' +
      '  · `--channel persistent --login`：打开有头窗口手动登录一次后复用\n' +
      '  · 也支持直接 `--cookie "k=v"` 补充登录态');
  }

  const result = {
    meta: {
      target: a.target,
      resolved: target,
      generatedAt: new Date().toISOString(),
      label: a.label && a.label !== true ? String(a.label) : null,
      click: clickChain.length ? clickChain.join(' >> ') : null,
      clickChain,
      viewports,
      primary: String(baseW),
      scale,
      note: 'rect 为文档绝对坐标（含滚动偏移）；fontSize 单位为 px；颜色为 rgb() 字符串',
    },
    views,
  };
  writeFileSync(out, JSON.stringify(result, null, 2));
  console.log(out);
}

export { COLLECT_JS, SCROLL_JS, FREEZE_CSS, collectAt, injectCookies };

/* 作为 CLI 直接运行时才执行 main */
const invokedDirectly = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(new URL(import.meta.url).pathname);
if (invokedDirectly) main().catch((e) => { console.error('✗ capture 失败:', e.message); process.exit(1); });
