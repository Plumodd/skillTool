#!/usr/bin/env node
/**
 * 字体样张：把同一段文字用多种候选字体渲染成一张图，便于与原片肉眼比对。
 *
 * 用法:
 *   node specimen.mjs <fontDir> "<text>" <fontFile1,fontFile2,...> <size> <out.png> [weight] [ls]
 */
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const require = createRequire(import.meta.url);
const puppeteer = require(
  'C:/Users/<USER>/AppData/Local/npm-cache/_npx/42dfcf3ac96bdaaa/node_modules/puppeteer-core'
);
const CHROME =
  'C:/Users/<USER>/.cache/hyperframes/chrome/chrome-headless-shell/win64-158.0.8127.107/chrome-headless-shell-win64/chrome-headless-shell.exe';

const dir = path.resolve(process.argv[2]);
const text = process.argv[3];
const list = process.argv[4].split(',');
const size = Number(process.argv[5]);
const out = path.resolve(process.argv[6]);
const weight = process.argv[7] || '400';
const ls = process.argv[8] || '0';

function hasFvar(buf) {
  const n = buf.readUInt16BE(4);
  for (let i = 0; i < n; i++) if (buf.toString('latin1', 12 + i * 16, 16 + i * 16) === 'fvar') return true;
  return false;
}

const rows = list.map((f, i) => {
  const buf = fs.readFileSync(path.join(dir, f));
  const variable = hasFvar(buf);
  const base = f.replace(/\.(ttf|otf)$/i, '');
  let w = variable ? '100 900' : /black|900/i.test(base) ? '900' : /bold|700/i.test(base) ? '700' : '400';
  const style = /italic/i.test(base) ? 'italic' : 'normal';
  return {
    f,
    css: `@font-face{font-family:"S${i}";src:url("${pathToFileURL(path.join(dir, f)).href}");font-weight:${w};font-style:${style};}`,
    style,
  };
});

const rowH = Math.round(size * 2.1);
const html = `<!doctype html><meta charset="utf-8"><style>
${rows.map((r) => r.css).join('\n')}
body{margin:0;background:#e3dbfb;font-family:sans-serif}
.row{height:${rowH}px;display:flex;align-items:center;padding:0 24px;position:relative}
.tag{position:absolute;left:6px;top:2px;font:10px monospace;color:#7a6aa8}
.t{font-size:${size}px;font-weight:${weight};letter-spacing:${ls}em;color:#2b2540;white-space:nowrap}
</style><body>
${rows
  .map(
    (r, i) =>
      `<div class="row"><span class="tag">${r.f}</span><span class="t" style="font-family:'S${i}';${
        r.style === 'italic' ? 'font-style:italic;' : ''
      }">${text}</span></div>`
  )
  .join('\n')}
</body>`;

const browser = await puppeteer.launch({
  executablePath: CHROME,
  args: ['--no-sandbox', '--allow-file-access-from-files'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: rowH * rows.length + 8 });
const tmp = path.join(dir, '..', '.spec.html');
fs.writeFileSync(tmp, html, 'utf8');
await page.goto(pathToFileURL(tmp).href);
await page.evaluate(async (list) => {
  await Promise.all(list.map((f) => document.fonts.load(f, 'Aa0')));
}, rows.map((r, i) => `${r.style === 'italic' ? 'italic ' : ''}${weight} ${size}px "S${i}"`));
await new Promise((r) => setTimeout(r, 200));
await page.screenshot({ path: out });
await browser.close();
console.log('wrote', out);
