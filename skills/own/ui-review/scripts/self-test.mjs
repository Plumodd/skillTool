#!/usr/bin/env node
/**
 * 无回归自检 —— 钉住几类「静默失真」缺陷，防止它们悄悄回来。
 *
 * 为什么需要它：这些缺陷的共同点是**报告看起来完全正常**。
 *   · 一个文件里 16 个菜单视图，只审了 1 个，报告写「共 1 个页面」→ 字面上没说谎，但漏了 15 个；
 *   · 折行问题被检出、扣了分，但类目表没同步 → 报告里一个字都看不到；
 *   · 折行的「宽度差来自祖先」被直接丢弃 → 祖先无文本、不会被评估 → 报告里一条都没有。
 * 三者都不会报错、不会崩，只会让你以为审全了 / 没问题。因此必须有断言把它们钉住。
 *
 * 断言（每条都是真实踩过的坑）：
 *   A. CATEGORY 表一致      —— detect.mjs 与 report.mjs 的类目**逐键相同**（否则类目静默不渲染）
 *   B. 折行能被检出         —— 容器 400→220 使文案 1→2 行 → 必须产出 wrap 问题
 *   C. 折行不被挤压顶掉     —— 同根因下「折行(P1)」优先于「挤压(P3)」，强信号不能被弱信号挤走
 *   D. 内容差异不计分       —— 内容差异条目的 grade 必须是 P4 且带 contentDiff 标记
 *   E. 覆盖声明存在         —— report.html / fix-task.md 必须印出「发现 N / 已审计 M」，
 *                            且发现多于已审时给出**明确告警**（漏审不得被读成全部通过）
 *
 * 用法:
 *   node self-test.mjs                 # 全部（A/D/E 为纯离线断言，B/C 需要浏览器）
 *   node self-test.mjs --offline       # 只跑不需要浏览器的断言
 *   node self-test.mjs --keep          # 保留临时产物便于排障
 */

import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync, mkdirSync, existsSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const FIX = path.join(ROOT, 'references', 'fixtures');

const argv = process.argv.slice(2);
const OFFLINE = argv.includes('--offline');
const KEEP = argv.includes('--keep');

const NODE = process.execPath;
const results = [];

function ok(name, detail = '') { results.push({ pass: true, name, detail }); console.log(`  ✓ ${name}${detail ? ' — ' + detail : ''}`); }
function bad(name, detail = '') { results.push({ pass: false, name, detail }); console.log(`  ✗ ${name}${detail ? ' — ' + detail : ''}`); }

function run(script, args) {
  const p = spawnSync(NODE, [path.join(__dirname, script), ...args], { encoding: 'utf8' });
  if (p.status !== 0) throw new Error(`${script} 退出码 ${p.status}\n${(p.stderr || '').slice(-800)}`);
  return (p.stdout || '').trim();
}

/* ---------- A. CATEGORY 表一致（纯离线） ---------- */

function assertCategoryParity() {
  const keysOf = (file) => {
    const src = readFileSync(path.join(__dirname, file), 'utf8');
    const m = src.match(/const CATEGORY = \{([\s\S]*?)\n\};/);
    if (!m) throw new Error(`${file} 里找不到 CATEGORY`);
    return m[1].split('\n')
      .map((l) => (l.match(/^\s*'?([\w-]+)'?\s*:/) || [])[1])
      .filter(Boolean);
  };
  const d = keysOf('detect.mjs');
  const r = keysOf('report.mjs');
  const onlyD = d.filter((k) => !r.includes(k));
  const onlyR = r.filter((k) => !d.includes(k));
  if (onlyD.length || onlyR.length) {
    bad('A. CATEGORY 表一致', `detect 独有 [${onlyD}] / report 独有 [${onlyR}] —— report 按此表遍历渲染，表里没有的类目在报告里等于不存在`);
  } else {
    ok('A. CATEGORY 表一致', `${d.length} 个类目逐键相同`);
  }
}

/* ---------- B/C/D. 折行与内容差异（需浏览器） ---------- */

function assertWrapDetect() {
  const dir = path.join(tmpdir(), 'uir-selftest-' + Date.now());
  mkdirSync(dir, { recursive: true });
  try {
    const impl = path.join(FIX, 'wrap-impl.html');
    const design = path.join(FIX, 'wrap-design.html');
    if (!existsSync(impl) || !existsSync(design)) { bad('B. 折行能被检出', `夹具缺失：${FIX}`); return; }

    run('capture.mjs', ['--target', impl, '--out', path.join(dir, 'capture.json'), '--viewports', '1440', '--width', '1440', '--height', '900']);
    run('ingest.mjs', ['--source', design, '--out', path.join(dir, 'design.json'), '--width', '1440', '--height', '900']);
    run('align.mjs', ['--design', path.join(dir, 'design.json'), '--capture', path.join(dir, 'capture.json'), '--out', path.join(dir, 'align.json')]);
    run('detect.mjs', ['--capture', path.join(dir, 'capture.json'), '--design', path.join(dir, 'design.json'), '--align', path.join(dir, 'align.json'), '--out', path.join(dir, 'issues.json')]);

    const iss = JSON.parse(readFileSync(path.join(dir, 'issues.json'), 'utf8'));
    const wraps = (iss.issues || []).filter((i) => i.category === 'wrap' && !i.contentDiff);

    // B：容器 400→220 使 17 字文案由 1 行变 2 行 —— 必须能检出
    if (wraps.length) ok('B. 折行能被检出', `${wraps.length} 条：` + wraps.map((w) => `${w.grade}/${w.title}`).join('、'));
    else bad('B. 折行能被检出', '夹具里 card-a 容器 400→220 使文案 1→2 行，却未产出任何 wrap 问题（曾被「宽度差来自祖先」判定整条丢弃）');

    // C：折行(P1) 不能被同根因的挤压(P3) 顶掉
    const hasWrapLine = wraps.some((w) => /行 →/.test(w.title || ''));
    if (hasWrapLine) ok('C. 折行未被挤压顶掉', '同根因下折行条目保留下来了');
    else bad('C. 折行未被挤压顶掉', '同根因只剩挤压条目，折行（更强信号）被弱信号挤掉 —— 应「先收集、后结算，折行 > 挤压」');

    // 根因说明要写出来，否则无法定位到真正该改的容器
    const rooted = wraps.some((w) => /根因是祖先容器/.test(w.detail || ''));
    if (rooted) ok('C2. 根因可定位', '折行条目里写明了被压窄的祖先容器');
    else bad('C2. 根因可定位', '折行条目未说明根因容器（宽度差来自祖先时必须点名）');

    // D：内容差异必须是 P4 + contentDiff，否则会按缺陷扣分
    const cd = (iss.issues || []).filter((i) => i.contentDiff);
    if (cd.every((i) => i.grade === 'P4')) ok('D. 内容差异标记正确', `${cd.length} 条，全部 P4 且带 contentDiff`);
    else bad('D. 内容差异标记正确', '存在 grade ≠ P4 的 contentDiff 条目 —— 会被按缺陷扣分');
  } finally {
    if (!KEEP) { try { rmSync(dir, { recursive: true, force: true }); } catch {} }
    else console.log(`  · 临时产物保留：${dir}`);
  }
}

/* ---------- E. 覆盖声明（离线合成清单） ---------- */

function assertCoverage() {
  // 用真实产物目录拼一份「发现 3 / 已审 1 / 失败 1 / 未审 1」的清单，验证报告必须报缺口
  const dir = path.join(tmpdir(), 'uir-selftest-cov-' + Date.now());
  mkdirSync(path.join(dir, 'p1'), { recursive: true });
  try {
    const impl = path.join(FIX, 'wrap-impl.html');
    const design = path.join(FIX, 'wrap-design.html');
    run('capture.mjs', ['--target', impl, '--out', path.join(dir, 'p1', 'capture.json'), '--viewports', '1440', '--width', '1440', '--height', '900']);
    run('ingest.mjs', ['--source', design, '--out', path.join(dir, 'p1', 'design.json'), '--width', '1440', '--height', '900']);
    run('align.mjs', ['--design', path.join(dir, 'p1', 'design.json'), '--capture', path.join(dir, 'p1', 'capture.json'), '--out', path.join(dir, 'p1', 'align.json')]);
    run('detect.mjs', ['--capture', path.join(dir, 'p1', 'capture.json'), '--design', path.join(dir, 'p1', 'design.json'), '--align', path.join(dir, 'p1', 'align.json'), '--out', path.join(dir, 'p1', 'issues.json')]);

    const mf = {
      target: impl,
      discovered: [
        { name: '视图 A', viewport: 1440 },
        { name: '视图 B', viewport: 1440, click: '[data-b]' },
        { name: '视图 C', viewport: 390, click: '[data-c]' },
      ],
      pages: [{ name: '视图 A', dir: path.join(dir, 'p1'), viewport: 1440, hasDesign: true }],
      failed: [{ name: '视图 B', viewport: 1440, reason: '自检构造的失败' }],
    };
    const mfPath = path.join(dir, 'pages.json');
    writeFileSync(mfPath, JSON.stringify(mf, null, 2));
    run('report.mjs', ['--pages', mfPath, '--out', path.join(dir, 'report.html')]);

    const html = readFileSync(path.join(dir, 'report.html'), 'utf8');
    const md = readFileSync(path.join(dir, 'fix-task.md'), 'utf8');
    const hasCov = /id="coverage"/.test(html) && /视图覆盖/.test(md);
    const flags = /coverage_complete: false/.test(md);
    const names = /视图 B/.test(html) && /视图 C/.test(html);
    if (hasCov && flags && names) {
      ok('E. 覆盖声明与漏审告警', '报告与任务书均印出逐视图状态，发现 3 → 已审 1 时标记 coverage_complete: false');
    } else {
      bad('E. 覆盖声明与漏审告警',
        `覆盖块=${hasCov} 不完整标记=${flags} 未审视图点名=${names} —— 漏审必须以明确告警出现，不能被读成「全部通过」`);
    }
  } finally {
    if (!KEEP) { try { rmSync(dir, { recursive: true, force: true }); } catch {} }
    else console.log(`  · 临时产物保留：${dir}`);
  }
}

/* ---------- main ---------- */

console.log('ui-review 自检' + (OFFLINE ? '（离线）' : ''));
console.log('');
try { assertCategoryParity(); } catch (e) { bad('A. CATEGORY 表一致', e.message); }
if (!OFFLINE) {
  try { assertWrapDetect(); } catch (e) { bad('B/C/D. 折行与内容差异', e.message); }
  try { assertCoverage(); } catch (e) { bad('E. 覆盖声明', e.message); }
}
console.log('');
const failed = results.filter((r) => !r.pass);
if (failed.length) {
  console.log(`✗ ${failed.length}/${results.length} 项未通过：` + failed.map((f) => f.name).join('、'));
  process.exit(1);
}
console.log(`✓ 全部 ${results.length} 项通过`);
