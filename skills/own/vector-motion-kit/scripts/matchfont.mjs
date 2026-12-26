#!/usr/bin/env node
/**
 * 字体匹配：在候选字体目录里找出与目标墨迹宽高比最接近的字体。
 *
 * 用法:
 *   node matchfont.mjs <fontDir> "<text>" <targetW> <targetH> [weight=400] [italic=0]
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
const tw = Number(process.argv[4]);
const th = Number(process.argv[5]);
const weight = process.argv[6] || '400';
const wantItalic = process.argv[7] === '1';

function hasFvar(buf) {
  const numTables = buf.readUInt16BE(4);
  for (let i = 0; i < numTables; i++) {
    const off = 12 + i * 16;
    const tag = buf.toString('latin1', off, off + 4);
    if (tag === 'fvar') return true;
  }
  return false;
}

const files = fs
  .readdirSync(dir)
  .filter((f) => /\.(ttf|otf)$/i.test(f))
  .filter((f) => (wantItalic ? /italic/i.test(f) : !/italic/i.test(f)));

const faces = files.map((f, i) => {
  const buf = fs.readFileSync(path.join(dir, f));
  const variable = hasFvar(buf);
  const base = f.replace(/\.(ttf|otf)$/i, '');
  let w;
  if (variable) w = '100 900';
  else if (/black|900/i.test(base)) w = '900';
  else if (/extrabold|800/i.test(base)) w = '800';
  else if (/bold|700/i.test(base)) w = '700';
  else if (/semibold|600/i.test(base)) w = '600';
  else if (/medium|500/i.test(base)) w = '500';
  else w = '400';
  const style = /italic/i.test(base) ? 'italic' : 'normal';
  return {
    i,
    file: f,
    variable,
    weight: w,
    style,
    css: `@font-face{font-family:"F${i}";src:url("${pathToFileURL(
      path.join(dir, f)
    ).href}");font-weight:${w};font-style:${style};}`,
  };
});

const html = `<!doctype html><meta charset="utf-8"><style>${faces
  .map((f) => f.css)
  .join('\n')}</style><body><script>
window.__run = (list, text, weight) => list.map((f) => {
  const c = document.createElement('canvas');
  const ctx = c.getContext('2d');
  ctx.font = (f.style === 'italic' ? 'italic ' : '') + weight + ' 100px "F' + f.i + '"';
  const m = ctx.measureText(text);
  const W = m.actualBoundingBoxLeft + m.actualBoundingBoxRight;
  const H = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent;
  return { i: f.i, W, H, A: m.actualBoundingBoxAscent, D: m.actualBoundingBoxDescent };
});
</script></body>`;

const browser = await puppeteer.launch({
  executablePath: CHROME,
  args: ['--no-sandbox', '--allow-file-access-from-files'],
});
const page = await browser.newPage();
const tmp = path.join(dir, '..', '.match.html');
fs.writeFileSync(tmp, html, 'utf8');
await page.goto(pathToFileURL(tmp).href);
const failed = await page.evaluate(
  async (list, wt) => {
    const bad = [];
    await Promise.all(
      list.map(async (f) => {
        try {
          await document.fonts.load(
            (f.style === 'italic' ? 'italic ' : '') + wt + ' 100px "F' + f.i + '"',
            'Aa0'
          );
        } catch (e) {
          bad.push(f.file + ' :: ' + e.name);
        }
      })
    );
    return bad;
  },
  faces,
  weight
);
if (failed.length) console.error('FAILED FONTS:', failed.join(' | '));
const res = await page.evaluate((l, t, wt) => window.__run(l, t, wt), faces, text, weight);
await browser.close();

const rows = res.map((r) => {
  const ratio = r.W / r.H;
  const scaleW = tw / r.W;
  const hAtW = r.H * scaleW;
  const err = Math.abs(hAtW - th) / th;
  return {
    file: faces[r.i].file,
    ratio,
    sizeW: 100 * scaleW,
    hAtW,
    sizeH: 100 * (th / r.H),
    wAtH: r.W * (th / r.H),
    err,
  };
});
rows.sort((a, b) => a.err - b.err);
console.log(
  `text="${text}"  target ${tw}x${th}  ratio=${(tw / th).toFixed(3)}  weight=${weight}`
);
console.log('font                                  ratio   size@W   H@W    size@H   W@H    err%');
for (const r of rows.slice(0, 16)) {
  console.log(
    `${r.file.padEnd(38)}${r.ratio.toFixed(3).padStart(6)} ${r.sizeW
      .toFixed(1)
      .padStart(7)} ${r.hAtW.toFixed(1).padStart(6)} ${r.sizeH.toFixed(1).padStart(7)} ${r.wAtH
      .toFixed(1)
      .padStart(6)} ${(r.err * 100).toFixed(1).padStart(6)}`
  );
}
