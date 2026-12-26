#!/usr/bin/env node
/**
 * 多页验收编排（完全由清单驱动，不写死任何页面）
 *
 * 覆盖两类形态，同一个清单结构表达：
 *   A. SPA 多视图 —— 同一个 URL，靠点击切视图 / 开弹层。用 click 字段，共用顶层 target。
 *   B. 传统多页站 —— 每个页面是独立 URL。用每页自己的 target 字段（顶层 target 可省略）。
 * 两者可混用：某页既可先 target 跳转、再 click 打开弹层。
 *
 * 页面数量 = manifest.pages 的条数。用户给 3 页就测 3 页，给 14 页就测 14 页，脚本不做任何假设。
 * 每页跑一遍 capture→ingest→align→detect，最后合并成 **一份** report.html 与 **一份** fix-task.md。
 *
 * 用法:
 *   node review-multi.mjs --manifest pages.json [--outdir .uireview] [--keep-all] [--fresh] [--only 1,3]
 *     [--also-md-report 额外产出逐页拼接的 report.md] [--link-images 报告图片改外链不内嵌]
 *
 * manifest（pages.json）:
 * {
 *   "target": "/abs/site/index.html",        // A 类必填；B 类可省略（各页自带 target）
 *   "height": 900,
 *   "wait": 800,
 *   "pages": [
 *     // A 类：同一页面的不同视图 / 弹层
 *     { "name": "PC · 工作台", "viewport": 1440, "design": "/abs/design-pc.html", "designWidth": 1440, "designHeight": 900 },
 *     { "name": "PC · 任务管理", "viewport": 1440, "click": "[data-view=todo]", "design": "/abs/pc-todo.html", "frame": "pc" },
 *     { "name": "PC · 新建任务弹窗", "viewport": 1440, "click": "[data-new]", "design": "/abs/pc-modal.html", "frame": "pc" },
 *     // B 类：独立 URL 的多个页面
 *     { "name": "订单列表", "target": "orders.html",   "viewport": 1280 },
 *     { "name": "设置",     "target": "../site/settings.html", "viewport": 1280, "design": "/abs/settings.png" }
 *   ]
 * }
 *   · target       —— 该页目标（URL / 绝对路径；相对路径按**清单所在目录**解析）。不传则用顶层 target
 *   · click        —— 快照前点击的选择器（切视图 / 开弹窗）；不传则用页面初始状态
 *   · design       —— 设计源（图片 / HTML 原型 / 预览板 / DSL / Figma URL）；不传则只做单侧结构检测
 *   · frame        —— 设计源是「缩略预览板」时，指定 1:1 帧容器的类名（如 pc / mobile）
 *   · designWidth/Height —— 设计帧像素，默认取 viewport / height
 *   · height       —— 本页快照高度，覆盖顶层 height
 *
 * 健壮性（一次点挂不再毁掉整轮）:
 *   · 每个子步骤失败自动重试（默认 1 次），仍失败只标记本页失败并继续跑后面的页面
 *   · 每页结束立即落盘 .parts/run.log，终端被截断也不丢进度
 *   · 重跑时若某页产物已齐全**且指纹一致**则直接复用（断点续跑）；要强制重算加 --fresh
 *   · 指纹包含 target/click/视口/高度/设计源 —— 改了清单不会拿到旧结论
 *   · 失败页会写进报告首页的告警区，绝不静默漏页
 *   · 收尾清理失败只降级为警告，不影响「报告已生成」的结论
 */

import { spawnSync } from 'node:child_process';
import { mkdirSync, existsSync, readFileSync, writeFileSync, rmSync, readdirSync, appendFileSync, realpathSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
/** 同步小睡，用于重试前的退避（不阻塞事件循环以外的任何东西） */
const sleepSync = (ms) => { try { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms); } catch {} };

// 子进程输出先落盘再回显：终端被 `| tail` 截断也不丢进度
let LOG_FILE = null;
function log(msg) {
  const line = String(msg);
  process.stderr.write(line + '\n');
  if (LOG_FILE) { try { appendFileSync(LOG_FILE, line + '\n'); } catch {} }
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

function parseList(v) {
  if (v == null || v === true) return null;
  const out = String(v).split(',').map((s) => Number(String(s).trim())).filter((n) => Number.isFinite(n) && n > 0);
  return out.length ? out : null;
}

/**
 * 跑一个子步骤，失败自动重试。
 * 子进程 stderr 会被收下来写进日志（避免终端截断导致「不知道为什么挂」）。
 */
function runStep(script, args, { attempts = 2, tag = script } = {}) {
  const p = path.join(__dirname, script);
  let last = '';
  for (let i = 1; i <= attempts; i++) {
    const r = spawnSync(process.execPath, [p, ...args], { encoding: 'utf8', stdio: ['inherit', 'pipe', 'pipe'] });
    const err = (r.stderr || '').trim();
    if (err) log(err.split('\n').map((l) => '  │ ' + l).join('\n'));
    if (r.status === 0) {
      if (i > 1) log(`  ↻ ${tag} 第 ${i} 次尝试成功`);
      return (r.stdout || '').trim();
    }
    last = err || `退出码 ${r.status}`;
    if (i < attempts) { log(`  ⚠ ${tag} 失败（${last.split('\n').pop()}），1.2s 后重试…`); sleepSync(1200); }
  }
  throw new Error(`${tag} 连续 ${attempts} 次失败：${last.split('\n').pop()}`);
}

/** idx 为 0 基序号，输出 01- / 02- … */
const dirSlug = (name, idx) =>
  String(idx + 1).padStart(2, '0') + '-' + String(name).replace(/[^\w\u4e00-\u9fa5-]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 28);

/** 只清理「本次运行自己生成」的中间产物，绝不递归删目录之外的任何东西 */
const INTERMEDIATES = [
  'capture.json', 'design.json', 'align.json', 'issues.json',
  'report.md', 'fix-prompt.md', 'design-frame.html', 'design-vision-task.md',
];
const INTERMEDIATE_RE = [/^shot-\d+(-full)?\.png$/, /^design-shot(-full)?\.png$/, /^capture-\d+\.json$/];

/**
 * 清理是**尽力而为**：任何删除失败（沙箱拦截 / 文件被占用 / 权限）都只降级为警告，
 * 绝不能把「报告已生成」的一轮误判为失败。
 */
function cleanup(outdir, partsDir) {
  // 安全闸：只在「确实有 report.html」且 outdir 不是文件系统根时清理
  try {
    if (!existsSync(path.join(outdir, 'report.html'))) return false;
    if (path.parse(outdir).root === outdir) return false;
  } catch { return false; }

  let ok = true;
  try { rmSync(partsDir, { recursive: true, force: true }); } catch (e) { ok = false; log('  ⚠ 中间产物目录未能删除（' + (e.code || e.message) + '），可手动清理：' + partsDir); }
  try {
    for (const f of readdirSync(outdir)) {
      const abs = path.join(outdir, f);
      const hit = INTERMEDIATES.includes(f) || INTERMEDIATE_RE.some((re) => re.test(f));
      if (hit) { try { rmSync(abs, { force: true }); } catch { ok = false; } }
    }
  } catch (e) { ok = false; log('  ⚠ 扫描产物目录失败：' + (e.code || e.message)); }
  return ok;
}

/** 页面产物目录里已有完整结果、**且指纹与当前清单一致** → 断点续跑可直接复用 */
function reuseIfDone(dir, fp) {
  for (const f of ['capture.json', 'issues.json', 'done.json']) {
    if (!existsSync(path.join(dir, f))) return null;
  }
  try {
    const done = JSON.parse(readFileSync(path.join(dir, 'done.json'), 'utf8'));
    // 指纹不匹配（换了 target / click / 视口 / 设计源）说明缓存已过期，必须重算，
    // 否则改了清单却拿到旧结论 —— 静默的假结果比报错危险得多。
    if (done.fp !== fp) return null;
    const iss = JSON.parse(readFileSync(path.join(dir, 'issues.json'), 'utf8'));
    return { ...done, stats: iss.stats };
  } catch { return null; }
}

/** click 归一化：支持字符串、数组、"A >> B" 链式；返回 {label, args} */
function clickSpec(v) {
  if (v == null || v === true) return { label: null, args: [] };
  const chain = [].concat(v).flatMap((s) => String(s).split(/\s*>>\s*/)).map((s) => s.trim()).filter(Boolean);
  return {
    label: chain.length ? chain.join(' >> ') : null,
    args: chain.flatMap((s) => ['--click', s]),
  };
}

/**
 * 归一化本地绝对路径：解析符号链接（macOS 上 /tmp 与 /private/tmp 是同一个目录的两个名字，
 * 不归一化会让同一页算出两个指纹 → 缓存永远失效）。
 */
function normalizeAbs(p) {
  try {
    const rp = realpathSync.native ? realpathSync.native(p) : realpathSync(p);
    return rp || p;
  } catch { return p; }   // 文件还不存在等情况，保持原样
}

/**
 * 归一化一个 target 字面量。
 * 注意：capture.mjs 只把 http(s) 当 URL，其余一律当**本地路径**处理，
 * 所以 file:// 必须转回本地绝对路径，不能原样传下去。
 */
function normalizeTargetStr(s) {
  if (/^https?:\/\//i.test(s)) return s;
  if (/^file:\/\//i.test(s)) {
    try { return normalizeAbs(decodeURIComponent(new URL(s).pathname)); } catch { return s; }
  }
  if (s.startsWith('#')) return s;
  return normalizeAbs(s.startsWith('/') ? s : path.resolve(s));
}

/**
 * 解析某一页的目标地址。
 *   · pg.target 存在 → 用它（支持 http(s) URL / file:// / 绝对路径 / 相对清单文件的路径）
 *   · 否则回落到顶层 mf.target
 * 多页站（index.html / about.html / ...）靠这个字段表达；SPA 多视图则共用顶层 target。
 */
function resolvePageTarget(pg, mf) {
  const raw = pg.target && pg.target !== true ? String(pg.target) : null;
  if (!raw) return normalizeTargetStr(String(mf.target));
  if (/^https?:\/\//i.test(raw) || raw.startsWith('#')) return raw;
  if (/^file:\/\//i.test(raw)) return normalizeTargetStr(raw);
  if (path.isAbsolute(raw)) return normalizeAbs(raw);
  return normalizeAbs(path.resolve(pg.__base || process.cwd(), raw));   // 相对路径按清单所在目录解析
}

function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.manifest) {
    console.error('用法: node review-multi.mjs --manifest pages.json [--outdir .uireview] [--keep-all] [--fresh] [--only 1,3] [--also-md-report] [--link-images]');    process.exit(1);
  }
  const mf = JSON.parse(readFileSync(path.resolve(a.manifest), 'utf8'));
  if (!Array.isArray(mf.pages) || !mf.pages.length) throw new Error('manifest 需要非空 pages[]');
  if (!mf.target && !mf.pages.some((p) => p && p.target)) {
    throw new Error('manifest 需要顶层 target（SPA 多视图共用），或在每个 page 上分别给 target（多页站）');
  }
  const manifestDir = path.dirname(path.resolve(a.manifest));
  // 相对 target / design 一律按「清单文件所在目录」解析，符合直觉
  for (const pg of mf.pages) { if (pg && typeof pg === 'object') pg.__base = manifestDir; }

  const outdir = path.resolve(a.outdir || mf.outdir || '.uireview');
  const partsDir = path.join(outdir, '.parts');
  mkdirSync(partsDir, { recursive: true });
  LOG_FILE = path.join(partsDir, 'run.log');
  try { writeFileSync(LOG_FILE, `# ui-review 多页运行日志 · ${new Date().toISOString()}\n`); } catch {}

  const fresh = a.fresh === true || a.fresh === 'true';
  const only = parseList(a.only);
  const height = Number(mf.height) || 900;
  const total = mf.pages.length;
  if (only) log(`· 本次仅跑第 ${only.join(', ')} 页（其余复用已有产物）`);

  const pages = [];
  const failed = [];

  mf.pages.forEach((pg, idx) => {
    const no = idx + 1;
    const name = String(pg.name || `页面 ${no}`);
    const vp = Number(pg.viewport) || 1440;
    const dir = path.join(partsDir, dirSlug(name, idx));
    mkdirSync(dir, { recursive: true });

    const pageTarget = resolvePageTarget(pg, mf);
    const ck = clickSpec(pg.click);
    // 缓存指纹：清单里任何会改变采集结果的字段变了都必须重算
    const fp = JSON.stringify([pageTarget, ck.label, vp, pg.height || height, pg.design ? String(pg.design) : null, pg.frame || null]);
    const entry = { name, dir, viewport: vp, target: pageTarget, click: ck.label, fp };

    const skipByOnly = only ? !only.includes(no) : false;
    if (!skipByOnly && !fresh) {
      const cached = reuseIfDone(dir, fp);
      if (cached) {
        log(`── [${no}/${total}] ${name} · ${vp}px · 复用已有产物`);
        pages.push({ ...entry, hasDesign: !!cached.hasDesign, stats: cached.stats });
        return;
      }
    }

    const sameTarget = pageTarget === String(mf.target);
    log(`\n── [${no}/${total}] ${name} · ${vp}px${pg.design ? ' · 有设计稿' : ' · 仅单侧结构检测'}` +
      (sameTarget ? '' : ` · target ${pageTarget}`) +
      (ck.label ? ` · click ${ck.label}` : ''));
    try {
      runStep('capture.mjs', [
        '--target', pageTarget, '--out', path.join(dir, 'capture.json'),
        '--viewports', String(vp), '--width', String(vp), '--height', String(pg.height || height),
        '--label', name,
        ...ck.args,
        ...(mf.wait ? ['--wait', String(mf.wait)] : []),
        ...(mf.cookie ? ['--cookie', String(mf.cookie)] : []),
      ], { tag: `capture(${name})` });

      // 「有设计稿」= 有设计**源**（有图层 **或** 有图都算）。
      // 不能只在有结构化图层时才算有设计 —— 用户给一张设计截图是极常见的情况，
      // 判成「没有设计稿」会让 detect 拿不到设计图，图像层对照直接失效。
      let hasDesign = false;
      let designTier = null;
      let hasAlign = false;
      if (pg.design) {
        runStep('ingest.mjs', [
          '--source', String(pg.design), '--out', path.join(dir, 'design.json'),
          '--width', String(pg.designWidth || vp), '--height', String(pg.designHeight || pg.height || height),
          ...(pg.frame ? ['--frame', String(pg.frame)] : []),
          ...(mf.cookie ? ['--cookie', String(mf.cookie)] : []),
        ], { tag: `ingest(${name})` });
        const d = JSON.parse(readFileSync(path.join(dir, 'design.json'), 'utf8'));
        designTier = d.tier || null;
        const hasEls = (d.elements || []).length > 0;
        const hasImgs = (d.images || []).length > 0;
        hasDesign = hasEls || hasImgs;

        if (hasEls) {
          // 元素级对齐要求**两侧都有 DOM**；实现侧是截图时对齐会产出满屏假「元素缺失」
          const cap = JSON.parse(readFileSync(path.join(dir, 'capture.json'), 'utf8'));
          const implHasEls = Object.values(cap.views || {}).some((v) => (v.elements || []).length > 0);
          if (implHasEls) {
            runStep('align.mjs', [
              '--design', path.join(dir, 'design.json'), '--capture', path.join(dir, 'capture.json'),
              '--out', path.join(dir, 'align.json'),
              ...(mf.mode ? ['--mode', String(mf.mode)] : []),
            ], { tag: `align(${name})` });
            hasAlign = true;
          } else {
            log('  · 实现侧无 DOM（截图）：跳过元素级对齐，改走图像层对照');
          }
        } else if (hasImgs) {
          log(`  ⚠ 设计源只有图（${designTier || 'B'} 档）：元素级比对不可用，将走图像层对照；` +
            '要元素级结论请改用 HTML 原型 / Figma / DSL');
        } else {
          log('  ⚠ 设计源既无图层也无图，视为无设计稿');
        }
      }

      runStep('detect.mjs', [
        '--capture', path.join(dir, 'capture.json'), '--out', path.join(dir, 'issues.json'),
        ...(hasDesign ? ['--design', path.join(dir, 'design.json')] : []),
        ...(hasAlign ? ['--align', path.join(dir, 'align.json')] : []),
      ], { tag: `detect(${name})` });

      const iss = JSON.parse(readFileSync(path.join(dir, 'issues.json'), 'utf8'));
      const rec = { name, viewport: vp, hasDesign, designTier, click: entry.click, target: pageTarget, fp };
      writeFileSync(path.join(dir, 'done.json'), JSON.stringify(rec, null, 2));
      const pk = iss.pixel && !iss.pixel.skipped ? iss.pixel : null;
      if (iss.meta && iss.meta.implKind === 'image' && pk) {
        // 截图页没有元素级 issue：报「0 项」会被误读为合格，改报图像层口径
        const rg = { P0: 0, P1: 0, P2: 0, P3: 0, P4: 0 };
        for (const r of (pk.regions || [])) rg[r.grade] = (rg[r.grade] || 0) + 1;
        log(`  → ${name}：图像一致度 ${(pk.matchRatio * 100).toFixed(2)}% / 差异区域 ${(pk.regions || []).length} 处` +
          `（P0 ${rg.P0}）· 实现侧无 DOM，非元素项计数`);
      } else if (!hasAlign) {
        // 设计源没有结构化图层（B 档，只有图）。有图像层结论就先报图像层 ——
        // 只报「单侧结构检查」会把已有的还原度结论吞掉，读的人会以为什么都没比对。
        if (pk) {
          log(`  → ${name}：图像一致度 ${(pk.matchRatio * 100).toFixed(2)}% / 差异区域 ${(pk.regions || []).length} 处` +
            `（设计源无结构化图层，元素级不可得）· 另有单侧结构检查 ${iss.stats.total} 项`);
        } else {
          // 连像素基准都拿不到时，「0 项」绝不能被读成合格 —— 必须把口径写出来
          log(`  → ${name}：单侧结构检查 P0 ${iss.stats.P0} / 共 ${iss.stats.total} 项` +
            `（未做元素级对账：设计源无结构化图层）`);
        }
      } else {
        log(`  → ${name}：P0 ${iss.stats.P0} / 共 ${iss.stats.total} 项`);
      }
      pages.push({ ...rec, dir, stats: iss.stats });
    } catch (e) {
      log(`  ✗ ${name} 失败：${e.message}`);
      failed.push({ name, viewport: vp, target: pageTarget, reason: e.message });
    }
  });

  if (!pages.length) {
    log('\n✗ 没有任何页面产出可用结果，已保留中间产物与日志供排查：' + LOG_FILE);
    process.exit(1);
  }

  log(`\n⑥ 合成报告…（成功 ${pages.length} 页${failed.length ? ` / 失败 ${failed.length} 页` : ''}）`);
  const pagesJson = path.join(partsDir, 'pages.json');
  /* discovered = 发现阶段认定的「应审视图全集」。
     报告必须能回答「一共几个视图、审了几个」—— 只把成功页写进 pages 会丢掉这个分母：
     6 个菜单视图里失败了 5 个时，报告看起来仍是「1 个页面，全部通过」。
     这里把 manifest 里的完整清单原样带下去，由 report.mjs 逐视图标注状态。 */
  const discovered = mf.pages.map((pg, i) => ({
    name: String(pg.name || `页面 ${i + 1}`),
    viewport: Number(pg.viewport) || 1440,
    click: pg.click || null,
    hasDesign: !!pg.design,
  }));
  writeFileSync(pagesJson, JSON.stringify({ target: mf.target, discovered, pages, failed, source: path.resolve(a.manifest) }, null, 2));
  const reportOut = path.join(outdir, 'report.html');
  const reportArgs = ['--pages', pagesJson, '--out', reportOut];
  if (a['also-md-report'] === true || a['also-md-report'] === 'true') reportArgs.push('--also-md-report');
  if (a['link-images'] === true || a['link-images'] === 'true') reportArgs.push('--link-images');
  runStep('report.mjs', reportArgs, { attempts: 1, tag: 'report' });

  if (failed.length) {
    log('  ⚠ 以下页面未纳入报告（已在上方日志留因）：' + failed.map((f) => f.name).join('、'));
  }

  // 报告已落盘 → 先把路径交给调用方，再做清理；清理失败不得影响结论
  const keep = a['keep-all'] === true || a['keep-all'] === 'true';
  if (keep || failed.length) {
    log(`  · 保留中间产物与日志：${partsDir}`);
  } else {
    try {
      if (cleanup(outdir, partsDir)) {
        const left = ['report.html', 'fix-task.md'];
        if (a['also-md-report'] === true || a['also-md-report'] === 'true') left.push('report.md');
        log('  ✓ 已清理中间产物，目录内仅保留 ' + left.join(' 与 '));
      }
      else log('  · 中间产物未完全清理（不影响报告可用性）：' + partsDir);
    } catch (e) {
      log('  · 清理阶段异常，已忽略（不影响报告可用性）：' + (e.code || e.message));
    }
  }
  console.log(reportOut);
}

try {
  main();
} catch (e) {
  console.error('✗ 多页流水线失败:', e.message);
  if (LOG_FILE) console.error('  日志：' + LOG_FILE);
  process.exit(1);
}
