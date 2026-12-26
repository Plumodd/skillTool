#!/usr/bin/env node
/**
 * 定点截图：加载 HyperFrames 合成，把 GSAP 时间轴 seek 到指定时间并截图。
 * 用于「测量 → 修正」快速闭环（无需完整渲染）。
 *
 * 用法:
 *   node shoot.mjs <html> <outDir> <t1,t2,...> [scale]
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

const html = path.resolve(process.argv[2]);
const outDir = path.resolve(process.argv[3]);
const times = process.argv[4].split(',').map(Number);
const scale = Number(process.argv[5] || 1);

fs.mkdirSync(outDir, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: CHROME,
  args: ['--no-sandbox', '--allow-file-access-from-files', '--font-render-hinting=none'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 720, deviceScaleFactor: scale });
page.on('pageerror', (e) => console.error('[pageerror]', e.message));
page.on('console', (m) => {
  if (m.type() === 'error') console.error('[console]', m.text());
});
await page.goto(pathToFileURL(html).href, { waitUntil: 'load' });
await page.evaluate(async () => {
  await document.fonts.ready;
  const list = [];
  document.fonts.forEach((f) => list.push(f));
  await Promise.all(list.map((f) => f.loaded.catch(() => null)));
});
await new Promise((r) => setTimeout(r, 300));

for (const t of times) {
  const ok = await page.evaluate((tt) => {
    const tl = window.__timelines && window.__timelines.main;
    if (!tl) return false;
    tl.pause();
    tl.time(tt, false);
    // 触发 clip 可见性同步（HyperFrames 用 data-start/data-duration 控制 display）
    document.querySelectorAll('.clip').forEach((el) => {
      const s = parseFloat(el.dataset.start || '0');
      const d = parseFloat(el.dataset.duration || '0');
      const on = tt >= s - 1e-6 && tt < s + d + 1e-6;
      el.style.visibility = on ? 'visible' : 'hidden';
    });
    return true;
  }, t);
  if (!ok) {
    console.error('no timeline at t=' + t);
    continue;
  }
  await new Promise((r) => setTimeout(r, 60));
  const file = path.join(outDir, `s_${t.toFixed(2)}.png`);
  await page.screenshot({ path: file, clip: { x: 0, y: 0, width: 1280, height: 720 } });
  console.log('shot', file);
}
await browser.close();
