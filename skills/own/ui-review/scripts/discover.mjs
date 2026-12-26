#!/usr/bin/env node
/**
 * 页面/视图自动发现 —— 让 skill 不依赖任何写死的页面清单或选择器。
 *
 * 只按通用语义判断，不预设任何业务属性名：
 *   A. 跳转型（多页站）：<a href> 指向**另一个文档** → 该页用 target 字段表达
 *   B. 点击型（SPA 多视图）：<button data-view> / [role=tab] / hash 锚点 → 该页用 click 字段表达
 *   C. 弹层状态：aria-haspopup / data-modal|dialog|sheet|popup|open|new|add|create → 用 click 表达
 *
 * 判定「跳转」的规则是通用的：把 href 解析成绝对地址，去掉 hash 后与本页不同 → 就是另一个文档。
 * 因此 hash 路由（#/foo）、同页锚点（#section）不会被误判成多页站。
 *
 * 产物是一份可直接喂给 review-multi.mjs 的 manifest 草稿（pages[]），
 * 名字取自元素可见文本，选择器取 id / data-* / aria-label 等稳定属性；补 design 字段即可跑。
 *
 * 用法:
 *   node discover.mjs --target <url|html> [--viewports 1440,390] [--out pages.json]
 *                     [--height 900] [--max 24] [--no-overlay] [--no-links] [--overlay-selector <css>]
 */

import { mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { launch, toFileUrl, isUrl } from './lib/browser.mjs';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function parseArgs(argv) {
  const a = {};
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith('--')) continue;
    const key = k.slice(2);
    const next = argv[i + 1];
    if (next == null || next.startsWith('--')) a[key] = true;
    else { a[key] = next; i++; }
  }
  return a;
}

const FREEZE_CSS = '*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}';

const DEFAULT_OVERLAY_SEL =
  '[aria-haspopup]:not([aria-haspopup=false]),[data-modal],[data-dialog],[data-sheet],[data-popup],[data-open],[data-new],[data-add],[data-create]';

/**
 * 浏览器侧：收集「能切换页面/视图/弹层」的候选元素。
 * overlaySel 由命令行 --overlay-selector 注入（默认用通用约定）。
 */
const DISCOVER_JS = (overlaySel) => `(function(){
  /* 生成「querySelector 一定能命中它自己」的选择器。
     关键约束：**选择器必须唯一**。实测坑 —— PC 侧边栏与移动端 tab 栏可能共用
     同一套 data-view 值，只按属性拼选择器会命中文档里第一个（在某个断点下往往
     是隐藏的那个），后续点击就点错了元素。 */
  function cssPath(el){
    if (!el || el.nodeType !== 1) return null;
    if (el.id) return '#' + CSS.escape(el.id);
    var attrs = ['data-view','data-tab','data-page','data-route','data-nav','data-target','data-testid','aria-label','name'];
    for (var i = 0; i < attrs.length; i++){
      var v = el.getAttribute && el.getAttribute(attrs[i]);
      if (!v) continue;
      var cand = el.tagName.toLowerCase() + '[' + attrs[i] + '="' + String(v).replace(/"/g, '\\\\"') + '"]';
      try { if (document.querySelectorAll(cand).length === 1) return cand; } catch (e) {}
    }

    // 退化为「祖先链」：逐层加长，直到 querySelector 的结果就是它本人
    for (var depth = 2; depth <= 8; depth++){
      var parts = [], cur = el, d = 0;
      while (cur && cur.nodeType === 1 && d < depth){
        var s = cur.tagName.toLowerCase();
        var p = cur.parentElement;
        if (p){
          var same = Array.prototype.filter.call(p.children, function(c){ return c.tagName === cur.tagName; });
          if (same.length > 1) s += ':nth-of-type(' + (same.indexOf(cur) + 1) + ')';
        }
        parts.unshift(s); cur = cur.parentElement; d++;
      }
      var path = parts.join(' > ');
      try {
        var hits = document.querySelectorAll(path);
        if (hits.length === 1 && hits[0] === el) return path;
      } catch (e) {}
      if (!cur) break;   // 已走到根仍不唯一 → 放弃（宁可不报，也不点错元素）
    }
    return null;
  }

  function visited(el){
    try { var r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; } catch (e) { return false; }
  }

  function label(el){
    var t = (el.innerText || el.textContent || el.getAttribute('aria-label') || el.title || '').trim();
    t = t.replace(/\\s+/g, ' ');
    return t.slice(0, 24);
  }

  // 是否为「当前已激活」的导航项 —— 它就是页面初始态，不必再单列一条
  function isActive(el){
    try {
      if (el.getAttribute('aria-selected') === 'true' || el.getAttribute('aria-current')) return true;
      var cl = el.className;
      if (typeof cl !== 'string') cl = (el.getAttribute('class') || '');
      return /(^|[\\s-])(active|current|selected|is-active|on)([\\s-]|$)/i.test(cl);
    } catch (e) { return false; }
  }

  // 把 href 解析成绝对地址并去掉 hash。返回 null 表示不是可导航的 URL。
  var HERE = location.href.split('#')[0];
  function resolve(href){
    if (!href) return null;
    if (/^(javascript:|mailto:|tel:|data:)/i.test(href)) return null;
    try { return new URL(href, location.href).href.split('#')[0]; } catch (e) { return null; }
  }

  function collect(selector, kind){
    var out = [];
    var nodes = document.querySelectorAll(selector);
    for (var i = 0; i < nodes.length; i++){
      var el = nodes[i];
      if (!visited(el)) continue;
      var sel = cssPath(el);
      if (!sel) continue;
      var href = el.getAttribute && el.getAttribute('href') || null;
      var abs = resolve(href);
      out.push({
        kind: kind,
        name: label(el) || (kind + ' ' + (i + 1)),
        selector: sel,
        tag: el.tagName.toLowerCase(),
        active: isActive(el),
        href: href,
        resolved: abs,
        // 指向另一个文档 = 多页站的页面；否则是同页内的视图/锚点
        navigates: !!abs && abs !== HERE,
      });
    }
    return out;
  }

  var views = [];
  views = views.concat(collect('nav a[href]', 'navLink'));
  views = views.concat(collect('[role=tab],[role=menuitem]', 'role'));
  views = views.concat(collect('[data-view],[data-tab],[data-page],[data-route],[data-nav]', 'dataAttr'));
  views = views.concat(collect('aside a[href],.sidebar a[href],[class*=side] a[href]', 'sideLink'));
  views = views.concat(collect('[aria-selected]', 'selected'));

  var overlays = collect(${JSON.stringify(overlaySel)}, 'overlay');

  // 站内链接（多页站场景）：任何同源的可导航链接都是候选页面
  var links = [];
  var as = document.querySelectorAll('a[href]');
  for (var j = 0; j < as.length; j++){
    var a = as[j];
    var abs2 = resolve(a.getAttribute('href'));
    if (!abs2) continue;
    if (abs2 === HERE) continue;                 // 同页（含 hash 锚点）不算另一个页面
    if (!visited(a)) continue;
    try { if (new URL(abs2).origin !== location.origin) continue; } catch (e) {}
    links.push({ name: label(a) || abs2, selector: cssPath(a), href: a.getAttribute('href'), resolved: abs2 });
  }

  function dedupe(list, key){
    var seen = {}, res = [];
    for (var i = 0; i < list.length; i++){
      var it = list[i], k = it[key];
      if (!k || seen[k]) continue;
      seen[k] = 1; res.push(it);
    }
    return res;
  }
  function uniqNames(list){
    var cnt = {};
    list.forEach(function(it){ cnt[it.name] = (cnt[it.name] || 0) + 1; });
    var seenN = {};
    return list.map(function(it){
      if (cnt[it.name] === 1) return it;
      seenN[it.name] = (seenN[it.name] || 0) + 1;
      return Object.assign({}, it, { name: it.name + ' #' + seenN[it.name] });
    });
  }

  var v = uniqNames(dedupe(views, 'selector'));
  var ov = uniqNames(dedupe(overlays, 'selector'));

  return {
    url: location.href,
    here: HERE,
    title: document.title,
    activeName: (v.filter(function(x){ return x.active; })[0] || {}).name || null,
    views: v.slice(0, 40),
    overlays: ov.slice(0, 20),
    links: uniqNames(dedupe(links, 'resolved')).slice(0, 40),
  };
})()`;

function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.target) {
    console.error('用法: node discover.mjs --target <url|html> [--viewports 1440,390] [--out pages.json] [--height 900] [--max 24] [--no-overlay] [--no-links] [--overlay-selector <css>]');
    process.exit(1);
  }
  const vps = String(a.viewports || a.viewport || 1440).split(',').map((s) => Number(s.trim())).filter((n) => n > 0);
  const max = Number(a.max) || 24;
  const withOverlay = !(a.overlay === false || a['no-overlay'] === true);
  const withLinks = !(a.links === false || a['no-links'] === true);
  const heightOverride = a.height && a.height !== true ? Number(a.height) : null;
  const defaultHeight = (w) => heightOverride || (w <= 480 ? 844 : 900);
  const target = isUrl(a.target) ? a.target : toFileUrl(path.resolve(a.target));

  return (async () => {
    /* 每个视口各自发现一次。
       必须在每个视口分别采集：导航形态是随断点切换的 —— PC 用侧边栏 .nav-item，
       移动端换成底部 .m-tab，两者在对方断点下 display:none，只采首视口会整批漏掉。
       `visited()` 会过滤掉不可见元素，正好保证「该断点下真的能点到」。 */
    const perVp = new Map();
    let here = null, title = null;
    for (const w of vps) {
      const browser = await launch({ width: w, height: defaultHeight(w), scale: 1, engine: 'cdp' });
      let data;
      try {
        const page = await browser.open(target);
        try { await page.evaluate(`(function(){var s=document.createElement('style');s.textContent=${JSON.stringify(FREEZE_CSS)};(document.head||document.documentElement).appendChild(s);return 1})()`); } catch {}
        await sleep(Number(a.wait) || 900);
        data = await page.evaluate(DISCOVER_JS(String(a['overlay-selector'] || DEFAULT_OVERLAY_SEL)));
        await page.close();
      } catch (e) {
        console.error(`  ⚠ ${w}px 视口发现失败：${e.message}（该视口跳过，其余继续）`);
        data = null;
      } finally {
        await browser.close();
      }
      if (!data) continue;
      here = here || data.here;
      title = title || data.title;
      perVp.set(w, data);
      const nV = data.views.filter((v) => !v.navigates).length;
      console.error(`  · ${w}px：视图 ${nV} 个、弹层 ${data.overlays.length} 个${data.activeName ? `（当前激活：${data.activeName}）` : ''}`);
    }

    const pages = [];
    // 跳转型（多页站）的 target 页在任意视口都会发现，取并集后每视口各出一份
    const crossVpTargets = [];
    const seenT = new Set();

    for (const w of vps) {
      const data = perVp.get(w);
      if (!data) continue;
      const h = defaultHeight(w);
      const activeView = data.views.find((v) => v.active);

      const clickPages = [];
      for (const v of data.views) {
        if (v.navigates) {
          const key = v.resolved;
          if (!seenT.has(key)) { seenT.add(key); crossVpTargets.push({ name: v.name || '未命名页面', target: v.resolved }); }
        } else if (!(activeView && v.selector === activeView.selector)) {
          clickPages.push({ name: v.name || '未命名视图', click: v.selector });
        }
      }
      if (withLinks) {
        for (const l of data.links) {
          const key = l.resolved;
          if (!seenT.has(key)) { seenT.add(key); crossVpTargets.push({ name: l.name || '未命名页面', target: l.resolved }); }
        }
      }
      const uniqC = clickPages.filter((p, i, arr) => arr.findIndex((q) => q.click === p.click) === i);
      if (withOverlay) {
        for (const o of data.overlays) {
          const nm = '弹层 · ' + (o.name || '未命名');
          if (!uniqC.some((q) => q.click === o.selector)) uniqC.push({ name: nm, click: o.selector });
        }
      }

      const vpTag = ` · ${w}px`;
      pages.push({
        name: (activeView ? activeView.name : (data.title || '首页')) + '（初始态）' + vpTag,
        viewport: w, height: h, click: null,
        ...(crossVpTargets.length ? { target: data.here } : {}),
      });
      for (const p of crossVpTargets) pages.push({ name: p.name + vpTag, target: p.target, viewport: w, height: h });
      for (const p of uniqC) pages.push({ name: p.name + vpTag, viewport: w, height: h, click: p.click });
    }

    const cut = pages.slice(0, max);
    const hasTargets = crossVpTargets.length > 0;
    const manifest = hasTargets
      ? { pages: cut }
      : { target: a.target, height: defaultHeight(vps[0]), pages: cut };
    if (a.out) {
      mkdirSync(path.dirname(path.resolve(a.out)), { recursive: true });
      writeFileSync(path.resolve(a.out), JSON.stringify(manifest, null, 2));
    }

    const totalClicks = cut.filter((p) => p.click).length;
    const mode = hasTargets && totalClicks ? '混合（多页站 + 视图）' : hasTargets ? '多页站（跳转型）' : 'SPA 多视图（点击型）';
    console.error(
      `✓ 形态判定：${mode} —— 视口 ${vps.length} 个、跳转页 ${crossVpTargets.length} 个、点击视图 ${totalClicks} 个` +
      `（标题：${title || '—'}）`,
    );
    console.error(`✓ manifest 草稿：${cut.length} 个待审计视图${pages.length > max ? `（原 ${pages.length} 个，被 --max ${max} 截断）` : ''}`);
    if (a.out) console.error(`✓ 已写出：${path.resolve(a.out)}（补 design/design-map 后交给 review-multi.mjs）`);
    else console.log(JSON.stringify(manifest, null, 2));
  })();
}

main().catch((e) => { console.error('✗ discover 失败:', e.message); process.exit(1); });
