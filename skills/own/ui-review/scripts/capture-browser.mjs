#!/usr/bin/env node
/**
 * 用户浏览器通道采集：用真实浏览器（带登录态 / 用户插件 / 真实字体渲染）采集页面。
 *
 * 三个通道，按 --channel 选择：
 *   bsk        browser-skill 的 bsk CLI，驱动用户已登录的 Chromium（需已安装 bsk + 扩展）
 *   chrome     复制本机 Chrome 的 Cookies + Local State 到临时 profile 后启动（零额外依赖，可复用登录态）
 *   persistent Playwright 持久化上下文，首次用 --login 手动登录一次，之后长期复用
 *   headless   回退到无登录态的无头浏览器（等价于 capture.mjs）
 *   auto       bsk → persistent（若已装 playwright）→ headless；不自动复制 Chrome profile
 *
 * 用法:
 *   node capture-browser.mjs --target https://internal.app/page --out .uireview/capture.json --viewports 1440,768,375
 *   node capture-browser.mjs --target <url> --channel persistent --login        # 首次手动登录
 *   node capture-browser.mjs --target <url> --channel chrome                     # 复用本机 Chrome 登录态
 */

import { mkdirSync, writeFileSync, copyFileSync, cpSync, existsSync, mkdtempSync, rmSync, statSync, readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir, homedir } from 'node:os';
import path from 'node:path';
import { collectAt, COLLECT_JS, FREEZE_CSS, loginWall } from './capture.mjs';
import { findChrome, isUrl, toFileUrl } from './lib/browser.mjs';

/* 冻结动画 + 采集，合并成一次 evaluate，减少往返 */
const FREEZE_AND_COLLECT = `(function(){var s=document.createElement('style');s.textContent=${JSON.stringify(FREEZE_CSS)};(document.head||document.documentElement).appendChild(s);return ${COLLECT_JS}})()`;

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

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/* ---------------- 通道探测 ---------------- */

function bskAvailable() {
  try {
    const r = spawnSync('bsk', ['status'], { encoding: 'utf8', timeout: 15000 });
    return r.status === 0;
  } catch { return false; }
}

/* bsk session start 会打印「4-letter session id」，但周围可能夹带其他 4 字单词，
   因此优先 JSON → 带标签 → 独立成行 → 兜底，避免误取 done/open/load 之类的词。 */
function parseSessionId(out) {
  const s = String(out || '').trim();
  if (!s) return null;
  try {
    const j = JSON.parse(s);
    const v = j.session_id || j.sessionId || j.id
      || (j.session && (j.session.id || j.session.session_id))
      || (typeof j.value === 'string' ? j.value : null);
    if (v && typeof v !== 'object') return String(v).trim();
  } catch {}
  const labeled = s.match(/(?:session(?:\s*id)?|\bsid\b|\bid)\s*[:=#]?\s*["']?([A-Za-z0-9_-]{3,64})["']?/i);
  if (labeled) return labeled[1];
  const lines = s.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  for (const l of lines) { const m = l.match(/^["'\[\(]?([A-Za-z]{4})["'\]\)]?$/); if (m) return m[1]; }
  const stop = new Set(['done', 'open', 'load', 'true', 'wait', 'null', 'fail', 'info', 'bsk!']);
  for (const l of lines) {
    for (const m of l.matchAll(/\b([A-Za-z0-9]{4})\b/g)) if (!stop.has(m[1].toLowerCase())) return m[1];
  }
  return null;
}

function chromeRunning() {
  try {
    if (process.platform === 'win32') {
      const r = spawnSync('tasklist', ['/FI', 'IMAGENAME eq chrome.exe'], { encoding: 'utf8' });
      return /chrome\.exe/i.test(String(r.stdout || ''));
    }
    const r = spawnSync('pgrep', ['-i', 'Google Chrome'], { encoding: 'utf8' });
    return r.status === 0 && !!String(r.stdout || '').trim();
  } catch { return false; }
}

/* 解析 "a=1; b=2" → Playwright cookie 数组（用于持久化上下文） */
function cookieList(cookieStr, url) {
  if (!cookieStr) return [];
  let host = null;
  try { host = new URL(url).hostname; } catch {}
  if (!host) return [];
  return String(cookieStr).split(';').map((s) => s.trim()).filter(Boolean).map((s) => {
    const i = s.indexOf('=');
    if (i < 0) return null;
    return { name: s.slice(0, i).trim(), value: s.slice(i + 1).trim(), domain: host, path: '/' };
  }).filter(Boolean);
}

async function playwrightAvailable() {
  try { await import('playwright'); return true; } catch { return false; }
}

function chromeProfileDir() {
  const cands = [
    path.join(homedir(), 'Library/Application Support/Google/Chrome'),
    path.join(homedir(), '.config/google-chrome'),
    path.join(homedir(), 'AppData/Local/Google/Chrome/User Data'),
  ];
  for (const d of cands) if (existsSync(path.join(d, 'Local State'))) return d;
  return null;
}

/* ---------------- 通道 1：bsk（用户已登录浏览器） ---------------- */

function parseBskJson(out) {
  const s = String(out || '').trim();
  if (!s) return null;
  try {
    const j = JSON.parse(s);
    if (j && Array.isArray(j.elements)) return j;
    for (const k of ['result', 'value', 'data', 'output']) {
      const v = j[k];
      if (v && Array.isArray(v.elements)) return v;
      if (typeof v === 'string') {
        try { const vv = JSON.parse(v); if (vv && Array.isArray(vv.elements)) return vv; } catch {}
      }
    }
  } catch {}
  const m = s.match(/\{[\s\S]*"elements"[\s\S]*\}/);
  if (m) { try { return JSON.parse(m[0]); } catch {} }
  return null;
}

async function runBsk(target, viewports, { width, height, wait, outdir, login }) {
  const start = spawnSync('bsk', ['session', 'start', '--width', String(width), '--height', String(height),
    ...(login ? [] : ['--no-focus'])], { encoding: 'utf8', timeout: 60000 });
  if (start.status !== 0) throw new Error('bsk session start 失败：' + (start.stderr || start.stdout || '').slice(0, 300));
  const sid = parseSessionId(start.stdout) || parseSessionId(start.stderr);
  if (!sid) throw new Error('无法从 bsk session start 输出解析 session id（可运行 `bsk session list` 查看）。原始输出：' + String(start.stdout || start.stderr || '').slice(0, 200));
  console.error(`  · bsk session ${sid} 已启动${login ? '（请在新窗口中完成登录，然后回到终端按回车）' : ''}`);
  if (login) { process.stdin.resume(); await new Promise((r) => process.stdin.once('data', r)); }

  const views = {};
  try {
    spawnSync('bsk', ['navigate', target, '--session', sid], { encoding: 'utf8', timeout: 90000 });
    await sleep(wait);
    for (const w of viewports) {
      spawnSync('bsk', ['emulate', '--session', sid, '--width', String(w), '--height', String(Math.round(height * 0.9))], { encoding: 'utf8', timeout: 30000 });
      await sleep(400);
      const ev = spawnSync('bsk', ['evaluate', FREEZE_AND_COLLECT, '--session', sid, '--json'], {
        encoding: 'utf8', timeout: 60000, maxBuffer: 64 * 1024 * 1024,
      });
      const data = parseBskJson(ev.stdout) || parseBskJson(ev.stderr);
      const shot = path.join(outdir, `shot-${w}.png`);
      spawnSync('bsk', ['screenshot', '--session', sid, '--out', shot], { encoding: 'utf8', timeout: 60000 });
      if (!data || !Array.isArray(data.elements)) {
        console.error(`  ⚠ 视口 ${w} 未能取回 DOM 快照（bsk evaluate 返回格式未识别），仅保留截图`);
        views[String(w)] = { width: w, height, docWidth: w, docHeight: height, elements: [], shot, full: null, hasHScroll: false, viewportWidth: w };
        continue;
      }
      views[String(w)] = { ...data, width: w, height, shot, full: null, viewportWidth: data.viewportWidth || w };
      console.error(`  ✓ 视口 ${w}px：${data.elements.length} 个元素`);
    }
  } finally {
    spawnSync('bsk', ['session', 'stop', sid], { encoding: 'utf8', timeout: 30000 });
    console.error(`  · bsk session ${sid} 已关闭`);
  }
  return views;
}

/* ---------------- 通道 2：复用本机 Chrome 登录态 ---------------- */

function buildReusedProfile() {
  const src = chromeProfileDir();
  if (!src) throw new Error('未找到本机 Chrome 用户数据目录');
  const dest = mkdtempSync(path.join(tmpdir(), 'uireview-profile-'));
  const cleanup = () => { try { rmSync(dest, { recursive: true, force: true }); } catch {} };
  const prof = activeProfileName(src);
  const copied = [];
  const failed = [];
  // ① 单文件：Cookie 库 + 加密密钥包装（Local State）+ 偏好
  const copyList = [
    ['Local State', 'Local State'],
    [`${prof}/Cookies`, `${prof}/Cookies`],
    [`${prof}/Cookies-journal`, `${prof}/Cookies-journal`],
    [`${prof}/Preferences`, `${prof}/Preferences`],
  ];
  for (const [rel, out] of copyList) {
    const s = path.join(src, rel);
    if (!existsSync(s)) continue;
    try {
      mkdirSync(path.dirname(path.join(dest, out)), { recursive: true });
      copyFileSync(s, path.join(dest, out));
      copied.push(path.basename(out));
    } catch { failed.push(rel); }
  }
  // ② 目录：站点存储。**只拷 Cookies 是不够的** —— SPA / 设计工具普遍把登录票据放在
  //    localStorage（如 Ardot 的 authToken 同时写 Cookie 与 Local Storage）；
  //    不拷这些目录会出现「文件都复制成功，却仍落到登录页」的静默失败。
  const storageDirs = ['Local Storage', 'Session Storage', 'IndexedDB', 'Network', 'Service Worker'];
  for (const d of storageDirs) {
    const s = path.join(src, prof, d);
    if (!existsSync(s)) continue;
    try {
      cpSync(s, path.join(dest, prof, d), { recursive: true });
      copied.push(d);
    } catch { failed.push(d); }
  }
  const cookiesSrc = path.join(src, `${prof}/Cookies`);
  if (existsSync(cookiesSrc) && !existsSync(path.join(dest, `${prof}/Cookies`))) {
    cleanup();
    throw new Error('未能复制 Chrome Cookies（很可能被运行中的 Chrome 锁定）。请先完全退出 Chrome 再试，或改用 `--channel bsk` / `--channel persistent --login`');
  }
  if (!copied.length) { cleanup(); throw new Error('未能复制任何 Chrome 登录数据'); }
  if (failed.length) console.error(`  ⚠ 部分登录数据复制失败（${failed.join(', ')}），登录态可能不完整`);
  return { dir: dest, src, profile: prof, copied, cleanup };
}

/* Chrome 实际使用的 profile 目录（默认 Default，可能是 Profile 1/2…） */
function activeProfileName(src) {
  try {
    const ls = JSON.parse(readFileSync(path.join(src, 'Local State'), 'utf8'));
    const last = ls && ls.profile && ls.profile.last_used;
    if (last && existsSync(path.join(src, last, 'Cookies'))) return last;
  } catch {}
  for (const cand of ['Default', 'Profile 1', 'Profile 2', 'Profile 3']) {
    if (existsSync(path.join(src, cand, 'Cookies'))) return cand;
  }
  return 'Default';
}

/* ---------------- 通道 3：Playwright 持久化上下文 ---------------- */

async function runPersistent(target, viewports, { width, height, wait, outdir, profileDir, login, cookie }) {
  const { chromium } = await import('playwright');
  mkdirSync(profileDir, { recursive: true });
  const ctx = await chromium.launchPersistentContext(profileDir, {
    headless: !login,
    viewport: { width, height },
    deviceScaleFactor: 1,
    args: ['--force-device-scale-factor=1'],
  });
  const views = {};
  try {
    const cl = cookieList(cookie, target);
    if (cl.length) { try { await ctx.addCookies(cl); } catch {} }
    const page = ctx.pages()[0] || await ctx.newPage();
    await page.goto(target, { waitUntil: 'load', timeout: 90000 }).catch(() => {});
    if (login) {
      console.error('\n  ⏸  请在打开的浏览器窗口中完成登录，完成后回到终端按【回车】继续…');
      process.stdin.resume();
      await new Promise((r) => process.stdin.once('data', r));
      await page.reload({ waitUntil: 'load', timeout: 60000 }).catch(() => {});
    }
    await sleep(wait);
    for (const w of viewports) {
      await page.setViewportSize({ width: w, height: Math.round(height * 0.9) });
      await sleep(500);
      await page.addStyleTag({ content: FREEZE_CSS }).catch(() => {});
      const data = await page.evaluate(COLLECT_JS);
      const shot = path.join(outdir, `shot-${w}.png`);
      await page.screenshot({ path: shot, fullPage: true });
      views[String(w)] = { ...data, width: w, height, shot, full: shot };
      console.error(`  ✓ 视口 ${w}px：${data.elements.length} 个元素`);
    }
  } finally {
    await ctx.close();
  }
  return views;
}

/* ---------------- 主流程 ---------------- */

async function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.target) {
    console.error('用法: node capture-browser.mjs --target <url> [--out capture.json] [--channel auto|bsk|chrome|persistent|headless] [--profile <dir>] [--login] [--viewports 1440,768,375]');
    process.exit(1);
  }
  const out = path.resolve(a.out || path.join(a.outdir || '.uireview', 'capture.json'));
  const outdir = path.dirname(out);
  mkdirSync(outdir, { recursive: true });

  const baseW = Number(a.width) || 1440;
  const height = Number(a.height) || 900;
  const vpRaw = a.viewports;
  const viewports = (!vpRaw || vpRaw === true || vpRaw === 'false' || vpRaw === 'none')
    ? [baseW]
    : String(vpRaw).split(',').map((s) => Number(s.trim())).filter(Boolean);
  const wait = Number(a.wait) || 1500;
  const profileDir = path.resolve(a.profile || path.join(outdir, 'browser-profile'));
  let channel = String(a.channel || 'auto');
  const target = isUrl(a.target) ? a.target : toFileUrl(path.resolve(a.target));

  if (channel === 'auto') {
    if (bskAvailable()) channel = 'bsk';
    else if (await playwrightAvailable()) channel = 'persistent';
    else if (findChrome()) channel = 'headless';
    else throw new Error('无可用浏览器通道：安装 bsk（browser-skill）或 playwright，或安装 Chrome');
    console.error(`  · 自动选择通道：${channel}`);
  }

  let views = {};
  let cleanup = null;
  let browserOpts = {};

  if (channel === 'bsk') {
    if (!bskAvailable()) throw new Error('通道 bsk 不可用：未检测到可用的 bsk CLI（browser-skill）');
    views = await runBsk(target, viewports, { width: baseW, height, wait, outdir, login: !!a.login });
  } else if (channel === 'chrome') {
    if (!findChrome()) throw new Error('通道 chrome 不可用：未找到 Chrome');
    if (chromeRunning()) console.error('  ⚠ 检测到 Chrome 正在运行，Cookies 数据库可能被锁定；建议先完全退出 Chrome 再试，或改用 --channel persistent --login');
    const p = buildReusedProfile();
    cleanup = p.cleanup;
    console.error(`  · 已复用本机 Chrome 登录数据（profile: ${p.profile}）：${p.copied.join(', ')} → 临时目录，用完即删`);
    browserOpts = { userDataDir: p.dir, headless: true, engine: 'cdp', extraArgs: ['--disable-features=ChromeWhatsNewUI'] };
    for (const w of viewports) {
      views[String(w)] = await collectAt(target, w, w === baseW ? height : Math.round(height * 0.9), {
        scale: 1, wait, outdir, shotName: `shot-${w}.png`, cookie: null, full: true, browserOpts,
      });
      console.error(`  ✓ 视口 ${w}px：${views[String(w)].elements.length} 个元素`);
    }
  } else if (channel === 'persistent') {
    if (!(await playwrightAvailable())) throw new Error('通道 persistent 需要 playwright：npm i playwright && npx playwright install chromium');
    views = await runPersistent(target, viewports, { width: baseW, height, wait, outdir, profileDir, login: !!a.login, cookie: a.cookie });
  } else if (channel === 'headless') {
    for (const w of viewports) {
      views[String(w)] = await collectAt(target, w, w === baseW ? height : Math.round(height * 0.9), {
        scale: 1, wait, outdir, shotName: `shot-${w}.png`, cookie: a.cookie, full: true, browserOpts,
      });
      console.error(`  ✓ 视口 ${w}px：${views[String(w)].elements.length} 个元素`);
    }
  } else {
    throw new Error(`未知通道: ${channel}`);
  }

  if (cleanup) cleanup();

  // 拿到登录页却继续出报告 = 把「没登录」当成「页面长这样」。任何通道都要拦。
  const primaryView = views[String(baseW)] || Object.values(views)[0];
  const lw = loginWall(primaryView);
  if (lw) {
    throw new Error(`目标页落到了登录页（${lw}），不是你要验的实现页。常见原因与对策：\n` +
      '  · 浏览器里其实没登录该站点，或登录的是另一个 profile → 确认后重试；\n' +
      '  · 站点的登录票据存在 localStorage 而非 Cookie（设计工具 / SPA 常见）→ 用 `--channel chrome`（会一并复制 Local Storage 等站点存储）；\n' +
      '  · 需要用有头窗口手动登录一次 → `--channel persistent --login`；\n' +
      '  · 也可以直接 `--cookie "k=v"` 补充登录态。');
  }

  writeFileSync(out, JSON.stringify({
    meta: {
      target: a.target,
      generatedAt: new Date().toISOString(),
      viewports,
      primary: String(baseW),
      scale: 1,
      channel,
      note: channel === 'headless'
        ? '无头浏览器采集，未携带任何登录态'
        : `通过「${channel}」通道采集，已复用浏览器登录态`,
    },
    views,
  }, null, 2));
  console.log(out);
}

try {
  await main();
} catch (e) {
  console.error('✗ 浏览器通道采集失败:', e.message);
  process.exit(1);
}
