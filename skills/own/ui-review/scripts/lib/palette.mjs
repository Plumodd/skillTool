#!/usr/bin/env node
/**
 * 从 UI 设计图（PNG/JPG）中提取主色板，供 design-vision-task.md 参考（颜色可确定性提取），
 * 间距/圆角/字号则交给多模态模型按 references/design-vision-task.md 读取。
 *
 * 也可单独调用：
 *   node scripts/lib/palette.mjs design.png [--top 8] [--out palette.json] [--skeleton tokens.json]
 */

import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { ensureImageDeps } from './deps.mjs';

function parseArgs(argv) {
  const a = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--top') a.top = Number(argv[++i]);
    else if (k === '--out') a.out = argv[++i];
    else if (k === '--skeleton') a.skeleton = argv[++i];
    else a._.push(k);
  }
  return a;
}

const toHex = (r, g, b) => '#' + [r, g, b].map((n) => Math.round(n).toString(16).padStart(2, '0')).join('').toUpperCase();

export async function extractPalette(file, top = 8, deps = null) {
  if (!deps) deps = await ensureImageDeps();
  if (!deps || !deps.PNG) return { skipped: true, reason: '无法加载 pngjs（可能离线）。请手动执行: npm i pngjs' };
  const { PNG } = deps;
  const png = PNG.sync.read(readFileSync(file));
  const counts = new Map();
  let total = 0;
  // 量化到 8 的倍数量级，合并抗锯齿产生的近似色
  for (let i = 0; i < png.data.length; i += 4) {
    const a = png.data[i + 3];
    if (a < 128) continue; // 跳过透明像素
    const r = png.data[i], g = png.data[i + 1], b = png.data[i + 2];
    const key = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3);
    const e = counts.get(key) || { r: 0, g: 0, b: 0, n: 0 };
    e.r += r; e.g += g; e.b += b; e.n++;
    counts.set(key, e);
    total++;
  }
  const palette = [...counts.values()]
    .sort((x, y) => y.n - x.n)
    .slice(0, top)
    .map((e) => ({ hex: toHex(e.r / e.n, e.g / e.n, e.b / e.n), pixels: e.n, pct: (e.n / total) * 100 }));
  return { palette, total };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const a = parseArgs(process.argv.slice(2));
  const input = a._[0];
  if (!input) {
    console.error('用法: node scripts/lib/palette.mjs design.png [--top 8] [--out palette.json] [--skeleton tokens.json]');
    process.exit(1);
  }
  extractPalette(input, a.top || 8)
    .then((r) => {
      if (r.skipped) { console.log('⏭ 跳过:', r.reason); process.exit(0); }
      console.log('| 色值 | 占比 | 像素数 |');
      console.log('|---|---|---|');
      for (const c of r.palette) console.log(`| \`${c.hex}\` | ${c.pct.toFixed(1)}% | ${c.pixels} |`);

      if (a.out) { writeFileSync(a.out, JSON.stringify({ palette: r.palette }, null, 2), 'utf8'); console.log(`\n💾 色板: ${a.out}`); }

      if (a.skeleton) {
        // 生成 tokens.json 骨架：颜色按占比降序列出，角色名由人/模型确认后重命名
        const color = {};
        r.palette.forEach((c, i) => {
          const role = i === 0 ? '_canvas_or_surface_待确认' : `color${i}_待命名`;
          color[role] = c.hex;
        });
        const skeleton = {
          '_说明': '由设计图自动提取的色板骨架。请把 _待命名/_待确认 的角色名改成语义名（如 primary/text/border），并补齐 space/radius/font/shadow/family 等节。',
          color,
          space: { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 },
          radius: { sm: 6, md: 10, lg: 16 },
          font: { xs: 12, base: 14, lg: 18, title: 24 },
          weight: { regular: 400, medium: 500, bold: 600 },
          shadow: { card: '0 2px 8px rgba(0,0,0,0.08)' },
          family: "'PingFang SC', 'Microsoft YaHei', system-ui, sans-serif",
        };
        writeFileSync(a.skeleton, JSON.stringify(skeleton, null, 2), 'utf8');
        console.log(`🧩 Token 骨架: ${a.skeleton}（请补全 space/radius/font 后使用）`);
      }
    })
    .catch((e) => { console.error('❌ 提取失败:', e.message); process.exit(1); });
}
