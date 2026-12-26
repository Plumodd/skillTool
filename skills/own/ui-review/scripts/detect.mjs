#!/usr/bin/env node
/**
 * 八类问题检测 + 五级严重度分级
 *
 * 分类（对应 UI 验收报告八大块）：
 *   1 layout      布局适配乱版
 *   2 size-offset 元素大小不一、有错位
 *   3 box-style   圆角、边框、边距、尺寸不精准
 *   4 overflow    元素/内容盒子溢出
 *   5 overlap     元素/文字叠加显示
 *   6 incomplete  元素/内容未展示完全
 *   7 color       颜色偏差
 *
 * 分级：P0 必须整改 / P1 需完善 / P2 需优化 / P3 可优化 / P4 未能确定还原度
 *
 * 用法:
 *   node detect.mjs --capture capture.json [--design design.json] [--align align.json] --out issues.json
 */

import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { pixelCompare } from './lib/pixdiff.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const CATEGORY = {
  layout: '布局适配乱版',
  'size-offset': '元素大小不一、有错位',
  'box-style': '圆角、边框、边距、尺寸不精准',
  overflow: '元素/内容盒子溢出',
  wrap: '折行、挤压、乱版',
  overlap: '元素/文字叠加显示',
  incomplete: '元素/内容未展示完全',
  color: '颜色偏差',
};
const GRADE = { P0: '必须整改', P1: '需完善', P2: '需优化', P3: '可优化', P4: '未能确定还原度' };
const ORDER = ['P0', 'P1', 'P2', 'P3', 'P4'];

const DEFAULT_TOL = {
  color: { p1: 8, p2: 3, p3: 1, largeAreaRatio: 0.03 },
  fontSize: { p1: 2, p2: 1, p3: 0.5 },
  size: { p1: 8, p2: 4, p3: 2 },
  radius: { p1: 4, p2: 2, p3: 1 },
  border: { p1: 1.5, p2: 1, p3: 0.5 },
  spacing: { p1: 4, p2: 2, p3: 1 },
  offset: { p0: 16, p1: 8, p2: 4, p3: 2 },
  viewportOverflow: { p0: 24, p1: 8, p2: 2 },
  /* 折行/挤压：行数按「(高 − 上下 padding) ÷ lineHeight」四舍五入估算。
     contentLenRatio —— 实现文本长度 ÷ 设计文本长度；超过该比值即认为「实现内容本来就更长」，
     此时行数增加属允许的数据差异，不计缺陷（用户口径：允许真实数据导致的长短不一致）。 */
  wrap: {
    contentLenRatio: 1.08,   // 超过即认定为内容本身更长 → 降级为内容差异
    linesP1: 2,              // 多出 ≥2 行 → 需完善
    linesP2: 1,              // 多出 1 行 → 需优化
    squeezeWidth: 8,         // 容器比设计窄 ≥8px 且文本不更短 → 挤压
    pushDownP1: 12,          // 折行把自身撑高 ≥12px（会连带推走下游）→ 需完善
    minLines: 1,
  },
  // 图像层对照：逐像素通道差超过 tolerance 即判为差异（仅两侧都无 DOM 时启用）
  pixel: { tolerance: 8 },
};

/* ---------------- 颜色 ---------------- */

function parseColor(s) {
  if (!s) return null;
  const v = String(s).trim();
  if (v === 'transparent' || v === 'none' || v === 'rgba(0, 0, 0, 0)') return null;
  let m = v.match(/rgba?\(([^)]+)\)/i);
  if (m) {
    const p = m[1].split(/[,\s/]+/).map(Number).filter((n) => !isNaN(n));
    if (p.length < 3) return null;
    return { r: p[0], g: p[1], b: p[2], a: p[3] == null ? 1 : p[3] };
  }
  m = v.match(/^#([0-9a-f]{6})$/i) || v.match(/^#([0-9a-f]{3})$/i);
  if (m) {
    let h = m[1];
    if (h.length === 3) h = h.split('').map((c) => c + c).join('');
    return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16), a: 1 };
  }
  return null;
}

function toLab(c) {
  const f = (v) => { v /= 255; return v > 0.04045 ? Math.pow((v + 0.055) / 1.055, 2.4) : v / 12.92; };
  const r = f(c.r), g = f(c.g), b = f(c.b);
  let x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047;
  let y = (r * 0.2126 + g * 0.7152 + b * 0.0722);
  let z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883;
  const k = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  x = k(x); y = k(y); z = k(z);
  return { L: 116 * y - 16, a: 500 * (x - y), b: 200 * (y - z) };
}

/* 只衡量 RGB 差异（CIE76）。透明度差异单独用 alphaOf 判断，
   避免「同色但 α 不同」被直接判成 ΔE=100 → P0 的误报。 */
function deltaE(c1, c2) {
  if (!c1 || !c2) return c1 === c2 ? 0 : 100;
  const l1 = toLab(c1), l2 = toLab(c2);
  return Math.sqrt((l1.L - l2.L) ** 2 + (l1.a - l2.a) ** 2 + (l1.b - l2.b) ** 2);
}

const hex = (c) => (c ? '#' + [c.r, c.g, c.b].map((n) => Math.round(n).toString(16).padStart(2, '0')).join('') : '—');
const alphaOf = (c) => (c && c.a != null ? Math.round(c.a * 100) / 100 : 1);
const hexWithAlpha = (c) => (c ? (alphaOf(c) >= 0.999 ? hex(c)
  : `rgba(${Math.round(c.r)}, ${Math.round(c.g)}, ${Math.round(c.b)}, ${alphaOf(c)})`) : '—');

/* ---------------- 工具 ---------------- */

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

const PAD_PROP = { paddingTop: 'padding-top', paddingRight: 'padding-right', paddingBottom: 'padding-bottom', paddingLeft: 'padding-left' };
const COLOR_PROP = { color: 'color', backgroundColor: 'background-color', borderTopColor: 'border-color' };

const area = (e) => Math.max(0, e.rect.w) * Math.max(0, e.rect.h);
const inter = (r1, r2) => {
  const x1 = Math.max(r1.x, r2.x), y1 = Math.max(r1.y, r2.y);
  const x2 = Math.min(r1.x + r1.w, r2.x + r2.w), y2 = Math.min(r1.y + r1.h, r2.y + r2.h);
  return Math.max(0, x2 - x1) * Math.max(0, y2 - y1);
};

function gradeBy(delta, t, { estimated = false } = {}) {
  if (t.p0 != null && delta > t.p0) return 'P0';
  if (delta > t.p1) return 'P1';
  if (estimated) {
    return delta > t.p1 * 1.5 ? 'P1' : 'P4';
  }
  if (delta > t.p2) return 'P2';
  if (delta > t.p3) return 'P3';
  return null;
}

function makeIssue(list, o) {
  list.push({
    id: 'ISS-' + String(list.length + 1).padStart(3, '0'),
    gradeName: GRADE[o.grade],
    categoryName: CATEGORY[o.category],
    ...o,
  });
}

/* ---------------- 单侧结构检测 ---------------- */

function detectStructural(view, vp, tol, issues) {
  const all = view.elements || [];
  const els = all.filter((e) => e.flags && e.flags.visible !== false);
  const vw = view.viewportWidth || vp;

  /* 真实父子链（避免 selector 截断导致的祖孙误判） */
  const byId = new Map(all.map((e) => [e.id, e]));
  const isAncestor = (aId, bId) => {
    let cur = bId, guard = 0;
    while (cur && guard++ < 40) {
      const el = byId.get(cur);
      if (!el || !el.pid) return false;
      if (el.pid === aId) return true;
      cur = el.pid;
    }
    return false;
  };
  const hasAncestorIn = (id, idSet) => {
    let cur = byId.get(id), guard = 0;
    while (cur && guard++ < 40) {
      if (!cur.pid) return false;
      if (idSet.has(cur.pid)) return true;
      cur = byId.get(cur.pid);
    }
    return false;
  };
  /* 寻找最近的、会裁剪本元素的 overflow:hidden/clip 祖先；返回溢出量与方向 */
  const clipAncestorOf = (e) => {
    let cur = e.pid ? byId.get(e.pid) : null, guard = 0;
    while (cur && guard++ < 40) {
      const s = cur.styles || {};
      const clips = /^(hidden|clip)$/.test(String(s.overflowX)) || /^(hidden|clip)$/.test(String(s.overflowY));
      if (clips && cur.rect) {
        const a = cur.rect, b = e.rect;
        const overR = (b.x + b.w) - (a.x + a.w);
        const overB = (b.y + b.h) - (a.y + a.h);
        const overL = a.x - b.x;
        const overT = a.y - b.y;
        const over = Math.max(overR, overB, overL, overT);
        if (over > 0) return { anc: cur, over, dir: over === overR ? 'right' : over === overB ? 'bottom' : over === overL ? 'left' : 'top' };
      }
      cur = cur.pid ? byId.get(cur.pid) : null;
    }
    return null;
  };

  /* C1 布局适配乱版 */
  if (view.hasHScroll) {
    makeIssue(issues, {
      category: 'layout', grade: 'P0', viewport: vp,
      title: '页面出现横向滚动条',
      detail: `文档宽度 ${view.docWidth}px 超出视口 ${vw}px，超出 ${view.docWidth - vw}px，属于整体乱版。`,
      selector: 'html', bbox: { x: 0, y: 0, w: vw, h: 200 },
      design: `视口宽 ${vw}px`, actual: `文档宽 ${view.docWidth}px`, delta: `+${view.docWidth - vw}px`,
      suggestion: '检查是否有元素设置固定宽度超屏、负 margin 或 white-space:nowrap 导致撑宽，移除横向溢出源。',
    });
  }
  /* 溢出候选先收集，再按祖先链收敛到根因元素，避免子元素刷屏 */
  const ovCands = [];
  for (const e of els) {
    const over = e.rect.x + e.rect.w - vw;
    if (over > tol.viewportOverflow.p2) ovCands.push({ e, over, kind: 'right' });
    else if (e.flags.offLeft && e.rect.x < -tol.viewportOverflow.p2) ovCands.push({ e, over: Math.abs(e.rect.x), kind: 'left' });
  }
  const ovIds = new Set(ovCands.map((c) => c.e.id));
  for (const c of ovCands) {
    if (hasAncestorIn(c.e.id, ovIds)) continue;
    const e = c.e;
    if (c.kind === 'right') {
      const g = gradeBy(c.over, tol.viewportOverflow);
      if (!g) continue;
      makeIssue(issues, {
        category: 'layout', grade: g, viewport: vp,
        title: `元素超出视口右边界 ${Math.round(c.over)}px`,
        detail: `元素右边缘位于 ${e.rect.x + e.rect.w}px，视口宽 ${vw}px${e.text ? `，文本「${e.text.slice(0, 24)}」` : ''}。其后代数个元素同样溢出，已收敛至根因元素。`,
        selector: e.selector, element: e, bbox: e.rect,
        design: `右边缘 ≤ ${vw}px`, actual: `${e.rect.x + e.rect.w}px`, delta: `+${Math.round(c.over)}px`,
        suggestion: '改为自适应宽度（max-width + 百分比/flex）或补充响应式断点，避免固定宽度撑破视口。',
      });
    } else {
      makeIssue(issues, {
        category: 'layout', grade: 'P1', viewport: vp,
        title: `元素溢出视口左侧 ${Math.round(c.over)}px`,
        detail: `元素左边缘位于 ${e.rect.x}px，已被裁到视口外。`,
        selector: e.selector, element: e, bbox: e.rect,
        design: '左边缘 ≥ 0', actual: `${e.rect.x}px`, delta: `-${Math.round(c.over)}px`,
        suggestion: '检查定位或负 margin 设置。',
      });
    }
  }
  for (const e of els) {
    if (e.rect.w > vw * 3 && e.rect.w > 600) {
      makeIssue(issues, {
        category: 'layout', grade: 'P2', viewport: vp,
        title: `元素宽度异常（${e.rect.w}px）`,
        detail: `元素宽度为视口宽的 ${(e.rect.w / vw).toFixed(1)} 倍，疑似布局失控。`,
        selector: e.selector, element: e, bbox: e.rect,
        design: `≤ ${vw}px`, actual: `${e.rect.w}px`, delta: `+${Math.round(e.rect.w - vw)}px`,
        suggestion: '确认是否为预期的大背景层，否则限制最大宽度。',
      });
    }
  }

  /* C4 溢出 */
  for (const e of els) {
    if (e.rect.w <= 2 || e.rect.h <= 2) continue; // 跳过 1px 视觉隐藏类辅助元素
    const hiddenX = e.styles.overflowX === 'hidden' || e.styles.overflowX === 'clip';
    const cutX = e.flags.scrollW - e.flags.clientW;
    const cutY = e.flags.scrollH - e.flags.clientH;
    const isText = !!e.text;
    if (e.flags.clippedX && cutX > 1 && (hiddenX || e.flags.ellipsis)) {
      const ratio = cutX / Math.max(1, e.flags.scrollW);
      const g = isText ? (ratio > 0.25 ? 'P0' : ratio > 0.1 ? 'P1' : 'P2') : 'P3';
      makeIssue(issues, {
        category: 'overflow', grade: g, viewport: vp,
        title: `${isText ? '文本' : '内容'}横向溢出被裁剪 ${Math.round(cutX)}px`,
        prop: 'width / overflow / white-space', fixValue: '内容完整可见（放开宽度或允许换行）',
        detail: `内容宽 ${e.flags.scrollW}px，可视宽 ${e.flags.clientW}px，被裁 ${(ratio * 100).toFixed(0)}%${e.flags.ellipsis ? '（已触发省略号）' : ''}。${e.text ? `文本「${e.text.slice(0, 30)}」` : ''}`,
        selector: e.selector, element: e, bbox: e.rect,
        design: '内容完整可见', actual: `溢出 ${Math.round(cutX)}px`, delta: `${(ratio * 100).toFixed(0)}%`,
        suggestion: e.flags.ellipsis ? '确认设计允许截断；否则改为换行或缩小字号。' : '设置 overflow 可见、换行或自适应宽度。',
      });
    }
    if (e.flags.clippedY && cutY > 2 && e.styles.overflowY === 'hidden' && isText) {
      const ratio = cutY / Math.max(1, e.flags.scrollH);
      if (ratio > 0.15) makeIssue(issues, {
        category: 'overflow', grade: ratio > 0.4 ? 'P0' : 'P1', viewport: vp,
        title: `文本纵向溢出被裁剪 ${Math.round(cutY)}px`,
        detail: `内容高 ${e.flags.scrollH}px，可视高 ${e.flags.clientH}px，被裁 ${(ratio * 100).toFixed(0)}%。${e.text ? `文本「${e.text.slice(0, 30)}」` : ''}`,
        selector: e.selector, element: e, bbox: e.rect,
        design: '内容完整可见', actual: `溢出 ${Math.round(cutY)}px`, delta: `${(ratio * 100).toFixed(0)}%`,
        suggestion: '放开高度限制或减小行高/字号。',
      });
    }
    if (e.flags.clamp) {
      makeIssue(issues, {
        category: 'overflow', grade: 'P2', viewport: vp,
        title: `文本被限制为 ${e.flags.clamp} 行`,
        detail: `元素设置了 -webkit-line-clamp: ${e.flags.clamp}${e.text ? `，文本「${e.text.slice(0, 30)}」` : ''}，超出部分不显示。`,
        selector: e.selector, element: e, bbox: e.rect,
        design: '需与设计核对', actual: `截断至 ${e.flags.clamp} 行`, delta: '—',
        suggestion: '核对设计是否允许多行截断；VLM 无法确认时请人工比对。',
        uncertain: true,
      });
    }
  }

  /* C4b 父级 overflow 裁切：自身 scroll 不越界、但被祖先 overflow:hidden/clip 裁掉的文本 */
  for (const e of els) {
    if (!e.text || e.rect.w <= 2 || e.rect.h <= 2) continue;
    if (e.flags.clippedX || e.flags.ellipsis) continue; // 自身已裁切，交给上一条规则
    const hit = clipAncestorOf(e);
    if (!hit || hit.over <= 6) continue;
    const ref = Math.max(1, Math.max(e.rect.w, e.rect.h));
    const ratio = hit.over / ref;
    if (ratio < 0.08) continue;
    const g = ratio > 0.5 ? 'P0' : ratio > 0.2 ? 'P1' : 'P2';
    const dirName = { right: '右', left: '左', top: '上', bottom: '下' }[hit.dir] || '';
    makeIssue(issues, {
      category: 'overflow', grade: g, viewport: vp,
      title: `文本被父级 overflow 裁切 ${Math.round(hit.over)}px`,
      prop: 'overflow / 父级尺寸', fixValue: '文本完整可见',
      detail: `文本「${e.text.slice(0, 30)}」超出父级 ${hit.anc.selector || hit.anc.tag} 边界 ${Math.round(hit.over)}px（${dirName}侧），被 overflow:${String(hit.anc.styles.overflowX === 'hidden' || hit.anc.styles.overflowX === 'clip' ? hit.anc.styles.overflowX : hit.anc.styles.overflowY)} 裁掉。`,
      selector: e.selector, element: e, bbox: e.rect,
      design: '内容完整可见', actual: `超出 ${Math.round(hit.over)}px`, delta: `${(ratio * 100).toFixed(0)}%`,
      suggestion: '父级放开 overflow 或调整子元素尺寸/间距，避免文本被裁。',
    });
  }

  /* C5 叠加 */
  const cands = els.filter((e) => area(e) > 100 && e.styles.position !== 'fixed').slice(0, 220);
  for (let i = 0; i < cands.length; i++) {
    for (let j = i + 1; j < cands.length; j++) {
      const A = cands[i], B = cands[j];
      if (isAncestor(A.id, B.id) || isAncestor(B.id, A.id)) continue;
      const ia = inter(A.rect, B.rect);
      if (ia <= 0) continue;
      const ratio = ia / Math.min(area(A), area(B));
      if (ratio < 0.3) continue;
      const bothText = !!A.text && !!B.text;
      const g = bothText ? 'P0' : (A.text || B.text ? 'P1' : 'P2');
      const other = bothText ? (A.text.length <= B.text.length ? A : B) : ((A.text ? A : B));
      makeIssue(issues, {
        category: 'overlap', grade: g, viewport: vp,
        title: bothText ? '文字相互叠加，影响可读性' : '元素与内容重叠遮挡',
        detail: `${A.selector || A.tag} 与 ${B.selector || B.tag} 交叠面积占较小元素的 ${(ratio * 100).toFixed(0)}%${other.text ? `，涉及文本「${other.text.slice(0, 24)}」` : ''}。`,
        selector: other.selector || A.selector, element: other, bbox: other.rect,
        design: '元素互不遮挡', actual: `重叠 ${(ratio * 100).toFixed(0)}%`, delta: `${(ratio * 100).toFixed(0)}%`,
        suggestion: bothText ? '调整布局或行高，避免文字压字。' : '检查定位、z-index 与负 margin。',
      });
      if (issues.length > 400) break;
    }
    if (issues.length > 400) break;
  }

  /* C6 未展示完全 */
  for (const e of view.elements || []) {
    if (e.flags.imgBroken) {
      makeIssue(issues, {
        category: 'incomplete', grade: 'P0', viewport: vp,
        title: '图片未加载成功',
        prop: 'img src', fixValue: '有效图片地址（检查 URL / 防盗链 / 懒加载）',
        detail: `元素 ${e.selector} 的图片资源加载失败（naturalWidth = 0）。`,
        selector: e.selector, element: e, bbox: e.rect,
        design: '图片正常显示', actual: '加载失败', delta: '—',
        suggestion: '检查图片 URL、防盗链与懒加载逻辑。',
      });
    }
    if (e.flags.hidden && e.text) {
      makeIssue(issues, {
        category: 'incomplete', grade: 'P2', viewport: vp,
        title: '存在被隐藏的文本元素',
        detail: `元素 ${e.selector} 处于隐藏状态${e.text ? `，文本「${e.text.slice(0, 30)}」` : ''}。若设计稿中应展示，则属内容缺失。`,
        selector: e.selector, element: e, bbox: e.rect,
        design: '需与设计核对', actual: 'display/visibility 隐藏', delta: '—',
        suggestion: '核对设计稿是否应展示该元素。',
        uncertain: true,
      });
    }
    if (e.flags.visible !== false && e.rect.h === 0 && e.text) {
      makeIssue(issues, {
        category: 'incomplete', grade: 'P1', viewport: vp,
        title: '文本元素高度为 0',
        detail: `元素 ${e.selector} 高度为 0，文本「${e.text.slice(0, 30)}」实际不可见。`,
        selector: e.selector, element: e, bbox: { ...e.rect, h: 20 },
        design: '文本可见', actual: 'height = 0', delta: '—',
        suggestion: '检查父级高度塌陷或溢出隐藏。',
      });
    }
  }

  /* C2 同级元素尺寸不一致（无需设计稿；仅比较"看起来是同一组件"的元素） */
  const clsKey = (e) => {
    const last = String(e.selector || '').split(' > ').pop() || '';
    const m = last.match(/^[a-z0-9]+((?:\.[A-Za-z0-9_-]+)*)/i);
    return (m && m[1]) ? m[1] : 'tag:' + e.tag;
  };
  const groups = {};
  for (const e of els) {
    if (!e.selector || e.type === 'region') continue;
    const key = clsKey(e) + '|' + e.tag;
    (groups[key] = groups[key] || []).push(e);
  }
  for (const [key, list] of Object.entries(groups)) {
    if (list.length < 3 || key.startsWith('tag:')) continue;
    const hs = list.map((e) => e.rect.h).sort((a, b) => a - b);
    const ws = list.map((e) => e.rect.w).sort((a, b) => a - b);
    const med = (arr) => arr[Math.floor(arr.length / 2)];
    const mh = med(hs), mw = med(ws);
    if (mh <= 0 || mw <= 0) continue;
    for (const e of list) {
      const dh = Math.abs(e.rect.h - mh), dw = Math.abs(e.rect.w - mw);
      const d = Math.max(dh / mh, dw / mw) * 100;
      if (d > 12 && (dh > 4 || dw > 4)) {
        const g = d > 50 ? 'P2' : 'P3';
        makeIssue(issues, {
          category: 'size-offset', grade: g, viewport: vp,
          title: `同类组件尺寸不一致（偏差 ${d.toFixed(0)}%）`,
          detail: `同名类组件（${key.split('|')[0]}）尺寸不一致：当前 ${e.rect.w}×${e.rect.h}，同类常见 ${mw}×${mh}${e.text ? `，文本「${e.text.slice(0, 20)}」` : ''}。`,
          selector: e.selector, element: e, bbox: e.rect,
          design: `同级一致 ${mw}×${mh}`, actual: `${e.rect.w}×${e.rect.h}`, delta: `${d.toFixed(0)}%`,
          suggestion: '统一为同一组件尺寸，检查是否被内容撑开或缺少统一类名。',
          uncertain: true,
        });
      }
    }
  }
}

/* ---------------- 对照检测 ---------------- */

/**
 * 估算元素内文本的渲染行数。
 * 用「内容高 ÷ 行高」四舍五入 —— 不依赖任何平台特有 API，设计侧与实现侧口径完全一致，
 * 因此两侧行数之差就是「折行」的直接证据。
 * lineHeight 为 'normal' 时按 1.45 × fontSize 近似（Chrome 默认 normal ≈ 1.4~1.5）。
 */
function estimateLines(el) {
  if (!el || !el.rect) return null;
  const st = el.styles || {};
  let lh = parseFloat(st.lineHeight);
  if (!isFinite(lh) || lh <= 0) {
    const fs = parseFloat(st.fontSize);
    lh = isFinite(fs) && fs > 0 ? fs * 1.45 : 0;
  }
  if (!lh) return null;
  const pad = (parseFloat(st.paddingTop) || 0) + (parseFloat(st.paddingBottom) || 0);
  const inner = el.rect.h - pad;
  if (inner <= 0) return null;
  return Math.max(1, Math.round(inner / lh));
}

const normText = (s) => String(s || '').replace(/[\s\u3000]+/g, '').trim();

/**
 * 折行 / 挤压 / 乱版检测（需要设计侧与实现侧都匹配上才可比）。
 *
 * 判据核心 —— 把「内容本来就更长」与「排版被压坏」区分开：
 *   · 实现文本长度 ÷ 设计文本长度 > contentLenRatio → 实现内容本就更多，
 *     行数变多是**允许的数据差异**，记 P4（内容差异）不计分；
 *   · 文本没有更长（甚至更短）却多出行 → 是真折行 → P2/P1；
 *   · 容器明确比设计窄、文本却不变短 → 被挤压（宽度被吃掉）→ P2/P1；
 *   · 折行还把自己撑高、进而推走下游 → 乱版传播 → P1。
 */
function detectWrap(pairs, viewport, tol, issues, byId) {
  const W = tol.wrap || {};
  const lenRatioTol = W.contentLenRatio ?? 1.08;
  const sqW = W.squeezeWidth ?? 8;

  /* 实现元素 id → 其配对设计元素的（已缩放）宽度。
     用于识别「这个宽度差是不是祖先给的」——折行/挤压的根因常在容器而不是文本本身。 */
  const matchedW = new Map();
  for (const p of pairs) {
    if (p.impl && p.design) matchedW.set(p.impl.id, (p.design._rectScaled || p.design.rect).w);
  }

  /* 携带该宽度差的**最顶层祖先** —— 它才是根因容器。
     为什么需要它（而不是直接丢弃「继承来的」症状）：
     祖先容器通常**没有自己的文本**（capture 的 text 为空），而折行检测只处理文本元素，
     于是祖先根本不会被评估 —— 一旦把子元素的折行按「继承」丢掉，这份折行就**彻底从报告消失**。
     真实踩坑：容器 400→220 使文案由 1 行变 2 行（高度 20→40），被继承判定吃掉后报告里一条都没有。
     所以改为「收敛到根因容器，同一根因只报一条」：既不重复，也不丢信息。
     （它取代了早先的 inheritedWidth()「判定为继承就 return true 丢弃」写法。） */
  const rootAncestor = (el, delta) => {
    if (!byId || !el) return null;
    let cur = byId.get(el.pid), hit = null, guard = 0;
    while (cur && guard++ < 30) {
      const dw = matchedW.get(cur.id);
      if (dw != null && Math.abs((dw - cur.rect.w) - delta) <= 4) hit = cur;   // 继续向上 → 取最顶层那个
      cur = byId.get(cur.pid);
    }
    return hit;
  };
  // 同一根因容器只保留一条（折行优先于挤压）；先收集候选，遍历结束后统一结算
  const cands = [];

  for (const p of pairs) {
    const d = p.design, i = p.impl;
    if (!i || !i.rect || !d || !d.rect) continue;
    if (i.flags && i.flags.visible === false) continue;

    const dText = normText(d.text), iText = normText(i.text);
    if (!dText || !iText) continue;              // 只判文本元素
    if (i.rect.w <= 2 || i.rect.h <= 2) continue;
    if (dText.length < 2) continue;              // 单字/图标文字不判

    const dr = d._rectScaled || d.rect;
    const dLines = estimateLines(d);
    const iLines = estimateLines(i);
    if (!dLines || !iLines) continue;

    const lenRatio = iText.length / Math.max(1, dText.length);
    const extraLines = iLines - dLines;
    const dW = Math.max(1, dr.w);
    const narrowBy = dW - i.rect.w;               // >0 = 实现比设计窄
    const heightGrow = i.rect.h - dr.h;

    /* 「宽度是布局决定的吗」—— 单行文本贴着容器（或撑满容器）时才讨论挤压。
       反例（实测）：实现是 <button class="nav-item"><svg><span>工作台</span></button>，
       那个 <span> 只有 43px（文本自适应宽），而设计的 <a> 是整行 177px —— 两者角色不同，
       宽度差 134px 纯属**表示方式不同**（多了一层嵌套），不是被挤压。
       宽度由内容决定的盒子，把它改窄也不会换行，因此「挤压」结论对它是无效命题。 */
    const parent = byId ? byId.get(i.pid) : null;
    let occupies = true;
    if (parent && parent.rect && parent.rect.w > 0) {
      const pst = parent.styles || {};
      const pad = (parseFloat(pst.paddingLeft) || 0) + (parseFloat(pst.paddingRight) || 0);
      const inner = parent.rect.w - pad;
      if (inner > 0) occupies = i.rect.w >= inner * 0.7;
    }

    // 内容本身就更长 → 允许的长短不一致，只登记不判缺陷
    if (extraLines >= 1 && lenRatio > lenRatioTol) {
      makeIssue(issues, {
        category: 'wrap', grade: 'P4', viewport,
        title: `内容差异：实现文案更长（${iText.length} vs ${dText.length} 字）`,
        prop: '—', fixValue: '无需修改（真实数据差异）',
        detail: `设计「${dText.slice(0, 20)}」→ 实现「${iText.slice(0, 20)}」，文字更长导致 ${dLines} 行变 ${iLines} 行。属真实数据差异，**不计入还原度扣分**；仅当它挤坏相邻元素时才需处理。`,
        selector: i.selector, element: i, bbox: i.rect,
        design: `${dLines} 行 / ${dText.length} 字`, actual: `${iLines} 行 / ${iText.length} 字`, delta: '数据差异',
        suggestion: '无需修改。若下游元素因此被推走，改的是下游的间距策略而不是这里删字。',
        contentDiff: true, uncertain: true,
      });
      continue;
    }

    // 真折行：文本没有更长却多出行
    if (extraLines >= 1) {
      /* 宽度差是祖先给的 → 收敛到根因容器，只报一条。
         绝不 direct-continue 丢弃：祖先无文本、不会被评估，丢掉就等于这份折行从报告里消失。 */
      const root = (narrowBy >= sqW) ? rootAncestor(i, narrowBy) : null;
      const crowded = extraLines >= (W.linesP1 ?? 2);
      const pushes = heightGrow >= (W.pushDownP1 ?? 12);
      const g = crowded || pushes ? 'P1' : 'P2';
      const rootNote = root
        ? `根因是祖先容器被压窄：${root.selector ? '`' + root.selector + '` ' : ''}${Math.round(matchedW.get(root.id))}→${Math.round(root.rect.w)}px（窄 ${narrowBy}px），内部文本因此折行。`
        : '';
      cands.push({
        kind: 'wrap', root, weight: extraLines,
        issue: {
        category: 'wrap', grade: g, viewport,
        title: `文本折行：${dLines} 行 → ${iLines} 行${pushes ? `，并把自身撑高 ${Math.round(heightGrow)}px` : ''}`,
        prop: 'width / font-size / letter-spacing / padding',
        fixValue: `回到 ${dLines} 行（≈${Math.round(dr.h)}px 高）`,
        detail: `文案长度基本一致（${iText.length} vs ${dText.length} 字），但设计 ${dLines} 行、实现 ${iLines} 行` +
          `${narrowBy >= sqW && occupies ? `；容器比设计窄 ${Math.round(narrowBy)}px（${Math.round(dW)}→${i.rect.w}）` : ''}` +
          `，高度 ${Math.round(dr.h)}→${Math.round(i.rect.h)}px。文字「${iText.slice(0, 24)}」。` +
          `${rootNote}${pushes ? ' 撑高会连带推走下方元素，属乱版传播。' : ''}`,
        selector: i.selector, element: i, bbox: i.rect,
        design: `${dLines} 行 / 宽 ${Math.round(dW)}px`,
        actual: `${iLines} 行 / 宽 ${i.rect.w}px`,
        delta: `+${extraLines} 行`,
        suggestion: '核对容器宽度/内边距是否被压缩、字号与字间距是否偏大；必要时给该行文本 nowrap 或收紧 padding。',
        },
      });
      continue;
    }

    // 未折行但容器被挤窄（文本不变短却少了宽度）——后续极易折行
    if (occupies && narrowBy >= sqW && lenRatio >= 0.95) {
      // 同折行：收敛到根因容器只报一条，而不是直接丢弃（祖先无文本、不会被评估，丢掉就没有了）
      const root = rootAncestor(i, narrowBy);
      const g = narrowBy >= sqW * 3 ? 'P2' : 'P3';
      cands.push({
        kind: 'squeeze', root, weight: narrowBy,
        issue: {
        category: 'wrap', grade: g, viewport,
        title: `文本容器被挤压 ${Math.round(narrowBy)}px`,
        prop: 'width / padding / flex-basis',
        fixValue: `宽度回到 ${Math.round(dW)}px`,
        detail: `实现比设计窄 ${Math.round(narrowBy)}px（${Math.round(dW)}→${i.rect.w}px），文案长度相当（${iText.length} vs ${dText.length} 字），` +
          `当前尚未折行但余量已不足。文字「${iText.slice(0, 24)}」。` +
          (root ? `根因是祖先容器${root.selector ? ' `' + root.selector + '`' : ''}被压窄。` : ''),
        selector: i.selector, element: i, bbox: i.rect,
        design: `宽 ${Math.round(dW)}px`, actual: `宽 ${i.rect.w}px`, delta: `−${Math.round(narrowBy)}px`,
        suggestion: '检查该行/格的宽度分配（flex 收缩、grid 列宽、padding 是否吃掉宽度）。',
        },
      });
    }
  }

  /* 结算：同一根因只保留**最强**的一条。
     为什么必须这样（真实踩坑）：配对顺序是任意的，兄弟元素里「只被挤窄、还没折行」的标题
     往往排在「已经折行」的正文之前。若边遍历边按 root 去重，弱信号（挤压 P3）会先占掉根因配额，
     把强信号（折行 P1）整条挤掉 —— 报告只剩「容器被挤压 28px」，而真正折行的事实消失了。
     折行 > 挤压；同类取更严重的。 */
  const RANK = { wrap: 2, squeeze: 1 };
  const best = new Map();
  for (const c of cands) {
    const k = c.root ? 'r' + c.root.id : 'e' + c.issue.element.id;
    const prev = best.get(k);
    if (!prev || RANK[c.kind] > RANK[prev.kind] ||
      (RANK[c.kind] === RANK[prev.kind] && c.weight > prev.weight)) best.set(k, c);
  }
  for (const c of best.values()) makeIssue(issues, c.issue);
}

function detectDiff(pairs, viewport, tol, issues, tier, implEls, vpDims) {
  // 实现侧元素表：用于「父元素已报错位 → 跳过其子孙」的去重（避免同一处错位按层级重复上报）。
  // 必须由调用方传入该视口的完整 elements（含 id/pid），否则去重静默失效。
  const byId = new Map((implEls || []).map((e) => [e.id, e]));

  /* 位置错位：先收集，再收敛到根因元素（父级错位时子元素属继承，不重复报） */
  const offCands = [];
  for (const p of pairs) {
    const d = p.design, i = p.impl;
    if (!i || !i.rect || !d.rect) continue;
    const dr = d._rectScaled || d.rect;
    const est = d.estimated === true || tier === 'B';
    const dx = Math.abs(i.rect.x - dr.x), dy = Math.abs(i.rect.y - dr.y);
    const off = Math.max(dx, dy);
    const gOff = gradeBy(off, tol.offset, { estimated: est });
    if (gOff) offCands.push({ p, i, dr, dx, dy, off, g: gOff, est });
  }
  const offIds = new Set(offCands.map((c) => c.i.id));
  for (const c of offCands) {
    let skip = false;
    let cur = byId.get(c.i.id), guard = 0;
    while (cur && guard++ < 40) {
      if (!cur.pid) break;
      if (offIds.has(cur.pid)) { skip = true; break; }
      cur = byId.get(cur.pid);
    }
    if (skip) continue;
    makeIssue(issues, {
      category: 'size-offset', grade: c.g, viewport,
      title: `元素位置错位 ${Math.round(c.off)}px`,
      prop: c.dx >= c.dy ? 'margin-left / left' : 'margin-top / top', fixValue: c.dx >= c.dy ? `x=${Math.round(c.dr.x)}px` : `y=${Math.round(c.dr.y)}px`,
      detail: `与设计稿位置偏移 dx=${Math.round(c.dx)}px dy=${Math.round(c.dy)}px${c.i.text ? `，元素「${c.i.text.slice(0, 24)}」` : `（${c.i.selector}）`}。后代元素随之偏移，已收敛至根因元素。`,
      selector: c.i.selector, element: c.i, bbox: c.i.rect,
      design: `x=${Math.round(c.dr.x)}, y=${Math.round(c.dr.y)}`, actual: `x=${c.i.rect.x}, y=${c.i.rect.y}`, delta: `${Math.round(c.off)}px`,
      suggestion: '校正 margin/定位值，优先使用统一的间距 token。',
      uncertain: c.est,
    });
  }

  for (const p of pairs) {
    const d = p.design, i = p.impl;
    if (!i || !i.rect || !d.rect) continue;
    const dr = d._rectScaled || d.rect;
    const est = d.estimated === true || tier === 'B';

    /* C2 尺寸差异（容器高度由内容决定，只比宽度） */
    const isBox = i.type === 'container' || i.type === 'region';
    const dw = Math.abs(i.rect.w - dr.w), dh = Math.abs(i.rect.h - dr.h);
    const dSize = isBox ? dw : Math.max(dw, dh);
    const rel = dSize / Math.max(1, Math.max(dr.w, dr.h));
    const gSize = gradeBy(dSize, tol.size, { estimated: est });
    if (gSize && rel > 0.03) makeIssue(issues, {
      category: 'size-offset', grade: gSize, viewport,
      title: `元素尺寸偏差 ${Math.round(dSize)}px（${(rel * 100).toFixed(0)}%）`,
        prop: 'width/height', fixValue: `${Math.round(dr.w)}px / ${Math.round(dr.h)}px`,
      detail: `设计 ${Math.round(dr.w)}×${Math.round(dr.h)}，实现 ${i.rect.w}×${i.rect.h}${i.text ? `，元素「${i.text.slice(0, 24)}」` : ''}。`,
      selector: i.selector, element: i, bbox: i.rect,
      design: `${Math.round(dr.w)}×${Math.round(dr.h)}`, actual: `${i.rect.w}×${i.rect.h}`, delta: `${Math.round(dSize)}px`,
      suggestion: '对齐设计尺寸，检查盒模型、padding 与 line-height。',
      uncertain: est,
    });

    /* C3 圆角 */
    const ds = d.styles || {}, is = i.styles || {};
    const dRad = Math.max(ds.radiusTL || 0, ds.radiusTR || 0, ds.radiusBR || 0, ds.radiusBL || 0);
    const iRad = Math.max(is.radiusTL || 0, is.radiusTR || 0, is.radiusBR || 0, is.radiusBL || 0);
    const dR = Math.abs(iRad - dRad);
    const gR = gradeBy(dR, tol.radius, { estimated: est });
    if (gR) makeIssue(issues, {
      category: 'box-style', grade: gR, viewport,
      title: `圆角偏差 ${dR}px`,
        prop: 'border-radius', fixValue: `${dRad}px`,
      detail: `设计圆角 ${dRad}px，实现 ${iRad}px${i.text ? `，元素「${i.text.slice(0, 20)}」` : `（${i.selector}）`}。`,
      selector: i.selector, element: i, bbox: i.rect,
      design: `${dRad}px`, actual: `${iRad}px`, delta: `${dR}px`,
      suggestion: '统一为设计圆角 token（如 --radius-md）。',
      uncertain: est,
    });
    if (iRad > 0) {
      const corners = [is.radiusTL || 0, is.radiusTR || 0, is.radiusBR || 0, is.radiusBL || 0];
      const dCorners = [ds.radiusTL || 0, ds.radiusTR || 0, ds.radiusBR || 0, ds.radiusBL || 0];
      const implVary = Math.max(...corners) - Math.min(...corners);
      const desVary = Math.max(...dCorners) - Math.min(...dCorners);
      if (implVary > 1 && desVary <= 1) makeIssue(issues, {
        category: 'box-style', grade: 'P2', viewport,
        title: `四角圆角不一致（差 ${implVary}px）`,
        prop: 'border-radius', fixValue: `${dRad}px`,
        detail: `设计四角统一，实现四角分别为 ${corners.join('/')}px。`,
        selector: i.selector, element: i, bbox: i.rect,
        design: `统一 ${dRad}px`, actual: corners.join('/'), delta: `${implVary}px`,
        suggestion: '使用统一 border-radius，避免单边覆盖。',
        uncertain: est,
      });
    }

    /* C3 边框 */
    const dBw = Math.max(ds.borderTopWidth || 0, ds.borderLeftWidth || 0);
    const iBw = Math.max(is.borderTopWidth || 0, is.borderLeftWidth || 0, is.borderRightWidth || 0, is.borderBottomWidth || 0);
    const dB = Math.abs(iBw - dBw);
    if (dB > tol.border.p3) {
      let g = gradeBy(dB, tol.border, { estimated: est });
      const missing = dBw > 0 && iBw === 0, added = dBw === 0 && iBw > 0;
      if (missing || added) g = 'P1';
      if (g) makeIssue(issues, {
        category: 'box-style', grade: g, viewport,
        title: missing ? '缺少设计中的边框' : (added ? '多出设计中没有的边框' : `边框宽度偏差 ${dB}px`),
        prop: 'border', fixValue: dBw > 0 ? `${dBw}px solid ${ds.borderTopColor || ''}`.trim() : 'none',
        detail: `设计边框 ${dBw}px，实现 ${iBw}px（${is.borderTopStyle || 'none'}）。`,
        selector: i.selector, element: i, bbox: i.rect,
        design: `${dBw}px`, actual: `${iBw}px`, delta: `${dB}px`,
        suggestion: '按设计补全/移除边框，并统一颜色与样式。',
        uncertain: est,
      });
    }

    /* C3 内边距 / 间距 */
    for (const [key, label] of [['paddingTop', '上内边距'], ['paddingRight', '右内边距'], ['paddingBottom', '下内边距'], ['paddingLeft', '左内边距']]) {
      const dv = ds[key], iv = is[key];
      if (dv == null || iv == null) continue;
      const dd = Math.abs(iv - dv);
      const g = gradeBy(dd, tol.spacing, { estimated: est });
      if (g) makeIssue(issues, {
        category: 'box-style', grade: g, viewport,
        title: `${label}偏差 ${dd}px`,
        prop: PAD_PROP[key], fixValue: `${dv}px`,
        detail: `设计 ${dv}px，实现 ${iv}px${i.text ? `，元素「${i.text.slice(0, 20)}」` : `（${i.selector}）`}。`,
        selector: i.selector, element: i, bbox: i.rect,
        design: `${dv}px`, actual: `${iv}px`, delta: `${dd}px`,
        suggestion: '改用统一的间距 token，避免散落的魔法数字。',
        uncertain: est,
      });
    }
    if (ds.gap != null && is.gap != null && Math.abs(is.gap - ds.gap) > tol.spacing.p3) {
      const dd = Math.abs(is.gap - ds.gap);
      const g = gradeBy(dd, tol.spacing, { estimated: est });
      if (g) makeIssue(issues, {
        category: 'box-style', grade: g, viewport,
        title: `子项间距 gap 偏差 ${dd}px`,
        prop: 'gap', fixValue: `${ds.gap}px`,
        detail: `设计 gap ${ds.gap}px，实现 ${is.gap}px。`,
        selector: i.selector, element: i, bbox: i.rect,
        design: `${ds.gap}px`, actual: `${is.gap}px`, delta: `${dd}px`,
        suggestion: '统一 flex/grid 的 gap 值。',
        uncertain: est,
      });
    }

    /* C3 尺寸精准度（补充 C2：仅报细微偏差） */
    if (!gSize && ((isBox ? dw : Math.max(dw, dh)) > tol.size.p3)) {
      makeIssue(issues, {
        category: 'box-style', grade: 'P3', viewport,
        title: `尺寸微偏差 ${Math.max(dw, dh)}px`,
        prop: 'width/height', fixValue: `${Math.round(dr.w)}px / ${Math.round(dr.h)}px`,
        detail: `设计 ${Math.round(dr.w)}×${Math.round(dr.h)}，实现 ${i.rect.w}×${i.rect.h}。`,
        selector: i.selector, element: i, bbox: i.rect,
        design: `${Math.round(dr.w)}×${Math.round(dr.h)}`, actual: `${i.rect.w}×${i.rect.h}`, delta: `${Math.max(dw, dh)}px`,
        suggestion: '亚像素级差异，可视情况忽略。',
        uncertain: est,
      });
    }

    /* C7 颜色 */
    // 「大面积」必须以**当前视口实际面积**为基准：写死 1440×900 会让移动端（390×844）
    // 的大面积判定阈值抬到实际值的 ~3.9 倍，系统性地把移动端主色偏差漏判成低等级。
    const vpArea = (vpDims && vpDims.w > 0 && vpDims.h > 0) ? vpDims.w * vpDims.h : 1440 * 900;
    const largeRatio = Number(tol.color && tol.color.largeAreaRatio) || 0.03;
    const large = area(i) > vpArea * largeRatio;
    for (const [key, label] of [['color', '文字颜色'], ['backgroundColor', '背景色'], ['borderTopColor', '边框色']]) {
      const dc = parseColor(ds[key]), ic = parseColor(is[key]);
      if (!dc && !ic) continue;
      if (!dc || !ic) {
        if (!ic && dc) makeIssue(issues, {
          category: 'color', grade: 'P4', viewport,
          title: `${label}无法比对（实现侧未取到值）`,
          detail: `设计 ${label} 为 ${hex(dc)}，实现侧未取到，需人工确认。`,
          selector: i.selector, element: i, bbox: i.rect,
          design: hex(dc), actual: '—', delta: '—', suggestion: '人工核对。', uncertain: true,
        });
        continue;
      }
      if (key === 'borderTopColor' && !(is.borderTopWidth > 0)) continue;
      if (key === 'color' && (!i.text || !i.text.trim())) continue;
      const de = deltaE(dc, ic);
      const aDiff = Math.abs(alphaOf(dc) - alphaOf(ic));
      if (de <= tol.color.p3 && aDiff <= 0.04) continue;
      /* 基础色一致、仅透明度不同：不作为硬伤，降为人工确认 */
      if (de <= tol.color.p3) {
        if (aDiff > 0.15) makeIssue(issues, {
          category: 'color', grade: 'P4', viewport,
          title: `${label}透明度差异（α ${alphaOf(dc)} → ${alphaOf(ic)}）`,
          prop: COLOR_PROP[key], fixValue: hexWithAlpha(dc),
          detail: `RGB 基本一致（ΔE≈${de.toFixed(1)}），但透明度不同：设计 α=${alphaOf(dc)}，实现 α=${alphaOf(ic)}。`,
          selector: i.selector, element: i, bbox: i.rect,
          design: hexWithAlpha(dc), actual: hexWithAlpha(ic), delta: `α ${aDiff.toFixed(2)}`,
          suggestion: '确认设计是否要求半透明；视觉影响不大时可忽略。',
          uncertain: true,
        });
        continue;
      }
      let g = gradeBy(de, tol.color, { estimated: est });
      if (!g) continue;
      if (g === 'P1' && large && key === 'backgroundColor') g = 'P0';
      if (de > 60) g = 'P0';
      /* 差异主要由透明度造成时，不判为硬伤，改标人工确认 */
      let uncertain = est;
      if (aDiff > 0.3 && de <= tol.color.p1) { g = 'P4'; uncertain = true; }
      else if (aDiff > 0.3) uncertain = true;
      makeIssue(issues, {
        category: 'color', grade: g, viewport,
        title: `${label}偏差 ΔE=${de.toFixed(1)}${aDiff > 0.3 ? `（含透明度差异 α ${alphaOf(dc)}→${alphaOf(ic)}）` : ''}`,
        prop: COLOR_PROP[key], fixValue: hexWithAlpha(dc),
        detail: `设计 ${hexWithAlpha(dc)}，实现 ${hexWithAlpha(ic)}${i.text ? `，元素「${i.text.slice(0, 20)}」` : `（${i.selector}）`}。`,
        selector: i.selector, element: i, bbox: i.rect,
        design: hexWithAlpha(dc), actual: hexWithAlpha(ic), delta: `ΔE ${de.toFixed(1)}`,
        suggestion: '替换为设计 token 中的标准色值。',
        uncertain,
      });
    }

    /* C7 字号 */
    if (ds.fontSize && is.fontSize) {
      const df = Math.abs(is.fontSize - ds.fontSize);
      const g = gradeBy(df, tol.fontSize, { estimated: est });
      if (g) makeIssue(issues, {
        category: 'color', grade: g, viewport,
        title: `字号偏差 ${df.toFixed(1)}px`,
        prop: 'font-size', fixValue: `${ds.fontSize}px`,
        detail: `设计 ${ds.fontSize}px，实现 ${is.fontSize}px${i.text ? `，文本「${i.text.slice(0, 24)}」` : ''}。`,
        selector: i.selector, element: i, bbox: i.rect,
        design: `${ds.fontSize}px`, actual: `${is.fontSize}px`, delta: `${df.toFixed(1)}px`,
        suggestion: '使用字体阶梯 token（如 --font-size-lg）。',
        uncertain: est,
      });
    }
  }

  /* C8 折行 / 挤压 / 乱版 —— 独立成类，避免被「尺寸偏差」稀释掉 */
  detectWrap(pairs, viewport, tol, issues, byId);
}

/* ---------------- 跨视口去重 ---------------- */

const normTitle = (t) => String(t).replace(/[\d.]+/g, '#');

function dedupe(issues, primary) {
  const map = new Map();
  const rank = (it) => ORDER.indexOf(it.grade) * 10 + (String(it.viewport) === String(primary) ? 0 : 1);
  for (const it of issues) {
    const key = it.category + '|' + (it.selector || it.title) + '|' + normTitle(it.title);
    const prev = map.get(key);
    if (!prev) { map.set(key, { ...it, _vps: [it.viewport] }); continue; }
    prev._vps.push(it.viewport);
    if (rank(it) < rank(prev)) {
      const vps = prev._vps;
      map.set(key, { ...it, _vps: vps });
    }
  }
  return [...map.values()].map((i) => {
    const list = [...new Set(i._vps.filter((v) => v != null))];
    const { _vps, ...rest } = i;
    // 注意：保留 winner 自身真实的 viewport（不强制改写成 primary），
    // 这样 report 才能把 bbox 画到「它真正所属视口」的截图上。
    return { ...rest, viewportList: list.length ? list : [primary] };
  });
}

/* 同类问题聚合：同一根因在不同元素上重复出现时合并为一条 */
const deltaNum = (s) => {
  if (s == null || s === '—') return null;
  const m = String(s).match(/-?[\d.]+/);
  return m ? parseFloat(m[0]) : null;
};

function aggregate(issues) {
  const groups = new Map();
  for (const it of issues) {
    const key = it.category + '|' + normTitle(it.title) + '|' + it.grade;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(it);
  }

  return [...groups.values()].map((list) => {
    // 代表条目取「偏差中位数」那条，并且整条同源（title / detail / design / actual /
    // bbox / delta 一起来自同一条），两个理由：
    //   1) 只改 delta 而留用另一条的 design/actual，会产出「设计 210×900、实现 240×900、
    //      偏差 1222px」这类自相矛盾的假数据；
    //   2) 取最大偏差会让个别「错配的离群值」顶上头条，把结论带偏 —— 中位数才是典型情况。
    const scored = list.map((it) => ({ it, n: deltaNum(it.delta) })).filter((s) => s.n != null);
    let rep = list[0];
    if (scored.length) {
      scored.sort((a, b) => a.n - b.n);
      rep = scored[Math.floor((scored.length - 1) / 2)].it;
    }

    const samples = [...new Set(list.map((i) => i.selector).filter(Boolean))].slice(0, 8);
    // 视口列表取并集（仅用于展示）：框的叠放位置仍由 rep.viewport 决定，不会跨视口错位
    const vps = [...new Set(list.flatMap((i) => i.viewportList || [i.viewport]).filter((v) => v != null))];

    return {
      ...rep,
      count: list.length,
      samples,
      viewportList: vps.length ? vps : rep.viewportList,
      title: list.length > 1 ? `${rep.title}（影响 ${list.length} 个元素）` : rep.title,
      detail: list.length > 1 ? `${rep.detail}　同类问题共出现 ${list.length} 次。` : rep.detail,
    };
  });
}

/* ---------------- 主流程 ---------------- */

async function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.capture) {
    console.error('用法: node detect.mjs --capture capture.json [--design design.json] [--align align.json] [--out issues.json] [--tol tolerance.json]');
    process.exit(1);
  }
  const out = path.resolve(a.out || '.uireview/issues.json');
  const tolPath = a.tol ? path.resolve(a.tol) : path.resolve(__dirname, '..', 'references', 'tolerance.json');
  /* 容差按「段」深合并一层。浅合并会埋雷：用户只写 tol.wrap.linesP1 = 3，
     整段 wrap 被替换掉 → contentLenRatio / squeezeWidth 等全部丢失，
     折行判定行为会静默改变（且没有任何提示）。逐段合并，缺哪个字段补哪个。 */
  let tol = DEFAULT_TOL;
  if (existsSync(tolPath)) {
    const user = JSON.parse(readFileSync(tolPath, 'utf8'));
    tol = { ...DEFAULT_TOL };
    for (const [k, v] of Object.entries(user)) {
      if (k === '_说明') continue;
      tol[k] = (v && typeof v === 'object' && !Array.isArray(v))
        ? { ...(DEFAULT_TOL[k] || {}), ...v }      // 段内逐字段合并，未写的字段保留默认
        : v;
    }
  }
  const capture = JSON.parse(readFileSync(path.resolve(a.capture), 'utf8'));
  const align = a.align && existsSync(a.align) ? JSON.parse(readFileSync(path.resolve(a.align), 'utf8')) : null;
  const design = a.design && existsSync(a.design) ? JSON.parse(readFileSync(path.resolve(a.design), 'utf8')) : null;

  const issues = [];
  for (const [vpKey, view] of Object.entries(capture.views)) {
    detectStructural(view, Number(vpKey), tol, issues);
  }

  if (align) {
    const vp = Number(align.meta.view || capture.meta.primary);
    const cv = capture.views[String(vp)] || capture.views[String(capture.meta.primary)] || {};
    detectDiff(align.pairs || [], vp, tol, issues, align.meta.designTier, cv.elements || [],
      { w: Number(cv.width), h: Number(cv.height) });
    /* 缺失元素必须区分「内容/数据差异」与「结构性缺失」。
       实测教训：设计稿用的是它自己的模拟文案（「晨间复盘 GoAi 初赛架构」），
       应用用的是另一套模拟数据（「提交季度复盘文档」）—— 这类差异**不是还原度问题**，
       旧逻辑把 41 条纯文案差异每条约 8 分地判成 P0，制造了巨大的假偏差。
       判据：带文本 → 内容差异（P4，不计分）；无文本且面积可观 → 结构性缺失（才计入）。 */
    for (const m of align.missing || []) {
      const label = (m.text || m.name || m.selector || m.tag || '').slice(0, 40);
      const mw = Math.round(m.rect.w), mh = Math.round(m.rect.h);
      const hasText = !!(m.text && String(m.text).trim());
      const bigArea = (m.rect.w * m.rect.h) >= 20000;   // ≈ 140×140 以上的块
      const midArea = (m.rect.w * m.rect.h) >= 2000;
      const grade = hasText ? 'P4' : (bigArea ? 'P0' : midArea ? 'P1' : 'P2');
      makeIssue(issues, {
        category: 'incomplete', grade, viewport: vp,
        title: hasText
          ? '内容差异：设计稿文案在实现中不存在'
          : '设计中有结构元素但实现缺失',
        detail: hasText
          ? `设计稿文案「${label}」（${mw}×${mh}）在实现中无对应文本。设计稿与实现各自使用**不同的模拟数据**属常见情况，**不计入还原度扣分**；` +
            '只有当你确认该处应当存在同一段内容时，才需要处理。'
          : `设计稿元素 ${m.selector || m.tag}（${mw}×${mh}）在实现中未找到对应元素，且它不含文本、属结构性元素，需人工确认是否漏做。`,
        selector: m.selector, element: null, bbox: m._rectScaled || m.rect,
        design: `存在：${label.slice(0, 30)}`, actual: '缺失', delta: '—',
        suggestion: hasText
          ? '无需修改（真实数据差异）；若确认此处必须展示完全相同的内容，再按设计补文案。'
          : '补全该结构元素，或确认设计稿已废弃。',
        uncertain: true,
        contentDiff: hasText,
      });
    }
    for (const x of (align.extra || []).slice(0, 30)) {
      const xText = !!(x.text && String(x.text).trim());
      makeIssue(issues, {
        category: 'incomplete', grade: 'P4', viewport: vp,
        title: xText ? '内容差异：实现多了设计稿没有的文案' : '实现中多出设计稿没有的元素',
        detail: xText
          ? `实现文案「${x.text.slice(0, 24)}」在设计稿中无对应。同样属**两套模拟数据不一致**，不计入还原度扣分。`
          : `实现元素 ${x.selector} 在设计稿中未找到对应，需人工确认是否为新增内容。`,
        selector: x.selector, element: x, bbox: x.rect,
        design: '无', actual: '存在', delta: '—',
        suggestion: '确认是否为预期新增；否则移除。',
        uncertain: true,
        contentDiff: xText,
      });
    }
  }

  const primary = capture.meta.primary || Object.keys(capture.views)[0];
  const merged = aggregate(dedupe(issues, primary));

  merged.sort((x, y) => ORDER.indexOf(x.grade) - ORDER.indexOf(y.grade));
  merged.forEach((it, idx) => { it.id = 'ISS-' + String(idx + 1).padStart(3, '0'); });

  const stats = { total: merged.length };
  for (const g of ORDER) stats[g] = merged.filter((i) => i.grade === g).length;
  // 内容差异单列：它们是「两套模拟数据不同」而非还原度缺陷，报告要能把它从分母里摘出来
  stats.contentDiff = merged.filter((i) => i.contentDiff).length;
  stats.scorable = merged.length - stats.contentDiff;
  const byCat = {};
  for (const [k, v] of Object.entries(CATEGORY)) {
    const list = merged.filter((i) => i.category === k);
    byCat[k] = { name: v, total: list.length };
    for (const g of ORDER) byCat[k][g] = list.filter((i) => i.grade === g).length;
  }

  // 图像层对照的两个触发条件：
  //   ① 两侧都没有 DOM（实现侧是用户发的截图）→ 几何层彻底失效，像素是唯一判据；
  //   ② **设计源只有图**（B 档，没有结构化图层）→ 元素级比对无从做起，像素层是唯一
  //      还能给出的「设计 ↔ 实现」结论。过去只在 ① 才跑，导致「设计稿是图片 + 实现是网页」
  //      这个最常见的组合直接退化成「单侧结构检查」，读报告的人会误以为还原度没问题。
  let pixel = null;
  const implKind = capture.meta.kind || 'dom';
  const implShot = (capture.views[primary] || {}).shot || (capture.views[primary] || {}).full;
  const designImg = design && Array.isArray(design.images) && design.images.length ? design.images[0] : null;
  const designHasEls = !!(design && Array.isArray(design.elements) && design.elements.length);
  const designIsImageOnly = !!designImg && !designHasEls;
  if ((implKind === 'image' || designIsImageOnly) && implShot && designImg) {
    try {
      pixel = await pixelCompare(designImg, implShot, path.join(path.dirname(out), 'pixel-diff.png'), {
        tolerance: Number(tol.pixel && tol.pixel.tolerance) || 8,
      });
      // 供报告层区分口径：实现侧有 DOM 时「元素级没结论」的原因是**设计源没图层**，
      // 而不是实现侧没 DOM —— 两者的补救办法完全不同，不能共用一句话。
      if (pixel) pixel.implHasDom = implKind !== 'image';
      if (pixel && !pixel.skipped) {
        // 设计源含多张图时，一次只比对得动一张（实现侧是单张截图/单张长图）。
        // 不声明这点的话，用户会以为 5 张设计图都验过了 —— 明确说出「只用了第 1 张，多图请按页拆清单」。
        const n = (design.images || []).length;
        if (n > 1) {
          pixel.designImagesTotal = n;
          pixel.designImagesUsed = 1;
          pixel.note = `设计源含 ${n} 张图，本次只用第 1 张与实现截图做图像层对照；`
            + '多张设计图请按页面拆成多条清单（一页一条，各自 design 一张图）。';
        }
        console.error(`  ✓ 图像层对照：一致度 ${(pixel.matchRatio * 100).toFixed(2)}%（差异 ${pixel.mismatch} / ${pixel.total} 像素，${pixel.regions.length} 个差异区域）`);
        if (pixel.rescaled) console.error(`  · 实现截图 ${pixel.rescaled.from} 已缩放对齐到设计图 ${pixel.rescaled.to}`);
        if (pixel.aspectWarn) console.error(`  ⚠ ${pixel.aspectWarn}`);
        if (n > 1) console.error(`  ⚠ 设计源含 ${n} 张图，本次只用第 1 张；多图请按页面拆成多条清单`);
      } else if (pixel && pixel.skipped) {
        console.error('  ⚠ 图像层对照已跳过：' + pixel.reason);
      }
    } catch (e) {
      console.error('  ⚠ 图像层对照失败：' + e.message);
    }
  } else if (implKind === 'image' && !designImg) {
    console.error('  · 实现侧为截图且没有设计图：缺少像素基准，无法做图像层对照');
  } else if (designIsImageOnly && !implShot) {
    console.error('  · 设计源是图片，但没拿到实现截图：缺少像素基准，无法做图像层对照');
  }

  writeFileSync(out, JSON.stringify({
    meta: {
      generatedAt: new Date().toISOString(),
      target: capture.meta.target,
      designTier: design ? design.tier : null,
      designKind: design ? design.kind : null,
      implKind,
      viewports: capture.meta.viewports,
      hasDesign: !!design,
      tolerance: tol,
    },
    stats, byCategory: byCat, issues: merged,
    pixel,
  }, null, 2));

  // 口径必须与下面的分级统计一致：用合并后的 merged.length（= stats.total），
  // 不能用合并前的 issues.length，否则会出现「检出 460 个问题：5 / 14 / 8 / 8 / 3」的自相矛盾。
  if (implKind === 'image' && pixel && !pixel.skipped) {
    // 截图模式没有元素级 issue：报「0 个问题」会让人误判为合格，必须改报图像层口径
    const rg = { P0: 0, P1: 0, P2: 0, P3: 0, P4: 0 };
    for (const r of (pixel.regions || [])) rg[r.grade] = (rg[r.grade] || 0) + 1;
    console.error(`  ✓ 图像层对照：一致度 ${(pixel.matchRatio * 100).toFixed(2)}%，差异区域 ${(pixel.regions || []).length} 处：` +
      ORDER.map((g) => `${GRADE[g]} ${rg[g]}`).join(' / '));
    console.error('  · 实现侧无 DOM，元素级结论不可得；上面为区域计数，非元素项计数');
  } else if (pixel && !pixel.skipped && !align) {
    // 设计源只有图（B 档）+ 实现侧有 DOM：元素级仍然做不到（设计侧没图层），
    // 但图像层给出了结论 —— 两件事都要说，不能只说「单侧结构检查」把图像层结论吞掉。
    const rg = { P0: 0, P1: 0, P2: 0, P3: 0, P4: 0 };
    for (const r of (pixel.regions || [])) rg[r.grade] = (rg[r.grade] || 0) + 1;
    console.error(`  ✓ 图像层对照：一致度 ${(pixel.matchRatio * 100).toFixed(2)}%，差异区域 ${(pixel.regions || []).length} 处：` +
      ORDER.map((g) => `${GRADE[g]} ${rg[g]}`).join(' / '));
    console.error(`  · 设计源无结构化图层 → 元素级（选择器/CSS 值）结论不可得；另有实现侧单侧结构检查 ${stats.total} 项`);
  } else if (!align) {
    // 设计源无结构化图层（B 档）或未提供对齐结果 → 只有实现侧单测检查，
    // 「检出 N 个问题」必须标明口径，不能让人读成「比对过了，没问题」
    console.error(`  ✓ 单侧结构检查 ${stats.total} 项：` + ORDER.map((g) => `${GRADE[g]} ${stats[g]}`).join(' / ') +
      '（未做元素级对账：设计源无结构化图层）');
  } else {
    console.error(`  ✓ 检出 ${stats.total} 个问题：` + ORDER.map((g) => `${GRADE[g]} ${stats[g]}`).join(' / '));
  }
  console.log(out);
}

main().catch((e) => { console.error('✗ detect 失败:', e.message); process.exit(1); });
