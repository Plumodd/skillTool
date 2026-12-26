#!/usr/bin/env node
/**
 * 生成 UI 验收报告：HTML（主） + Markdown（留档） + fix-prompt（给开发 agent）
 *
 * 报告八大块（每块内按 P0~P4 五级分组）：
 *   1 布局适配乱版  2 折行/挤压/乱版  3 元素大小不一/错位  4 圆角边框边距尺寸
 *   5 盒子溢出  6 元素/文字叠加  7 元素/内容未展示完全  8 颜色偏差
 *   另有独立的「内容差异（不计分）」块：设计稿与实现各自用不同模拟数据，不计分、不进待办
 *
 * 用法:
 *   node report.mjs --issues issues.json --capture capture.json [--design design.json] [--align align.json] --out report.html
 */

import { readFileSync, writeFileSync, existsSync, unlinkSync } from 'node:fs';
import path from 'node:path';

/* 类目必须与 detect.mjs 的 CATEGORY **逐键一致**。
   反面教材（真实踩坑）：detect 新增了 wrap（折行、挤压、乱版），report 这张表没同步，
   于是 wrap 问题被检出、写进 issues.json、还扣了分，但报告里**一个字都看不到** ——
   七个区块按这张表遍历渲染，表里没有的类目就等于不存在。
   这类「检出了但没渲染」的偏差最危险：用户以为报告就是全部，实际漏了整整一类。 */
const CATEGORY = {
  layout: '布局适配乱版',
  wrap: '折行、挤压、乱版',
  'size-offset': '元素大小不一、有错位',
  'box-style': '圆角、边框、边距、尺寸不精准',
  overflow: '元素/内容盒子溢出',
  overlap: '元素/文字叠加显示',
  incomplete: '元素/内容未展示完全',
  color: '颜色偏差',
};
const GRADE = { P0: '必须整改', P1: '需完善', P2: '需优化', P3: '可优化', P4: '未能确定还原度' };
const ORDER = ['P0', 'P1', 'P2', 'P3', 'P4'];
const GCOLOR = { P0: '#c5221f', P1: '#e37400', P2: '#1967d2', P3: '#5f6368', P4: '#8430ce' };
const GBG = { P0: '#fce8e6', P1: '#fef7e0', P2: '#e8f0fe', P3: '#f1f3f4', P4: '#f6e8fd' };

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
const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

/* ---------------- 图片内嵌 ---------------- */

const MIME = {
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.gif': 'image/gif', '.svg': 'image/svg+xml', '.bmp': 'image/bmp',
};

/**
 * 把截图内联成 data URI。
 * 这样报告是**自包含单文件**：换机器、丢给别人、删掉截图源文件都还能看，
 * 也就不必再把一堆截图留在产物目录里。
 */
function embed(abs) {
  try {
    const buf = readFileSync(abs);
    const mime = MIME[path.extname(abs).toLowerCase()] || 'image/png';
    return 'data:' + mime + ';base64,' + buf.toString('base64');
  } catch { return ''; }
}

/* ---------------- 评分 ---------------- */

function score(issues, align, capture, data) {
  // 实现侧是截图（无 DOM）时，几何层拿不到，唯一判据是图像层对照结果。
  // 这时绝不能沿用「0 个问题 → 100 分 → 通过」的算法，否则会把「无法判定」说成「合格」。
  const px = data && data.pixel && !data.pixel.skipped ? data.pixel : null;
  if (px) {
    const reg = px.regions || [];
    const match = Math.round(px.matchRatio * 1000) / 10;
    return {
      total: match,
      pass: reg.filter((r) => r.grade === 'P0').length === 0 && match >= 85,
      pixelOnly: true,
      // 只放 0~100 的量表项（差异区域是个计数，放进来会让进度条按「区域数 %」画，属误导）
      dimensions: { 图像一致度: match },
    };
  }
  const c = (g) => issues.filter((i) => i.grade === g).length;
  /* 内容/数据差异不进扣分：
     设计稿与自己实现的模拟数据本来就是两套文案，「设计有这句、实现是那句」不是还原度问题。
     旧口径把这类差异按 P0 计入，会把页面对着一堆假偏差打到十几分（实测 10.6/43/9.8）。
     计分只取真实排版缺陷，内容差异单列展示。 */
  const scorable = issues.filter((i) => !i.contentDiff);
  const cS = (g) => scorable.filter((i) => i.grade === g).length;
  const deduction = cS('P0') * 8 + cS('P1') * 3 + cS('P2') * 1 + cS('P3') * 0.2;
  const total = Math.max(0, Math.round((100 - deduction) * 10) / 10);

  const catDed = (cat) => {
    const list = scorable.filter((i) => i.category === cat);
    const d = list.filter((i) => i.grade === 'P0').length * 8
      + list.filter((i) => i.grade === 'P1').length * 3
      + list.filter((i) => i.grade === 'P2').length * 1
      + list.filter((i) => i.grade === 'P3').length * 0.2;
    return Math.max(0, Math.min(100, Math.round((100 - d) * 10) / 10));
  };
  const dc = align ? (align.meta.designCount || 0) : 0;
  const completeness = dc ? Math.max(0, Math.min(100, Math.round((align.meta.matched / dc) * 1000) / 10)) : null;

  return {
    total,
    // 判定只看「真实缺陷」的 P0：内容差异不该让页面判不通过
    pass: cS('P0') === 0 && total >= 85,
    contentDiff: c('P4') && issues.filter((i) => i.contentDiff).length,
    dimensions: {
      完整度: completeness,
      一致度: catDed('box-style') != null ? Math.round((catDed('box-style') + catDed('color')) / 2 * 10) / 10 : null,
      布局度: Math.round((catDed('layout') + catDed('size-offset') + catDed('overflow') + catDed('overlap') + catDed('wrap')) / 5 * 10) / 10,
      内容度: catDed('incomplete'),
    },
  };
}

/* ---------------- HTML ---------------- */

function issueCard(it) {
  const g = it.grade;
  return '<div class="issue ' + g + '" data-grade="' + g + '" data-cat="' + it.category + '" data-bbox="' +
    (it.bbox ? [it.bbox.x, it.bbox.y, it.bbox.w, it.bbox.h].join(',') : '') + '" data-vp="' + (it.viewport || '') + '" tabindex="0">' +
    '<div class="issue-head">' +
      // 内容差异不是「未能确定还原度」，它是「确认过、且不是缺陷」—— 徽标必须区分开，
      // 否则同一张卡片在一个标题写着「不计分」的区块里顶着 P4 徽标，读的人会当它是待修项。
      '<span class="badge" style="background:' + (it.contentDiff ? '#f1f3f4' : GBG[g]) + ';color:' + (it.contentDiff ? '#5f6368' : GCOLOR[g]) +
      ';border-color:' + (it.contentDiff ? '#5f636833' : GCOLOR[g] + '33') + '">' +
      (it.contentDiff ? '内容差异 · 不计分' : g + ' · ' + GRADE[g]) + '</span>' +
      (it.contentDiff ? '' : '<span class="issue-id">' + it.id + '</span>') +
      '<span class="issue-title">' + esc(it.title) + '</span>' +
    '</div>' +
    '<div class="issue-body">' +
      '<p class="detail">' + esc(it.detail) + '</p>' +
      '<div class="kv">' +
        '<div><span>选择器</span><code>' + esc(it.selector || '—') + '</code></div>' +
        '<div><span>设计值</span><b>' + esc(it.design) + '</b></div>' +
        '<div><span>实现值</span><b class="act">' + esc(it.actual) + '</b></div>' +
        '<div><span>偏差</span><b>' + esc(it.delta) + '</b></div>' +
        (it.count > 1 && it.samples && it.samples.length
        ? '<div style="grid-column:1/-1"><span>涉及元素</span><code>' + esc(it.samples.join('　')) + '</code></div>' : '') +
      (it.viewportList && it.viewportList.length
          ? '<div><span>视口</span><b>' + it.viewportList.join(' / ') + 'px</b></div>'
          : (it.viewport ? '<div><span>视口</span><b>' + it.viewport + 'px</b></div>' : '')) +
        (it.uncertain ? '<div><span>可信度</span><b class="warn">推断值，需人工确认</b></div>' : '') +
      '</div>' +
      '<p class="fix"><span>修复建议</span>' + esc(it.suggestion) + '</p>' +
    '</div>' +
  '</div>';
}

function buildHtml(data, { capture, align, design, dir, inline = true }) {
  const s = data.stats;
  const sc = score(data.issues, align, capture, data);
  const primary = (capture.meta.primary && capture.views[capture.meta.primary]) ? capture.meta.primary : Object.keys(capture.views)[0];
  const relPath = (abs) => (abs ? path.relative(dir, abs).split(path.sep).join('/') : '');
  // 默认内嵌成 data URI（自包含单文件）；--link-images 时退回相对路径引用
  const imgSrc = (abs) => {
    if (!abs) return '';
    if (!inline) return relPath(abs);
    return embed(abs) || relPath(abs);
  };
  const vpKeys = Object.keys(capture.views);
  const orderedVps = [primary, ...vpKeys.filter((k) => k !== primary)];

  /* 结构问题 vs 内容差异，必须分栏。
     设计稿文案与实现的模拟数据本来就是两套数据，「这句换成那句」不是还原度缺陷。
     旧版把它们混在同一套类目里，会出现「折行 12 项」里 11 项其实是文案不同 —— 数字失真，
     读的人会去改本来不用改的文案。这里把 contentDiff 摘出去单独成节，且不参与计数与筛选。 */
  const structural = (data.issues || []).filter((i) => !i.contentDiff);
  const cdiff = (data.issues || []).filter((i) => i.contentDiff);
  const sSt = ORDER.reduce((o, g) => { o[g] = structural.filter((i) => i.grade === g).length; return o; }, {});
  sSt.total = structural.length;

  const nav = Object.entries(CATEGORY).map(([k, v]) => {
    const n = structural.filter((i) => i.category === k).length;
    return '<a class="nav-item" href="#cat-' + k + '">' + v + '<em>' + n + '</em></a>';
  }).join('') + (cdiff.length
    ? '<a class="nav-item" href="#cat-contentdiff" style="opacity:.85">内容差异（不计分）<em>' + cdiff.length + '</em></a>'
    : '');

  /* 每个视口各自叠框：bbox 属于哪个视口，就画到那个视口的截图上，避免跨视口坐标错位 */
  const boxesFor = (vpKey) => {
    const v = capture.views[vpKey];
    if (!v) return '';
    const imgW = v.docWidth || v.viewportWidth || v.width || 1;
    const imgH = v.docHeight || v.height || 1;
    return structural.filter((i) => i.bbox && String(i.viewport) === String(vpKey)).map((i) => {
      const b = i.bbox;
      const l = Math.max(0, Math.min(100, (b.x / imgW) * 100));
      const t = Math.max(0, Math.min(100, (b.y / imgH) * 100));
      const w = Math.max(0.3, Math.min(100 - l, (b.w / imgW) * 100));
      const h = Math.max(0.3, Math.min(100 - t, (b.h / imgH) * 100));
      return '<div class="box ' + i.grade + '" data-id="' + i.id + '" style="left:' + l.toFixed(3) + '%;top:' + t.toFixed(3) + '%;width:' + w.toFixed(3) + '%;height:' + h.toFixed(3) + '%;border-color:' + GCOLOR[i.grade] + '" title="' + esc(i.id + ' ' + i.title) + '"><span>' + i.grade + '</span></div>';
    }).join('');
  };

  /* 设计稿截图：验收报告必须能同时看到「设计」和「实现」，否则结论无从对照 */
  const designShot = design && Array.isArray(design.images) ? design.images[0] : null;
  const designBlock = (designShot && existsSync(designShot))
    ? '<div class="shots"><h2>设计稿</h2>' +
      '<div class="shotitem"><div class="shotcap">设计源：' + esc(design.kind || 'image') +
      ' · ' + esc(String(design.tier || '?')) + ' 档' + (design.estimated ? '（推断值）' : '') +
      (design.source ? ' · ' + esc(String(design.source).split('/').pop()) : '') +
      '</div><div class="shotbox"><img src="' + esc(imgSrc(designShot)) + '" alt="设计稿"></div></div>' +
      '</div>'
    : '';

  const shotBlocks = orderedVps.map((vpKey) => {
    const v = capture.views[vpKey];
    if (!v) return '';
    const shotAbs = v.full || v.shot;
    const cap = '视口 ' + esc(vpKey) + 'px' + (String(vpKey) === String(primary) ? ' · 主视口' : '');
    const inner = shotAbs
      ? '<img src="' + esc(imgSrc(shotAbs)) + '" alt="实现截图 ' + esc(vpKey) + 'px">'
      : '<div class="noimg">该视口未采集到截图</div>';
    return '<div class="shotitem"><div class="shotcap">' + cap + '</div>' +
      '<div class="shotbox">' + inner + '<div class="boxes">' + boxesFor(vpKey) + '</div></div></div>';
  }).join('');

  const sections = Object.entries(CATEGORY).map(([k, v]) => {
    const list = structural.filter((i) => i.category === k);
    let inner;
    if (!list.length) {
      inner = '<div class="empty">本项未检出问题</div>';
    } else {
      inner = ORDER.map((g) => {
        const sub = list.filter((i) => i.grade === g);
        if (!sub.length) return '';
        return '<div class="grade-group" data-grade="' + g + '">' +
          '<h3><span class="dot" style="background:' + GCOLOR[g] + '"></span>' + g + ' · ' + GRADE[g] +
          '<em>' + sub.length + ' 项</em></h3>' +
          sub.map((i) => issueCard(i)).join('') +
          '</div>';
      }).join('');
    }
    const st = ORDER.reduce((o, g) => { o[g] = list.filter((i) => i.grade === g).length; return o; }, {});
    return '<section class="cat" id="cat-' + k + '">' +
      '<h2>' + v + '<span class="cat-count">' + list.length + ' 项</span></h2>' +
      '<div class="cat-chips">' + ORDER.filter((g) => st[g]).map((g) =>
        '<span class="chip" style="background:' + GBG[g] + ';color:' + GCOLOR[g] + '">' + GRADE[g] + ' ' + st[g] + '</span>').join('') + '</div>' +
      inner + '</section>';
  }).join('') + (cdiff.length
    /* 内容差异单独成节、且不计分：设计稿用一套模拟数据、实现用另一套，文案长短不一属正常。
       只列出来供核对「是不是有意为之」，绝不参与还原分与通过判定。 */
    ? '<section class="cat" id="cat-contentdiff">' +
      '<h2>内容差异（不计分）<span class="cat-count">' + cdiff.length + ' 项</span></h2>' +
      '<div class="notice">' +
      '<b>这一类不是还原度缺陷。</b>设计稿与实现各自使用<b>不同的模拟数据</b>，文案长短、有无本就会不同 —— ' +
      '因此它们<b>不计入综合还原分，也不参与「通过 / 不通过」判定</b>（旧口径把它们按 P0 计入，会凭空打出十几分）。' +
      '这里只逐条列出，供你核对<b>是不是有意为之</b>；确认内容应当一致时，再按设计补文案即可。' +
      '</div>' +
      cdiff.map((i) => issueCard(i)).join('') +
      '</section>'
    : '');

  const dims = Object.entries(sc.dimensions).filter(([, v]) => v != null)
    .map(([k, v]) => '<div class="dim"><div class="dim-head"><span>' + k + '</span><b>' + v + '</b></div>' +
      '<div class="bar"><i style="width:' + v + '%;background:' + (v >= 85 ? '#137333' : v >= 70 ? '#e37400' : '#c5221f') + '"></i></div></div>').join('');

  /* 实现侧是截图（无 DOM）→ 图像层对照：设计图 / 实现截图 / 差异图 三图 + 差异区域表 */
  const px = data.pixel && !data.pixel.skipped ? data.pixel : null;
  const implKind = capture.meta.kind || 'dom';
  const implShotAbs = (capture.views[primary] || {}).full || (capture.views[primary] || {}).shot;
  const regionHint = (r) => {
    const pct = Math.round(r.density * 100);
    if (r.density >= 0.6) return '该区域 ' + pct + '% 像素不一致，基本是整块不同：元素缺失 / 位置大幅偏移 / 配色不同';
    if (r.density >= 0.4) return '该区域 ' + pct + '% 像素不一致，差异集中：核对尺寸、间距、圆角与颜色';
    return '该区域 ' + pct + '% 像素不一致，差异较小：多为颜色深浅或细节偏差';
  };
  const pixelBlock = px
    ? '<div class="shots" id="pixelblock"><h2>' +
      (px.implHasDom ? '图像层对照（设计图 ↔ 实现截图 · 设计源无结构化图层）' : '图像层对照（设计图 ↔ 实现截图）') + '</h2>' +
      '<div class="pixkw">图像一致度 <b>' + (px.matchRatio * 100).toFixed(2) + '%</b>' +
      ' · 差异像素 <b>' + px.mismatch + '</b> / ' + px.total +
      ' · 差异区域 <b>' + (px.regions || []).length + '</b> 处' +
      ' · 判定容差 ' + px.tolerance + '（单像素通道差，超过即计为差异）</div>' +
      '<div class="pix3">' +
      (designShot && existsSync(designShot)
        ? '<div class="shotitem"><div class="shotcap">设计图 ' + esc(px.designSize || '') + '</div>' +
          '<div class="shotbox"><img src="' + esc(imgSrc(designShot)) + '" alt="设计图"></div></div>' : '') +
      '<div class="shotitem"><div class="shotcap">实现截图 ' + esc(px.implSize || '') +
      (px.rescaled ? '（已缩放对齐到 ' + esc(px.rescaled.to) + '）' : '') + '</div>' +
      '<div class="shotbox"><img src="' + esc(imgSrc(implShotAbs)) + '" alt="实现截图"></div></div>' +
      '<div class="shotitem"><div class="shotcap">差异图（红 = 不一致）</div>' +
      '<div class="shotbox"><img src="' + esc(imgSrc(px.diffShot)) + '" alt="差异图"></div></div>' +
      '</div>' +
      (px.aspectWarn ? '<div class="notice warn">' + esc(px.aspectWarn) + '</div>' : '') +
      (px.note ? '<div class="notice warn">' + esc(px.note) + '</div>' : '') +
      (px.implHasDom
        ? '<div class="notice warn">本页<b>设计源是图片</b>（B 档，没有结构化图层）：元素级「设计值」不可得，' +
          '得分与判定按 <b>图像一致度</b>。实现侧有 DOM，因此下方另有<b>单侧结构问题</b>（带选择器，可直接改）—— 两套清单都要修。' +
          '要合成元素级清单，请把<b>设计源</b>换成 HTML 原型 / Figma / MasterGo DSL 后重跑。</div>'
        : '') +
      ((px.regions || []).length
        ? '<table class="ptable"><colgroup><col style="width:7%"><col style="width:27%"><col style="width:13%"><col style="width:12%"><col style="width:9%"><col style="width:32%"></colgroup>' +
          '<thead><tr><th class="num">#</th><th>位置（左上角 · 尺寸）</th><th class="num">局部差异率</th>' +
          '<th class="num">差异像素</th><th class="c">等级</th><th>说明与核查方向</th></tr></thead><tbody>' +
          px.regions.map((r, i) => '<tr><td class="num">' + (i + 1) + '</td>' +
            '<td><code>x' + r.x + ' y' + r.y + ' · ' + r.w + '×' + r.h + '</code></td>' +
            '<td class="num">' + Math.round(r.density * 100) + '%</td>' +
            '<td class="num">' + r.px + '</td>' +
            '<td class="c"><span class="pill" style="background:' + GBG[r.grade] + ';color:' + GCOLOR[r.grade] + '">' + r.grade + '</span></td>' +
            '<td>' + esc(regionHint(r)) + '</td></tr>').join('') +
          '</tbody></table>'
        : '<div class="notice ok">✓ 未检出成片的图像层差异（差异像素零散，多为抗锯齿与字体渲染差异）。</div>') +
      '<div class="legend" style="font-size:12px"><span>' + esc(px.note || '') + '</span></div></div>'
    : '';

  const implNotice = implKind === 'image'
    ? '<div class="notice warn"><b>实现侧输入是截图（没有 DOM），本次只能做图像层对照。</b>' +
      '元素级结论（具体元素的尺寸 / 圆角 / 内边距 / 字号 / 错位像素值）<b>无法给出</b>，' +
      '下面的八类元素级检测本次<b>不适用</b>。要拿到元素级结论，请改传实现页的 <b>URL</b> 或 <b>HTML 原型</b>。</div>'
    : '';

  return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">' +
'<meta name="viewport" content="width=device-width,initial-scale=1">' +
'<title>UI 验收报告 · ' + esc(capture.meta.target) + '</title>' +
'<style>' +
'*{box-sizing:border-box}' +
'body{margin:0;background:#f6f7f9;color:#1f2328;font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}' +
'.wrap{max-width:1160px;margin:0 auto;padding:28px 20px 80px}' +
'header{background:#fff;border:1px solid #e3e6ea;border-radius:14px;padding:26px 28px;margin-bottom:18px}' +
'h1{margin:0 0 6px;font-size:21px;font-weight:600;letter-spacing:.3px}' +
'.meta{color:#5f6368;font-size:13px}' +
'.meta code{background:#f1f3f4;padding:2px 7px;border-radius:5px;font-size:12px;color:#1f2328}' +
'.score-row{display:flex;gap:26px;align-items:center;margin-top:20px;flex-wrap:wrap}' +
'.score{width:118px;height:118px;border-radius:50%;display:flex;flex-direction:column;align-items:center;justify-content:center;border:6px solid ' + (sc.pass ? '#137333' : '#c5221f') + ';flex:none}' +
'.score b{font-size:30px;line-height:1;font-weight:600}' +
'.score span{font-size:11px;color:#5f6368;margin-top:4px}' +
'.verdict{padding:6px 16px;border-radius:20px;font-size:13px;font-weight:500;display:inline-block}' +
'.verdict.pass{background:#e6f4ea;color:#137333}' +
'.verdict.fail{background:#fce8e6;color:#c5221f}' +
'.dims{flex:1;min-width:280px;display:grid;grid-template-columns:repeat(2,1fr);gap:10px 24px}' +
'.dim-head{display:flex;justify-content:space-between;font-size:12px;color:#5f6368;margin-bottom:4px}' +
'.dim-head b{color:#1f2328;font-size:13px}' +
'.bar{height:5px;background:#eceff2;border-radius:3px;overflow:hidden}' +
'.bar i{display:block;height:100%;border-radius:3px}' +
'.tier{margin-top:14px;font-size:12px;color:#5f6368;border-top:1px dashed #e3e6ea;padding-top:12px}' +
'nav{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:18px}' +
'.nav-item{background:#fff;border:1px solid #e3e6ea;border-radius:9px;padding:8px 13px;font-size:13px;color:#1f2328;text-decoration:none;display:flex;gap:7px;align-items:center}' +
'.nav-item em{font-style:normal;background:#f1f3f4;color:#5f6368;border-radius:10px;padding:1px 7px;font-size:11px}' +
'.nav-item:hover{border-color:#1a73e8;color:#1a73e8}' +
'.toolbar{background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:12px 16px;margin-bottom:18px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}' +
'.toolbar .lbl{font-size:12px;color:#5f6368;margin-right:4px}' +
'.fbtn{border:1px solid #dadce0;background:#fff;border-radius:16px;padding:4px 13px;font-size:12px;cursor:pointer;color:#3c4043}' +
'.fbtn.on{background:#1f2328;color:#fff;border-color:#1f2328}' +
'.shots{background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:16px;margin-bottom:18px}' +
'.shots h2{font-size:15px;margin:0 0 12px;font-weight:600}' +
'.shotbox{position:relative;display:inline-block;max-width:100%;border:1px solid #eceff2;border-radius:8px;overflow:hidden;background:#fafbfc}' +
'.shotbox img{display:block;max-width:100%;width:100%;height:auto}' +
'.shotitem{margin-bottom:16px}' +
'.shotcap{font-size:12px;color:#5f6368;margin:0 0 6px}' +
'.boxes{position:absolute;inset:0}' +
'.noimg{color:#80868b;font-size:13px;padding:28px;text-align:center}' +
'.box{position:absolute;border:2px solid;pointer-events:auto;cursor:pointer;box-sizing:border-box}' +
'.box span{position:absolute;top:-9px;left:-1px;font-size:9px;line-height:1;padding:1px 3px;color:#fff;border-radius:2px}' +
'.box.P0 span{background:#c5221f}.box.P1 span{background:#e37400}.box.P2 span{background:#1967d2}.box.P3 span{background:#5f6368}.box.P4 span{background:#8430ce}' +
'.box{opacity:.75}.box:hover,.box.hi{opacity:1;box-shadow:0 0 0 2px rgba(26,115,232,.35)}' +
'.legend{display:flex;gap:14px;flex-wrap:wrap;margin-top:12px;font-size:12px;color:#5f6368}' +
'.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}' +
'section.cat{background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:20px 22px;margin-bottom:16px}' +
'section.cat h2{font-size:16px;margin:0 0 10px;font-weight:600;display:flex;align-items:center;gap:10px}' +
'.cat-count{font-size:12px;font-weight:400;color:#5f6368;background:#f1f3f4;border-radius:10px;padding:2px 9px}' +
'.cat-chips{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:14px}' +
'.chip{font-size:11px;padding:2px 9px;border-radius:10px}' +
'.grade-group{margin:14px 0 0}' +
'.grade-group h3{font-size:13px;font-weight:600;margin:0 0 8px;display:flex;align-items:center;gap:7px;color:#3c4043}' +
'.grade-group h3 em{font-style:normal;font-weight:400;color:#80868b;font-size:12px}' +
'.dot{width:8px;height:8px;border-radius:50%;display:inline-block}' +
'.issue{border:1px solid #eceff2;border-left:3px solid ' + '#dadce0' + ';border-radius:8px;padding:11px 14px;margin-bottom:8px;background:#fcfcfd;outline:none}' +
'.issue:focus,.issue.hi{border-color:#1a73e8;background:#f8fbff}' +
'.issue-head{display:flex;gap:9px;align-items:center;flex-wrap:wrap}' +
'.badge{font-size:11px;padding:2px 9px;border-radius:10px;border:1px solid;font-weight:500}' +
'.issue-id{font-size:11px;color:#80868b;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}' +
'.issue-title{font-size:13.5px;font-weight:500;color:#1f2328}' +
'.detail{margin:7px 0 9px;font-size:12.5px;color:#5f6368}' +
'.kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:6px 16px;font-size:12px}' +
'.kv div{display:flex;gap:7px;align-items:baseline;min-width:0}' +
'.kv span{color:#80868b;flex:none}' +
'.kv b{font-weight:500;color:#1f2328;word-break:break-all}' +
'.kv b.act{color:#c5221f}' +
'.kv b.warn{color:#8430ce}' +
'.kv code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;background:#f1f3f4;padding:1px 5px;border-radius:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}' +
'.fix{margin:9px 0 0;font-size:12.5px;color:#3c4043;background:#f8f9fa;border-radius:6px;padding:7px 10px}' +
'.fix span{color:#80868b;margin-right:7px}' +
'.empty{color:#80868b;font-size:13px;padding:14px;background:#f8f9fa;border-radius:8px}' +
'hide{display:none}' +
'@media(max-width:720px){.dims{grid-template-columns:1fr}}' +
'</style></head><body><div class="wrap">' +
'<header><h1>UI 验收报告</h1>' +
'<div class="meta">目标：<code>' + esc(capture.meta.target) + '</code>' +
(design && design.source ? ' · 设计源：<code>' + esc(design.source) + '</code>' : '') +
' · 生成时间：' + esc(new Date(data.meta.generatedAt).toLocaleString('zh-CN')) +
' · 视口：' + esc((capture.meta.viewports || []).join(' / ')) + 'px</div>' +
'<div class="score-row">' +
((!design && !px)
  // 没有设计稿：这个「100 分」是没比对过的 100 分，必须换成「未比对」，否则与上方橙色告警自相矛盾
  ? '<div class="score no"><b>—</b><span>未做还原度比对</span></div>' +
    '<div><div class="verdict fail">仅单侧结构检查 · 无设计稿无法判定还原度</div>' +
    '<div class="tier">设计源类型：<b>无</b> · 共检出 <b>' + sSt.total + '</b> 项：' + ORDER.map((g) => GRADE[g] + ' ' + sSt[g]).join(' / ') +
    (cdiff.length ? '；另有<b>内容差异 ' + cdiff.length + '</b> 项（两套模拟数据不同，不计分）' : '') + '</div></div>'
  : '<div class="score"><b>' + sc.total + '</b><span>' + (sc.pixelOnly ? '图像一致度' : '综合还原分') + '</span></div>' +
    '<div><div class="verdict ' + (sc.pass ? 'pass' : 'fail') + '">' +
    (sc.pixelOnly ? (sc.pass ? '图像层通过' : '不通过 · 存在成片差异区域') : (sc.pass ? '通过验收' : (s.P0 ? '不通过 · 存在必须整改项' : '不通过 · 分数不足'))) + '</div>' +
    '<div class="tier">检测档位：<b>' + (data.meta.designTier || '—') + '</b> · 设计源类型：<b>' + (data.meta.designKind || '无') + '</b>' +
    (align && align.meta.warning ? '<br><span style="color:#e37400">' + esc(align.meta.warning) + '</span>' : '') +
    '<br>共检出 <b>' + sSt.total + '</b> 项：' + ORDER.map((g) => GRADE[g] + ' ' + sSt[g]).join(' / ') +
    (cdiff.length ? '；另有<b>内容差异 ' + cdiff.length + '</b> 项（两套模拟数据不同，不计分）' : '') + '</div></div>') +
'<div class="dims">' + dims + '</div></div></header>' +
implNotice +
(px ? '' : ('<nav>' + nav + '</nav>')) +
'<div class="toolbar"><span class="lbl">按等级筛选</span>' +
'<button class="fbtn on" data-g="all">全部</button>' +
ORDER.map((g) => '<button class="fbtn" data-g="' + g + '">' + g + ' ' + GRADE[g] + '（' + sSt[g] + '）</button>').join('') +
'</div>' +
designBlock +
pixelBlock +
(implKind === 'image'
  ? '<div class="shots"><h2>八类元素级问题</h2><div class="notice warn">实现侧是截图、没有 DOM，八类<b>元素级</b>检测' +
    '（乱版 / 错位 / 圆角边距 / 溢出 / 叠加 / 未展示完全 / 颜色）本次<b>不适用</b> —— ' +
    '这不等于「没有问题」，而是「无法从截图判定」。请只依据上面的<b>图像层对照</b>结论。</div></div>'
  : ('<div class="shots"><h2>实现侧截图与问题定位</h2>' + shotBlocks +
    '<div class="legend">' + ORDER.map((g) => '<span><i style="background:' + GCOLOR[g] + '"></i>' + g + ' ' + GRADE[g] + '</span>').join('') + '<span style="color:#80868b">点击色块或问题卡片可互相定位</span></div>' +
    '</div>' + sections)) +
'<div class="shots"><h2>同目录产物</h2><div class="legend" style="font-size:13px">' +
'<span><code>report.md</code> 验收报告 Markdown 留档</span>' +
'<span><code>fix-task.md</code> 供 AI 执行的整改任务书（含选择器 / CSS 属性 / 应改值 / 复验命令）</span>' +
'<span><code>issues.json</code> 结构化问题数据</span></div></div>' +
'</div>' +
'<script>' +
'var fbtns=document.querySelectorAll(".fbtn");' +
'fbtns.forEach(function(b){b.addEventListener("click",function(){' +
'fbtns.forEach(function(x){x.classList.remove("on")});b.classList.add("on");' +
'var g=b.getAttribute("data-g");' +
'document.querySelectorAll(".grade-group").forEach(function(el){el.style.display=(g==="all"||el.getAttribute("data-grade")===g)?"":"none"});' +
'document.querySelectorAll(".box").forEach(function(el){el.style.display=(g==="all"||el.className.indexOf(g)>-1)?"":"none"});' +
'})});' +
'function hi(id){' +
'document.querySelectorAll(".box").forEach(function(b){b.classList.toggle("hi",b.getAttribute("data-id")===id)});' +
'document.querySelectorAll(".issue").forEach(function(c){c.classList.toggle("hi",c.querySelector(".issue-id").textContent===id)});' +
'}' +
'document.querySelectorAll(".box").forEach(function(b){b.addEventListener("click",function(){' +
'var id=b.getAttribute("data-id");hi(id);' +
'var card=Array.prototype.find.call(document.querySelectorAll(".issue"),function(c){return c.querySelector(".issue-id").textContent===id});' +
'if(card){card.scrollIntoView({behavior:"smooth",block:"center"});}' +
'})});' +
'document.querySelectorAll(".issue").forEach(function(c){c.addEventListener("click",function(){' +
'hi(c.querySelector(".issue-id").textContent);' +
'document.querySelector(".shots").scrollIntoView({behavior:"smooth",block:"start"});' +
'})});' +
'</script></body></html>';
}

/* ---------------- Markdown ---------------- */

function buildMd(data, { capture, align }) {
  const s = data.stats;
  const sc = score(data.issues, align, capture, data);
  const L = [];
  L.push('# UI 验收报告');
  L.push('');
  L.push('- 目标：`' + capture.meta.target + '`');
  L.push('- 生成时间：' + new Date(data.meta.generatedAt).toLocaleString('zh-CN'));
  L.push('- 检测档位：**' + (data.meta.designTier || '—') + '** · 设计源：' + (data.meta.designKind || '无'));
  L.push('- ' + (sc.pixelOnly ? '图像一致度' : '综合还原分') + '：**' + sc.total + '** · 结论：**' +
    (sc.pass ? (sc.pixelOnly ? '图像层通过' : '通过验收') : '不通过') + '**');
  L.push('');
  L.push(...pixelLines(data));
  L.push('## 问题总览');
  L.push('');
  // 与 report.html / fix-task.md 同口径：只统计结构问题，内容差异单列
  const structM = (data.issues || []).filter((i) => !i.contentDiff);
  const cdiffM = (data.issues || []).filter((i) => i.contentDiff);
  L.push('| 等级 | 含义 | 数量 |');
  L.push('|---|---|---|');
  for (const g of ORDER) L.push('| ' + g + ' | ' + GRADE[g] + ' | ' + structM.filter((i) => i.grade === g).length + ' |');
  L.push('');
  for (const [k, v] of Object.entries(CATEGORY)) {
    const list = structM.filter((i) => i.category === k);
    L.push('## ' + v + '（' + list.length + '）');
    L.push('');
    if (!list.length) { L.push('未检出问题。'); L.push(''); continue; }
    L.push('| # | 等级 | 问题 | 选择器 | 设计值 | 实现值 | 偏差 | 修复建议 |');
    L.push('|---|---|---|---|---|---|---|---|');
    for (const i of list) {
      L.push('| ' + i.id + ' | ' + GRADE[i.grade] + ' | ' + String(i.title).replace(/\|/g, '\\|') +
        ' | `' + String(i.selector || '—').replace(/\|/g, '\\|') + '` | ' + String(i.design).replace(/\|/g, '\\|') +
        ' | ' + String(i.actual).replace(/\|/g, '\\|') + ' | ' + String(i.delta).replace(/\|/g, '\\|') +
        ' | ' + String(i.suggestion).replace(/\|/g, '\\|') + ' |');
    }
    L.push('');
  }
  if (cdiffM.length) {
    L.push('## 内容差异（' + cdiffM.length + ' 项 · 不计分、不进整改清单）');
    L.push('');
    L.push('设计稿与实现各自使用**不同的模拟数据**，文案长短 / 有无本就不同 —— 不是还原度缺陷，**不要改**。');
    L.push('');
    L.push('| # | 问题 | 选择器 | 设计值 | 实现值 |');
    L.push('|---|---|---|---|---|');
    for (const i of cdiffM) {
      L.push('| ' + i.id + ' | ' + String(i.title).replace(/\|/g, '\\|') +
        ' | `' + String(i.selector || '—').replace(/\|/g, '\\|') + '` | ' + String(i.design).replace(/\|/g, '\\|') +
        ' | ' + String(i.actual).replace(/\|/g, '\\|') + ' |');
    }
    L.push('');
  }
  return L.join('\n');
}

const shortSel = (s) => {
  if (!s) return '—';
  const parts = String(s).split(' > ').map((x) => x.replace(/:nth-of-type\(\d+\)/g, '').replace(/:nth-child\(\d+\)/g, ''));
  return parts.slice(-2).join(' > ');
};

/**
 * 图像层对照结论文本。
 * 两种来源要分开措辞，因为**补救办法完全不同**：
 *   · 实现侧是截图（无 DOM）→ 缺的是实现侧的 DOM，补 URL / HTML 原型
 *   · 设计源是图片（B 档，无结构化图层）→ 缺的是设计侧的图层，补 HTML 原型 / Figma / DSL
 * 混成一句话会让用户照着错的建议去补，白跑一轮。
 */
function pixelLines(data) {
  const px = data.pixel && !data.pixel.skipped ? data.pixel : null;
  if (!px) return [];
  const implHasDom = !!px.implHasDom;
  const L = [];
  L.push(implHasDom
    ? '## 图像层对照（设计源为图片，无结构化图层 → 只能做像素级比对）'
    : '## 图像层对照（实现侧为截图，无 DOM）');
  L.push('');
  L.push('- 图像一致度：**' + (px.matchRatio * 100).toFixed(2) + '%**（差异像素 ' + px.mismatch + ' / ' + px.total + '）');
  L.push('- 差异区域：**' + (px.regions || []).length + '** 处 · 判定容差：' + px.tolerance + '（单像素通道差，超过即计为差异）');
  if (px.rescaled) L.push('- 实现截图 `' + px.rescaled.from + '` 已缩放对齐到设计图 `' + px.rescaled.to + '`');
  if (px.aspectWarn) L.push('- ⚠ ' + px.aspectWarn);
  if (px.note) L.push('- ⚠ ' + px.note);
  L.push('');
  const reg = px.regions || [];
  if (!reg.length) {
    L.push('未检出成片的图像层差异（差异像素零散，多为抗锯齿与字体渲染差异）。');
    L.push('');
    return L;
  }
  L.push('> 区域按 16px 网格聚类，坐标为**设计图坐标系**（左上角为原点）。' +
    (implHasDom
      ? '本次实现侧有 DOM，但设计源没有结构化图层，两侧对不齐元素，因此只给「哪一块不一致」，不给具体 CSS 值。'
      : '实现侧无 DOM，因此只给「哪一块不一致」，不给具体 CSS 值。'));
  L.push('');
  L.push('| # | 等级 | 位置（左上角） | 尺寸 | 局部差异率 | 差异像素 | 核查方向 |');
  L.push('|---|---|---|---|---|---|---|');
  reg.forEach((r, i) => {
    const hint = r.density >= 0.6
      ? '整块不一致：核对该区域元素是否缺失 / 位置大幅偏移 / 配色不同'
      : r.density >= 0.4
        ? '差异集中：逐项核对尺寸、间距、圆角、颜色'
        : '差异较小：核对颜色深浅与细节样式';
    L.push('| ' + (i + 1) + ' | ' + r.grade + ' | x' + r.x + ', y' + r.y + ' | ' + r.w + '×' + r.h +
      ' | ' + Math.round(r.density * 100) + '% | ' + r.px + ' | ' + hint + ' |');
  });
  L.push('');
  L.push('> 要拿到**元素级**应改值（选择器 / CSS 属性 / 具体像素），' +
    (implHasDom
      ? '请把**设计源**换成 HTML 原型 / Figma（--token）/ MasterGo DSL 后重跑 —— 实现侧已经是网页，缺的是设计侧的结构化图层。'
      : '请把实现侧换成页面 **URL 或 HTML 原型**后重跑。'));
  L.push('');
  return L;
}

/**
 * 图像层对照的「任务视角」计数。
 * 实现侧是截图时没有元素级 issue，任务清单只能来自差异区域 ——
 * 这里把区域按等级聚合，供任务书的 frontmatter / 任务总览 / 完成标准统一取数，
 * 避免出现「区域表有 9 行、任务总览却写 0 项」这种自相矛盾。
 */
function pixelGrades(data) {
  const px = data && data.pixel && !data.pixel.skipped ? data.pixel : null;
  if (!px) return null;
  const grades = { P0: 0, P1: 0, P2: 0, P3: 0, P4: 0 };
  for (const r of (px.regions || [])) grades[r.grade] = (grades[r.grade] || 0) + 1;
  return {
    px,
    grades,
    regions: (px.regions || []).length,
    match: Math.round(px.matchRatio * 1000) / 10,
  };
}

/* 供 AI 读取执行的整改任务书 */
function buildFixTask(data, { capture, align }) {
  const s = data.stats;
  /* 整改清单只装「结构问题」。内容差异（设计稿与实现各自用不同模拟数据）不是要修的活 ——
     把它们排进任务清单，AI 会一本正经地去改本来正确的文案，越改越偏。
     因此这里从分母里摘出去，改到文末的「内容差异」节，并注明**不要改**。 */
  const structIssues = (data.issues || []).filter((i) => !i.contentDiff);
  const cdiffIssues = (data.issues || []).filter((i) => i.contentDiff);
  const sS = { total: structIssues.length };
  for (const g of ORDER) sS[g] = structIssues.filter((i) => i.grade === g).length;
  const sc = score(data.issues, align, capture, data);
  const pg = pixelGrades(data);
  // 图像层对照 + 实现侧有 DOM（设计源是图片）→ 两套待办都要列：
  // 差异区域（设计坐标）与元素级结构问题（选择器）。只列一套会漏活。
  const domToo = !!(pg && pg.px.implHasDom);
  const totalTasks = pg ? pg.regions + (domToo ? sS.total : 0) : sS.total;
  const totalP0 = pg ? pg.grades.P0 + (domToo ? sS.P0 : 0) : sS.P0;
  // 没有设计稿 → 不存在「还原分」这个量，frontmatter 不能写 score/verdict: pass
  const nocmp = !pg && !data.meta.hasDesign;
  const L = [];
  L.push('---');
  L.push('title: UI 整改任务书');
  L.push('target: ' + capture.meta.target);
  L.push('design_source: ' + (data.meta.designKind || '无'));
  L.push('design_tier: ' + (data.meta.designTier || '—'));
  L.push('generated_at: ' + data.meta.generatedAt);
  if (nocmp) {
    L.push('verdict: undetermined');
    L.push('basis: single-side-structural');
    L.push('note: 本页无设计稿，只做了单侧结构检查，未做设计↔实现比对，因此没有还原分');
    L.push('blocking_p0: ' + sS.P0);
    L.push('total_tasks: ' + sS.total);
  } else {
    L.push('score: ' + sc.total);
    L.push('verdict: ' + (sc.pass ? 'pass' : 'fail'));
    if (pg) {
      // 图像层模式：得分口径是「图像一致度」，任务来自差异区域（不是元素级 issue）
      L.push('basis: ' + (domToo ? 'image-layer+dom-structural' : 'image-layer'));
      L.push('image_match: ' + pg.match);
      L.push('diff_regions: ' + pg.regions);
      if (domToo) {
        L.push('structural_tasks: ' + sS.total + '  # 实现侧有 DOM，另附单侧结构问题（含选择器）');
        L.push('note: 设计源是图片、无结构化图层 → 元素级「设计值」不可得；'
          + '得分与判定按图像一致度，结构问题按单侧检查另行列出');
      }
      L.push('blocking_p0: ' + totalP0);
      L.push('total_tasks: ' + totalTasks);
    } else {
      L.push('basis: dom-element');
      L.push('blocking_p0: ' + sS.P0);
      L.push('total_tasks: ' + sS.total);
    }
  }
  L.push('---');
  L.push('');
  L.push('# UI 整改任务书（供 AI 执行）');
  L.push('');
  L.push('## 任务目标');
  L.push('');
  if (nocmp) {
    L.push('本页**没有设计稿**，未做「设计 ↔ 实现」比对，因此**没有还原分、也无法判定还原度是否合格**。');
    L.push('下面列出的 ' + sS.total + ' 项全部来自实现侧单侧结构检查（溢出 / 叠加 / 裁切 / 横向滚动 / 乱版），' +
      '属于「页面自身就不对」的问题，与设计稿无关，仍应修掉。');
    L.push('');
    L.push('> 要拿到还原度结论（设计值 vs 实现值），请补上设计稿：**HTML 原型 / Figma（--token）/ MasterGo DSL / 设计图**，然后重跑。');
  } else if (pg) {
    L.push('消除全部 **P0 差异区域**，并使**图像一致度**达到 **85% 及以上**（当前 ' + pg.match + '%，判定：' + (sc.pass ? '通过' : '不通过') + '）。');
    L.push('');
    if (domToo) {
      L.push('> 本页**设计源是图片**（B 档，没有结构化图层），因此元素级「设计值」不可得，得分与判定按**图像一致度**。');
      L.push('> 差异区域用「设计图坐标 + 区域尺寸」表述（换算到实现页面的实际位置后再定位）。');
      L.push('> 实现侧有 DOM，另附 **' + sS.total + ' 项**单侧结构问题（含 P0 ' + sS.P0 +
        '）—— 这些与设计稿无关，是页面自身就不对的问题，也要一并修掉；它们**带选择器**。');
      L.push('> 要拿到元素级「设计值 ↔ 实现值」，请把**设计源**换成 HTML 原型 / Figma（--token）/ MasterGo DSL 后重跑。');
    } else {
      L.push('> 本次实现侧输入是**截图**，没有 DOM。因此只能做图像层像素对照：');
      L.push('> 任务位置用「设计图坐标 + 区域尺寸」表述，**给不出选择器与具体 CSS 值**。');
      L.push('> 若需要元素级应改值，请把实现侧换成页面 URL / HTML 原型后重跑。');
    }
  } else {
    L.push('消除全部 **P0 必须整改** 项，并使综合还原分达到 **85 分及以上**（当前 ' + sc.total + ' 分，判定：' + (sc.pass ? '通过' : '不通过') + '）。');
  }
  L.push('');
  L.push('## 执行规则');
  L.push('');
  if (pg && !domToo) {
    L.push('1. **逐区域核对**：按差异区域清单，对照设计图与该区域的实际渲染逐块比对。');
    L.push('2. 先处理 P0 整块不一致（多为元素缺失 / 大幅偏移 / 配色不同），再处理 P1 局部差异。');
    L.push('3. 区域坐标是**设计图坐标系**，需换算到实现页面的实际位置后再定位元素。');
    L.push('4. 修完重新截图，与设计图做像素对照，确认该区域差异消失。');
    L.push('5. 无法仅凭图像判断的区域（如动态内容、字体渲染差异）先记录，不要盲改。');
  } else if (pg && domToo) {
    L.push('1. **两套清单都要做**：① 图像层差异区域（按设计图坐标定位）；② 单侧结构问题（按选择器定位）。');
    L.push('2. 先处理 P0：差异区域里的整块不一致 + 结构问题里的溢出 / 叠加 / 裁切。');
    L.push('3. 区域坐标是**设计图坐标系**，需换算到实现页面的实际位置后再定位元素。');
    L.push('4. 结构问题给的「设计值」是从实现侧推断的**期望值**（本页无设计图层），标为「需人工确认」的不要盲改。');
    L.push('5. 颜色 / 间距 / 圆角 / 字号优先抽成 token 变量，禁止硬编码字面量。');
    L.push('6. 改完重新截图，与设计图做像素对照，确认一致度上升且 P0 归零。');
  } else {
    L.push('1. **逐条执行**，严格按清单修改；不要顺手重构清单外的样式。');
    L.push('2. 颜色 / 间距 / 圆角 / 字号优先使用设计 token 变量，禁止硬编码字面量。');
    L.push('3. 每条任务都给出了选择器与「期望值」，修改后必须仍能满足页面功能。');
    L.push('4. 标为「需人工确认」的任务不要猜测修改，跳过并在回复中列出。');
    L.push('5. 改完后执行文末《复验命令》，确认 P0 归零。');
  }
  L.push('');
  L.push('## 任务总览');
  L.push('');
  if (pg) {
    L.push('| 等级 | 含义 | 差异区域数 |');
    L.push('|---|---|---|');
    for (const g of ORDER) L.push('| ' + g + ' | ' + GRADE[g] + ' | ' + pg.grades[g] + ' |');
    L.push('| — | **区域合计** | **' + pg.regions + '** |');
    if (domToo) {
      L.push('');
      L.push('外加实现侧单侧结构问题（与设计稿无关，仍需修）：');
      L.push('');
      L.push('| 等级 | 含义 | 结构任务数 |');
      L.push('|---|---|---|');
      for (const g of ORDER) L.push('| ' + g + ' | ' + GRADE[g] + ' | ' + sS[g] + ' |');
      L.push('| — | **合计** | **' + sS.total + '** |');
    }
  } else {
    L.push('| 等级 | 含义 | 任务数 |');
    L.push('|---|---|---|');
    for (const g of ORDER) L.push('| ' + g + ' | ' + GRADE[g] + ' | ' + sS[g] + ' |');
  }
  L.push('');
  for (const g of ORDER) {
    const list = structIssues.filter((i) => i.grade === g);
    if (!list.length) continue;
    L.push('## ' + g + ' · ' + GRADE[g] + '（' + list.length + ' 项）');
    L.push('');
    for (const i of list) {
      L.push('### ' + i.id + ' · ' + i.title);
      L.push('');
      L.push('- **分类**：' + i.categoryName);
      L.push('- **定位**：`' + shortSel(i.selector) + '`' + (i.viewportList && i.viewportList.length ? '（视口 ' + i.viewportList.join(' / ') + 'px）' : ''));
      if (i.prop) L.push('- **CSS 属性**：`' + i.prop + '`');
      if (i.fixValue) L.push('- **应改为**：`' + i.fixValue + '`');
      L.push('- **设计值**：' + i.design);
      L.push('- **当前值**：' + i.actual);
      if (i.delta && i.delta !== '—') L.push('- **偏差**：' + i.delta);
      if (i.count > 1 && i.samples && i.samples.length) {
        const uniq = [...new Set(i.samples.map(shortSel))];
        L.push('- **涉及元素**（共 ' + i.count + ' 个）：' + uniq.map((x) => '`' + x + '`').join('、'));
      }
      if (i.uncertain) L.push('- **可信度**：推断值，需人工确认');
      L.push('- **修复动作**：' + i.suggestion);
      L.push('');
    }
  }

  /* 内容差异：单独一节，明确「不要改」。
     设计要求就允许「真实数据不同导致内容长短不一致」，因此这些不是缺陷 ——
     混在 P4 任务里会让执行者去删字 / 改文案，把对的改错。 */
  if (cdiffIssues.length) {
    L.push('## 内容差异（' + cdiffIssues.length + ' 项 · **不计分、不要改**）');
    L.push('');
    L.push('以下差异来自**设计稿与实现各自使用不同的模拟数据**（文案长短 / 有无不同），');
    L.push('**不是还原度缺陷**，也不影响上面的分数与判定。**不要为了对齐设计稿去改这些文案** ——');
    L.push('逐条列出只为让你确认「是不是有意为之」；只有当某条确实应当展示与设计完全相同的内容时，才按设计补文案。');
    L.push('');
    for (const i of cdiffIssues) {
      L.push('- **' + i.id + '** ' + i.title +
        (i.selector ? ' ｜ `' + shortSel(i.selector) + '`' : '') +
        (i.design && i.actual ? ' ｜ 设计：' + i.design + ' → 实现：' + i.actual : ''));
    }
    L.push('');
  }
  L.push('## 复验命令');
  L.push('');
  L.push('```bash');
  L.push('node <ui-review>/scripts/review.mjs \\');
  L.push('  --target ' + capture.meta.target + ' \\');
  L.push('  --design <设计源> \\');
  L.push('  --outdir .uireview --viewports ' + (capture.meta.viewports || []).join(','));
  L.push('```');
  L.push('');
  L.push(...pixelLines(data));
  L.push('## 完成标准');
  L.push('');
  if (pg && domToo) {
    L.push('- [ ] 差异区域 P0 数量 = 0');
    L.push('- [ ] 单侧结构 P0 数量 = 0');
    L.push('- [ ] 图像一致度 ≥ 85%（当前 ' + pg.match + '%）');
    L.push('- [ ] 未引入新的 P1 问题');
    L.push('- [ ] （可选）把设计源换成 HTML 原型 / Figma / DSL 后重跑，拿到元素级「设计值 ↔ 实现值」结论');
  } else {
    L.push('- [ ] P0 数量 = 0');
    if (nocmp) {
      L.push('- [ ] ~~综合还原分 ≥ 85~~ — **本页无设计稿，没有还原分**，补上设计稿并重跑后再判');
    } else {
      L.push('- [ ] ' + (sc.pixelOnly ? '图像一致度 ≥ 85%（且无 P0 差异区域）' : '综合还原分 ≥ 85'));
    }
    L.push('- [ ] 未引入新的 P1 问题');
  }
  L.push('');
  return L.join('\n');
}

/* ---------------- 多页合并（SPA 多视图） ---------------- */

const EXTRA_CSS =
// ── 总览表格：固定列宽 + 表头不折行，去掉冗余的「全站合计」列 ──
'.ptable{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:8px;table-layout:fixed}' +
'.ptablewrap{margin-top:20px;overflow-x:auto}' +
'.ptablecap{font-size:12.5px;font-weight:600;color:#3c4043;margin-top:18px;padding-top:16px;border-top:1px dashed #e3e6ea}' +
'.ptablecap span{font-weight:400;color:#80868b;margin-left:6px}' +
'.ptable th,.ptable td{border:1px solid #e3e6ea;padding:7px 10px;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
'.ptable th{background:#f8f9fa;color:#5f6368;font-weight:500}' +
'.ptable td.num{font-variant-numeric:tabular-nums;text-align:right}' +
'.ptable th.num{text-align:right}' +
'.ptable td.c{text-align:center}' +
'.ptable th.c{text-align:center}' +
'.ptable tbody tr:hover{background:#f8fbff}' +
'.ptable tbody tr.on{background:#e8f0fe;box-shadow:inset 3px 0 0 #1a73e8}' +
'.ptable a{color:#1a73e8;text-decoration:none;font-weight:500}' +
'.ptable a:hover{text-decoration:underline}' +
'.pill{display:inline-block;padding:1px 8px;border-radius:9px;font-size:11px;white-space:nowrap}' +
'.tier2{font-size:11px;color:#80868b;margin-left:3px}' +
'.score.ok{border-color:#137333}.score.no{border-color:#c5221f}' +
// ── 逐页 Tab：一次只看一页，避免 N 页纵向堆叠 ──
'.tabbar{position:sticky;top:0;z-index:30;background:rgba(255,255,255,.97);backdrop-filter:blur(8px);' +
  'border-bottom:2px solid #e3e6ea;margin:26px 0 0;padding:10px 0 8px}' +
'.tabrow{display:flex;align-items:flex-end;gap:10px}' +
'.tabs{display:flex;gap:5px;flex:1;min-width:0;overflow-x:auto;scrollbar-width:thin;padding-top:2px;scroll-behavior:smooth}' +
'.tabs.ovf{mask-image:linear-gradient(to right,#000 calc(100% - 26px),transparent);' +
  '-webkit-mask-image:linear-gradient(to right,#000 calc(100% - 26px),transparent)}' +
'.tab{display:inline-flex;align-items:center;gap:7px;border:1px solid #e3e6ea;border-bottom:none;' +
  'background:#fff;border-radius:8px 8px 0 0;padding:8px 13px 9px;font-size:13px;color:#3c4043;' +
  'cursor:pointer;font-family:inherit;white-space:nowrap;flex:none}' +
'.tab:hover{background:#f1f6fe;border-color:#a8c7fa;color:#1a73e8}' +
'.tab.on{background:#1a73e8;border-color:#1a73e8;color:#fff;font-weight:500}' +
'.tab .tmeta{font-size:11px;background:#f1f3f4;color:#5f6368;border-radius:9px;padding:1px 7px}' +
'.tab.on .tmeta{background:rgba(255,255,255,.24);color:#fff}' +
'.tab .tp0{width:7px;height:7px;border-radius:50%;background:#c5221f;flex:none}' +
'.tab.on .tp0{background:#ffd7d5}' +
'.tabnav{display:flex;gap:6px;align-items:center;flex:none;padding-bottom:1px}' +
'.tabnav button{font-family:inherit;font-size:13px;line-height:1;padding:8px 11px;border:1px solid #e3e6ea;' +
  'background:#fff;border-radius:7px;color:#3c4043;cursor:pointer}' +
'.tabnav button:hover:not(:disabled){border-color:#1a73e8;color:#1a73e8}' +
'.tabnav button:disabled{color:#bdc1c6;cursor:default;border-color:#eceff2}' +
'.tabnav .tno{font-size:12px;color:#80868b;font-variant-numeric:tabular-nums;min-width:56px;text-align:center}' +
'.frow{display:flex;gap:7px;align-items:center;flex-wrap:wrap;margin-top:10px;padding-top:9px;border-top:1px solid #f1f3f4}' +
'.frow .lbl{font-size:12.5px;color:#5f6368}' +
'.panel{display:none}' +
'.panel.on{display:block;padding-top:6px}' +
'.ptitle{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin:18px 0 4px}' +
'.ptitle h2{margin:0;font-size:19px;font-weight:600}' +
'.pmeta{color:#5f6368;font-size:12.5px}' +
'.notice{margin:14px 0;padding:12px 15px;border-radius:8px;font-size:13px;line-height:1.65}' +
'.notice.warn{border:1px solid #ffe0a3;border-left:4px solid #e37400;background:#fff8e6;color:#7a4b00}' +
'.notice.ok{border:1px solid #cfe8d5;border-left:4px solid #137333;background:#f1f8f3;color:#1e4620}' +
'.pixkw{margin:0 0 12px;font-size:13px;color:#5f6368}' +
'.pixkw b{color:#1f2328;font-size:15px}' +
'.pix3{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;margin-bottom:14px}' +
'.pix3 .shotitem{margin-bottom:0}';

/** 从单页文档中抽出可复用片段：<style> 与 .wrap 内容（去掉页头 / 分类导航 / 工具栏 / 产物说明 / 脚本） */
function sliceDoc(doc) {
  const css = (doc.match(/<style>([\s\S]*?)<\/style>/) || [, ''])[1];
  const body = (doc.match(/<body>([\s\S]*?)<\/body>/) || [, ''])[1];
  let frag = body
    .replace(/<header>[\s\S]*?<\/header>/, '')
    .replace(/<nav>[\s\S]*?<\/nav>/, '')
    .replace(/<div class="toolbar">[\s\S]*?<\/div>/, '')
    .replace(/<div class="shots"><h2>同目录产物<\/h2>[\s\S]*?<\/div><\/div>/, '')
    .replace(/<script>[\s\S]*?<\/script>/, '')
    .replace(/<div class="wrap">/, '');
  frag = frag.replace(/<\/div>\s*$/, '');
  return { css, frag };
}

/** 把 N 份单页报告合成一份：全局总览 + 逐页对照与问题清单 */
/* 覆盖声明的数据层：逐视图判定「已审 / 失败 / 未审」。
   HTML 报告与 fix-task.md 都要印同一份结论，因此抽成共用函数，避免两处口径漂移。 */
function coverageStats(discovered, docs, missed) {
  const key = (o) => String(o.name || '') + '|' + String(o.viewport || '');
  const auditedKeys = new Set((docs || []).map(key));
  const failedMap = new Map((missed || []).map((m) => [key(m), m]));

  // 没拿到发现清单（旧流程 / 单页）→ 用「已审 + 失败」反推，覆盖声明仍然给出，只是退了化的口径
  const list = (discovered && discovered.length)
    ? discovered
    : [
      ...(docs || []).map((d) => ({ name: d.name, viewport: d.viewport })),
      ...(missed || []).map((m) => ({ name: m.name, viewport: m.viewport })),
    ];

  const rows = list.map((it) => {
    const k = key(it);
    const st = auditedKeys.has(k) ? 'audited' : (failedMap.has(k) ? 'failed' : 'notrun');
    const reason = st === 'failed' ? ((failedMap.get(k) || {}).reason || '') : '';
    return { name: it.name || '未命名', viewport: it.viewport, click: it.click || null, st, reason };
  });

  const A = rows.filter((r) => r.st === 'audited').length;
  const F = rows.filter((r) => r.st === 'failed').length;
  const U = rows.filter((r) => r.st === 'notrun').length;
  const D = rows.length;
  // 已审但不在发现清单里（人工补的清单 / 缓存产物）—— 归属不明，也要说清楚
  const extra = (docs || []).filter((d) => !list.some((it) => key(it) === key(d))).length;
  return { rows, D, A, F, U, extra, incomplete: U > 0 || F > 0 };
}

/* 覆盖声明 —— 报告的第一个必须回答的问题：
   「这个应用一共几个视图 / 我审了几个 / 有没有漏的」。
   一个文件里常藏着整套菜单视图（PC 侧边栏 + 移动端 tab 栏是两套导航），
   只审初始态就交差，等于把「6 个页面」缩成「1 个页面」，而报告本身看不出来。
   因此这里逐视图列出状态，凡是「发现了却没审」的一律红字点名，绝不让漏审被读成「全部通过」。 */
function coverageBlock(discovered, docs, missed, unverified = false) {
  /* 发现阶段本身就没跑成（或用户显式 --single）→ 此时「审了 1 页」不能声明成「只有 1 个视图」。
     一个文件里藏 6 个菜单视图是常态，把「没查过」说成「覆盖完整」是最危险的谎言。 */
  if (unverified) {
    return '<div id="coverage" style="margin:10px 0;padding:10px 14px;border:1px solid #c5221f33;' +
      'border-left:4px solid #c5221f;border-radius:6px;background:#fce8e6;color:#8b1a16;font-size:13px">' +
      '<b>⚠ 视图覆盖未经验证：本次只审计了单一入口（' + docs.length + ' 个视图），未做视图发现。</b><br>' +
      '因此<b>无法确认</b>该文件 / 站点是否还有其他视图（菜单 / Tab / 弹层）—— 一个 HTML 文件里装着整套菜单视图是常态，' +
      '只审初始态会漏掉绝大部分内容。<b>「未发现」不等于「不存在」，本报告结论不能外推到未审计的视图。</b><br>' +
      '请排查发现阶段失败的原因后重跑；若确认就是单页应用，请用 <code>--single</code> 显式声明（报告会按单页口径标注）。' +
      '</div>';
  }
  const { rows, D, A, F, U, extra, incomplete } = coverageStats(discovered, docs, missed);

  const PILL = {
    audited: '<span class="pill" style="background:#e6f4ea;color:#137333">已审计</span>',
    failed: '<span class="pill" style="background:#fce8e6;color:#c5221f">审计失败</span>',
    notrun: '<span class="pill" style="background:#fef7e0;color:#b06000">未审计</span>',
  };
  // 「发现 N / 已审 M」不一致就是覆盖缺口 —— 颜色和措辞都要严重到不会被跳过
  const bg = incomplete ? '#fce8e6' : '#e6f4ea';
  const bd = incomplete ? '#c5221f' : '#137333';
  const fg = incomplete ? '#8b1a16' : '#0d652d';

  const head = '<b>' + (incomplete ? '⚠ 视图覆盖不完整：' : '✓ 视图覆盖完整：') + '</b>' +
    '共发现 <b>' + D + '</b> 个视图 → 已审计 <b>' + A + '</b>' +
    (F ? ' · <b>失败 ' + F + '</b>' : '') +
    (U ? ' · <b>未审计 ' + U + '</b>' : '') +
    (extra ? ' · 另有 ' + extra + ' 个清单外结果' : '') + '。';

  const warn = incomplete
    ? ' <b>本报告只覆盖了上面标「已审计」的视图，结论不能外推到未审计的视图</b> —— ' +
      '未审计 ≠ 没问题（它们是「没验过」）。请修掉失败原因后重跑，拿到完整覆盖再下结论。'
    : ' 全部发现的视图都已进入本次对比。';

  const table = '<table class="ptable" style="margin-top:8px"><colgroup><col style="width:52%"><col style="width:14%"><col style="width:34%"></colgroup>' +
    '<thead><tr><th>发现的视图</th><th class="num">视口</th><th>本次状态</th></tr></thead><tbody>' +
    rows.map((r) => '<tr' + (r.st === 'audited' ? '' : ' style="background:#fff') + '>' +
      '<td>' + esc(r.name) + (r.click ? '<div style="font-size:11px;color:#80868b;font-family:ui-monospace,Menlo,monospace">' + esc(r.click) + '</div>' : '') + '</td>' +
      '<td class="num">' + esc(r.viewport) + '</td>' +
      '<td>' + PILL[r.st] + (r.reason ? '<span style="font-size:11.5px;color:#c5221f;margin-left:6px">' + esc(r.reason) + '</span>' : '') + '</td>' +
      '</tr>').join('') +
    '</tbody></table>';

  return '<div id="coverage" style="margin:10px 0;padding:10px 14px;border:1px solid ' + bd +
    '33;border-left:4px solid ' + bd + ';border-radius:6px;background:' + bg + ';color:' + fg + ';font-size:13px">' +
    head + warn + table + '</div>';
}

function composeMulti(paged, { target, missed = [], discovered = [], unverified = false }) {
  const docs = paged.map((p) => {
    const doc = buildHtml(p.data, p.ctx);
    return { ...p, doc, ...sliceDoc(doc) };
  });

  // 汇总：跨页合计 + 逐页得分
  // ⚠ 只对**真的做过比对**的页面算分：没有设计稿的页只做了单侧结构检查，
  //   它的「0 个问题 → 100 分 → 通过」是没比对过的 100 分，混进全站分与「通过」判定会误导。
  const pixelPages = docs.filter((d) => d.data.pixel && !d.data.pixel.skipped);
  const uncompared = docs.filter((d) => !d.hasDesign && !pixelPages.includes(d));
  const cmpDocs = docs.filter((d) => !uncompared.includes(d));
  /* 全站合计只累计「结构问题」：内容差异是两套模拟数据不同，不计分也不该灌进汇总数字。
     旧口径把 stats（含 contentDiff）直接相加，P4 会被文案差异顶到几十条，摘要数字失真。 */
  const agg = { total: 0, P0: 0, P1: 0, P2: 0, P3: 0, P4: 0 };
  for (const d of cmpDocs) for (const g of ORDER) agg[g] += (d.data.issues || []).filter((x) => !x.contentDiff && x.grade === g).length;
  agg.total = ORDER.reduce((n, g) => n + agg[g], 0);
  // 内容差异总数（跨页），单列展示，不进上面的 agg
  const cdTotal = docs.reduce((n, d) => n + (d.data.issues || []).filter((x) => x.contentDiff).length, 0);
  const ovDed = agg.P0 * 8 + agg.P1 * 3 + agg.P2 * 1 + agg.P3 * 0.2;
  // 实现侧全是截图（无 DOM）时，DOM 口径的「0 项 → 100 分 → 通过」是彻头彻尾的误报。
  // 这时全站分改为「各页图像一致度的平均」，判定也要按差异区域来。
  const allPixel = pixelPages.length > 0 && pixelPages.length === cmpDocs.length;
  const avgMatch = allPixel
    ? pixelPages.reduce((n, d) => n + d.data.pixel.matchRatio, 0) / pixelPages.length : null;
  const ovScore = allPixel ? Math.round(avgMatch * 1000) / 10 : Math.max(0, Math.round((100 - ovDed) * 10) / 10);
  // 截图页的判据在图像层，不能因为它「0 个元素项」就在全站判定里被当成通过
  const pixelFail = pixelPages.some((d) => {
    const px = d.data.pixel;
    return px.matchRatio < 0.85 || (px.regions || []).some((r) => r.grade === 'P0');
  });
  const ovPass = !cmpDocs.length
    ? false
    : (allPixel
      ? pixelPages.every((d) => d.data.pixel.matchRatio >= 0.85 && (d.data.pixel.regions || []).every((r) => r.grade !== 'P0'))
      : (agg.P0 === 0 && ovScore >= 85 && !pixelFail));
  const pxPages = pixelPages.length;
  const noCmp = uncompared.length;

  // 只有 1 页时不必叫「页面 1」——统一形态（1 个 Tab）但称谓要自然
  const single = docs.length === 1;
  // 头部「共 N 个页面」要说**发现**的数量，不是审到的数量 —— 漏审时若仍写「共 1 页」，读者无从察觉
  const totalViews = discovered.length || (docs.length + missed.length);
  const cdNote = cdTotal ? '｜ <b>内容差异 ' + cdTotal + '</b> 项（设计稿与实现各自用不同模拟数据，<b>不计分</b>）' : '';
  const nm = (d, i) => d.name || (single ? '当前页面' : '页面 ' + (i + 1));

  const rowFor = (d, i) => {
    const sc = score(d.data.issues, d.align, d.capture, d.data);
    const px = d.data.pixel && !d.data.pixel.skipped ? d.data.pixel : null;
    // 没设计稿 = 没做过还原比对：不给分数、不给「通过」，否则「100 分通过」会被读成还原度合格
    const nocmp = !d.hasDesign && !px;
    const reg = px ? (px.regions || []) : [];
    const p0n = px ? reg.filter((r) => r.grade === 'P0').length : d.data.stats.P0;
    const cnt = px ? reg.length : d.data.stats.total;
    const tier = d.data.meta.designTier || '—';
    const src = px
      ? '<span class="pill" style="background:#e8f0fe;color:#1967d2">截图对照 · 图像层</span>'
      : d.hasDesign
        ? '<span class="pill" style="background:#e6f4ea;color:#137333">有 · ' + esc(tier) + ' 档</span>' +
          (String(tier) === 'B' ? '<span class="tier2">仅图</span>' : '')
        : '<span class="pill" style="background:#fef7e0;color:#b06000">无设计稿</span>' +
          '<span class="tier2">仅结构</span>';
    return '<tr data-row="' + i + '"' + (nocmp ? ' data-nocmp="1"' : '') + '><td><a href="#pg-' + (i + 1) + '" data-tab="' + i + '" title="' +
      esc(nm(d, i)) + '">' + esc(nm(d, i)) + '</a></td>' +
      '<td class="num">' + esc(d.viewport) + '</td>' +
      '<td>' + src + '</td>' +
      '<td class="num">' + (p0n ? '<b style="color:#c5221f">' + p0n + '</b>' : '<span style="color:#bdc1c6">0</span>') + '</td>' +
      '<td class="num">' + cnt + (px ? ' 处' : '') + '</td>' +
      (nocmp
        ? '<td class="num"><span style="color:#bdc1c6" title="没有设计稿，未做设计↔实现比对，因此没有还原分">—</span></td>' +
          '<td class="c"><span class="pill" style="background:#f1f3f4;color:#5f6368">未比对</span></td>'
        : '<td class="num"' + (sc.pass ? '' : ' style="color:#c5221f"') + '><b>' + sc.total + '</b></td>' +
          '<td class="c">' + (sc.pass ? '<span class="pill" style="background:#e6f4ea;color:#137333">通过</span>' : '<span class="pill" style="background:#fce8e6;color:#c5221f">不通过</span>') + '</td>') +
      '</tr>';
  };

  const table = '<table class="ptable"><colgroup>' +
    '<col style="width:26%"><col style="width:8%"><col style="width:14%">' +
    '<col style="width:8%"><col style="width:10%"><col style="width:10%"><col style="width:11%">' +
    '</colgroup><thead><tr>' +
    '<th>页面</th><th class="num">视口</th><th>设计源</th><th class="num">P0</th>' +
    '<th class="num">问题数</th><th class="num">得分</th><th class="c">判定</th>' +
    '</tr></thead><tbody>' + docs.map(rowFor).join('') + '</tbody></table>';

  // Tab 栏 + 逐页面板（一次只显示一页）
  const pageTab = docs.map((d, i) => {
    const st = d.data.stats;
    const px = d.data.pixel && !d.data.pixel.skipped ? d.data.pixel : null;
    const reg = px ? (px.regions || []) : [];
    const p0n = px ? reg.filter((r) => r.grade === 'P0').length : st.P0;
    const tierB = d.hasDesign && String(d.data.meta.designTier || '') === 'B';
    const meta = px
      ? Math.round(px.matchRatio * 100) + '%'
      : (tierB ? '仅图对照' : (d.hasDesign ? st.total + ' 项' : '仅结构'));
    return '<button class="tab' + (i === 0 ? ' on' : '') + '" data-tab="' + i + '" role="tab" ' +
      'aria-selected="' + (i === 0 ? 'true' : 'false') + '" title="' + esc(nm(d, i)) + '">' +
      (p0n ? '<span class="tp0" title="有 ' + p0n + ' 项 P0"></span>' : '') +
      '<span class="tname">' + esc(nm(d, i)) + '</span>' +
      '<span class="tmeta">' + meta + '</span></button>';
  }).join('');

  const entryOf = (d) => d.target || (d.capture && d.capture.meta && d.capture.meta.target) || '';
  // 多页站各页 target 不同 → 「入口」要显示各自的地址；SPA 多视图则显示点击选择器
  const multiTarget = new Set(docs.map(entryOf)).size > 1;
  const shortEntry = (t) => {
    if (!t) return '—';
    try {
      const u = new URL(t);
      const base = u.pathname.split('/').filter(Boolean).pop() || u.host;
      return u.protocol === 'file:' ? base : (u.host + u.pathname).replace(/\/$/, '');
    } catch { return String(t).split('/').filter(Boolean).pop() || String(t); }
  };

  const parts = docs.map((d, i) => {
    const sc = score(d.data.issues, d.align, d.capture, d.data);
    const st = d.data.stats;
    // 跨页重编问题 id，避免不同页面的 ISS-001 在同一点击联动里互相串台。
    // 单页没有串台风险 → 保留原始 ISS-001，否则单页报告里的 id 会平白多一段前缀，
    // 既没意义，也会让外部（fix-task / 既有对接）按 id 引用时对不上。
    const frag = single ? d.frag : d.frag.replace(/ISS-\d{3}/g, (m) => 'P' + (i + 1) + '-' + m);
    const pagePx = d.data.pixel && !d.data.pixel.skipped ? d.data.pixel : null;
    const regs = pagePx ? (pagePx.regions || []) : [];
    // 图像层结论的「为什么没有元素级结论」，取决于缺的是哪一侧：实现侧没 DOM，还是设计源没图层
    const implIsShot = !!(d.capture && d.capture.meta && d.capture.meta.kind === 'image');
    const meta = [esc(d.viewport) + 'px',
      pagePx ? ((d.capture && d.capture.meta && d.capture.meta.kind === 'image')
        ? '实现侧为截图（无 DOM）· 图像层对照'
        : '设计源为图片（无图层）· 图像层对照')
        : (d.hasDesign
          ? '设计稿 ' + esc(d.data.meta.designTier || '') + ' 档' + (String(d.data.meta.designTier) === 'B' ? '（仅图，无元素级比对）' : '')
          : '无对应设计稿'),
      (multiTarget ? '入口 ' + esc(shortEntry(entryOf(d))) : '入口 ' + (d.click ? esc(d.click) : '页面初始态')),
      d.click && multiTarget ? '点击 ' + esc(d.click) : null,
      pagePx ? '一致度 ' + (pagePx.matchRatio * 100).toFixed(2) + '%' : 'P0 ' + st.P0,
      pagePx ? regs.length + ' 处差异' : st.total + ' 项',
      '本页 ' + sc.total + (pagePx ? ' 分（图像层）' : ' 分')].filter(Boolean).join(' · ');

    // 设计源只有图（B 档）→ 没有图层可比，不能因为「0 个问题」就说还原度合格
    const tierB = d.hasDesign && String(d.data.meta.designTier || '') === 'B';
    let notice = '';
    if (!d.hasDesign) {
      notice += '<div class="notice warn"><b>本页无对应设计稿，未做「设计 ↔ 实现」比对。</b>' +
        '下面只报了单侧结构问题（响应式乱版、盒子溢出、元素叠加、内容未展示完全）——' +
        '<b>不能据此判定本页还原度合格</b>，补上设计稿后可得到完整结论。</div>';
    } else if (tierB && !pagePx) {
      notice += '<div class="notice warn"><b>本页设计源是图片（B 档），没有结构化图层。</b>' +
        '因此只做了单侧结构检测，<b>未做元素级比对</b>（选择器 / 具体像素值给不出）——' +
        '<b>不能据此判定本页还原度合格</b>。要元素级结论，请把设计源换成 <b>HTML 原型 / Figma / MasterGo DSL</b>；' +
        '或按 <code>design-vision-task.md</code> 用多模态模型补出设计区域后再跑一次。</div>';
    }
    if (pagePx) {
      const p0r = regs.filter((r) => r.grade === 'P0').length;
      // 措辞必须按「缺哪一侧」分流：说错了会让用户照着错的方向去补，白跑一轮
      const why = implIsShot
        ? '本页实现侧是<b>截图</b>，没有 DOM，元素级结论不可得。'
        : '本页<b>设计源是图片</b>（无结构化图层），元素级结论不可得。把设计源换成 <b>HTML 原型 / Figma（--token）/ MasterGo DSL</b> ' +
          '即可拿到选择器与具体像素值 —— 实现侧已经是网页，无需再改。';
      notice += regs.length
        ? '<div class="notice warn">' + why + '图像层对照检出 <b>' + regs.length +
          '</b> 处差异区域（其中 P0 <b>' + p0r + '</b> 处），一致度 <b>' + (pagePx.matchRatio * 100).toFixed(2) + '%</b>。</div>'
        : '<div class="notice ok">✓ 图像层对照未检出成片差异（一致度 ' + (pagePx.matchRatio * 100).toFixed(2) + '%）。' +
          (implIsShot ? '' : '（设计源无结构化图层，元素级结论仍不可得）') + '</div>';
    } else if (!st.total && d.hasDesign && !tierB) {
      notice += '<div class="notice ok">✓ 本页未检出问题，设计稿与实现逐元素比对通过。</div>';
    } else if (!st.total && !d.hasDesign) {
      notice += '<div class="notice ok">✓ 本页未检出问题（仅单侧结构检测范围内）。</div>';
    }

    // 实现侧是截图时没有元素级问题，计数改用「差异区域」的分级，否则筛选按钮会显示一排 0，看着像坏了。
    // 实现侧有 DOM 时元素级结构问题仍然存在，不能因为多了图像层结论就把它们的分级数吞掉。
    // 内容差异（两套模拟数据不同）单列在「内容差异」节里，不进这里的等级计数 —— 否则 P4 会虚高。
    const src = pagePx && implIsShot ? regs : null;
    const structList = (d.data.issues || []).filter((x) => !x.contentDiff);
    const counts = JSON.stringify(ORDER.reduce((o, g) => {
      o[g] = src ? src.filter((r) => r.grade === g).length : structList.filter((x) => x.grade === g).length;
      return o;
    }, {}));
    return '<div class="panel' + (i === 0 ? ' on' : '') + '" id="pg-' + (i + 1) + '" role="tabpanel" data-counts=\'' + counts + '\'>' +
      '<div class="ptitle"><h2>' + (single ? '' : (i + 1) + '. ') + esc(nm(d, i)) + '</h2>' +
      '<span class="pmeta">' + meta + '</span></div>' + notice + frag + '</div>';
  }).join('');

  const fbtns = '<button class="fbtn on" data-g="all">全部</button>' +
    ORDER.map((g) => '<button class="fbtn" data-g="' + g + '">' + g + ' ' + GRADE[g] + '（' + agg[g] + '）</button>').join('');

  // 多页站（各页独立地址）时，头部「目标」不能只写第 1 页 —— 会让人误读成整份报告只针对那一页
  const tgts = [...new Set(docs.map(entryOf))].filter(Boolean);
  const headTarget = tgts.length > 1
    ? tgts.length + ' 个地址：' + tgts.map(shortEntry).join('、') + '（各页入口详见对应 Tab 顶部）'
    : (target || tgts[0] || '');
  const headLabel = tgts.length > 1 ? '目标（' + tgts.length + '）' : '目标';
  // 设计源要在头部一眼可见：用户给的是链接、截图还是 HTML 原型，直接决定结论的可信范围
  const designSrcs = [...new Set(docs.map((d) => (d.design && d.design.source) || '').filter(Boolean))];
  const headDesign = !designSrcs.length
    ? '无（仅单侧结构检测）'
    : designSrcs.length === 1
      ? '<code>' + esc(designSrcs[0]) + '</code>'
      : designSrcs.length + ' 个（各页设计源见对应 Tab 顶部）';

  return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<title>UI 验收报告 · ' + esc(tgts.length > 1 ? (docs.length + ' 个页面 / ' + tgts.length + ' 个地址') : (target || '')) + '</title>' +
    '<style>' + docs[0].css + EXTRA_CSS + '</style></head><body><div class="wrap">' +
    '<header><h1>UI 验收报告 · ' + (single ? '' : '全站 ') + '<b>' + totalViews + '</b> 个页面</h1>' +
    '<div class="meta">' + headLabel + '：<code>' + esc(headTarget) + '</code> · 设计源：' + headDesign + ' · 生成时间：' +
    esc(new Date(docs[0].data.meta.generatedAt).toLocaleString('zh-CN')) + '</div>' +
    (missed.length
      ? '<div style="margin:10px 0;padding:10px 14px;border:1px solid #f5c6c4;border-left:4px solid #c5221f;border-radius:6px;background:#fce8e6;color:#8b1a16;font-size:13px">' +
        '<b>⚠ 有 ' + missed.length + ' 个页面未能纳入本次对比</b>（已跳过后继续，不影响其余页面）：<br>' +
        missed.map((f) => '· <b>' + esc(f.name) + '</b>（' + esc(f.viewport) + 'px）— ' + esc(f.reason || '未知原因')).join('<br>') +
        '</div>'
      : '') +
    coverageBlock(discovered, docs, missed, unverified) +
    '<div class="score-row">' +
    (noCmp === docs.length
      // 一页都没有设计稿：整份报告不成立「还原度」这个结论，不能给分
      ? '<div class="score no"><b>—</b><span>未做还原度比对</span></div>'
      : '<div class="score ' + (ovPass ? 'ok' : 'no') + '"><b>' + ovScore + '</b><span>' +
        (allPixel ? '平均图像一致度' : (pxPages || noCmp ? '综合还原分（仅已比对页）' : '综合还原分')) + '</span></div>') +
    '<div><div class="verdict ' + (ovPass ? 'pass' : 'fail') + '">' +
    (noCmp === docs.length
      ? '仅单侧结构检查 · 无设计稿无法判定还原度'
      : (allPixel
        ? (ovPass ? '图像层通过' : '不通过 · 存在成片差异区域')
        : (ovPass ? '通过验收' : (agg.P0 ? '不通过 · 存在必须整改项'
          : (pixelFail ? '不通过 · 截图页存在成片差异区域' : '不通过 · 分数不足'))))) + '</div>' +
    '<div class="tier">共 <b>' + totalViews + '</b> 个页面（已比对 <b>' + cmpDocs.length + '</b>' +
    (noCmp ? '，仅结构检查 <b>' + noCmp + '</b>' : '') +
    (docs.length + missed.length < totalViews ? '，<b style="color:#c5221f">未覆盖 ' + (totalViews - docs.length - missed.length) + '</b>' : '') + '）· ' +
    (noCmp === docs.length
      ? '全部页面<b>没有设计稿</b>：只做了实现侧的单侧结构检查（溢出 / 叠加 / 裁切 / 横向滚动 / 乱版），' +
        '<b>不能据此判定还原度合格</b> —— 补上设计稿（HTML 原型 / Figma / 设计图）后再看还原度结论'
      : (allPixel
        ? '实现侧全部为截图 → <b>图像层对照</b>口径：平均一致度 <b>' + ovScore + '%</b>'
        : (pxPages || noCmp
          ? '合计检出 <b>' + agg.total + '</b> 项：' + ORDER.map((g) => GRADE[g] + ' ' + agg[g]).join(' / ') +
            '（仅已比对页）' +
            (pxPages ? '｜ 另有 <b>' + pxPages + '</b> 页实现侧是截图，走图像层对照：平均一致度 <b>' +
              (Math.round(pixelPages.reduce((n, d) => n + d.data.pixel.matchRatio, 0) / pxPages * 1000) / 10) + '%</b>' : '') +
            (noCmp ? '｜ <b>' + noCmp + '</b> 页无设计稿，只做单侧结构检查，<b>不计入分数与判定</b>' : '') + cdNote
          : '合计检出 <b>' + agg.total + '</b> 项：' + ORDER.map((g) => GRADE[g] + ' ' + agg[g]).join(' / ') + cdNote))) +
    '</div></div>' +
    '</div>' +
    '<div class="ptablewrap"><div class="ptablecap">' + (single ? '验收摘要' : '逐页总览') + '<span>' +
    (single ? '共 1 个页面' : '点击页面名可跳到对应 Tab' + (multiTarget ? '；各页为独立地址，入口见对应 Tab 顶部' : '')) +
    '</span></div>' + table + '</div>' +
    '</header>' +
    '<div class="tabbar"><div class="tabrow">' +
    '<div class="tabs" id="tabstrip" role="tablist">' + pageTab + '</div>' +
    '<div class="tabnav">' +
    '<button id="prevBtn" disabled title="上一页（←）">←</button>' +
    '<span class="tno" id="tno">1 / ' + docs.length + '</span>' +
    '<button id="nextBtn" title="下一页（→）"' + (docs.length < 2 ? ' disabled' : '') + '>→</button>' +
    '</div></div>' +
    (allPixel ? '' : '<div class="frow"><span class="lbl">' + (single ? '按等级筛选' : '按等级筛选（作用于当前页）') + '</span>' + fbtns + '</div>') +
    '</div>' +
    parts +
    '<div class="shots"><h2>本报告产物</h2><div class="legend" style="font-size:13px">' +
    '<span><code>report.html</code> 本文件（图片已内嵌，单文件自包含）</span>' +
    '<span><code>fix-task.md</code> 供 AI 执行的整改任务书（含选择器 / CSS 属性 / 应改值 / 复验命令）</span>' +
    '</div></div>' +
    '</div><script>(function(){' +
    'var ORDER=' + JSON.stringify(ORDER) + ',GL=' + JSON.stringify(GRADE) + ';' +
    'var tabs=[].slice.call(document.querySelectorAll(".tab"));' +
    'var panels=[].slice.call(document.querySelectorAll(".panel"));' +
    'var fbtns=[].slice.call(document.querySelectorAll(".fbtn"));' +
    'var rows=[].slice.call(document.querySelectorAll(".ptable tbody tr"));' +
    'var prevBtn=document.getElementById("prevBtn"),nextBtn=document.getElementById("nextBtn"),tno=document.getElementById("tno");' +
    'var strip=document.getElementById("tabstrip");' +
    'function markOvf(){if(strip)strip.classList.toggle("ovf",strip.scrollWidth-strip.clientWidth>4)}' +
    'window.addEventListener("resize",markOvf);' +
    'var cur=0,curG="all";' +
    'function counts(i){try{return JSON.parse(panels[i].getAttribute("data-counts")||"{}")}catch(e){return {}}}' +
    'function applyGrade(){var p=panels[cur];' +
    'p.querySelectorAll(".grade-group").forEach(function(el){el.style.display=(curG==="all"||el.getAttribute("data-grade")===curG)?"":"none"});' +
    'p.querySelectorAll(".box").forEach(function(el){el.style.display=(curG==="all"||el.className.indexOf(curG)>-1)?"":"none"});}' +
    'function paintFilter(){var c=counts(cur),tot=0;ORDER.forEach(function(g){tot+=(c[g]||0)});' +
    'fbtns.forEach(function(b){var g=b.getAttribute("data-g");' +
    'b.textContent=(g==="all"?"全部":g+" "+GL[g])+"（"+(g==="all"?tot:(c[g]||0))+"）";' +
    'b.classList.toggle("on",g===curG);});}' +
    'function show(i,noScroll){if(i<0||i>=panels.length)return;cur=i;' +
    'tabs.forEach(function(t,k){t.classList.toggle("on",k===i);t.setAttribute("aria-selected",k===i?"true":"false");});' +
    'panels.forEach(function(p,k){p.classList.toggle("on",k===i);});' +
    'rows.forEach(function(r,k){r.classList.toggle("on",k===i);});' +
    'prevBtn.disabled=(i===0);nextBtn.disabled=(i===panels.length-1);tno.textContent=(i+1)+" / "+panels.length;' +
    'if(strip&&tabs[i]){var sr=strip.getBoundingClientRect(),tr=tabs[i].getBoundingClientRect();' +
    'if(tr.left<sr.left)strip.scrollLeft-=(sr.left-tr.left)+8;' +
    'else if(tr.right>sr.right)strip.scrollLeft+=(tr.right-sr.right)+8;}' +
    'paintFilter();applyGrade();' +
    'try{history.replaceState(null,"","#pg-"+(i+1));}catch(e){}' +
    'if(!noScroll){var bar=document.querySelector(".tabbar");if(bar){var y=bar.getBoundingClientRect().top+window.pageYOffset-4;if(window.pageYOffset>y)window.scrollTo({top:y,behavior:"smooth"});}}}' +
    'tabs.forEach(function(t){t.addEventListener("click",function(){show(parseInt(t.getAttribute("data-tab"),10)||0)});});' +
    'rows.forEach(function(r){var a=r.querySelector("a[data-tab]");if(a)a.addEventListener("click",function(e){e.preventDefault();show(parseInt(a.getAttribute("data-tab"),10)||0)});});' +
    'prevBtn.addEventListener("click",function(){show(cur-1)});' +
    'nextBtn.addEventListener("click",function(){show(cur+1)});' +
    'document.addEventListener("keydown",function(e){' +
    'if(e.target&&/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))return;' +
    'if(e.key==="ArrowLeft"){show(cur-1);}else if(e.key==="ArrowRight"){show(cur+1);}' +
    'else if(e.key==="Home"){show(0);}else if(e.key==="End"){show(panels.length-1);}});' +
    'fbtns.forEach(function(b){b.addEventListener("click",function(){curG=b.getAttribute("data-g");paintFilter();applyGrade();});});' +
    'function hi(id){panels[cur].querySelectorAll(".box").forEach(function(b){b.classList.toggle("hi",b.getAttribute("data-id")===id)});' +
    'panels[cur].querySelectorAll(".issue").forEach(function(c){c.classList.toggle("hi",c.querySelector(".issue-id").textContent===id)});}' +
    'document.querySelectorAll(".box").forEach(function(b){b.addEventListener("click",function(){' +
    'var id=b.getAttribute("data-id");hi(id);' +
    'var card=Array.prototype.find.call(panels[cur].querySelectorAll(".issue"),function(c){return c.querySelector(".issue-id").textContent===id});' +
    'if(card)card.scrollIntoView({behavior:"smooth",block:"center"});});});' +
    'document.querySelectorAll(".issue").forEach(function(c){c.addEventListener("click",function(){' +
    'hi(c.querySelector(".issue-id").textContent);c.scrollIntoView({behavior:"smooth",block:"center"});});});' +
    'window.addEventListener("hashchange",function(){var m=/^#pg-(\\d+)$/.exec(location.hash);if(m)show(parseInt(m[1],10)-1,true);});' +
    'var m0=/^#pg-(\\d+)$/.exec(location.hash);' +
    'if(m0&&panels.length>1)show(parseInt(m0[1],10)-1,true);else{paintFilter();applyGrade();markOvf();}' +
    '})();</script></body></html>';
}

/** 多页 Markdown 留档：逐页拼接，不能只写第 1 页 */
function buildMdMulti(paged, { missed = [] } = {}) {
  const L = ['# UI 验收报告（多页合并）', ''];
  const entryOf = (p) => p.target || (p.capture && p.capture.meta && p.capture.meta.target) || '';
  const tgts = [...new Set(paged.map(entryOf))].filter(Boolean);
  L.push('- 页面数：**' + paged.length + '**' + (missed.length ? '（另有 ' + missed.length + ' 页失败未纳入，见文末）' : ''));
  L.push('- 目标地址：' + (tgts.length > 1
    ? tgts.length + ' 个 → ' + tgts.map((t) => '`' + t + '`').join('、')
    : '`' + (tgts[0] || '—') + '`'));
  L.push('- 生成时间：' + new Date(paged[0].data.meta.generatedAt).toLocaleString('zh-CN'));
  L.push('');
  L.push('| # | 页面 | 视口 | 设计稿 | P0 | 问题数 | 得分 |');
  L.push('|---|---|---|---|---|---|---|');
  paged.forEach((p, i) => {
    const sc = score(p.data.issues, p.align, p.capture, p.data);
    L.push('| ' + (i + 1) + ' | ' + (p.name || ('页面 ' + (i + 1))) + ' | ' + (p.viewport || '—') + ' | ' +
      (p.hasDesign ? (p.data.meta.designTier || 'S') + ' 档' : '无') + ' | ' + (p.data.stats.P0 || 0) + ' | ' +
      (p.data.stats.total || 0) + ' | ' + sc.total + ' |');
  });
  L.push('');
  paged.forEach((p, i) => {
    const body = buildMd(p.data, { capture: p.capture, align: p.align })
      .replace(/^# UI 验收报告\s*$/m, '## ' + (i + 1) + '. ' + (p.name || ('页面 ' + (i + 1))));
    L.push(body);
    L.push('');
  });
  if (missed.length) {
    L.push('## 未能纳入的页面');
    L.push('');
    for (const f of missed) L.push('- **' + f.name + '**（' + f.viewport + 'px）— ' + (f.reason || '未知原因'));
    L.push('');
  }
  return L.join('\n');
}

/** 多页整改任务书：一份文件，按页面分章 */
function buildFixTaskMulti(paged, { missed = [], discovered = [] } = {}) {
  const scored = paged.map((p) => {
    const pg = pixelGrades(p.data);
    // 无设计稿 = 没做过还原比对：它的问题只来自单侧结构检查，不能混进「还原分」口径
    const nocmp = !p.hasDesign && !pg;
    return { ...p, sc: score(p.data.issues, p.align, p.capture, p.data), pg, nocmp };
  });
  const cmpPages = scored.filter((p) => !p.nocmp);
  const nocmpPages = scored.filter((p) => p.nocmp);
  /* 结构问题 vs 内容差异分开计量：内容差异是「设计稿与实现各自用不同模拟数据」，
     不是还原度缺陷，既不进分数，也不该进待办清单（否则 AI 会去改本来不用改的文案）。 */
  const structOf = (p) => (p.data.issues || []).filter((x) => !x.contentDiff);
  const cdOf = (p) => (p.data.issues || []).filter((x) => x.contentDiff);
  // 计分口径：只累计「已比对页」的结构问题
  const agg = { total: 0, P0: 0, P1: 0, P2: 0, P3: 0, P4: 0 };
  for (const p of cmpPages) for (const g of ORDER) agg[g] += structOf(p).filter((x) => x.grade === g).length;
  agg.total = ORDER.reduce((n, g) => n + agg[g], 0);
  // 待办口径：所有页都要修 —— 无设计稿页的单侧结构问题（P0 溢出/叠加等）同样必须修，不能被排除在任务书之外
  const allAgg = { total: 0, P0: 0, P1: 0, P2: 0, P3: 0, P4: 0 };
  for (const p of scored) for (const g of ORDER) allAgg[g] += structOf(p).filter((x) => x.grade === g).length;
  allAgg.total = ORDER.reduce((n, g) => n + allAgg[g], 0);
  // 内容差异总数（跨页，单列展示，不进 agg/allAgg）
  const cdTotal = scored.reduce((n, p) => n + cdOf(p).length, 0);
  // 截图页没有元素级 issue，判据在图像层：单独累计，不混进上面按「元素项」计量的口径
  const pixelPages = scored.filter((p) => p.pg);
  const pixelRegions = pixelPages.reduce((n, p) => n + p.pg.regions, 0);
  const pixelP0 = pixelPages.reduce((n, p) => n + p.pg.grades.P0, 0);
  // 全站判定以「每页都过」为准，天然覆盖 DOM 页与截图页两种口径；
  // 只对已比对页下结论 —— 没比对的页不参与，避免「没验过」被算成「通过」
  const allPass = cmpPages.length > 0 && cmpPages.every((p) => p.sc.pass);
  const ovDed = agg.P0 * 8 + agg.P1 * 3 + agg.P2 * 1 + agg.P3 * 0.2;
  const ovScore = Math.max(0, Math.round((100 - ovDed) * 10) / 10);
  // 逐页入口：多页站各页 target 不同，必须按页取；SPA 多视图则共用同一 target
  const entryOf = (p) => p.target || (p.capture && p.capture.meta && p.capture.meta.target) || '';
  const targets = new Set(paged.map(entryOf));
  const multiTarget = targets.size > 1;
  const target = multiTarget ? [...targets].join(' , ') : entryOf(paged[0]);

  const L = [];
  const cov = coverageStats(discovered, paged, missed);
  L.push('---');
  L.push('title: UI 整改任务书（全站 ' + paged.length + ' 个页面）');
  L.push('target: ' + target);
  L.push('pages: ' + paged.length);
  L.push('generated_at: ' + new Date().toISOString());
  /* 覆盖声明放在 frontmatter 最前面几行之一：AI / 人都要能第一眼看到
     「发现几个视图、审了几个」，否则「6 个菜单页只审了 1 个」会被当成全部完成。 */
  L.push('views_discovered: ' + cov.D);
  L.push('views_audited: ' + cov.A);
  if (cov.F) L.push('views_failed: ' + cov.F);
  if (cov.U) L.push('views_not_audited: ' + cov.U + '  # ⚠ 发现了但没审 —— 结论不完整，不能当作通过');
  L.push('coverage_complete: ' + (cov.incomplete ? 'false' : 'true'));
  L.push('overall_score: ' + ovScore);
  if (nocmpPages.length) L.push('overall_score_basis: 仅已比对页；' + nocmpPages.length + ' 页无设计稿只做单侧结构检查，未计入');
  else if (pixelPages.length) L.push('overall_score_basis: 仅统计元素级问题的扣分；图像层结论（图像一致度）按页面单独列出，不并入此分');
  L.push('verdict: ' + (cmpPages.length ? (allPass ? 'pass' : 'fail') : 'undetermined'));
  // 待办总数 = 元素级/结构问题 + 图像层差异区域（两者都要修，不能只报一个）
  L.push('blocking_p0: ' + (allAgg.P0 + pixelP0));
  L.push('total_tasks: ' + (allAgg.total + pixelRegions));
  // 内容差异单列：不是待办，不要求 AI 去改（改文案反而会改错），只提示「确认是否有意为之」
  if (cdTotal) L.push('content_diff: ' + cdTotal + '  # 设计稿与实现各自用不同模拟数据，不计分、不进待办');
  if (nocmpPages.length) {
    L.push('scored_pages: ' + cmpPages.length);
    L.push('pages_without_design: ' + nocmpPages.length);
    L.push('tasks_without_design_page: ' + nocmpPages.reduce((n, p) => n + structOf(p).length, 0)
      + '  # 其中 P0 ' + nocmpPages.reduce((n, p) => n + structOf(p).filter((x) => x.grade === 'P0').length, 0) + '，来自单侧结构检查，仍需修');
  }
  if (pixelPages.length) {
    L.push('pixel_pages: ' + pixelPages.length);
    L.push('diff_regions: ' + pixelRegions);
    L.push('pixel_p0: ' + pixelP0);
  }
  L.push('---');
  L.push('');
  L.push('# UI 整改任务书（全站 ' + paged.length + ' 个页面，供 AI 执行）');
  L.push('');
  L.push('## 任务目标');
  L.push('');
  L.push('消除全部 **P0 必须整改** 项，并使**每个已比对页面**达到各自口径的 **85 分**'
    + (pixelPages.length ? '（元素级比对 = 综合还原分；图像层对照 = 图像一致度）' : '及以上') + '。');
  if (nocmpPages.length) {
    L.push('另有 ' + nocmpPages.length + ' 个页面**没有设计稿**，本次只做单侧结构检查，无还原分、不参与「85 分」判定。');
  }
  L.push('当前合计：**' + (allAgg.total + pixelRegions) + '** 项待办（P0 ' + (allAgg.P0 + pixelP0) + '），其中元素级问题 ' + allAgg.total
    + ' 项 / P0 ' + allAgg.P0 + '、图像层差异区域 ' + pixelRegions + ' 处 / P0 ' + pixelP0 + '；**全站综合还原分 ' + ovScore + '**'
    + (pixelPages.length ? '（仅元素级扣分口径）' : '') + '。');
  if (nocmpPages.length) {
    L.push('');
    L.push('> ⚠ **有 ' + nocmpPages.length + ' 个页面没有设计稿**，只做了实现侧单侧结构检查（溢出 / 叠加 / 裁切 / 横向滚动 / 乱版），');
    L.push('> **未做「设计 ↔ 实现」比对，不计入上面的综合分与判定，也不能说它们「还原度合格」**；');
    L.push('> 补上设计稿（HTML 原型 / Figma / 设计图）后重跑即可得到完整结论。');
  }

  /* 覆盖声明：整改任务书也要能回答「一共几个视图、审了几个」。
     反面案例：一个文件里 6 个菜单视图，只审了初始态 1 个，任务书若只写「本次 1 个页面」，
     执行的人会以为改完这 1 页就收工了。 */
  L.push('');
  L.push('## 视图覆盖声明');
  L.push('');
  L.push((cov.incomplete ? '⚠ **覆盖不完整**：' : '✓ 覆盖完整：') +
    '共发现 **' + cov.D + '** 个视图 → 已审计 **' + cov.A + '**' +
    (cov.F ? '、失败 **' + cov.F + '**' : '') + (cov.U ? '、未审计 **' + cov.U + '**' : '') + '。');
  if (cov.incomplete) {
    L.push('');
    L.push('**本任务书只针对上面「已审计」的视图，修复结论不能外推到未审计的视图** —— 未审计 ≠ 没问题，是「没验过」。');
  }
  L.push('');
  L.push('| 视图 | 视口 | 本次状态 | 备注 |');
  L.push('|---|---|---|---|');
  for (const r of cov.rows) {
    const st = r.st === 'audited' ? '已审计' : r.st === 'failed' ? '**审计失败**' : '**未审计**';
    L.push('| ' + String(r.name).replace(/\|/g, '\\|') + ' | ' + r.viewport + ' | ' + st + ' | ' +
      (r.reason ? String(r.reason).replace(/\|/g, '\\|') : (r.click ? '`' + r.click + '`' : '初始态')) + ' |');
  }

  /* 内容差异：单独一节、明确「不要改」。混进待办里会让 AI 去改本来是对的文案。
     —— 允许内容长短不一致（真实数据不同），要修的是「折行 / 挤压 / 乱版」这类排版问题。 */
  if (cdTotal) {
    L.push('');
    L.push('## 内容差异（' + cdTotal + ' 项 · **不计分、不进待办**）');
    L.push('');
    L.push('设计稿与实现各自使用**不同的模拟数据**，文案长短 / 有无本就不同 —— 这**不是还原度缺陷**，');
    L.push('**不要为了对齐设计稿去改这些文案**。逐条列在下面只为让你确认「是不是有意为之」。');
    L.push('');
    const cdList = [];
    for (const p of scored) {
      const nm2 = p.name || '页面';
      for (const it of cdOf(p)) cdList.push({ page: nm2, it });
    }
    for (const { page, it } of cdList.slice(0, 200)) {
      L.push('- [' + page + '] ' + it.title + (it.selector ? '（`' + it.selector + '`）' : ''));
    }
    if (cdList.length > 200) L.push('- …另有 ' + (cdList.length - 200) + ' 条，完整清单见 report.html 的「内容差异（不计分）」节');
  }
  if (pixelPages.length) {
    L.push('');
    const shotPages = pixelPages.filter((p) => !p.pg.px.implHasDom);
    const imgDesignPages = pixelPages.length - shotPages.length;
    L.push('> 其中 **' + pixelPages.length + ' 个页面**走的是**图像层对照**（得分口径 = 图像一致度）：');
    if (shotPages.length) L.push('> · ' + shotPages.length + ' 页实现侧是**截图**（无 DOM），任务按设计图坐标给出，给不出选择器；');
    if (imgDesignPages) L.push('> · ' + imgDesignPages + ' 页**设计源是图片**（无结构化图层），实现侧有 DOM，因此额外附上单侧结构问题（带选择器）；');
    L.push('> 另有 **' + pixelRegions + '** 个差异区域（含 P0 ' + pixelP0 + ' 个）需一并核对。');
  }
  L.push('');
  L.push('## 页面总览');
  L.push('');
  L.push(multiTarget
    ? '| # | 页面 | 入口 | 视口 | 设计源 | P0 | 问题数 / 区域数 | 本页得分 | 判定 |'
    : '| # | 页面 | 视口 | 设计源 | P0 | 问题数 / 区域数 | 本页得分 | 判定 |');
  L.push(multiTarget ? '|---|---|---|---|---|---|---|---|---|' : '|---|---|---|---|---|---|---|---|');
  scored.forEach((p, i) => {
    // 截图页的「项」是图像层差异区域，不是元素级 issue —— 同一列里区分开，避免看起来像 0 问题。
    // 「设计源是图片」的页面两套计数都有，两个数都写出来。
    const domToo = !!(p.pg && p.pg.px.implHasDom);
    const cntP0 = p.pg ? (domToo ? p.data.stats.P0 + ' + ' + p.pg.grades.P0 + '区' : p.pg.grades.P0) : p.data.stats.P0;
    const cntAll = p.pg
      ? (domToo ? p.data.stats.total + ' 项 + ' + p.pg.regions + ' 区' : '区域 ' + p.pg.regions)
      : String(p.data.stats.total);
    const cols = [
      (i + 1),
      (p.name || '页面' + (i + 1)),
      ...(multiTarget ? ['`' + entryOf(p) + '`' + (p.click ? ' + `' + p.click + '`' : '')] : []),
      p.viewport + 'px',
      (p.hasDesign ? (p.data.meta.designKind || '有') + ' · ' + (p.data.meta.designTier || '') : '无（仅结构检测）') +
        (p.pg ? (domToo ? '（图+DOM）' : '（图）') : ''),
      cntP0,
      cntAll,
      p.nocmp ? '—' : p.sc.total,
      p.nocmp ? '未比对' : (p.sc.pass ? '通过' : '不通过'),
    ];
    L.push('| ' + cols.join(' | ') + ' |');
  });
  L.push('');
  if (pixelPages.length) {
    L.push('> 「（图）」标记的页面走**图像层对照**：其「区域数」是图像层差异区域数量（按 16px 网格聚类），');
    L.push('> 得分为**图像一致度**，与元素级比对的「综合还原分」不是同一把尺子，请勿直接横向比较。');
    L.push('> 「（图+DOM）」表示**设计源是图片**（无结构化图层）、实现侧有 DOM：因此同时给了结构问题项数与差异区域数，');
    L.push('> 结构问题带选择器可直接改，差异区域只给设计图坐标 —— 想两者合一，请把设计源换成 HTML 原型 / Figma / DSL。');
    L.push('');
  }
  if (!multiTarget) {
    L.push('> 入口说明：全部页面共用同一地址 `' + target + '`，各页通过点击进入不同视图 / 弹层；每页具体入口写在下文各页标题行。');
    L.push('');
  }
  if (missed.length) {
    L.push('> ⚠ **有 ' + missed.length + ' 个页面未纳入本次对比**，整改前请先补测它们：');
    missed.forEach((f) => L.push('> · **' + f.name + '**（' + f.viewport + 'px）— ' + (f.reason || '未知原因')));
    L.push('');
  }
  L.push('## 执行规则');
  L.push('');
  L.push('1. **逐条执行**，严格按清单修改；不要顺手重构清单外的样式。');
  L.push('2. 颜色 / 间距 / 圆角 / 字号优先使用设计 token 变量，禁止硬编码字面量。');
  L.push('3. 每条任务都给出了选择器与「期望值」，修改后必须仍能满足页面功能。');
  L.push('4. 标为「需人工确认」的任务不要猜测修改，跳过并在回复中列出。');
  L.push('5. 改完后执行文末《复验命令》，确认每个页面 P0 归零。');
  if (pixelPages.length) {
    L.push('6. 标「（图）」的页面没有 DOM，任务按**设计图坐标 + 区域尺寸**执行：先换算到实际位置再定位元素。');
  }
  L.push('');

  scored.forEach((p, i) => {
    const body = buildFixTask(p.data, { capture: p.capture, align: p.align, name: p.name });
    // 去掉单页版自带的前言与复验命令，只保留任务清单正文
    const cut = body.split('## 任务总览').slice(1).join('## 任务总览');
    const only = cut ? '## 任务总览' + cut.split('## 复验命令')[0] : body;
    L.push('---');
    L.push('');
    L.push('# 第 ' + (i + 1) + ' 页 · ' + (p.name || '页面' + (i + 1)) + '（' + p.viewport + 'px）');
    L.push('');
    L.push('> 设计源：' + (p.hasDesign ? (p.data.meta.designKind || '有') + ' · ' + p.data.meta.designTier + ' 档' : '无（仅单侧结构检查，**未做还原比对**）') +
      ' ｜ 入口：' + (p.click ? '`' + p.click + '`' : (multiTarget ? '`' + entryOf(p) + '`' : '页面初始态')) +
      (p.click && multiTarget ? '（在 `' + entryOf(p) + '` 上）' : '') +
      (p.pg
        ? (p.pg.px.implHasDom
          ? ' ｜ 图像一致度 ' + p.sc.total + '（设计源是图片，仅图像层） ｜ 差异区域 ' + p.pg.regions + '（P0 ' + p.pg.grades.P0 +
            '） ｜ 另有单侧结构问题 ' + p.data.stats.total + ' 项（P0 ' + p.data.stats.P0 + '，带选择器）'
          : ' ｜ 差异区域 ' + p.pg.regions + '（P0 ' + p.pg.grades.P0 + '） ｜ 图像一致度 ' + p.sc.total + '（实现侧无 DOM，仅图像层）')
        : (p.nocmp
          ? ' ｜ 单侧结构检查 ' + p.data.stats.total + ' 项（含 P0 ' + p.data.stats.P0 + '） ｜ **无还原分**'
          : ' ｜ P0 ' + p.data.stats.P0 + ' / 共 ' + p.data.stats.total + ' 项 ｜ 本页得分 ' + p.sc.total)));
    L.push('');
    L.push(only);
    L.push('');
    // 单页版把「图像层对照」排在《复验命令》之后，上面裁剪时会连带丢掉 → 这里补回；
    // 若正文本就带着（未裁剪路径），不重复追加
    if (!/## 图像层对照/.test(only)) L.push(...pixelLines(p.data));
    L.push('');
  });

  L.push('## 复验命令');
  L.push('');
  L.push('```bash');
  L.push('# 全站复验（推荐，按清单逐页跑）');
  L.push('node <ui-review>/scripts/review-multi.mjs --manifest <pages.json> --outdir .uireview');
  L.push('');
  if (multiTarget) {
    L.push('# 单页复验（各页入口不同，逐页对应）');
    scored.forEach((p, i) => {
      L.push('node <ui-review>/scripts/review.mjs --target ' + entryOf(p) + ' \\');
      L.push('  ' + (p.hasDesign ? '--design <第 ' + (i + 1) + ' 页设计源> ' : '') +
        '--outdir .uireview --viewports ' + p.viewport +
        (p.click ? '   # 该页含入口动作，需在 capture.mjs 上加 --click "' + p.click + '"' : ''));
    });
  } else {
    L.push('# 单页复验（各视图共用同一地址，用 --click 进入对应视图）');
    L.push('node <ui-review>/scripts/review.mjs --target ' + target + ' \\');
    L.push('  --design <设计源> --outdir .uireview --viewports <视口>');
    L.push('# 指定的视图 / 弹层：改用 capture.mjs 加 --click "<选择器>" 后再跑 align/detect');
  }
  L.push('```');
  L.push('');
  L.push('## 完成标准');
  L.push('');
  L.push('- [ ] 每个页面 P0 数量 = 0（含图像层差异区域里的 P0）');
  L.push('- [ ] 每个页面综合还原分 ≥ 85' + (nocmpPages.length || pixelPages.length ? '（仅元素级已比对页；无设计稿页与图像层页无此项）' : ''));
  if (pixelPages.length) {
    L.push('- [ ] 图像层对照页：图像一致度 ≥ 85% 且无 P0 差异区域');
    const domTooPages = pixelPages.filter((p) => p.pg.px.implHasDom).length;
    if (domTooPages) L.push('- [ ] 其中 ' + domTooPages + ' 页（设计源是图片）还要把并列的单侧结构问题一并修掉');
  }
  if (nocmpPages.length) L.push('- [ ] 补上设计稿后重跑，给无设计稿的 ' + nocmpPages.length + ' 个页面拿到还原度结论');
  if (pixelPages.length) L.push('- [ ] （可选）把设计源换成 HTML 原型 / Figma / MasterGo DSL 后重跑，拿到元素级「设计值 ↔ 实现值」');
  L.push('- [ ] 未引入新的 P1 问题');
  L.push('');
  return L.join('\n');
}

/* ---------------- main ---------------- */

function main() {
  const a = parseArgs(process.argv.slice(2));
  const outHtml = path.resolve(a.out || '.uireview/report.html');
  const dir = path.dirname(outHtml);
  const inline = !(a['link-images'] === true || a['link-images'] === 'true');
  const readJson = (abs) => (abs && existsSync(abs) ? JSON.parse(readFileSync(abs, 'utf8')) : null);

  let paged = null;
  let missed = [];
  let discovered = [];
  let unverified = a['coverage-unverified'] === true || a['coverage-unverified'] === 'true';

  if (a.pages && a.pages !== true) {
    // 多页模式：清单由 review-multi.mjs 产出，每页一个产物目录
    const mf = JSON.parse(readFileSync(path.resolve(a.pages), 'utf8'));
    missed = mf.failed || [];
    // discovered = 发现阶段认定的「应审视图全集」；它可能比 pages+failed 更大（有视图被静默丢掉）
    discovered = Array.isArray(mf.discovered) && mf.discovered.length
      ? mf.discovered
      : (Array.isArray(mf.pages) ? mf.pages.map((p) => ({ name: p.name, viewport: p.viewport, click: p.click || null })) : []);
    paged = (mf.pages || []).map((pg) => {
      const pdir = path.resolve(pg.dir);
      return {
        name: pg.name, viewport: pg.viewport, hasDesign: !!pg.hasDesign, click: pg.click || null,
        target: pg.target || null,
        data: readJson(path.join(pdir, 'issues.json')),
        capture: readJson(path.join(pdir, 'capture.json')),
        align: readJson(path.join(pdir, 'align.json')),
        design: readJson(path.join(pdir, 'design.json')),
        dir: pdir,
      };
    }).filter((p) => p.data && p.capture);
    if (!paged.length) { console.error('✗ pages 清单里没有可用的数据集（缺 issues.json / capture.json）'); process.exit(1); }
  } else {
    if (!a.issues || !a.capture) {
      console.error('用法: node report.mjs --pages <pages.json> --out report.html');
      console.error('   或: node report.mjs --issues issues.json --capture capture.json [--design design.json] [--align align.json] --out report.html');
      process.exit(1);
    }
    paged = [{
      name: null,
      data: readJson(path.resolve(a.issues)),
      capture: readJson(path.resolve(a.capture)),
      align: readJson(a.align ? path.resolve(a.align) : null),
      design: readJson(a.design ? path.resolve(a.design) : null),
      dir,
    }];
  }

  for (const p of paged) p.ctx = { capture: p.capture, align: p.align, design: p.design, dir: p.dir, inline };

  // 统一 Tab 形态：1 页 = 1 个 Tab，N 页 = N 个 Tab。
  // 不再对单页走另一套纵向版式 —— 用户不必记两种报告长什么样，Tab 数恒等于页面数。
  // ⚠ 但「发现多于 1 个视图」时也必须走多页版式：否则一个 6 视图应用只审出 1 页时，
  //   报告会退回单页形态、连覆盖声明都印不出来 —— 恰好是最需要它的时候它消失了。
  const multi = paged.length > 1 || discovered.length > 1;
  const target = paged[0].capture.meta.target;
  writeFileSync(outHtml, composeMulti(paged, { target, missed, discovered, unverified }));

  // 整改任务书：多页按页面分章；单页用扁平版（对 AI 更直接）
  const fixPath = path.join(dir, 'fix-task.md');
  let fixMd = multi
    ? buildFixTaskMulti(paged, { missed, discovered })
    : buildFixTask(paged[0].data, paged[0].ctx);
  /* 单页路径下发现阶段没跑成 → 整改任务书也要带上同一条声明。
     否则「只审了 1 个入口」会被执行者读成「这就是全部」，改完就以为收工了。 */
  if (unverified && !multi) {
    fixMd = fixMd.replace(/^---\n/, '---\ncoverage_complete: unknown  # ⚠ 未做视图发现，无法确认是否还有其他视图（菜单/Tab/弹层）\n') +
      '\n> ⚠ **视图覆盖未经验证**：本次只审计了单一入口，未做视图发现。' +
      '无法确认该文件 / 站点是否还有其他视图（菜单 / Tab / 弹层）—— ' +
      '**「未发现」不等于「不存在」**，本任务书不能当作「该页面全部问题」。' +
      '请排查发现阶段失败原因后重跑；确认是单页应用则用 `--single` 显式声明。\n';
  }
  writeFileSync(fixPath, fixMd);

  // report.md 不再是默认产物（验收报告看 html、整改看 fix-task.md 即可）
  // 多页时必须逐页拼接 —— 只写第 1 页会让「留档版」静默丢掉其余页面
  if (a['also-md-report'] === true || a['also-md-report'] === 'true') {
    const md = multi
      ? buildMdMulti(paged, { missed })
      : buildMd(paged[0].data, { capture: paged[0].capture, align: paged[0].align });
    writeFileSync(path.join(dir, 'report.md'), md);
  }
  const legacy = path.join(dir, 'fix-prompt.md');
  if (existsSync(legacy)) { try { unlinkSync(legacy); } catch {} }

  const sizeMb = (Buffer.byteLength(readFileSync(outHtml)) / 1048576).toFixed(1);
  console.error(`  ✓ 报告已生成（${paged.length} 页 / ${paged.length} 个 Tab，${sizeMb}MB，图片${inline ? '已内嵌' : '外链'}）`);
  console.error('  ✓ 整改任务书：' + fixPath);
  console.log(outHtml);
}

main();
