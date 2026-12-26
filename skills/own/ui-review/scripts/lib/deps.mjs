/**
 * 可选依赖加载器：pixelmatch / pngjs
 * 优先从已安装位置加载，缺失时自动安装到 skill 内 .deps（离线环境会给出手动安装提示）。
 * 图片类能力（PNG 编解码）与像素比对共用这套逻辑，避免重复实现。
 */

import { createRequire } from 'node:module';
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export const DEPS = path.join(__dirname, '..', '..', '.deps');

function npmCandidates() {
  const list = ['npm', 'npm.cmd'];
  const sibling = path.join(path.dirname(process.execPath), 'npm');
  if (existsSync(sibling)) list.unshift(sibling);
  return list;
}

// pixelmatch v6+ 为纯 ESM：require() 会拿到命名空间对象，必须取 .default
const pickFn = (m, name) => (m && (typeof m.default === 'function' ? m.default : m[name])) || null;

export async function loadDeps() {
  let pixelmatch = null;
  // pixelmatch 是纯 ESM：直接用文件 URL import，避免 require(ESM) 的实验性警告
  const pmFile = path.join(DEPS, 'node_modules', 'pixelmatch', 'index.js');
  if (existsSync(pmFile)) {
    try { pixelmatch = pickFn(await import(pathToFileURL(pmFile).href), 'pixelmatch'); } catch {}
  }
  let PNG = null;
  for (const base of [path.join(DEPS, 'noop.js'), fileURLToPath(import.meta.url)]) {
    try {
      const req = createRequire(base);
      PNG = PNG || req('pngjs').PNG || req('pngjs').default?.PNG;
      if (!pixelmatch) pixelmatch = pickFn(req('pixelmatch'), 'pixelmatch');
      if (PNG) break;
    } catch {}
  }
  if (!PNG || !pixelmatch) {
    try {
      if (!PNG) PNG = (await import('pngjs')).PNG || (await import('pngjs')).default?.PNG;
      if (!pixelmatch) pixelmatch = pickFn(await import('pixelmatch'), 'pixelmatch');
    } catch {}
  }
  return PNG || pixelmatch ? { PNG, pixelmatch } : null;
}

export async function installDeps() {
  mkdirSync(DEPS, { recursive: true });
  for (const npm of npmCandidates()) {
    const r = spawnSync(npm, ['install', 'pixelmatch', 'pngjs', '--prefix', DEPS, '--no-audit', '--no-fund', '--silent'], { encoding: 'utf8' });
    if (r.status === 0) return loadDeps();
  }
  return null;
}

/** 取图片依赖（只需 pngjs）；缺失则自动安装，失败返回 null */
export async function ensureImageDeps() {
  let deps = await loadDeps();
  if (!deps || !deps.PNG) {
    console.log('⏳ 首次使用图片能力，正在安装 pngjs ...');
    deps = await installDeps();
  }
  return deps && deps.PNG ? deps : null;
}

/** 取像素比对依赖（需 pixelmatch + pngjs） */
export async function ensurePixelDeps() {
  let deps = await loadDeps();
  if (!deps || !deps.pixelmatch || !deps.PNG) {
    console.log('⏳ 首次使用像素比对，正在安装 pixelmatch/pngjs ...');
    deps = await installDeps();
  }
  return deps && deps.pixelmatch && deps.PNG ? deps : null;
}

/**
 * 取 WebSocket 构造函数，用于驱动 Chrome DevTools Protocol。
 * 优先级：全局 WebSocket（Node ≥ 21 原生）→ 已安装的 ws 包 → 自动安装 ws 到 .deps。
 * 这样即使宿主是 Node 20（无全局 WebSocket），只要有浏览器二进制也能跑渲染/校验脚本。
 */
export async function ensureWs() {
  if (typeof globalThis.WebSocket === 'function') return globalThis.WebSocket;
  for (const base of [path.join(DEPS, 'noop.js'), fileURLToPath(import.meta.url)]) {
    try {
      const W = createRequire(base)('ws');
      const WS = W && (W.default || W);
      if (typeof WS === 'function') return WS;
    } catch {}
  }
  mkdirSync(DEPS, { recursive: true });
  try { writeFileSync(path.join(DEPS, 'noop.js'), '// marker\n'); } catch {}
  for (const npm of npmCandidates()) {
    const r = spawnSync(npm, ['install', 'ws', '--prefix', DEPS, '--no-audit', '--no-fund', '--silent'], { encoding: 'utf8' });
    if (r.status === 0) {
      try {
        const W = createRequire(path.join(DEPS, 'noop.js'))('ws');
        const WS = W && (W.default || W);
        if (typeof WS === 'function') return WS;
      } catch {}
    }
  }
  return null;
}
