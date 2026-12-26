#!/usr/bin/env node
/**
 * 一键流水线：采集 → 接入设计源 → 对齐 → 检测 → 出报告
 *
 * **默认自动发现多视图**：给一个 URL / 文件时，先探测这是不是一个「单文件多视图」
 * 应用（菜单 / Tab / 弹层切换内容）。若是，自动展开成逐视图清单并逐个审计 ——
 * 绝不把「一个文件里的 6 个菜单页」当成 1 个页面交差。
 *
 * 用法:
 *   node review.mjs --target ./index.html                      # 自动展开所有菜单视图
 *   node review.mjs --target https://example.com --design ./设计稿.png
 *   node review.mjs --target ./impl.html --design ./原型.html --viewports 1440,390
 *   node review.mjs --target <url> --design "https://www.figma.com/design/KEY/..." --token $FIGMA_TOKEN
 *
 * 覆盖设计稿：`--design` 默认只覆盖「初始视图」，其余视图做单侧结构检测；
 * 要让每个视图都对上各自的设计帧，用 --design-map 给出一份映射（按名称子串匹配）。
 *
 * 选项:
 *   --single              关闭自动发现，只按单页审计（旧行为）
 *   --design-map <json>   逐视图设计源映射。JSON 文件路径或内联 JSON 数组：
 *                         [{"match":"待办","viewport":1440,"design":"预览板.html","frame":"pc#2"},
 *                          {"match":"日程","viewport":1440,"design":"预览板.html","frame":"pc#3"}]
 *                         match = 视图名子串；viewport 可选，用来区分同名的 PC / 移动端视图
 *                         （「待办」在 1440 与 390 各有一份，不带视口会把 PC 帧喂给移动端）。
 */

import { spawnSync } from 'node:child_process';
import { mkdirSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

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

function run(script, args) {
  const p = path.join(__dirname, script);
  // stdin 继承终端，保证 --login 等「按回车继续」的交互等待可用；stdout 走管道用于回传产物路径
  const r = spawnSync(process.execPath, [p, ...args], { encoding: 'utf8', stdio: ['inherit', 'pipe', 'inherit'] });
  if (r.status !== 0) throw new Error(`${script} 执行失败`);
  return (r.stdout || '').trim();
}

/** 读取 --design-map：支持文件路径或内联 JSON 数组 */
function readDesignMap(v) {
  if (v == null || v === true) return null;
  const s = String(v);
  try {
    const raw = existsSync(s) ? readFileSync(s, 'utf8') : s;
    const arr = JSON.parse(raw);
    return Array.isArray(arr) ? arr.filter((r) => r && r.match) : null;
  } catch (e) {
    console.error(`  ⚠ --design-map 无法解析（${e.message}），已忽略`);
    return null;
  }
}

function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.target) {
    console.error('用法: node review.mjs --target <url|html> [--design <图片|zip|html|figma-url|dsl>] [--outdir .uireview] [--viewports 1440,390] [--token <token>] [--single] [--design-map <json>]');
    process.exit(1);
  }
  const outdir = path.resolve(a.outdir || '.uireview');
  mkdirSync(outdir, { recursive: true });

  const viewports = a.viewports ? String(a.viewports) : (a.design ? '1440,390' : '1440,390');

  /* ⓪ 先发现形态：一个文件里可能藏着多个菜单视图，直接按单页审会漏掉绝大部分内容 */
  let discovered = null;
  let discoverFailed = false;
  if (!a.single) {
    console.error('⓪ 发现页面形态（菜单 / Tab / 弹层）…');
    const pagesJson = path.join(outdir, 'pages.json');
    try {
      run('discover.mjs', ['--target', a.target, '--viewports', viewports, '--out', pagesJson,
        ...(a.cookie ? ['--cookie', a.cookie] : [])]);
      discovered = JSON.parse(readFileSync(pagesJson, 'utf8'));
    } catch (e) {
      /* 发现失败 ≠ 这是单页应用。两者不能混为一谈：
         静默退回单页流程，会让「一个 6 菜单视图的文件」被当成「1 个页面且覆盖完整」交差。
         因此明确标记失败，并在下面把「覆盖未经验证」印在最显眼处。 */
      discoverFailed = true;
      console.error(`  ⚠ 自动发现失败（${e.message}）`);
      console.error('     → 将按单视图审计，但**无法确认该文件是否只有一个视图**；');
      console.error('       多视图文件只审初始态会漏掉绝大部分内容。排障后重跑，或显式用 --single 表示确为单页。');
    }
  }

  const pages = discovered && Array.isArray(discovered.pages) ? discovered.pages : [];
  if (pages.length >= 2) {
    /* 多视图：把设计源分发到各视图，然后交给 review-multi 逐视图审计 */
    const dmap = readDesignMap(a['design-map']);
    const built = pages.map((p, idx) => {
      const out = { ...p };
      /* 匹配规则：名称子串（可选叠加视口约束）。
         视口字段是必需的 —— 「待办」在 1440 与 390 各有一个视图（两套导航形态），
         只按名称匹配会让同一条规则命中两个断点，把 PC 设计帧喂给移动端视图，
         基线直接错位、比对结论全废。 */
      const hit = dmap && dmap.find((r) =>
        (!r.viewport || Number(r.viewport) === Number(p.viewport)) &&
        String(p.name || '').includes(String(r.match)));
      if (hit) {
        out.design = hit.design;
        if (hit.frame) out.frame = hit.frame;
        if (hit.designWidth) out.designWidth = hit.designWidth;
        if (hit.designHeight) out.designHeight = hit.designHeight;
      } else if (a.design && idx === 0) {
        // 没有映射时，--design 只覆盖初始视图（大多数情况下它就是这份设计稿要对应的那一屏）
        out.design = a.design;
        if (a.frame) out.frame = a.frame;
      }
      return out;
    });
    /* 顶层 target 只在「SPA 多视图」（各页各自不带 target）时给。
       多页站每页自带 target，此时设了顶层反而会误导（会被当成共用地址）。
       ⚠ 旧写法按 discovered.target 判断是反的：SPA 场景 discovered.target 恰好有值，
         于是顶层 target 被整个丢掉，review-multi 直接抛「manifest 需要顶层 target」，
         表现为「发现到 16 个视图却一个都审不了」—— 必须按 pages 判断。 */
    const pageHasTarget = built.some((p) => p.target);
    const manifest = {
      ...(pageHasTarget ? {} : { target: discovered.target || a.target }),
      ...(discovered.height ? { height: discovered.height } : {}),
      ...(a.cookie ? { cookie: String(a.cookie) } : {}),
      pages: built,
    };
    const manifestPath = path.join(outdir, 'manifest.json');
    writeFileSync(manifestPath, JSON.stringify(manifest, null, 2));

    const withDesign = built.filter((p) => p.design).length;
    console.error(`\n✓ 展开为 ${built.length} 个视图审计（其中 ${withDesign} 个有设计稿对照，其余做单侧结构检测）`);
    console.error(`  清单：${manifestPath}`);
    if (!dmap && a.design) {
      console.error(`  ⚠ --design 只覆盖了初始视图。要让每个视图对上各自的设计帧，请用 --design-map（见 SKILL.md）`);
    } else if (!a.design && !dmap) {
      console.error('  ⚠ 未提供设计稿：全部视图只做单侧结构检测（溢出 / 折行挤压 / 叠加 / 越界）。');
      console.error('     补 --design 或 --design-map 即可得到「设计 ↔ 实现」逐元素还原度结论。');
    }
    console.error('');
    const out = run('review-multi.mjs', ['--manifest', manifestPath, '--outdir', outdir,
      ...(a.fresh ? ['--fresh'] : []), ...(a['keep-all'] ? ['--keep-all'] : []),
      ...(a['also-md-report'] ? ['--also-md-report'] : [])]);
    console.log(out);
    return;
  }

  if (discovered && pages.length === 1) {
    console.error('✓ 形态判定：单视图页面（未发现可切换的菜单 / Tab / 弹层）→ 按单页审计');
  }

  const captureJson = path.join(outdir, 'capture.json');
  console.error('① 采集实现侧…');
  if (a['via-browser']) {
    run('capture-browser.mjs', ['--target', a.target, '--out', captureJson, '--viewports', viewports,
      ...(a.channel ? ['--channel', a.channel] : []),
      ...(a.login ? ['--login', true] : []),
      ...(a.profile ? ['--profile', a.profile] : []),
      ...(a.cookie ? ['--cookie', a.cookie] : []),
      ...(a.width ? ['--width', a.width] : []), ...(a.height ? ['--height', a.height] : []),
      ...(a.wait ? ['--wait', a.wait] : [])]);
  } else {
    run('capture.mjs', ['--target', a.target, '--out', captureJson, '--viewports', viewports,
      ...(a.width ? ['--width', a.width] : []), ...(a.height ? ['--height', a.height] : []),
      ...(a.cookie ? ['--cookie', a.cookie] : []), ...(a.wait ? ['--wait', a.wait] : [])]);
  }
  console.error('  → ' + captureJson);

  let designJson = null;
  if (a.design) {
    console.error('② 接入设计源…');
    designJson = path.join(outdir, 'design.json');
    run('ingest.mjs', ['--source', a.design, '--out', designJson,
      ...(a.token ? ['--token', a.token] : []), ...(a.width ? ['--width', a.width] : []),
      ...(a.height ? ['--height', a.height] : []), ...(a.frame ? ['--frame', a.frame] : []),
      ...(a.cookie ? ['--cookie', a.cookie] : [])]);
    console.error('  → ' + designJson);
  }

  let alignJson = null;
  if (designJson && existsSync(designJson)) {
    const d = JSON.parse(readFileSync(designJson, 'utf8'));
    if ((d.elements || []).length) {
      console.error('③ 元素对齐…');
      alignJson = path.join(outdir, 'align.json');
      run('align.mjs', ['--design', designJson, '--capture', captureJson, '--out', alignJson,
        ...(a.mode ? ['--mode', a.mode] : [])]);
      console.error('  → ' + alignJson);
    } else {
      console.error('③ 设计源无结构化图层，跳过对齐（档位 B，仅单侧结构检测）');
    }
  }

  console.error('④ 问题检测…');
  const issuesJson = path.join(outdir, 'issues.json');
  run('detect.mjs', ['--capture', captureJson, '--out', issuesJson,
    ...(designJson ? ['--design', designJson] : []), ...(alignJson ? ['--align', alignJson] : [])]);
  console.error('  → ' + issuesJson);

  console.error('⑤ 生成报告…');
  const reportHtml = path.join(outdir, 'report.html');
  const out = run('report.mjs', ['--issues', issuesJson, '--capture', captureJson, '--out', reportHtml,
    ...(designJson ? ['--design', designJson] : []), ...(alignJson ? ['--align', alignJson] : []),
    // 发现阶段没跑成 / 用户 --single：报告必须声明「覆盖未经验证」，不能默认单页 = 全部
    ...(discoverFailed ? ['--coverage-unverified'] : [])]);
  console.error('  → ' + reportHtml);
  console.log(out);
}

try {
  main();
} catch (e) {
  console.error('✗ 流水线失败:', e.message);
  process.exit(1);
}
