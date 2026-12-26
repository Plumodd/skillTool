#!/usr/bin/env node
/**
 * 文字度量校准：用 canvas measureText 精确测量墨迹包围盒，并反推匹配目标宽度的字号。
 *
 * 用法:
 *   node fit.mjs '<json>'
 *   json = [{ id, text, font, targetW?, targetH?, ls? }]
 *     font: 例如 "700 italic 100px 'Playfair Display'"（100px 为基准字号）
 *     ls:   letter-spacing（px，按 100px 基准）
 *     targetW / targetH: 目标墨迹宽 / 高（px），给出则反推 font-size
 *
 * 输出每个 id 的基准墨迹盒（100px）与建议字号。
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
const FONT_DIR = 'C:/Users/<USER>/<SESSION_DIR>/replica/assets/fonts';

const items = JSON.parse(process.argv[2]);

const faces = [];
for (const f of fs.readdirSync(FONT_DIR)) {
  if (!/\.(ttf|otf|woff2?)$/i.test(f)) continue;
  const base = f.replace(/\.(ttf|otf|woff2?)$/i, '');
  const m = base.match(/^(.*?)-(?:v\d+-)?(latin-)?(regular|700|bold|italic)$/i);
  let family = base;
  let weight = '400';
  let style = 'normal';
  const lower = base.toLowerCase();
  if (/700|bold/.test(lower)) weight = '700';
  if (/italic/.test(lower)) style = 'italic';
  family = base
    .replace(/-(v\d+-)?(latin-)?(regular|700|bold|italic)$/i, '')
    .replace(/-/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
  faces.push(
    `@font-face{font-family:"${family}";src:url("${pathToFileURL(
      path.join(FONT_DIR, f)
    ).href}");font-weight:${weight};font-style:${style};}`
  );
}

const html = `<!doctype html><meta charset="utf-8"><style>${faces.join(
  '\n'
)}</style><body><script>
window.__run = (items) => items.map((it) => {
  const c = document.createElement('canvas');
  const ctx = c.getContext('2d');
  ctx.font = it.font;
  if (it.ls) ctx.letterSpacing = it.ls + 'px';
  const m = ctx.measureText(it.text);
  const ink = {
    left: m.actualBoundingBoxLeft,
    right: m.actualBoundingBoxRight,
    ascent: m.actualBoundingBoxAscent,
    descent: m.actualBoundingBoxDescent,
    width: m.actualBoundingBoxLeft + m.actualBoundingBoxRight,
    height: m.actualBoundingBoxAscent + m.actualBoundingBoxDescent,
    advance: m.width,
  };
  let size = null;
  let scale = null;
  if (it.targetW) { scale = it.targetW / ink.width; size = 100 * scale; }
  else if (it.targetH) { scale = it.targetH / ink.height; size = 100 * scale; }
  return { id: it.id, ink, size, scale, inkAtSize: scale ? {
    left: ink.left * scale, right: ink.right * scale,
    ascent: ink.ascent * scale, descent: ink.descent * scale,
    width: ink.width * scale, height: ink.height * scale,
    advance: ink.advance * scale } : null };
});
</script></body>`;

const browser = await puppeteer.launch({
  executablePath: CHROME,
  args: ['--no-sandbox', '--allow-file-access-from-files', '--font-render-hinting=none'],
});
const page = await browser.newPage();
const tmp = path.join(path.dirname(new URL(import.meta.url).pathname.replace(/^\//, '')), '.fit.html');
fs.writeFileSync(tmp, html, 'utf8');
await page.goto(pathToFileURL(tmp).href);
await page.evaluate(() => document.fonts.ready);
// 强制加载所有字体
await page.evaluate(async (list) => {
  await Promise.all(list.map((f) => document.fonts.load(f, 'Aa0')));
}, [...new Set(items.map((i) => i.font.replace(/\d+px/, '100px')))]);
const out = await page.evaluate((it) => window.__run(it), items);
await browser.close();

for (const r of out) {
  const f = (n) => (n == null ? '   -' : n.toFixed(1).padStart(7));
  console.log(
    `${String(r.id).padEnd(14)} ink@100 L${f(r.ink.left)} R${f(r.ink.right)} A${f(
      r.ink.ascent
    )} D${f(r.ink.descent)} W${f(r.ink.width)} H${f(r.ink.height)} adv${f(r.ink.advance)}` +
      (r.size ? `  => font-size ${r.size.toFixed(2)}px  (ink ${r.inkAtSize.width.toFixed(1)}x${r.inkAtSize.height.toFixed(1)}, A${r.inkAtSize.ascent.toFixed(1)} D${r.inkAtSize.descent.toFixed(1)})` : '')
  );
}
