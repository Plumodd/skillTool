#!/usr/bin/env node
// browser 档渲染器: HTML → Chromium print-to-pdf (矢量文字, 可选可检索)
// 用法: node browser_pdf.js <input.html> <output.pdf>
// playwright 模块由调用方通过 NODE_PATH 指定(自身 node_modules 或兄弟 skill 共享)。
const { pathToFileURL } = require("url");

const [, , htmlPath, outPath] = process.argv;
if (!htmlPath || !outPath) {
  console.error("usage: node browser_pdf.js <input.html> <output.pdf>");
  process.exit(2);
}

(async () => {
  const { chromium } = require("playwright");
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    // 走 goto(file://) 而非 setContent: setContent 下页面 URL 是 about:blank,
    // <img src="/abs/path.png"> 作为根相对 URL 无法映射到文件系统, 本地图片全丢。
    await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "load" });
    await page.pdf({
      path: outPath,
      format: "A4",
      printBackground: true,
      // 页边距(1pt=4/3px): 上 48pt / 下 56pt / 左右 48pt
      margin: { top: "64px", bottom: "75px", left: "64px", right: "64px" },
    });
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e && e.message ? e.message : String(e));
  process.exit(1);
});
