#!/usr/bin/env node
/**
 * 元素对齐：设计侧元素 ↔ 实现侧元素
 *
 * 三级策略：
 *   1) 文本锚点：可见文案归一化后精确/近似匹配（强 anchor）
 *   2) 综合打分：0.45×文本相似 + 0.30×位置 IoU + 0.15×尺寸相似 + 0.10×类型相似，贪心互斥分配（阈值 0.6）
 *   3) 未配对的分别归入 missing（设计有实现无）与 extra（实现有设计无）
 *
 * 用法:
 *   node align.mjs --design .uireview/design.json --capture .uireview/capture.json --out .uireview/align.json
 */

import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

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

const norm = (s) => String(s || '').replace(/[\s\u3000]/g, '').replace(/[.,;:!?'"()[\]{}<>/\\|，。；：！？、（）《》“”‘’]/g, '');

function lev(a, b) {
  if (a === b) return 0;
  if (!a.length) return b.length;
  if (!b.length) return a.length;
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    for (let j = 1; j <= b.length; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    prev = cur;
  }
  return prev[b.length];
}

function textSim(a, b) {
  const na = norm(a), nb = norm(b);
  if (!na && !nb) return 1;
  if (!na || !nb) return 0;
  if (na === nb) return 1;
  const d = lev(na, nb);
  return Math.max(0, 1 - d / Math.max(na.length, nb.length));
}

function iou(r1, r2) {
  const x1 = Math.max(r1.x, r2.x), y1 = Math.max(r1.y, r2.y);
  const x2 = Math.min(r1.x + r1.w, r2.x + r2.w), y2 = Math.min(r1.y + r1.h, r2.y + r2.h);
  const iw = Math.max(0, x2 - x1), ih = Math.max(0, y2 - y1);
  const inter = iw * ih;
  if (inter <= 0) return 0;
  const a1 = Math.max(1, r1.w * r1.h), a2 = Math.max(1, r2.w * r2.h);
  return inter / (a1 + a2 - inter);
}

function sizeSim(r1, r2) {
  const dw = Math.abs(r1.w - r2.w) / Math.max(1, Math.max(r1.w, r2.w));
  const dh = Math.abs(r1.h - r2.h) / Math.max(1, Math.max(r1.h, r2.h));
  return Math.max(0, 1 - (dw + dh) / 2);
}

const TYPE_SAME = (t1, t2) => (t1 === t2 ? 1 : (['text', 'heading'].includes(t1) && ['text', 'heading'].includes(t2) ? 0.8 :
  (['container', 'region', 'item'].includes(t1) && ['container', 'region', 'item'].includes(t2) ? 0.7 : 0)));

const area = (e) => Math.max(0, e.rect.w) * Math.max(0, e.rect.h);

function pick(elements, limit) {
  return elements
    .filter((e) => e && e.rect && e.flags && e.flags.visible !== false && area(e) >= 4)
    .sort((a, b) => area(b) - area(a))
    .slice(0, limit);
}

function scaleElements(elements, sx, sy) {
  if (sx === 1 && sy === 1) return elements;
  return elements.map((e) => ({
    ...e,
    rect: { x: Math.round(e.rect.x * sx), y: Math.round(e.rect.y * sy), w: Math.round(e.rect.w * sx), h: Math.round(e.rect.h * sy) },
    _scaled: true,
  }));
}

/* 估计设计侧与实现侧的全局平移：用高相似度文本锚点的中位位移，
   修正 Figma 子节点「原点非页面左上角」等造成的整体偏移。 */
function estimateShift(D, I) {
  const best = new Map();
  for (let i = 0; i < D.length; i++) {
    if (!D[i].text) continue;
    for (let j = 0; j < I.length; j++) {
      if (!I[j].text) continue;
      const ts = textSim(D[i].text, I[j].text);
      if (ts < 0.9) continue;
      const prev = best.get(i);
      if (!prev || ts > prev.ts) best.set(i, { i, j, ts });
    }
  }
  const arr = [...best.values()];
  if (arr.length < 3) return null;
  const med = (a) => a[Math.floor(a.length / 2)];
  const dxs = arr.map((c) => I[c.j].rect.x - D[c.i].rect.x).sort((a, b) => a - b);
  const dys = arr.map((c) => I[c.j].rect.y - D[c.i].rect.y).sort((a, b) => a - b);
  const mdx = med(dxs), mdy = med(dys);
  /* 一致性校验：至少 60% 锚点位移落在中位数 ±6px 内，否则认为是布局本质不同，不做平移 */
  const close = arr.filter((c) =>
    Math.abs((I[c.j].rect.x - D[c.i].rect.x) - mdx) <= 6 &&
    Math.abs((I[c.j].rect.y - D[c.i].rect.y) - mdy) <= 6).length;
  if (close < Math.ceil(arr.length * 0.6)) return null;
  return { dx: Math.round(mdx), dy: Math.round(mdy), pairs: arr.length };
}

function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.design || !a.capture) {
    console.error('用法: node align.mjs --design design.json --capture capture.json [--out align.json] [--view 1440] [--limit 300] [--mode auto|scale|flow]');
    process.exit(1);
  }
  const design = JSON.parse(readFileSync(path.resolve(a.design), 'utf8'));
  const capture = JSON.parse(readFileSync(path.resolve(a.capture), 'utf8'));
  const viewKey = String(a.view || capture.meta.primary || Object.keys(capture.views)[0]);
  const view = capture.views[viewKey] || Object.values(capture.views)[0];
  const limit = Number(a.limit) || 300;
  const mode = String(a.mode || 'auto');

  const dRaw = pick(design.elements || [], limit);
  const iRaw = pick(view.elements || [], limit);

  const dDocW = Math.max(...dRaw.map((e) => e.rect.x + e.rect.w), 1);
  const iDocW = view.docWidth || view.viewportWidth || view.width;
  const ratio = iDocW / dDocW;
  const useScale = mode === 'scale' || (mode === 'auto' && Math.abs(ratio - 1) > 0.02);
  const sx = useScale ? ratio : 1;
  const sy = mode === 'flow' ? 1 : sx;

  const D0 = scaleElements(dRaw, sx, sy);
  const I = iRaw;

  /* 全局平移估计：仅在 auto / flow 模式下启用，存在 ≥3 个文本锚点且位移显著才应用 */
  let shift = null;
  let D = D0;
  if (mode === 'auto' || mode === 'flow') {
    const est = estimateShift(D0, I);
    const maxDx = Math.max(200, iDocW * 2);
    const maxDy = Math.max(200, (view.docHeight || iDocW) * 2);
    if (est && (Math.abs(est.dx) > 2 || Math.abs(est.dy) > 2) && Math.abs(est.dx) < maxDx && Math.abs(est.dy) < maxDy) {
      shift = est;
      /* 整页尺寸的无文本框架（页面底板）按定义锚定在原点，不参与平移，避免被误推走 */
      const pageH = view.docHeight || 0;
      const isPageFrame = (e) => !e.text && e.rect.w >= iDocW * 0.9 && (!pageH || e.rect.h >= pageH * 0.8);
      D = D0.map((e) => (isPageFrame(e) ? e : { ...e, rect: { ...e.rect, x: e.rect.x + shift.dx, y: e.rect.y + shift.dy } }));
    }
  }

  const usedI = new Set();
  const pairs = [];
  const cands = [];
  for (let i = 0; i < D.length; i++) {
    for (let j = 0; j < I.length; j++) {
      const ts = textSim(D[i].text, I[j].text);
      const pi = iou(D[i].rect, I[j].rect);
      const ss = sizeSim(D[i].rect, I[j].rect);
      const tys = TYPE_SAME(D[i].type, I[j].type);
      const score = 0.45 * ts + 0.3 * pi + 0.15 * ss + 0.1 * tys;
      if (ts >= 0.9 && ts > 0) cands.push({ i, j, score: Math.min(1, score + 0.25), ts, pi, ss, tys, anchor: 'text' });
      else if (score >= 0.45) cands.push({ i, j, score, ts, pi, ss, tys, anchor: 'geo' });
    }
  }
  cands.sort((x, y) => y.score - x.score);
  const usedD = new Set();
  for (const c of cands) {
    if (usedD.has(c.i) || usedI.has(c.j)) continue;
    if (c.score < 0.6) continue;
    usedD.add(c.i); usedI.add(c.j);
    pairs.push({
      design: { ...dRaw[c.i], _rectScaled: D[c.i].rect },
      impl: I[c.j],
      score: Math.round(c.score * 1000) / 1000,
      detail: { textSim: +c.ts.toFixed(3), posIoU: +c.pi.toFixed(3), sizeSim: +c.ss.toFixed(3), typeSim: +c.tys.toFixed(3) },
      anchor: c.anchor,
    });
  }

  const missing = dRaw.filter((_, idx) => !usedD.has(idx)).map((e) => ({ ...e, _rectScaled: D[dRaw.indexOf(e)]?.rect || e.rect }));
  const extra = I.filter((_, idx) => !usedI.has(idx));

  const res = {
    meta: {
      designKind: design.kind, designTier: design.tier, view: viewKey,
      designCount: dRaw.length, implCount: I.length, matched: pairs.length,
      scaleMode: mode, scaleX: +sx.toFixed(4), scaleY: +sy.toFixed(4),
      designDocWidth: dDocW, implDocWidth: iDocW,
      shiftDx: shift ? shift.dx : 0, shiftDy: shift ? shift.dy : 0, shiftPairs: shift ? shift.pairs : 0,
      warning: [
        Math.abs(ratio - 1) > 0.15
          ? `设计稿宽 ${dDocW}px 与实现视口宽 ${iDocW}px 差异 ${Math.round((ratio - 1) * 100)}%，尺寸类比对结果仅供参考，建议改用同宽设计稿或指定 --mode flow`
          : null,
        shift
          ? `已按 ${shift.pairs} 个文本锚点估计并应用全局平移 (${shift.dx}, ${shift.dy})px，用于校正设计源与页面原点差异`
          : null,
      ].filter(Boolean).join('；') || null,
    },
    pairs, missing, extra,
  };
  const out = path.resolve(a.out || '.uireview/align.json');
  writeFileSync(out, JSON.stringify(res, null, 2));
  console.error(`  ✓ 对齐：匹配 ${pairs.length} / 设计 ${dRaw.length}，缺失 ${missing.length}，多余 ${extra.length}`);
  console.log(out);
}

main();
