#!/usr/bin/env node
/**
 * Ardot 设计稿 → 设计帧 PNG 导出（给 ui-review 当设计源用）
 *
 * 为什么需要它：Ardot 画布是 WebGL，普通 headless 浏览器拿到的是**空白画布**；
 * 而且它的登录态同时写在 Cookie 与 localStorage，只复制 Cookies 会静默落到登录页。
 * 本脚本把这两件事都处理掉：
 *   ① launchCanvas() 保留 GPU / SwiftShader（不禁用 GPU 与软件光栅化）
 *   ② 复制本机 Chrome 的 Cookies **+ Local Storage / IndexedDB / Session Storage**
 *   ③ 隐藏左右面板与工具条、把缩放控件移出视口（DOM 文本仍可读），
 *      选中图层 → Shift+2 缩放至选中 → 读缩放比例与帧尺寸徽标 → 按中心对齐精确裁剪
 *
 * 用法:
 *   node design-ardot.mjs --url "https://<DESIGN_TOOL_HOST>/file/xxx?node_id=0%3A1" --out .uireview/design
 *   node design-ardot.mjs --url <url> --layers "PC 工作台总览,移动端 日程"      # 只导指定帧
 *   node design-ardot.mjs --url <url> --headful                                # 画布异常时改有头
 *
 * 产出：<out>/<slug>.png 与 <out>/manifest.json（含 designW/designH 与裁剪参数）
 * 完成后把 manifest.json 里的 file 填进 pages.json 的 design 字段即可。
 */

import { mkdirSync, writeFileSync, copyFileSync, cpSync, existsSync, rmSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import path from 'node:path';
import { launchCanvas } from './lib/browser.mjs';
import { ensureImageDeps } from './lib/deps.mjs';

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

const VW = 1680, VH = 1050, SCALE = 2, INSET = 2;

/** Ardot 设计图层里画布尺寸可能是任意值，这里按「缩放至选中」后的中心对齐裁剪 */
const HIDE_CSS =
  '[class*="drawer_drawer-left"],[class*="drawer_drawer-right"],[class*="toolbar"],[class*="Toolbar"]{display:none!important}' +
  '[class*="zoom"],[class*="Zoom"]{position:fixed!important;left:-9000px!important;top:0!important;opacity:0!important;pointer-events:none!important}';

/** 本机 Chrome 的 profile 目录（macOS / Linux / Windows） */
function chromeProfileRoot() {
  const cands = [
    path.join(homedir(), 'Library/Application Support/Google/Chrome'),      // macOS
    path.join(homedir(), '.config/google-chrome'),                          // Linux
    process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Google/Chrome/User Data'), // Windows
  ].filter(Boolean);
  for (const c of cands) if (existsSync(path.join(c, 'Local State'))) return c;
  return null;
}

/**
 * 复制登录态到临时 profile。
 * 关键：**必须把 Local Storage / IndexedDB / Session Storage 一起复制** ——
 * 画布型设计工具（Ardot 等）的登录 token 往往只在 localStorage，只给 Cookie 会静默落到登录页。
 */
function buildProfile(srcRoot, dst, profileName) {
  rmSync(dst, { recursive: true, force: true });
  mkdirSync(dst, { recursive: true });
  const copied = [];
  const one = (rel) => {
    const s = path.join(srcRoot, rel);
    if (!existsSync(s)) return;
    const d = path.join(dst, rel);
    mkdirSync(path.dirname(d), { recursive: true });
    try { copyFileSync(s, d); copied.push(rel); } catch {}
  };
  one('Local State');
  one(`${profileName}/Cookies`);
  one(`${profileName}/Cookies-journal`);
  one(`${profileName}/Preferences`);
  one(`${profileName}/Local State`);
  for (const x of ['Local Storage', 'Session Storage', 'IndexedDB', 'Network', 'Service Worker']) {
    const rel = `${profileName}/${x}`;
    const s = path.join(srcRoot, rel);
    if (!existsSync(s)) continue;
    try { cpSync(s, path.join(dst, rel), { recursive: true }); copied.push(rel + '/'); } catch {}
  }
  return copied;
}

const slugify = (s) => s.trim().replace(/[^\w\u4e00-\u9fa5]+/g, '-').replace(/^-|-$/g, '') ||
  'frame-' + Math.random().toString(36).slice(2, 7);

async function main() {
  const a = parseArgs(process.argv.slice(2));
  const url = a.url;
  if (!url) {
    console.error('缺少 --url（Ardot 设计稿链接）');
    process.exit(2);
  }
  const outDir = path.resolve(a.out || '.uireview/design');
  const profileName = a.profile || 'Default';
  mkdirSync(outDir, { recursive: true });

  const srcRoot = chromeProfileRoot();
  let userDataDir;
  if (srcRoot) {
    userDataDir = path.join(tmpdir(), 'uir-ardot-' + Date.now().toString(36));
    const copied = buildProfile(srcRoot, userDataDir, profileName);
    console.log('已复用本机 Chrome 登录态：' + copied.length + ' 项（含 Local Storage / IndexedDB）');
  } else {
    console.log('⚠ 未找到本机 Chrome profile；将用干净 profile（需登录的设计稿会落到登录页）');
  }

  const b = await launchCanvas({
    width: VW, height: VH, scale: SCALE,
    userDataDir,
    headless: !a.headful,
  });
  const page = await b.open('about:blank');
  await page.send('Page.navigate', { url });
  await page.waitReady();
  await sleep(Number(a.wait || 15000));
  const title = await page.evaluate('document.title');
  console.log('页面标题：' + title);
  if (/登录|login|sign\s*in/i.test(String(title))) {
    await b.close();
    throw new Error('落在登录页（标题：' + title + '）。请先在 Chrome 里登录该设计工具，或加 --headful 手动登录后重试。');
  }

  await page.evaluate(`(function(){var s=document.createElement('style');s.id='uir-hide';s.textContent=${JSON.stringify(HIDE_CSS)};document.head.appendChild(s);return 1})()`);
  await sleep(600);

  // 列图层（左侧设计图层列表）
  let layers = [];
  if (typeof a.layers === 'string' && a.layers.trim()) {
    layers = a.layers.split(',').map((s) => s.trim()).filter(Boolean);
  } else {
    const raw = await page.evaluate(`JSON.stringify((function(){
      var out=[], seen={};
      var els=[].slice.call(document.querySelectorAll('div,span,li'));
      for(var i=0;i<els.length;i++){
        var t=(els[i].textContent||'').trim();
        if(!t||t.length>40||seen[t]) continue;
        if(els[i].children.length) continue;
        var r=els[i].getBoundingClientRect();
        // 只看左栏范围内的短文本
        if(r.x<0||r.x>420||r.width<=0||r.height<=0) continue;
        seen[t]=1; out.push(t);
      }
      return out;
    })())`);
    layers = JSON.parse(raw).filter((t) =>
      !/^(页面|Page|设计图层|文件|组件|资源|图层|效果|导出|历史|资产)/.test(t));
  }
  if (!layers.length) throw new Error('未从左侧图层列表读到任何图层名；用 --layers "名称1,名称2" 手动指定');
  console.log('待导出图层（' + layers.length + '）：' + layers.join(' / '));

  async function key(k, code, mod) {
    const base = { modifiers: mod, key: k, code, windowsVirtualKeyCode: k.toUpperCase().charCodeAt(0) };
    await page.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...base });
    await page.send('Input.dispatchKeyEvent', { type: 'keyUp', ...base });
  }

  /** 读「缩放百分比」与「帧尺寸徽标」(如 1440 × 900) */
  async function readZoomAndSize() {
    return JSON.parse(await page.evaluate(`JSON.stringify((function(){
      function scan(root){
        var els=[].slice.call(root.querySelectorAll('*')), z=null, s=null;
        for(var i=0;i<els.length;i++){
          var t=(els[i].textContent||'').trim();
          if(z===null && t.length<=5 && /^\\d{1,3}%$/.test(t)) z=parseInt(t,10);
          if(!s){ var m=t.match(/^(\\d{2,5})\\s*[×x]\\s*(\\d{2,5})$/); if(m) s={w:+m[1],h:+m[2]}; }
          if(z!==null&&s) break;
        }
        return {zoom:z,size:s};
      }
      var zc=document.querySelector('[class*="zoom"],[class*="Zoom"]');
      var r=zc?scan(zc):{zoom:null,size:null};
      if(r.zoom===null||!r.size){ var f=scan(document); if(r.zoom===null) r.zoom=f.zoom; if(!r.size) r.size=f.size; }
      return r;
    })())`));
  }

  // 先聚焦画布并缩放至适应，确保所有帧进入视口
  await page.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: VW / 2, y: VH / 2, button: 'left', clickCount: 1 });
  await page.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: VW / 2, y: VH / 2, button: 'left', clickCount: 1 });
  await sleep(400);
  await key('1', 'Digit1', 8);
  await sleep(1800);

  const deps = await ensureImageDeps();
  const manifest = [];
  for (let i = 0; i < layers.length; i++) {
    const name = layers[i];
    const hit = await page.evaluate(`(function(){
      var t=${JSON.stringify(name)};
      var hit=[].slice.call(document.querySelectorAll('div,span,li')).filter(function(e){return (e.textContent||'').trim()===t});
      if(!hit.length) return 0;
      var el=hit[hit.length-1], b=el.getBoundingClientRect();
      var o={bubbles:true,cancelable:true,view:window,button:0,clientX:b.left+b.width/2,clientY:b.top+b.height/2};
      ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(function(x){
        var C=x.indexOf('pointer')===0?(window.PointerEvent||MouseEvent):MouseEvent; el.dispatchEvent(new C(x,o));
      });
      return 1;
    })()`);
    if (!hit) { console.log(`  · 跳过「${name}」：图层列表里没命中`); continue; }
    await sleep(1400);
    await key('2', 'Digit2', 8);       // 缩放至选中（居中对齐）
    await sleep(1700);
    const { zoom, size } = await readZoomAndSize();
    if (!size) { console.log(`  · 跳过「${name}」：读不到帧尺寸徽标（可加 --wait 延长等待）`); continue; }
    const z = (zoom || 100) / 100;
    const cw = size.w * z - INSET * 2, ch = size.h * z - INSET * 2;
    const cx = (VW - size.w * z) / 2 + INSET, cy = (VH - size.h * z) / 2 + INSET;
    const slug = slugify(name);
    const file = path.join(outDir, slug + '.png');
    const r = await page.send('Page.captureScreenshot', {
      format: 'png',
      clip: { x: cx, y: cy, width: cw, height: ch, scale: 1 },
      captureBeyondViewport: false,
    });
    writeFileSync(file, Buffer.from(r.data, 'base64'));
    let px = '';
    if (deps && deps.PNG) { try { const im = deps.PNG.sync.read(Buffer.from(r.data, 'base64')); px = im.width + '×' + im.height; } catch {} }
    console.log(`  · [${i + 1}/${layers.length}] ${name}  ${size.w}×${size.h} @zoom ${zoom}%  → ${slug}.png (${px})`);
    manifest.push({ name, slug, designW: size.w, designH: size.h, zoom: z, file, clip: { x: cx, y: cy, w: cw, h: ch } });
  }

  writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify(manifest, null, 1));
  await b.close();
  if (userDataDir) { try { rmSync(userDataDir, { recursive: true, force: true }); } catch {} }
  console.log('\n✓ 导出 ' + manifest.length + ' 帧 → ' + outDir);
  console.log('  下一步：把 manifest.json 里每帧的 file 填进 pages.json 的 design 字段，再跑 review-multi.mjs');
  if (!manifest.length) process.exit(1);
}

main().catch((e) => { console.error('✗ ' + e.message); process.exit(1); });
