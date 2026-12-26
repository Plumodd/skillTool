#!/usr/bin/env node
/**
 * 设计侧接入：图片 / 压缩包 / Figma URL / MasterGo DSL / HTML 原型 / 墨刀 → 统一 design.json
 *
 * 统一中间表示与 capture.mjs 的 element 结构一致，让下游 align/detect 无需区分来源。
 * 档位：S = 有结构化图层/DOM；A = 有图 + 由视觉模型补全区域；B = 只有图。
 *
 * 用法:
 *   node ingest.mjs --source ./设计稿.png --out .uireview/design.json
 *   node ingest.mjs --source "https://cdn.x.com/design.png" --out .uireview/design.json   # 设计图直链
 *   node ingest.mjs --source ./设计稿.zip --out .uireview/design.json
 *   node ingest.mjs --source ./原型.html --out .uireview/design.json
 *   node ingest.mjs --source "https://www.figma.com/design/KEY/Name?node-id=12-34" --token $FIGMA_TOKEN
 *   node ingest.mjs --source ./mastergo-dsl.json --out .uireview/design.json
 *   node ingest.mjs --source ./预览板.html --frame pc --width 1440 --height 900 --out .uireview/design.json
 */

import { mkdirSync, writeFileSync, readFileSync, existsSync, statSync, readdirSync, copyFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { collectAt } from './capture.mjs';
import { extractPalette } from './lib/palette.mjs';
import { ensureImageDeps } from './lib/deps.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const IMG_EXT = new Set(['.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.avif']);

/**
 * 设计工具网页版：页面 DOM 是「工具本身」（编辑器画布/面板），不是设计稿，
 * 一律降级为纯截图 + 视觉模型识别，不能拿它的 DOM 当设计元素去比对。
 * Ardot（<DESIGN_TOOL_HOST>）同样没有公开只读 API，属于此类。
 */
const DESIGN_EDITOR_HOSTS = /modao|mockingbot|js\.design|pixso|mastergo|lanhu|damao|framer|ardot\.tencent\.com|ardot\./i;

/**
 * 登录墙兜底：设计 URL 打不开（需登录）时会被重定向到登录页。若不拦住，就会把「实现」
 * 静默地对着登录页做比对，结论全废。
 * 主判据 = 导航后的最终 URL 落到登录路径（最可靠）；
 * 兜底判据 = 页面几乎没内容且文案全是「登录/扫码/授权」。
 */
const LOGIN_HINT = /登录|登陆|扫码|请先|授权|sign\s?in|log\s?in|login/i;
function looksLikeLoginWall(v) {
  const href = String(v.href || '');
  if (/[/.](login|log-in|signin|sign-in|sso|passport|oauth|auth)\b/i.test(href)) return true;
  const els = v.elements || [];
  if (!els.length || els.length > 60) return false;
  const text = els.map((e) => e.text || '').join(' ');
  return LOGIN_HINT.test(href + ' ' + String(v.title || '') + ' ' + text);
}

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

/* ---------------- Figma ---------------- */

function figColor(c, alpha) {
  if (!c) return null;
  const a = alpha == null ? (c.a == null ? 1 : c.a) : alpha;
  const rgb = [c.r, c.g, c.b].map((v) => Math.round(v * 255)).join(', ');
  return a >= 0.999 ? `rgb(${rgb})` : `rgba(${rgb}, ${Math.round(a * 100) / 100})`;
}

function parseFigmaUrl(u) {
  const m = String(u).match(/figma\.com\/(?:design|file|proto)\/([A-Za-z0-9_-]+)/);
  if (!m) return null;
  const nm = String(u).match(/[?&]node-id=([0-9]+[-:][0-9]+)/);
  return { fileKey: m[1], nodeId: nm ? nm[1].replace('-', ':') : null };
}

const FIGMA_TYPE = {
  TEXT: 'text', RECTANGLE: 'container', FRAME: 'container', GROUP: 'container',
  COMPONENT: 'container', INSTANCE: 'container', VECTOR: 'image', ELLIPSE: 'image',
  LINE: 'container', BOOLEAN_OPERATION: 'image',
};

function figmaToElements(node, origin, out, depth = 0) {
  if (!node || depth > 14) return;
  const bb = node.absoluteBoundingBox;
  if (bb && node.visible !== false) {
    const st = node.style || {};
    const solid = (node.fills || []).find((f) => f.type === 'SOLID' && f.visible !== false);
    const stroke = (node.strokes || []).find((s) => s.type === 'SOLID' && s.visible !== false);
    const radii = node.rectangleCornerRadii || null;
    const cr = node.cornerRadius;
    const shadow = (node.effects || []).find((e) => e.type === 'DROP_SHADOW' && e.visible !== false);
    const isText = node.type === 'TEXT';
    out.push({
      id: 'd' + out.length,
      selector: '#' + String(node.id).replace(/[:/]/g, '_'),
      tag: String(node.type).toLowerCase(),
      type: FIGMA_TYPE[node.type] || 'container',
      text: (node.characters || '').slice(0, 160),
      name: node.name || '',
      rect: {
        x: Math.round(bb.x - origin.x),
        y: Math.round(bb.y - origin.y),
        w: Math.round(bb.width),
        h: Math.round(bb.height),
      },
      styles: {
        color: isText ? figColor(solid && solid.color) : null,
        backgroundColor: isText ? null : figColor(solid && solid.color),
        fontSize: st.fontSize || null,
        fontWeight: st.fontWeight || null,
        fontFamily: st.fontFamily || null,
        letterSpacing: st.letterSpacing || 0,
        lineHeight: st.lineHeightPx || null,
        textAlign: (st.textAlignHorizontal || '').toLowerCase(),
        radiusTL: radii ? radii[0] : (cr || 0), radiusTR: radii ? radii[1] : (cr || 0),
        radiusBR: radii ? radii[2] : (cr || 0), radiusBL: radii ? radii[3] : (cr || 0),
        borderTopWidth: stroke ? (node.strokeWeight || 1) : 0,
        borderTopColor: figColor(stroke && stroke.color),
        borderTopStyle: stroke ? 'solid' : 'none',
        paddingTop: node.paddingTop || 0, paddingRight: node.paddingRight || 0,
        paddingBottom: node.paddingBottom || 0, paddingLeft: node.paddingLeft || 0,
        gap: node.itemSpacing || 0,
        boxShadow: shadow ? 'drop' : 'none',
        opacity: node.opacity == null ? 1 : node.opacity,
        display: 'flex',
        position: 'static',
      },
      flags: { visible: true, hidden: false, clippedX: false, clippedY: false, ellipsis: false },
      estimated: false,
      source: 'figma',
    });
  }
  for (const c of node.children || []) figmaToElements(c, origin, out, depth + 1);
}

async function fetchFigma(url, token, outdir) {
  const parsed = parseFigmaUrl(url);
  if (!parsed) throw new Error('无法解析 Figma URL');
  if (!token) throw new Error('Figma 需要 access token：--token <FIGMA_TOKEN> 或设置环境变量 FIGMA_TOKEN');
  const endpoint = parsed.nodeId
    ? `https://api.figma.com/v1/files/${parsed.fileKey}/nodes?ids=${encodeURIComponent(parsed.nodeId)}`
    : `https://api.figma.com/v1/files/${parsed.fileKey}?depth=3`;
  const res = await fetch(endpoint, { headers: { 'X-Figma-Token': token } });
  if (!res.ok) throw new Error(`Figma API ${res.status} ${res.statusText}`);
  const json = await res.json();
  const roots = parsed.nodeId ? Object.values(json.nodes || {}) : [json];
  const elements = [];
  for (const r of roots) {
    const doc = r.document || r;
    const origin = doc.absoluteBoundingBox || { x: 0, y: 0 };
    figmaToElements(doc, origin, elements);
  }
  let images = [];
  try {
    const ids = parsed.nodeId ? parsed.nodeId : (json.document?.children?.[0]?.id || null);
    if (ids) {
      const ir = await fetch(`https://api.figma.com/v1/images/${parsed.fileKey}?ids=${encodeURIComponent(ids)}&format=png&scale=2`, {
        headers: { 'X-Figma-Token': token },
      });
      const ij = await ir.json();
      for (const [k, u] of Object.entries(ij.images || {})) {
        if (!u) continue;
        const f = path.join(outdir, `figma-${String(k).replace(':', '_')}.png`);
        const bin = Buffer.from(await (await fetch(u)).arrayBuffer());
        writeFileSync(f, bin);
        images.push(f);
      }
    }
  } catch {}
  return { elements, images };
}

/* ---------------- 本地文件 ---------------- */

function unzipTo(zipPath, destDir) {
  mkdirSync(destDir, { recursive: true });
  const r = spawnSync('unzip', ['-o', '-q', zipPath, '-d', destDir], { encoding: 'utf8' });
  if (r.status !== 0) {
    const r2 = spawnSync('ditto', ['-x', '-k', zipPath, destDir], { encoding: 'utf8' });
    if (r2.status !== 0) throw new Error('解压失败，请手动解压后传入文件夹路径（需要 unzip 或 ditto）');
  }
  return destDir;
}

/**
 * 设计图直链判定。
 * 关键：图片直链（.../design.png）**不能当网页采集** —— 否则浏览器渲染出的
 * `<img>` 页只有一两个无意义元素，会被误判成「A 档在线原型」，还会跳过视觉模型补全，
 * 最终拿垃圾 DOM 去和实现比对。这里必须先识别成「只有图」(B 档)。
 */
const IMG_URL_RE = /\.(png|jpe?g|webp|bmp|gif|avif|svg)(?:[?#]|$)/i;
async function urlIsImage(u) {
  if (IMG_URL_RE.test(u)) return true;
  try {
    const r = await fetch(u, { method: 'HEAD', redirect: 'follow', signal: AbortSignal.timeout(8000) });
    return /^image\//i.test(String(r.headers.get('content-type') || ''));
  } catch { return false; }
}

async function downloadTo(u, dest) {
  const r = await fetch(u, { redirect: 'follow', signal: AbortSignal.timeout(30000) });
  if (!r.ok) throw new Error(`下载设计图失败：HTTP ${r.status} ${u}`);
  const buf = Buffer.from(await r.arrayBuffer());
  if (!buf.length) throw new Error(`下载设计图内容为空：${u}`);
  writeFileSync(dest, buf);
  return dest;
}

function collectImages(p) {
  const abs = path.resolve(p);
  if (!existsSync(abs)) throw new Error(`路径不存在: ${p}`);
  if (statSync(abs).isDirectory()) {
    const list = [];
    (function walk(d) {
      for (const f of readdirSync(d).sort()) {
        const fp = path.join(d, f);
        if (statSync(fp).isDirectory()) { if (!f.startsWith('.')) walk(fp); }
        else if (IMG_EXT.has(path.extname(f).toLowerCase())) list.push(fp);
      }
    })(abs);
    return list;
  }
  if (IMG_EXT.has(path.extname(abs).toLowerCase())) return [abs];
  throw new Error(`不是图片或文件夹: ${p}`);
}

/* ---------------- 设计预览板：抽取 1:1 帧 ---------------- */

/**
 * 设计交付里常见一种「预览板」HTML：把设计帧塞进缩略卡片里展示，并给帧加了
 * transform:scale(.52) 之类的缩放，外面还套着 board/item/slot 包装。
 * 直接采集这种页面，拿到的是缩小后的坐标（误差随缩放放大），必须先把帧提出来。
 *
 * 返回一个独立、与原设计同像素、无缩放的设计帧 HTML。
 */
function extractFrame(html, frameClass, W, H, index = 1) {
  // 按 class **分词**精确匹配帧容器。不能用 \b${cls}\b：`\bpc\b` 同样会命中
  // `slot-pc`，导致抽到外层缩略槽（尺寸/缩放都不对，且被 reset 的 display:none 命中）。
  const tagRe = /<div\b([^>]*)>/gi;
  let open = null, found = 0;
  for (let t; (t = tagRe.exec(html)); ) {
    const cm = /\bclass\s*=\s*"([^"]*)"/i.exec(t[1]);
    if (!cm) continue;
    if (!cm[1].trim().split(/\s+/).includes(frameClass)) continue;
    if (++found === index) { open = { index: t.index, text: t[0] }; break; }
  }
  if (!open) {
    throw new Error(index > 1
      ? `本次只找到 ${found} 个 class 含 "${frameClass}" 的帧容器，取不到第 ${index} 个；请核对 --frame 的序号`
      : `未找到 class 含 "${frameClass}" 的帧容器；请用 --frame 指定帧容器的类名（同 class 多帧可用 "pc#2" 取第 2 个）`);
  }
  const innerStart = open.index + open.text.length;

  // 平衡 div 计数找到该帧的闭合标签
  const TAG = /<div\b[^>]*>|<\/div>/gi;
  TAG.lastIndex = innerStart;
  let depth = 1, innerEnd = -1;
  for (let t; (t = TAG.exec(html)); ) {
    if (t[0][1] === '/') depth--; else depth++;
    if (depth === 0) { innerEnd = t.index; break; }
  }
  if (innerEnd < 0) throw new Error('设计帧 div 未闭合，无法提取');

  // 只保留 <body> 到首个页面外壳（.page-head / .board）之间的内容：正好是
  // <svg> sprite（帧内 <use href="#i-*"> 图标依赖它）。必须剔掉 .page-head，
  // 否则预览板自己的标题/说明会占位，把设计帧整体下推（实测 172px）导致坐标错位。
  const bodyM = /<body\b[^>]*>/i.exec(html);
  const bodyEnd = bodyM ? bodyM.index + bodyM[0].length : 0;
  const chrome = [
    html.search(/<div\s+class="[^"]*\bpage-head\b[^"]*"/i),
    html.search(/<div\s+class="[^"]*\bboard\b[^"]*"/i),
  ].filter((i) => i >= 0);
  const cutAt = chrome.length && Math.min(...chrome) < open.index ? Math.min(...chrome) : open.index;
  const head = html.slice(0, bodyEnd);
  const sprite = html.slice(bodyEnd, cutAt);
  const inner = html.slice(innerStart, innerEnd);

  const reset = `
<style id="uir-frame-reset">
  html,body{margin:0!important;padding:0!important;width:${W}px!important;height:${H}px!important;overflow:hidden!important}
  .${frameClass}{position:static!important;transform:none!important;top:auto!important;left:auto!important;
    width:${W}px!important;height:${H}px!important;margin:0!important;overflow:hidden!important}
  .page-head,.board,.item,.slot-pc,.slot-mobile{display:none!important}
</style>
`;
  return head + sprite + reset + `<div class="${frameClass}">` + inner + '</div></body></html>';
}

/* ---------------- VLM 任务生成 ---------------- */

function buildVlmTask(images, outFile, palette) {
  const tpl = path.join(__dirname, '..', 'references', 'design-vision-task.md');
  let body = existsSync(tpl) ? readFileSync(tpl, 'utf8') : '# 设计图区域识别任务\n\n{{IMAGES}}\n\n{{SCHEMA}}';
  body = body
    .replace('{{IMAGES}}', images.map((p, i) => `${i + 1}. \`${p}\``).join('\n'))
    .replace('{{OUT}}', outFile);
  if (palette && palette.length) {
    body += '\n\n## 设计图主色板（脚本从图片确定性提取，填写颜色时请优先取用）\n\n';
    body += '| 色值 | 占比 |\n|---|---|\n';
    body += palette.map((c) => `| \`${c.hex}\` | ${c.pct.toFixed(1)}% |`).join('\n');
    body += '\n\n> 颜色请优先从以上色板取用，不要凭感觉编造色值；其余属性按图估计并标 estimated:true。\n';
  }
  writeFileSync(outFile, body);
  return outFile;
}

/* ---------------- 主流程 ---------------- */

async function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.source) {
    console.error('用法: node ingest.mjs --source <图片|文件夹|zip|html|figma-url|dsl.json> [--out design.json] [--token <token>] [--width 1440] [--height 900] [--frame <帧容器类名[#序号]>] [--cookie "k=v"]');
    process.exit(1);
  }
  const out = path.resolve(a.out || path.join(a.outdir || '.uireview', 'design.json'));
  const outdir = path.dirname(out);
  mkdirSync(outdir, { recursive: true });
  const src = String(a.source);
  const token = a.token || process.env.FIGMA_TOKEN || process.env.MG_MCP_TOKEN || null;

  let result = null;

  if (/figma\.com/i.test(src) && /^https?:/i.test(src)) {
    const { elements, images } = await fetchFigma(src, token, outdir);
    result = { kind: 'figma', tier: 'S', elements, images, estimated: false };
    console.error(`  ✓ Figma 图层树：${elements.length} 个节点，导出 ${images.length} 张图`);
  } else if (/\.html?$/i.test(src) || /^file:\/\//i.test(src) || (existsSync(src) && statSync(src).isFile() && /\.html?$/i.test(src))) {
    let file = path.resolve(src);
    if (a.frame) {
      // 设计预览板（缩略展示页）→ 先抽成 1:1 设计帧再采集，否则拿到的是被 scale 缩过的坐标。
      // 支持 "pc" 取第一个、'pc#2' 取第 2 个同 class 帧（预览板常把多帧放同一 class）。
      const raw = String(a.frame).replace(/^\./, '');
      const im = /^(.*?)#(\d+)$/.exec(raw);
      const frameClass = im ? im[1] : raw;
      const frameIndex = im ? Math.max(1, Number(im[2])) : 1;
      file = path.join(outdir, 'design-frame.html');
      writeFileSync(file, extractFrame(readFileSync(path.resolve(src), 'utf8'), frameClass,
        Number(a.width) || 1440, Number(a.height) || 900, frameIndex));
      console.error(`  ✓ 已从预览板抽取 1:1 设计帧 .${frameClass}${frameIndex > 1 ? ` #${frameIndex}` : ''} → ${path.basename(file)}（${Number(a.width) || 1440}×${Number(a.height) || 900}）`);
    }
    const v = await collectAt('file://' + file,
      Number(a.width) || 1440, Number(a.height) || 900,
      { scale: Number(a.scale) || 1, wait: Number(a.wait) || 500, outdir, shotName: 'design-shot.png', cookie: null, full: true });
    result = { kind: 'html', tier: 'S', elements: v.elements.map((e) => ({ ...e, estimated: false, source: 'html' })), images: [v.full || v.shot], estimated: false };
    console.error(`  ✓ HTML 原型 DOM：${result.elements.length} 个元素`);
  } else if (/\.json$/i.test(src) && existsSync(src)) {
    const raw = JSON.parse(readFileSync(src, 'utf8'));
    const doc = raw.document || raw.dsl || raw.node || raw;
    const elements = [];
    const origin = (doc.absoluteBoundingBox || doc.boundingBox || { x: 0, y: 0 });
    const originX = origin.x || 0, originY = origin.y || 0;
    (function conv(node, depth) {
      if (!node || depth > 14) return;
      const bb = node.absoluteBoundingBox || node.boundingBox || node.frame || node.rect;
      if (bb && (bb.width || bb.w)) {
        const w = bb.width || bb.w, h = bb.height || bb.h;
        const st = node.style || node.textStyle || {};
        elements.push({
          id: 'd' + elements.length,
          selector: '#' + String(node.id || node.name || 'node').replace(/[\s:/]+/g, '_'),
          tag: String(node.type || 'frame').toLowerCase(),
          type: /text/i.test(node.type || '') ? 'text' : 'container',
          text: (node.characters || node.text || '').slice(0, 160),
          name: node.name || '',
          rect: { x: Math.round((bb.x || 0) - originX), y: Math.round((bb.y || 0) - originY), w: Math.round(w), h: Math.round(h) },
          styles: {
            color: figColor(node.fills?.[0]?.color ?? st.color),
            backgroundColor: figColor(node.fills?.[0]?.color),
            fontSize: st.fontSize || node.fontSize || null,
            fontWeight: st.fontWeight || null, fontFamily: st.fontFamily || null,
            radiusTL: node.cornerRadius || node.radius || 0, radiusTR: node.cornerRadius || node.radius || 0,
            radiusBR: node.cornerRadius || node.radius || 0, radiusBL: node.cornerRadius || node.radius || 0,
            borderTopWidth: node.strokeWeight || 0,
            paddingTop: node.paddingTop || 0, paddingRight: node.paddingRight || 0,
            paddingBottom: node.paddingBottom || 0, paddingLeft: node.paddingLeft || 0,
            gap: node.itemSpacing || 0, boxShadow: 'none', opacity: 1,
          },
          flags: { visible: true, hidden: false, clippedX: false, clippedY: false },
          estimated: false, source: 'dsl',
        });
      }
      for (const c of node.children || node.layers || []) conv(c, depth + 1);
    })(doc, 0);
    result = { kind: 'dsl', tier: 'S', elements, images: [], estimated: false };
    console.error(`  ✓ DSL 图层：${elements.length} 个节点`);
  } else if (/\.zip$/i.test(src)) {
    const dest = path.join(outdir, 'design-unzipped');
    unzipTo(path.resolve(src), dest);
    const images = collectImages(dest);
    result = { kind: 'zip', tier: 'B', elements: [], images, estimated: true };
    console.error(`  ✓ 压缩包解压：${images.length} 张设计图（需视觉模型补全区域）`);
  } else if (/^https?:/i.test(src) && await urlIsImage(src)) {
    // 设计图直链：先下载成文件，再按「只有图」走 B 档 + 视觉识别任务
    const em = new URL(src).pathname.match(/\.(png|jpe?g|webp|bmp|gif|avif)$/i);
    const dest = path.join(outdir, 'design-url' + (em ? em[0].toLowerCase() : '.png'));
    await downloadTo(src, dest);
    const images = collectImages(dest);
    result = { kind: 'image-url', tier: 'B', elements: [], images, estimated: true };
    console.error(`  ✓ 设计图直链：已下载 ${images.length} 张 → ${path.basename(dest)}（需视觉模型补全区域）`);
  } else if (/^https?:/i.test(src)) {
    const v = await collectAt(src, Number(a.width) || 1440, Number(a.height) || 900,
      { scale: Number(a.scale) || 1, wait: Number(a.wait) || 2500, outdir, shotName: 'design-shot.png', cookie: a.cookie, full: true });
    if (looksLikeLoginWall(v) && !a.cookie) {
      throw new Error(
        `设计源 URL 落到登录页（${v.href || src}），拿不到设计稿：该平台需要登录态或没有公开只读接口。\n` +
        '  → 请在设计工具里导出 PNG / DSL 后再传（Figma 可用 --token 走官方 API）；\n' +
        '  → 若有分享链接或登录态，可加 --cookie "k=v; k2=v2" 重试。');
    }
    const shot = v.full || v.shot;
    if (DESIGN_EDITOR_HOSTS.test(src)) {
      // 设计工具的编辑器页面 DOM 是「工具自身」而非设计稿，不能当设计元素比对，
      // 一律降级为截图 + 视觉模型识别（与 image/zip 一致）。
      result = { kind: 'url-shot', tier: 'B', elements: [], images: [shot], estimated: true };
      console.error('  ⚠ 该设计平台无公开只读 API，已降级为纯截图模式（DOM 为该平台编辑器自身，不作为设计元素）');
      console.error('  ✓ 设计 URL 截图完成（需视觉模型补全区域；需登录态请加 --cookie）');
    } else {
      // 其它在线原型：远端 DOM 仍可作为参考，但坐标为远端渲染，标注为估计值
      result = { kind: 'url-proto', tier: 'A', elements: v.elements.map((e) => ({ ...e, estimated: true, source: 'url' })), images: [shot], estimated: true };
      console.error(`  ✓ 在线原型 DOM：${v.elements.length} 个元素（视为估计值）`);
    }
  } else {
    const images = collectImages(src);
    result = { kind: 'image', tier: 'B', elements: [], images, estimated: true };
    console.error(`  ✓ 设计图：${images.length} 张（需视觉模型补全区域）`);
  }

  result.source = src;
  result.generatedAt = new Date().toISOString();
  if (!result.elements.length && result.images.length) {
    let palette = null;
    try {
      const deps = await ensureImageDeps(); // 首次会安装 pngjs；离线时返回 null，静默跳过
      if (deps && deps.PNG && result.images[0]) {
        const pal = await extractPalette(result.images[0], 8, deps);
        if (pal && Array.isArray(pal.palette) && pal.palette.length) palette = pal.palette;
      }
    } catch {}
    if (palette) result.palette = palette;
    result.vlmTask = buildVlmTask(result.images, path.join(outdir, 'design-vision-task.md'), palette);
    console.error(`  → 已生成视觉识别任务：${result.vlmTask}${palette ? `（含 ${palette.length} 个主色参考）` : ''}`);
  }
  writeFileSync(out, JSON.stringify(result, null, 2));
  console.log(out);
}

main().catch((e) => { console.error('✗ ingest 失败:', e.message); process.exit(1); });
