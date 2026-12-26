/**
 * 浏览器适配层（零依赖优先）
 * 优先级：Playwright（若已安装） -> 系统 Chrome/Edge + CDP（Node 22 原生 WebSocket + fetch）
 * 这样 skill 在 CodeBuddy / Zcode / DSH 等任何环境都能直接跑，无需预装依赖。
 */

import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { ensureWs } from './deps.mjs';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// 兼容浏览器原生 WebSocket 与 ws 包两种事件接口（addEventListener / on）
function onEvent(target, type, cb, once = false) {
  if (target && typeof target.addEventListener === 'function') {
    target.addEventListener(type, cb, once ? { once: true } : undefined);
  } else if (target && typeof target.on === 'function') {
    (once ? target.once : target.on).call(target, type, cb);
  }
}

function toText(d) {
  if (typeof d === 'string') return d;
  if (d && typeof d.text === 'function') return d.text(); // Blob
  if (Buffer.isBuffer(d)) return d.toString('utf8');
  if (d instanceof Uint8Array) return Buffer.from(d).toString('utf8');
  return String(d);
}

const CHROME_PATHS = [
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
];

export function findChrome() {
  const env = process.env.UI_REVIEW_BROWSER;
  if (env && existsSync(env)) return env;
  for (const p of CHROME_PATHS) if (existsSync(p)) return p;
  for (const c of ['google-chrome', 'chromium', 'chromium-browser', 'google-chrome-stable', 'msedge']) {
    try {
      const r = spawnSync('which', [c], { encoding: 'utf8' });
      if (r.status === 0 && r.stdout.trim()) return r.stdout.trim();
    } catch {}
  }
  return null;
}

const pickPort = () => 9200 + Math.floor(Math.random() * 600);

/* ---------------- CDP 实现 ---------------- */

class CdpPage {
  constructor(ws, { width, height, scale }) {
    this.ws = ws;
    this.width = width;
    this.height = height;
    this.scale = scale;
    this._id = 0;
    this._pending = new Map();
    // 兼容浏览器原生 WebSocket（事件对象含 .data）与 ws 包（message 直接给 Buffer）
    onEvent(ws, 'message', async (ev) => {
      let d = ev;
      if (ev && typeof ev === 'object' && 'data' in ev) d = ev.data;
      const text = toText(d);
      let m;
      try { m = JSON.parse(text); } catch { return; }
      if (m.id && this._pending.has(m.id)) {
        const { resolve, reject } = this._pending.get(m.id);
        this._pending.delete(m.id);
        m.error ? reject(new Error(JSON.stringify(m.error))) : resolve(m.result);
      }
    });
  }

  send(method, params = {}) {
    const id = ++this._id;
    return new Promise((resolve, reject) => {
      this._pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
      setTimeout(() => {
        if (this._pending.has(id)) {
          this._pending.delete(id);
          reject(new Error(`CDP 超时: ${method}`));
        }
      }, 60000);
    });
  }

  async goto(url) {
    await this.send('Page.enable');
    await this.send('Runtime.enable');
    await this.setViewport(this.width, this.height);
    await this.send('Page.navigate', { url });
    await this.waitReady();
  }

  async setViewport(width, height) {
    await this.send('Emulation.setDeviceMetricsOverride', {
      width, height, deviceScaleFactor: this.scale, mobile: false,
    });
  }

  async waitReady(timeout = 30000) {
    const start = Date.now();
    while (Date.now() - start < timeout) {
      try {
        const st = await this.evaluate('document.readyState');
        if (st === 'complete') { await sleep(120); return true; }
      } catch {}
      await sleep(150);
    }
    return false;
  }

  async evaluate(expression) {
    const r = await this.send('Runtime.evaluate', {
      expression, returnByValue: true, awaitPromise: true,
    });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.text || 'evaluate 执行出错');
    return r.result.value;
  }

  async screenshot(file, full = false) {
    if (full) {
      const m = await this.send('Page.getLayoutMetrics');
      const w = Math.max(1, Math.ceil(m.contentSize.width));
      const h = Math.max(1, Math.ceil(m.contentSize.height));
      await this.setViewport(w, h);
    }
    const r = await this.send('Page.captureScreenshot', {
      format: 'png', captureBeyondViewport: !!full,
    });
    writeFileSync(file, Buffer.from(r.data, 'base64'));
    return file;
  }

  async close() {
    try { await this.send('Page.close'); } catch {}
    try { this.ws.close(); } catch {}
  }
}

async function launchCdp({ width, height, scale, userDataDir: dirOpt, extraArgs = [], headless = true, gpu = false }) {
  const chrome = findChrome();
  if (!chrome) throw new Error('未找到 Chrome/Chromium/Edge，且未安装 playwright。请安装 Chrome 或执行 npm i playwright');
  const WS = await ensureWs();
  if (!WS) throw new Error('需要 WebSocket：请升级到 Node ≥ 22，或安装 ws（npm i ws），或安装 playwright');

  const port = pickPort();
  const tmpDir = dirOpt ? null : mkdtempSync(path.join(tmpdir(), 'uifid-'));
  const userDataDir = dirOpt || tmpDir;
  // 画布型站点（Figma / Ardot / MasterGo 等）用 WebGL 渲染，禁用 GPU 与软件光栅化会让画布永远空白。
  // 因此 gpu:true 时必须撤掉这两个开关，并放行 SwiftShader 兜底。
  const gpuArgs = gpu
    ? ['--ignore-gpu-blocklist', '--enable-gpu-rasterization', '--enable-unsafe-swiftshader']
    : ['--disable-gpu', '--disable-software-rasterizer'];
  const proc = spawn(chrome, [
    ...(headless ? ['--headless=new'] : []),
    `--remote-debugging-port=${port}`,
    `--user-data-dir=${userDataDir}`,
    ...gpuArgs,
    '--no-first-run',
    '--no-default-browser-check',
    '--hide-scrollbars',
    '--disable-dev-shm-usage',
    // 容器/沙箱/CI 环境下 Chrome 无法初始化 sandbox，会导致 GPU 进程崩溃并整体退出
    '--no-sandbox',
    '--disable-setuid-sandbox',
    '--allow-file-access-from-files',
    '--force-device-scale-factor=1',
    ...extraArgs,
    'about:blank',
  ], { stdio: 'ignore' });

  const base = `http://127.0.0.1:${port}`;
  let ok = false;
  for (let i = 0; i < 80; i++) {
    try {
      const r = await fetch(`${base}/json/version`, { signal: AbortSignal.timeout(800) });
      if (r.ok) { ok = true; break; }
    } catch {}
    await sleep(200);
  }
  if (!ok) { try { proc.kill(); } catch {} throw new Error('Chrome 无头模式启动超时'); }

  return {
    kind: 'cdp',
    async open(url) {
      let target;
      try {
        const r = await fetch(`${base}/json/new?about:blank`, { method: 'PUT' });
        target = await r.json();
      } catch {
        const r = await fetch(`${base}/json/new?about:blank`);
        target = await r.json();
      }
      const ws = new WS(target.webSocketDebuggerUrl, {
        perMessageDeflate: false,
        maxPayload: 256 * 1024 * 1024,
      });
      await new Promise((res, rej) => {
        const timer = setTimeout(() => rej(new Error('WebSocket 连接超时')), 15000);
        onEvent(ws, 'open', () => { clearTimeout(timer); res(); }, true);
        onEvent(ws, 'error', () => { clearTimeout(timer); rej(new Error('WebSocket 连接失败')); }, true);
      });
      const page = new CdpPage(ws, { width, height, scale });
      await page.goto(url);
      return page;
    },
    async close() {
      try { await fetch(`${base}/json/close/`, { method: 'POST' }).catch(() => {}); } catch {}
      try { proc.kill(); } catch {}
      if (!dirOpt) { try { rmSync(userDataDir, { recursive: true, force: true }); } catch {} }
    },
  };
}

/* ---------------- Playwright 实现（可选） ---------------- */

async function launchPlaywright({ width, height, scale }) {
  const { chromium } = await import('playwright');
  const browser = await chromium.launch();
  return {
    kind: 'playwright',
    async open(url) {
      const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale });
      await page.goto(url, { waitUntil: 'load', timeout: 60000 });
      await sleep(150);
      return {
        evaluate: (expr) => page.evaluate(expr),
        screenshot: async (file, full) => { await page.screenshot({ path: file, fullPage: !!full }); },
        close: () => page.close(),
      };
    },
    async close() { await browser.close(); },
  };
}

/* ---------------- 统一入口 ---------------- */

export async function launch(opts = {}) {
  const o = { width: 1440, height: 900, scale: 2, ...opts };
  if (opts.engine === 'cdp') return launchCdp(o);
  try {
    return await launchPlaywright(o);
  } catch {
    return launchCdp(o);
  }
}

/**
 * 启动一个「能渲染画布」的 CDP 浏览器：保留 GPU / SwiftShader。
 * 用于 Figma / Ardot / MasterGo 这类 WebGL 画布站点取设计帧。
 * 默认有头（部分站点的画布在无头下仍走软件路径）。
 */
export function launchCanvas(opts = {}) {
  const o = { width: 1680, height: 1050, scale: 1, engine: 'cdp', gpu: true, ...opts };
  if (o.headless === undefined) o.headless = false;
  return launchCdp(o);
}

export function toFileUrl(p) {
  const abs = path.resolve(p);
  return 'file://' + abs.split(path.sep).join('/');
}

export function isUrl(s) {
  return /^https?:\/\//i.test(s);
}
