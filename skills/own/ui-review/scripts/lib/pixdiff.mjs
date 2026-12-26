/**
 * 图像层对照：设计图 ↔ 实现截图
 *
 * 何时用它：两侧**都没有 DOM**（用户发的是截图，而不是 URL / HTML 原型）时，
 * 「几何层」（元素 rect / 圆角 / 内边距 / 字号）完全拿不到，像素层是唯一可用判据。
 * 只依赖 pngjs（与调色板共用同一套依赖加载），不再额外引入 pixelmatch，
 * 差异计数与差异区域用同一份逐像素判定，避免两个口径互相打架。
 */

import { readFileSync, writeFileSync } from 'node:fs';
import { ensureImageDeps } from './deps.mjs';

/** 最近邻重采样：放大时用（放大没有新信息，最近邻不引入额外模糊） */
function resampleNN(img, dw, dh) {
  const out = Buffer.alloc(dw * dh * 4);
  const sx = img.width / dw, sy = img.height / dh;
  for (let y = 0; y < dh; y++) {
    const yy = Math.min(img.height - 1, Math.floor(y * sy));
    for (let x = 0; x < dw; x++) {
      const xx = Math.min(img.width - 1, Math.floor(x * sx));
      const si = (yy * img.width + xx) * 4, di = (y * dw + x) * 4;
      out[di] = img.data[si]; out[di + 1] = img.data[si + 1];
      out[di + 2] = img.data[si + 2]; out[di + 3] = img.data[si + 3];
    }
  }
  return out;
}

/**
 * 盒式平均重采样：**缩小时用**。
 * 设计图常是 2x（retina）导出、实现截图是 1x。若直接用最近邻把实现放大 2 倍再逐像素比，
 * 所有文字与圆角边缘都会变成硬锯齿，与设计图的平滑边缘处处不同 —— 一致度被系统性压低，
 * 差异图看起来「满屏红」，结论就不可信了。缩小时按像素块取平均，保留抗锯齿层次，比较才公平。
 */
function resampleBox(img, dw, dh) {
  const out = Buffer.alloc(dw * dh * 4);
  const sx = img.width / dw, sy = img.height / dh;
  for (let y = 0; y < dh; y++) {
    const y0 = Math.floor(y * sy);
    const y1 = Math.max(y0 + 1, Math.min(img.height, Math.ceil((y + 1) * sy)));
    for (let x = 0; x < dw; x++) {
      const x0 = Math.floor(x * sx);
      const x1 = Math.max(x0 + 1, Math.min(img.width, Math.ceil((x + 1) * sx)));
      let r = 0, g = 0, b = 0, a = 0, n = 0;
      for (let yy = y0; yy < y1; yy++) {
        for (let xx = x0; xx < x1; xx++) {
          const si = (yy * img.width + xx) * 4;
          r += img.data[si]; g += img.data[si + 1]; b += img.data[si + 2]; a += img.data[si + 3]; n++;
        }
      }
      const di = (y * dw + x) * 4;
      out[di] = Math.round(r / n); out[di + 1] = Math.round(g / n);
      out[di + 2] = Math.round(b / n); out[di + 3] = Math.round(a / n);
    }
  }
  return out;
}

/** 统一入口：按目标尺寸选缩小（盒式平均）或放大（最近邻） */
function resample(img, dw, dh) {
  if (dw === img.width && dh === img.height) return img.data;
  return (dw < img.width || dh < img.height) ? resampleBox(img, dw, dh) : resampleNN(img, dw, dh);
}

/** 差异密度 → 等级（局部差异率越高越严重） */
function gradeByDensity(d) {
  if (d >= 0.6) return 'P0';
  if (d >= 0.4) return 'P1';
  if (d >= 0.25) return 'P2';
  return 'P3';
}

/** 把零散差异像素按网格聚类成「差异区域」，避免报告里出现成千上万条单像素结论 */
function clusterRegions(mask, W, H) {
  const CELL = 16;
  const cols = Math.ceil(W / CELL), rows = Math.ceil(H / CELL);
  const cnt = new Int32Array(cols * rows);
  for (let y = 0; y < H; y++) {
    const cy = (y / CELL) | 0;
    for (let x = 0; x < W; x++) {
      if (mask[y * W + x]) cnt[cy * cols + ((x / CELL) | 0)]++;
    }
  }
  const hot = new Uint8Array(cols * rows);
  for (let i = 0; i < cnt.length; i++) {
    const cap = CELL * CELL;
    hot[i] = cnt[i] / cap >= 0.18 ? 1 : 0;
  }
  const seen = new Uint8Array(cols * rows);
  const regions = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const idx = r * cols + c;
      if (!hot[idx] || seen[idx]) continue;
      // BFS 合并四邻接的「热格」成一个矩形区域
      const q = [[c, r]];
      seen[idx] = 1;
      let c0 = c, c1 = c, r0 = r, r1 = r;
      while (q.length) {
        const [cx, cy] = q.shift();
        c0 = Math.min(c0, cx); c1 = Math.max(c1, cx);
        r0 = Math.min(r0, cy); r1 = Math.max(r1, cy);
        for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
          const nx = cx + dx, ny = cy + dy;
          if (nx < 0 || ny < 0 || nx >= cols || ny >= rows) continue;
          const ni = ny * cols + nx;
          if (hot[ni] && !seen[ni]) { seen[ni] = 1; q.push([nx, ny]); }
        }
      }
      const x0 = c0 * CELL, x1 = Math.min(W, (c1 + 1) * CELL);
      const y0 = r0 * CELL, y1 = Math.min(H, (r1 + 1) * CELL);
      let bad = 0;
      for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) if (mask[y * W + x]) bad++;
      const area = (x1 - x0) * (y1 - y0);
      if (bad < 40) continue; // 噪声过滤
      regions.push({
        x: x0, y: y0, w: x1 - x0, h: y1 - y0,
        px: bad, area, density: bad / area,
        grade: gradeByDensity(bad / area),
      });
    }
  }
  regions.sort((a, b) => b.px - a.px);
  return regions.slice(0, 24);
}

/**
 * @param {string} designFile 设计图（PNG）
 * @param {string} implFile   实现侧截图（PNG）
 * @param {string} outDiff    差异对比图输出路径
 * @param {{ tolerance?: number, maxRegions?: number }} opts  tolerance = 单像素通道差阈值(0-255)，默认 8
 */
export async function pixelCompare(designFile, implFile, outDiff, opts = {}) {
  const deps = await ensureImageDeps();
  if (!deps || !deps.PNG) {
    return { skipped: true, reason: '无法加载 pngjs（可能离线）。请手动执行: npm i pngjs' };
  }
  const { PNG } = deps;

  let A, B;
  try { A = PNG.sync.read(readFileSync(designFile)); }
  catch (e) { return { skipped: true, reason: `设计图无法解码：${e.message}` }; }
  try { B = PNG.sync.read(readFileSync(implFile)); }
  catch (e) { return { skipped: true, reason: `实现截图无法解码：${e.message}` }; }

  // 比较网格取「较粗的那一侧」的像素密度：不超过任何一侧的原生分辨率。
  // 理由见 resampleBox 注释 —— 在低密度一侧原生分辨率上比较，才不会因为放大插值制造假差异。
  // 对外仍以**设计图坐标系**表述：区域坐标按 1/k 换算回设计图，计数按 1/k² 换算回设计图像素。
  const W0 = A.width, H0 = A.height;
  const k = Math.min(1, B.width / W0, B.height / H0);
  const W = Math.max(1, Math.round(W0 * k));
  const H = Math.max(1, Math.round(H0 * k));
  const design = resample(A, W, H);
  const impl = resample(B, W, H);
  const sameSize = B.width === W0 && B.height === H0;

  const tol = Number(opts.tolerance) > 0 ? Number(opts.tolerance) : 8;
  const mask = new Uint8Array(W * H);
  const diff = new PNG({ width: W, height: H });
  let mismatchGrid = 0;

  for (let i = 0, p = 0; i < W * H; i++, p += 4) {
    const d = Math.max(
      Math.abs(design[p] - impl[p]),
      Math.abs(design[p + 1] - impl[p + 1]),
      Math.abs(design[p + 2] - impl[p + 2]),
    );
    const bad = d > tol;
    mask[i] = bad ? 1 : 0;
    if (bad) mismatchGrid++;
    if (bad) {
      diff.data[p] = 255; diff.data[p + 1] = 0; diff.data[p + 2] = 90; diff.data[p + 3] = 235;
    } else {
      const g = (0.299 * design[p] + 0.587 * design[p + 1] + 0.114 * design[p + 2]) | 0;
      diff.data[p] = g; diff.data[p + 1] = g; diff.data[p + 2] = g; diff.data[p + 3] = 70;
    }
  }

  // 区域在比较网格上聚类 → 坐标换算回设计图坐标系（报告里所有坐标都是设计图坐标）
  const gridRegions = clusterRegions(mask, W, H);
  const inv = 1 / k, inv2 = inv * inv;
  const regions = gridRegions.map((r) => ({
    x: Math.round(r.x * inv), y: Math.round(r.y * inv),
    w: Math.round(r.w * inv), h: Math.round(r.h * inv),
    px: Math.round(r.px * inv2), area: Math.round(r.area * inv2),
    density: r.density, grade: r.grade,
  }));
  writeFileSync(outDiff, PNG.sync.write(diff));

  // 对外口径统一到**设计图**：total/差异像素都按设计图像素表述，比例与网格上一致
  const total = W0 * H0;
  const mismatch = Math.round(mismatchGrid * inv2);
  const ratio = mismatchGrid / (W * H);
  const aspectA = W0 / H0, aspectB = B.width / B.height;
  const aspectOff = Math.abs(aspectA - aspectB) / aspectA;
  const downscaled = k < 1;

  return {
    width: W0, height: H0,
    designSize: `${A.width}×${A.height}`,
    implSize: `${B.width}×${B.height}`,
    compareGrid: `${W}×${H}`,
    rescaled: sameSize ? null : { from: `${B.width}×${B.height}`, to: `${W0}×${H0}` },
    aspectWarn: aspectOff > 0.1
      ? `设计图与实现截图宽高比相差 ${(aspectOff * 100).toFixed(0)}%，缩放对齐会引入形变，位置类结论仅供参考`
      : null,
    tolerance: tol,
    mismatch, total,
    ratio,
    matchRatio: 1 - ratio,
    regions,
    diffShot: outDiff,
    note: '逐像素通道差 > 容差即判为差异；区域按 16px 网格聚类（划分在比较网格上，坐标已换算回设计图），密度越高越严重'
      + (downscaled ? `；本次比较网格 ${W}×${H}（取较粗一侧的像素密度，避免放大插值制造假差异）` : ''),
  };
}
