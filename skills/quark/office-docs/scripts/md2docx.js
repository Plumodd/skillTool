#!/usr/bin/env node
/**
 * md2docx.js — Markdown（含引用）→ Word 标准转换器
 *
 * 解决的核心问题：带引用的 Markdown（`……约66%[stanford.edu](https://…)。`）如果把引用
 * 当普通行内链接渲染，Word 里会变成 `……约66%stanford.edu。`，引用文字与正文混在一起。
 * 本转换器把「引用型链接」统一渲染为上标编号 + 文末《参考文献》，与正文彻底分离。
 *
 * 用法：
 *   node md2docx.js <input.md> <output.docx> [options]
 *
 * 选项：
 *   --cite-style=number|footnote|inline   引用呈现方式，默认 number（上标编号+文末参考文献）
 *   --cite-detect=auto|domain|all|off     引用识别策略，默认 auto
 *   --theme=standard|business|official    主题，默认 standard（标准黑白）
 *   --title=<文字>                        文档标题（默认取首个 `# ` 标题）
 *   --header=<文字>                       页眉文字（默认同标题，`none` 表示不加页眉）
 *   --refs-heading=<文字>                 参考文献章节标题，默认「参考文献」
 *
 * 环境：依赖全局 docx（npm install -g docx，v9+）。
 */

const fs = require(`fs`);
const path = require(`path`);

let D;
try {
  D = require(`docx`);
} catch (e) {
  console.error(`[md2docx] 找不到 docx 库。请在 skill 根目录执行: npm install`);
  console.error(`[md2docx] （require 不会搜索全局 node_modules，npm install -g docx 需配合 NODE_PATH=<全局 node_modules 路径> 才生效）`);
  process.exit(1);
}

const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, LevelFormat, ExternalHyperlink, FootnoteReferenceRun,
  HeadingLevel, BorderStyle, WidthType, ShadingType, VerticalAlign, PageNumber, ImageRun, UnderlineType,
} = D;

// ============================================================
// 0. 参数解析
// ============================================================

const argv = process.argv.slice(2);
const positional = argv.filter((a) => !a.startsWith(`--`));
const flags = {};
argv.filter((a) => a.startsWith(`--`)).forEach((a) => {
  const idx = a.indexOf(`=`);
  if (idx === -1) flags[a.slice(2)] = true;
  else flags[a.slice(2, idx)] = a.slice(idx + 1);
});

if (positional.length < 2) {
  console.error(`用法: node md2docx.js <input.md> <output.docx> [--cite-style=number|footnote|inline] [--theme=standard|business|official]`);
  process.exit(1);
}

const inPath = positional[0];
const outPath = positional[1];
const CITE_STYLE = flags[`cite-style`] || `number`;
const CITE_DETECT = flags[`cite-detect`] || `auto`;
const THEME_NAME = flags.theme || `standard`;
const REFS_HEADING = flags[`refs-heading`] || `参考文献`;

if ([`number`, `footnote`, `inline`].indexOf(CITE_STYLE) === -1) {
  console.error(`[md2docx] --cite-style 只能是 number | footnote | inline`);
  process.exit(1);
}

const srcText = fs.readFileSync(inPath, `utf8`);
const lines = srcText.split(/\r?\n/);

// ============================================================
// 1. 设计令牌（与 references/docx-js.md 保持一致）
// ============================================================

// 3 套克制主题：文字/标题一律纯黑，主题色仅用于表头底色
const THEMES = {
  standard: {
    primary: `000000`, headerBg: `000000`, headerText: `FFFFFF`,
    zebra: null, border: `000000`, codeBg: `F5F5F5`, quoteBar: `808080`,
    link: { color: `000000`, underline: false },
    tableStyle: `threeline`,
    fontHeading: { ascii: `Times New Roman`, eastAsia: `黑体` },
    fontBody: { ascii: `Times New Roman`, eastAsia: `宋体` },
  },
  business: {
    primary: `000000`, headerBg: `1F3A5F`, headerText: `FFFFFF`,
    zebra: `F5F5F5`, border: `D0D7DE`, codeBg: `F5F7FA`, quoteBar: `808080`,
    link: { color: null, underline: true },
    tableStyle: `grid`,
    fontHeading: { ascii: `Times New Roman`, eastAsia: `黑体` },
    fontBody: { ascii: `Times New Roman`, eastAsia: `宋体` },
  },
  official: {
    primary: `000000`, headerBg: `000000`, headerText: `FFFFFF`,
    zebra: null, border: `000000`, codeBg: `F5F5F5`, quoteBar: `CC3333`,
    link: { color: `000000`, underline: false },
    tableStyle: `threeline`,
    redLine: `CC3333`,
    fontHeading: { ascii: `Times New Roman`, eastAsia: `黑体` },
    fontBody: { ascii: `Times New Roman`, eastAsia: `宋体` },
  },
};

const THEME = THEMES[THEME_NAME] || THEMES.standard;
const FONT = { heading: THEME.fontHeading, body: THEME.fontBody };
const MONO = { ascii: `Consolas`, eastAsia: `宋体` };

const FS = {
  title: 44, h1: 32, h2: 28, h3: 24, body: 24, table: 21,
  caption: 18, sub: 24, date: 22, foot: 18, cite: 20,
};
const SPACING = { lineBody: 360, paraAfter: 120, h1: { before: 360, after: 200 }, h2: { before: 280, after: 160 }, firstLine: 480 };
const NEUTRAL = { text: `000000`, secondary: `4D4D4D`, muted: `808080` };
const PAGE_W = 9026; // A4 纵向、1 英寸边距的可用宽度（DXA）

const tableBorder = { style: BorderStyle.SINGLE, size: 4, color: THEME.border };
const cellBorders = { top: tableBorder, bottom: tableBorder, left: tableBorder, right: tableBorder };
const NO_BORDER = { style: BorderStyle.NONE, size: 0, color: `FFFFFF` };
const THREE_LINE = THEME.tableStyle === `threeline`;

/** 超链接文字 run：主题未指定颜色时用 Word 内置 Hyperlink 样式，否则按主题色渲染 */
function linkTextRun(text, size) {
  const L = THEME.link || {};
  if (!L.color) {
    return new TextRun({ text: text, style: `Hyperlink`, size: size || FS.body, font: FONT.body });
  }
  return new TextRun({
    text: text,
    color: L.color,
    underline: L.underline ? { type: UnderlineType.SINGLE } : undefined,
    size: size || FS.body,
    font: FONT.body,
  });
}

// ============================================================
// 2. 引用注册表
// ============================================================

const CITES = new Map();      // key -> { n, label, url }，key = URL（有的话）否则文字
const FOOT_DEFS = new Map();  // 显式脚注定义：[^id]: 文字  →  id -> { label, url }
const FOOTNOTES = {};         // docx footnotes: { "1": { children: [Paragraph] } }
const PRE_REFS = [];          // md 原有「参考文献」小节条目 { label, url }

/**
 * 登记一条引用。URL 可选：没有 URL 时用引用文字作为主键，
 * 因此「材料里只有文字、没有链接」的规范学术脚注可以正常表达，
 * 不需要为了拿到编号/脚注而凭空补一个 URL。
 */
function citeEntry(label, url) {
  const key = url ? url : `text:` + String(label).trim();
  if (!CITES.has(key)) CITES.set(key, { n: CITES.size + 1, label: label, url: url || `` });
  return CITES.get(key);
}

const stats = { paragraphs: 0, headings: 0, tables: 0, images: 0, citeMarks: 0, inlineLinks: 0, footRefs: 0, unresolved: 0 };

// ============================================================
// 3. 行内分词器（tokenizer，替代单个大正则）
// ============================================================

const RE = {
  image: /!\[([^\]]*)\]\(\s*([^)\s]+)(?:\s+["'][^"']*["'])?\s*\)/y,
  // 脚注引用（标准 markdown 脚注语法）：此处不需要 URL
  footref: /\[\^([^\]\s]+)\]/y,
  // 标签内允许出现成对的 [ ]，以支持 GB/T 7714 的文献类型标识：[J] [EB/OL] [N] [M]
  link: /\[((?:[^\[\]]|\[[^\[\]]*\])+)\]\(\s*([^)\s]+)(?:\s+["'][^"']*["'])?\s*\)/y,
  strong: /\*\*([^*]+?)\*\*/y,
  em: /\*([^*\s][^*]*?)\*/y,
  del: /~~([^~]+?)~~/y,
  code: /`([^`]+?)`/y,
  autolink: /<((?:https?:\/\/|mailto:)[^>\s]+)>/y,
};

function matchAt(re, src, i) {
  re.lastIndex = i;
  return re.exec(src);
}

/** 把一行行内文本切成 token 数组；style 为继承的字符样式 */
function tokenize(src, style) {
  style = style || {};
  const tokens = [];
  let buf = ``;
  let i = 0;
  const flush = () => {
    if (buf) { tokens.push(Object.assign({ t: `text`, v: buf }, style)); buf = ``; }
  };

  while (i < src.length) {
    const c = src[i];

    // 转义字符：\[ \* \` 等原样输出
    if (c === `\\` && i + 1 < src.length) { buf += src[i + 1]; i += 2; continue; }

    // 图片必须先于链接判定，否则 ![alt](url) 会被当成链接（临场脚本的既有 bug）
    if (c === `!` && src[i + 1] === `[`) {
      const m = matchAt(RE.image, src, i);
      if (m) { flush(); tokens.push({ t: `image`, alt: m[1], src: m[2] }); i = RE.image.lastIndex; continue; }
    }

    if (c === `[`) {
      // 先试脚注引用 [^id]，再试普通链接
      if (src[i + 1] === `^`) {
        const mf = matchAt(RE.footref, src, i);
        if (mf) { flush(); tokens.push({ t: `footref`, id: mf[1] }); i = RE.footref.lastIndex; continue; }
      }
      const m = matchAt(RE.link, src, i);
      if (m) { flush(); tokens.push({ t: `link`, label: m[1], url: m[2] }); i = RE.link.lastIndex; continue; }
    }

    if (c === `<`) {
      const m = matchAt(RE.autolink, src, i);
      if (m) { flush(); tokens.push({ t: `link`, label: m[1], url: m[1] }); i = RE.autolink.lastIndex; continue; }
    }

    if (c === `*` && src[i + 1] === `*`) {
      const m = matchAt(RE.strong, src, i);
      if (m) {
        flush();
        tokenize(m[1], Object.assign({}, style, { b: true })).forEach((tk) => tokens.push(tk));
        i = RE.strong.lastIndex;
        continue;
      }
    }

    if (c === `*`) {
      const m = matchAt(RE.em, src, i);
      if (m) {
        flush();
        tokenize(m[1], Object.assign({}, style, { i: true })).forEach((tk) => tokens.push(tk));
        i = RE.em.lastIndex;
        continue;
      }
    }

    if (c === `~` && src[i + 1] === `~`) {
      const m = matchAt(RE.del, src, i);
      if (m) {
        flush();
        tokenize(m[1], Object.assign({}, style, { s: true })).forEach((tk) => tokens.push(tk));
        i = RE.del.lastIndex;
        continue;
      }
    }

    if (c === `\``) {
      const m = matchAt(RE.code, src, i);
      if (m) { flush(); tokens.push(Object.assign({ t: `text`, v: m[1], mono: true }, style)); i = RE.code.lastIndex; continue; }
    }

    buf += c;
    i++;
  }
  flush();
  return tokens;
}

// ============================================================
// 4. 引用识别（域名型 + 位置型）
// ============================================================

function hostOf(url) {
  try { return new URL(url).hostname.replace(/^www\./, ``).toLowerCase(); } catch (e) { return ``; }
}

/** 纯域名 / 与 URL 主机名同源的品牌名 → 判定为引用 */
function isDomainLike(label, url) {
  const l = String(label).trim();
  if (/^\[?\d{1,3}\]?$/.test(l)) return true;                       // [1] 这类已编号引用
  if (/^[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(l)) return true;          // stanford.edu / benchlm.ai
  const h = hostOf(url);
  if (!h) return false;
  const brand = h.split(`.`)[0];
  const ll = l.toLowerCase().replace(/\s+/g, ``);
  if (h === ll || brand === ll) return true;                        // GitHub → github.com
  if (ll.length >= 4 && !/[\u4e00-\u9fff]/.test(ll) && h.indexOf(ll) !== -1) return true;  // arXiv → arxiv.org
  return false;
}

/**
 * 位置型判定：紧贴前文（前面不是空格/左括号）且后接句末标点、行尾或另一个引用。
 * 这类是「句末来源标注」，如 `……专门准备[微软](url)。`，必须上标化。
 */
function classifyCitations(tokens) {
  const isCite = new Array(tokens.length).fill(false);

  for (let k = 0; k < tokens.length; k++) {
    if (tokens[k].t !== `link`) continue;
    if (CITE_DETECT === `off`) continue;
    if (CITE_DETECT === `all`) { isCite[k] = true; continue; }
    if (isDomainLike(tokens[k].label, tokens[k].url)) isCite[k] = true;
  }

  if (CITE_DETECT === `auto`) {
    for (let k = 0; k < tokens.length; k++) {
      if (tokens[k].t !== `link` || isCite[k]) continue;
      const prev = tokens[k - 1];
      const next = tokens[k + 1];
      const label = String(tokens[k].label);
      // 长句式标签（含空格且较长）视为正文链接，避免误伤「详见 [产品设计文档](url)」
      if (/\s/.test(label) && label.length > 12) continue;
      const prevTail = prev && prev.t === `text` ? prev.v.slice(-1) : ``;
      const attached = !!prev && prev.t === `text` && prevTail !== `` && !/[\s（(【《“"'：:,，]/.test(prevTail);
      let endsSentence = false;
      if (!next) endsSentence = true;
      else if (next.t === `link`) endsSentence = true;
      else if (next.t === `text`) endsSentence = /^[。！？；：，、）】》”"'.;!?)]/.test(next.v);
      if (attached && endsSentence) isCite[k] = true;
    }
  }

  for (let k = 0; k < tokens.length; k++) if (isCite[k]) tokens[k].cite = true;
  return tokens;
}

/**
 * 标点归一：GB/T 7714 要求上标置于句末标点之前。
 * md 里若写成「……。[stanford.edu](url)」，把标点搬到引用之后。
 */
function normalizeCitePunct(tokens) {
  for (let k = 1; k < tokens.length; k++) {
    const tk = tokens[k];
    const isMark = (tk.t === `link` && tk.cite) || tk.t === `footref`;
    if (!isMark) continue;
    const prev = tokens[k - 1];
    if (prev.t !== `text`) continue;
    const m = /([。！？；])$/.exec(prev.v);
    if (m) { prev.v = prev.v.slice(0, -1); tk.trailPunct = m[1]; }
  }
  return tokens;
}

// ============================================================
// 5. 行内渲染（token → docx run）
// ============================================================

function mkRun(text, o) {
  o = o || {};
  return new TextRun({
    text: text,
    bold: !!o.b,
    italics: !!o.i,
    strike: !!o.s,
    color: o.color || NEUTRAL.text,
    size: o.size || FS.body,
    font: o.mono ? MONO : (o.font || FONT.body),
  });
}

function citeNumberRuns(entries, size) {
  // 相邻引用合并为一个上标 [1,3]；无 URL 的条目不加超链接
  const sup = (text) => new TextRun({ text: text, superScript: true, size: size || FS.body, color: NEUTRAL.text, font: FONT.body });
  const runs = [sup(`[`)];
  entries.forEach((e, idx) => {
    if (idx > 0) runs.push(sup(`,`));
    if (e.url) runs.push(new ExternalHyperlink({ link: e.url, children: [sup(String(e.n))] }));
    else runs.push(sup(String(e.n)));
  });
  runs.push(sup(`]`));
  return runs;
}

function footnoteRuns(entries) {
  return entries.map((e) => {
    if (!FOOTNOTES[String(e.n)]) {
      // 无 URL 时脚注只输出文献文字，不追加分隔符与链接
      const kids = [new TextRun({ text: e.url ? e.label + ` — ` : e.label, size: FS.foot, color: NEUTRAL.secondary, font: FONT.body })];
      if (e.url) {
        kids.push(new ExternalHyperlink({ link: e.url, children: [linkTextRun(displayUrl(e.url), FS.foot)] }));
      }
      FOOTNOTES[String(e.n)] = {
        children: [new Paragraph({
          style: `FootnoteText`,
          alignment: AlignmentType.LEFT,
          spacing: { after: 0, line: 240, lineRule: `auto` },
          children: kids,
        })],
      };
    }
    return new FootnoteReferenceRun(e.n);
  });
}

/** URL 显示文字：去掉协议头与 www.（点击仍用完整 URL），缩短后更容易跟在标题后同行 */
function displayUrl(url) {
  return String(url).replace(/^https?:\/\//i, ``).replace(/^www\./i, ``);
}

function citeInlineRuns(entries) {
  const small = (text) => new TextRun({ text: text, size: FS.cite, color: NEUTRAL.muted, font: FONT.body });
  const runs = [small(`（`)];
  entries.forEach((e, idx) => {
    if (idx > 0) runs.push(small(`；`));
    if (e.url) runs.push(new ExternalHyperlink({ link: e.url, children: [small(e.label)] }));
    else runs.push(small(e.label));
  });
  runs.push(small(`）`));
  return runs;
}

/**
 * 拆分脚注定义文字：结尾带 URL 时拆出来（与 extract_text.py 的 `文字 — URL` 输出对齐，保证往返不丢信息）；
 * 没有 URL 就原样作为文献文字，不做任何补全。
 */
function splitFootDef(text) {
  const m = /^([\s\S]*?)\s*[\u2014\-]\s*((?:https?:\/\/|www\.)[^\s]+)$/.exec(String(text).trim());
  if (m) return { label: m[1].trim(), url: /^www\./i.test(m[2]) ? `https://` + m[2] : m[2] };
  return { label: String(text).trim(), url: `` };
}

/** tokens → runs（自动完成引用识别、合并、标点归一） */
function renderInline(rawTokens, opts) {
  opts = opts || {};
  const size = opts.size || FS.body;
  const tokens = normalizeCitePunct(classifyCitations(rawTokens));
  const runs = [];
  let k = 0;

  while (k < tokens.length) {
    const tk = tokens[k];

    if (tk.t === `text`) {
      if (tk.v) runs.push(mkRun(tk.v, { b: tk.b, i: tk.i, s: tk.s, mono: tk.mono, size: size, color: opts.color }));
      k++;
      continue;
    }

    if (tk.t === `image`) { k++; continue; }  // 行内图片交由块级处理

    // 显式脚注引用 [^id]：文字直接取自 [^id]: 定义，不推断、不补 URL
    if (tk.t === `footref`) {
      const group = [];
      let j = k;
      let trailPunct = ``;
      while (j < tokens.length) {
        const t2 = tokens[j];
        if (t2.t === `footref`) {
          const def = FOOT_DEFS.get(t2.id);
          if (def) {
            group.push(citeEntry(def.label, def.url));
            stats.footRefs++;
          } else {
            // 有引用无定义：不自作主张，原样保留文字并计入未解析
            stats.unresolved++;
            runs.push(mkRun(`[^` + t2.id + `]`, { size: size, color: opts.color }));
          }
          if (t2.trailPunct) trailPunct += t2.trailPunct;
          j++;
        } else if (t2.t === `text` && /^\s*$/.test(t2.v)) {
          j++;
        } else break;
      }
      if (group.length > 0) {
        const uniqF = [];
        const seenF = new Set();
        group.forEach((e) => { if (!seenF.has(e.n)) { seenF.add(e.n); uniqF.push(e); } });
        let marksF;
        if (CITE_STYLE === `footnote`) marksF = footnoteRuns(uniqF);
        else if (CITE_STYLE === `inline`) marksF = citeInlineRuns(uniqF);
        else marksF = citeNumberRuns(uniqF, size);
        marksF.forEach((r) => runs.push(r));
        stats.citeMarks += uniqF.length;
      }
      if (trailPunct) runs.push(mkRun(trailPunct, { size: size, color: opts.color }));
      k = j;
      continue;
    }

    if (tk.t === `link` && tk.cite) {
      // 收集相邻引用（中间只允许空白）
      const group = [];
      let j = k;
      let trailPunct = ``;
      while (j < tokens.length) {
        const t2 = tokens[j];
        if (t2.t === `link` && t2.cite) {
          group.push(citeEntry(t2.label, t2.url));
          if (t2.trailPunct) trailPunct += t2.trailPunct;
          j++;
        } else if (t2.t === `text` && /^\s*$/.test(t2.v)) {
          j++;
        } else break;
      }
      const uniq = [];
      const seen = new Set();
      group.forEach((e) => { if (!seen.has(e.n)) { seen.add(e.n); uniq.push(e); } });

      let marks;
      if (CITE_STYLE === `footnote`) marks = footnoteRuns(uniq);
      else if (CITE_STYLE === `inline`) marks = citeInlineRuns(uniq);
      else marks = citeNumberRuns(uniq, size);
      marks.forEach((r) => runs.push(r));
      stats.citeMarks += uniq.length;

      if (trailPunct) runs.push(mkRun(trailPunct, { size: size, color: opts.color }));
      k = j;
      continue;
    }

    if (tk.t === `link`) {
      // 正文链接：保留原位超链接
      stats.inlineLinks++;
      runs.push(new ExternalHyperlink({
        link: tk.url,
        children: [linkTextRun(tk.label, size)],
      }));
      k++;
      continue;
    }

    k++;
  }

  if (runs.length === 0) runs.push(mkRun(``, { size: size }));
  return runs;
}

function plainText(tokens) {
  return tokens.map((t) => {
    if (t.t === `text`) return t.v;
    if (t.t === `link`) return t.cite ? `` : t.label;
    return ``;   // footref / image 不计入纯文本（用于列宽与数字列判定）
  }).join(``).trim();
}

// ============================================================
// 6. 表格
// ============================================================

function buildTable(rows) {
  const ncol = Math.max.apply(null, rows.map((r) => r.length));
  const norm = rows.map((r) => {
    const c = r.slice();
    while (c.length < ncol) c.push(``);
    return c;
  });

  // 按内容长度分配列宽（8%~40%），比等分更耐看
  const weights = [];
  for (let c = 0; c < ncol; c++) {
    let maxLen = 4;
    for (let r = 0; r < norm.length; r++) {
      const s = plainText(tokenize(norm[r][c]));
      const len = (s.replace(/[\x00-\x7F]/g, ``).length * 2 + s.replace(/[^\x00-\x7F]/g, ``).length) / 2 + 2;
      if (len > maxLen) maxLen = len;
    }
    weights.push(Math.min(maxLen, 28));
  }
  const total = weights.reduce((a, b) => a + b, 0);
  const widths = weights.map((w) => {
    const ratio = Math.min(Math.max(w / total, 0.08), 0.4);
    return Math.floor(PAGE_W * ratio);
  });

  // 数字列右对齐
  const colAlign = [];
  for (let c = 0; c < ncol; c++) {
    let numeric = norm.length > 1;
    for (let r = 1; r < norm.length; r++) {
      const s = plainText(tokenize(norm[r][c]));
      if (s === `` || !/^[\d.,%％\s+\-~—约]+$/.test(s)) { numeric = false; break; }
    }
    colAlign.push(numeric ? AlignmentType.RIGHT : AlignmentType.CENTER);
  }

  const headerRow = new TableRow({
    tableHeader: true,
    cantSplit: true,      // 表头不得跨页拆分
    children: norm[0].map((cell, c) => new TableCell({
      // 三线表：仅表格顶线与表头下线，无竖线、无底色
      borders: THREE_LINE
        ? { top: { style: BorderStyle.SINGLE, size: 12, color: THEME.border }, bottom: { style: BorderStyle.SINGLE, size: 6, color: THEME.border }, left: NO_BORDER, right: NO_BORDER }
        : cellBorders,
      width: { size: widths[c], type: WidthType.DXA },
      shading: THREE_LINE ? undefined : { fill: THEME.headerBg, type: ShadingType.CLEAR },
      verticalAlign: VerticalAlign.CENTER,
      children: [new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 0, line: 260 },
        // 文字色须与上面 shading 同步判断：三线表无底色，若仍取 headerText（白）会白字白底不可见
        children: [new TextRun({ text: plainText(tokenize(cell)), bold: true, color: THREE_LINE ? THEME.primary : THEME.headerText, size: FS.table, font: FONT.heading })],
      })],
    })),
  });

  const lastIdx = norm.length - 2;   // dataRows 内的最后一行索引
  const dataRows = norm.slice(1).map((row, rIdx) => new TableRow({
    cantSplit: true,      // 单行内容不得被分页切开
    children: row.map((cell, c) => new TableCell({
      // 三线表：数据行无边框，仅最后一行补底线
      borders: THREE_LINE
        ? { top: NO_BORDER, bottom: rIdx === lastIdx ? { style: BorderStyle.SINGLE, size: 12, color: THEME.border } : NO_BORDER, left: NO_BORDER, right: NO_BORDER }
        : cellBorders,
      width: { size: widths[c], type: WidthType.DXA },
      shading: (!THREE_LINE && THEME.zebra && rIdx % 2 === 1) ? { fill: THEME.zebra, type: ShadingType.CLEAR } : undefined,
      verticalAlign: VerticalAlign.CENTER,
      children: [new Paragraph({
        alignment: colAlign[c],
        spacing: { after: 0, line: 260 },
        children: renderInline(tokenize(cell), { size: FS.table }),
      })],
    })),
  }));

  stats.tables++;
  return new Table({
    alignment: AlignmentType.CENTER,
    columnWidths: widths,
    margins: { top: 80, bottom: 80, left: 120, right: 120 },
    rows: [headerRow].concat(dataRows),
  });
}

// ============================================================
// 7. 块级解析
// ============================================================

const children = [];
let docTitle = flags.title || ``;
let inRefsSection = false;   // 命中 md 原有「参考文献」小节后，条目转存 PRE_REFS
let i = 0;

// ---------- 预扫描：收集显式脚注定义 [^id]: 文字 ----------
// 输入形态自适应：文件里有 [^id]: 定义就走显式脚注通道；
// 只有 [文字](URL) 就走域名/位置推断通道；两者共存时各自生效，用户无需选开关。
const skipLines = new Set();
for (let p = 0; p < lines.length; p++) {
  const m = /^\[\^([^\]\s]+)\]:\s*(.*)$/.exec(lines[p].trim());
  if (!m) continue;
  const parsed = splitFootDef(m[2]);
  FOOT_DEFS.set(m[1], parsed);
  skipLines.add(p);
}

if (FOOT_DEFS.size > 0) {
  // 跳过 extract_text.py 输出的「脚注：」小标题及其前的分隔线
  for (let p = 0; p < lines.length; p++) {
    const t = lines[p].trim();
    if (!/^(脚注[：:]|Footnotes?[:：])$/.test(t)) continue;
    skipLines.add(p);
    for (let q = p - 1; q >= 0; q--) {
      const prev = lines[q].trim();
      if (prev === ``) continue;
      if (/^(-{3,}|_{3,}|\*{3,})$/.test(prev)) skipLines.add(q);
      break;
    }
  }
}

if (CITE_DETECT === `all`) {
  console.error(`[md2docx] 警告：--cite-detect=all 会把文中所有链接无条件当作引用，`
    + `包括本来应该保留在正文的阅读链接；建议用 auto（默认）或显式脚注语法 [^id]。`);
}

function pushHeading(text, level) {
  stats.headings++;
  const conf = {
    1: { heading: HeadingLevel.HEADING_1, size: FS.h1, color: NEUTRAL.text, spacing: SPACING.h1 },
    2: { heading: HeadingLevel.HEADING_2, size: FS.h2, color: NEUTRAL.text, spacing: SPACING.h2 },
    3: { heading: HeadingLevel.HEADING_3, size: FS.h3, color: NEUTRAL.text, spacing: { before: 200, after: 100 } },
  }[level];
  children.push(new Paragraph({
    heading: conf.heading,
    alignment: AlignmentType.LEFT,
    spacing: conf.spacing,
    children: [new TextRun({ text: text, bold: true, size: conf.size, color: conf.color, font: FONT.heading })],
  }));
}

while (i < lines.length) {
  const raw = lines[i];
  const t = raw.trim();

  // 显式脚注定义行与「脚注：」小标题已在预扫描里收集，不重复渲染
  if (skipLines.has(i)) { i++; continue; }

  if (t === ``) { i++; continue; }

  // 代码围栏
  if (/^```/.test(t)) {
    i++;
    const code = [];
    while (i < lines.length && !/^```/.test(lines[i].trim())) { code.push(lines[i]); i++; }
    i++;
    code.forEach((cl) => {
      children.push(new Paragraph({
        alignment: AlignmentType.LEFT,
        shading: { fill: THEME.codeBg, type: ShadingType.CLEAR },
        spacing: { after: 0, line: 280 },
        indent: { left: 240, right: 240 },
        children: [new TextRun({ text: cl || ` `, size: FS.table, font: MONO, color: NEUTRAL.text })],
      }));
    });
    children.push(new Paragraph({ spacing: { after: 120 }, children: [] }));
    continue;
  }

  // 分隔线
  if (/^(-{3,}|\*{3,}|_{3,})$/.test(t)) {
    children.push(new Paragraph({
      border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: THEME.border, space: 1 } },
      spacing: { before: 160, after: 160 },
      children: [],
    }));
    i++;
    continue;
  }

  // 标题
  const hm = /^(#{1,4})\s+(.*)$/.exec(t);
  if (hm) {
    const level = hm[1].length;
    const text = hm[2].trim();
    if (level === 1) {
      if (!docTitle) docTitle = text;
      children.push(new Paragraph({
        heading: HeadingLevel.TITLE,
        alignment: AlignmentType.CENTER,
        spacing: { before: 240, after: 200 },
        children: [new TextRun({ text: text, bold: true, size: FS.title, color: NEUTRAL.text, font: FONT.heading })],
      }));
      stats.headings++;
      inRefsSection = false;
    } else if (CITE_DETECT !== `off` && /^(核心)?参考文献$|^References?$/i.test(text)) {
      // md 原有参考文献小节：条目转存，稍后与正文引用统一编号后输出
      // ⚠️ 仅当 cite-detect 开启时吸收；off 时不吸收，原样保留标题和内容
      inRefsSection = true;
    } else {
      inRefsSection = false;
      pushHeading(text, level - 1);
    }
    i++;
    continue;
  }

  // 表格
  if (t.startsWith(`|`)) {
    const rows = [];
    while (i < lines.length && lines[i].trim().startsWith(`|`)) {
      const cells = lines[i].trim().replace(/^\|/, ``).replace(/\|$/, ``).split(`|`).map((s) => s.trim());
      if (!cells.every((c) => /^:?-{2,}:?$/.test(c))) rows.push(cells);
      i++;
    }
    if (rows.length > 0) {
      children.push(new Paragraph({ spacing: { before: 80 }, children: [] }));
      children.push(buildTable(rows));
      children.push(new Paragraph({ spacing: { after: 120 }, children: [] }));
    }
    continue;
  }

  // 引用块
  if (/^>\s?/.test(t)) {
    const quote = [];
    while (i < lines.length && /^>\s?/.test(lines[i].trim())) { quote.push(lines[i].trim().replace(/^>\s?/, ``)); i++; }
    quote.forEach((q) => {
      children.push(new Paragraph({
        alignment: AlignmentType.LEFT,
        border: { left: { style: BorderStyle.SINGLE, size: 12, color: THEME.quoteBar, space: 8 } },
        indent: { left: 320 },
        spacing: { after: 80, line: SPACING.lineBody },
        children: renderInline(tokenize(q), { color: NEUTRAL.secondary }),
      }));
    });
    continue;
  }

  // 独立图片行
  const im = /^!\[([^\]]*)\]\(\s*([^)\s]+)\s*\)$/.exec(t);
  if (im) {
    const imgPath = path.isAbsolute(im[2]) ? im[2] : path.resolve(path.dirname(inPath), im[2]);
    if (fs.existsSync(imgPath)) {
      const ext = path.extname(imgPath).slice(1).toLowerCase();
      const type = ext === `jpg` ? `jpeg` : ext;
      try {
        children.push(new Paragraph({
          alignment: AlignmentType.CENTER,
          spacing: { before: 160, after: 60 },
          children: [new ImageRun({
            type: type,
            data: fs.readFileSync(imgPath),
            transformation: { width: 480, height: 300 },
            altText: { title: im[1] || `图片`, description: im[1] || `图片`, name: im[1] || `image` },
          })],
        }));
        if (im[1]) {
          children.push(new Paragraph({
            alignment: AlignmentType.CENTER,
            spacing: { after: 160 },
            children: [new TextRun({ text: im[1], size: FS.caption, color: NEUTRAL.secondary, font: FONT.body })],
          }));
        }
        stats.images++;
      } catch (e) {
        console.error(`[md2docx] 图片插入失败（已跳过）: ` + imgPath + ` — ` + e.message);
      }
    } else {
      console.error(`[md2docx] 图片不存在（已跳过）: ` + imgPath);
    }
    i++;
    continue;
  }

  // 参考文献小节内的非列表内容（内联段落、表格等）：跳过，不渲染
  // 列表项由下方列表处理器收集到 PRE_REFS
  if (inRefsSection && !/^\s*([-*+]|\d+[.)])\s/.test(raw)) {
    i++;
    continue;
  }

  // 列表（无序 / 有序），支持缩进层级
  const lm = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/.exec(raw);
  if (lm) {
    const indent = lm[1].replace(/\t/g, `  `).length;
    const level = Math.min(Math.floor(indent / 2), 2);
    const ordered = /\d/.test(lm[2]);
    const content = lm[3].trim();

    // 参考文献小节内的条目：只登记，不渲染
    if (inRefsSection) {
      const rm = /^\[([^\]]+)\]\(\s*([^)\s]+)\s*\)\s*$/.exec(content);
      if (rm) PRE_REFS.push({ label: rm[1], url: rm[2] });
      else PRE_REFS.push({ label: content, url: `` });
      i++;
      continue;
    }

    // 列表项常含 URL，一律左对齐，避免两端对齐拉散
    children.push(new Paragraph({
      alignment: AlignmentType.LEFT,
      numbering: { reference: ordered ? `md-decimal` : `md-bullet`, level: level },
      spacing: { after: 60, line: SPACING.lineBody },
      children: renderInline(tokenize(content), {}),
    }));
    stats.paragraphs++;
    i++;
    continue;
  }

  // 表题：**表1：xxx**
  if (/^\*\*表\s*\d+/.test(t)) {
    children.push(new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { before: 200, after: 100 },
      children: renderInline(tokenize(t), { size: FS.caption }),
    }));
    i++;
    continue;
  }

  // 整行加粗：副标题 / 报告日期
  if (/^\*\*.+\*\*$/.test(t)) {
    const inner = t.slice(2, -2);
    const isDate = /报告日期|日期：|Date:/.test(inner);
    children.push(new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { before: isDate ? 60 : 120, after: isDate ? 240 : 60 },
      children: [new TextRun({
        text: inner, bold: !isDate,
        size: isDate ? FS.date : FS.sub,
        color: isDate ? NEUTRAL.muted : NEUTRAL.secondary,
        font: FONT.body,
      })],
    }));
    i++;
    continue;
  }

  // 普通段落：中文正文两端对齐
  children.push(new Paragraph({
    style: `Body`,
    alignment: AlignmentType.BOTH,
    children: renderInline(tokenize(t), {}),
  }));
  stats.paragraphs++;
  i++;
}

// ============================================================
// 8. 参考文献 / 延伸阅读（与正文引用编号打通）
// ============================================================

const normUrl = (u) => String(u).replace(/\/$/, ``).replace(/^https?:\/\/(www\.)?/, ``);

function refTitleFor(url, fallback) {
  if (!url) return fallback;
  const hit = PRE_REFS.filter((r) => r.url === url)[0];
  if (hit) return hit.label;
  const hit2 = PRE_REFS.filter((r) => r.url && normUrl(r.url) === normUrl(url))[0];
  return hit2 ? hit2.label : fallback;
}

function refParagraph(prefix, title, url) {
  const runs = [new TextRun({ text: prefix, bold: true, size: FS.table, color: NEUTRAL.text, font: FONT.body })];
  // 无 URL 时只输出文献文字，不追加分隔符
  runs.push(new TextRun({ text: url ? ` ` + title + ` — ` : ` ` + title, size: FS.table, color: NEUTRAL.text, font: FONT.body }));
  if (url) {
    runs.push(new ExternalHyperlink({
      link: url,
      children: [linkTextRun(displayUrl(url), FS.table)],
    }));
  }
  // 参考文献：URL 直接跟在标题后流式输出，不做悬挂缩进、不强行换行
  return new Paragraph({
    alignment: AlignmentType.LEFT,   // 含长 URL，不用两端对齐
    spacing: { after: 60, line: 300 },
    children: runs,
  });
}

if (CITE_STYLE !== `footnote` && CITES.size > 0) {
  pushHeading(REFS_HEADING, 1);
  const sorted = Array.from(CITES.values()).sort((a, b) => a.n - b.n);
  sorted.forEach((e) => children.push(refParagraph(`[` + e.n + `]`, refTitleFor(e.url, e.label), e.url)));
}

// 未被正文引用的原有条目 → 延伸阅读
const citedNorm = new Set(Array.from(CITES.keys()).map(normUrl));
const extra = PRE_REFS.filter((r) => (r.url ? !citedNorm.has(normUrl(r.url)) : true));
if (extra.length > 0) {
  pushHeading(`延伸阅读`, 1);
  extra.forEach((r, idx) => children.push(refParagraph(`[E` + (idx + 1) + `]`, r.label, r.url)));
}

// ============================================================
// 9. 文档组装
// ============================================================

const headerText = flags.header === `none` ? `` : (flags.header || docTitle || ``);

const docOptions = {
  styles: {
    // ⚠️ 必须显式声明段落对齐：不写 w:jc 时会落到阅读器内置 Normal 样式，
    // 中文版 Word 内置正文是「两端对齐」，含长 URL 的行会被拉散成一字一空格；
    // LibreOffice 默认左对齐，因此只用 soffice 转 PDF 校验是看不出来的。
    default: {
      document: {
        run: { font: FONT.body, size: FS.body, color: NEUTRAL.text },
        paragraph: { alignment: AlignmentType.LEFT },
      },
    },
    paragraphStyles: [
      {
        id: `Title`, name: `Title`, basedOn: `Normal`,
        run: { size: FS.title, bold: true, color: NEUTRAL.text, font: FONT.heading },
        paragraph: { spacing: { before: 240, after: 200 }, alignment: AlignmentType.CENTER },
      },
      {
        id: `Heading1`, name: `Heading 1`, basedOn: `Normal`, next: `Normal`, quickFormat: true,
        run: { size: FS.h1, bold: true, color: NEUTRAL.text, font: FONT.heading },
        paragraph: { spacing: SPACING.h1, outlineLevel: 0, alignment: AlignmentType.LEFT },
      },
      {
        id: `Heading2`, name: `Heading 2`, basedOn: `Normal`, next: `Normal`, quickFormat: true,
        run: { size: FS.h2, bold: true, color: NEUTRAL.text, font: FONT.heading },
        paragraph: { spacing: SPACING.h2, outlineLevel: 1, alignment: AlignmentType.LEFT },
      },
      {
        id: `Heading3`, name: `Heading 3`, basedOn: `Normal`, next: `Normal`, quickFormat: true,
        run: { size: FS.h3, bold: true, color: NEUTRAL.text, font: FONT.heading },
        paragraph: { spacing: { before: 200, after: 100 }, outlineLevel: 2, alignment: AlignmentType.LEFT },
      },
      {
        id: `Body`, name: `Body`, basedOn: `Normal`,
        run: { size: FS.body, font: FONT.body, color: NEUTRAL.text },
        paragraph: {
          alignment: AlignmentType.BOTH,   // 中文正文两端对齐（正文已无裸 URL，不会被拉散）
          spacing: { after: SPACING.paraAfter, line: SPACING.lineBody },
          indent: { firstLine: SPACING.firstLine },
        },
      },
    ],
  },
  features: { updateFields: false },
  numbering: {
    config: [
      {
        reference: `md-bullet`,
        levels: [0, 1, 2].map((lv) => ({
          level: lv,
          format: LevelFormat.BULLET,
          text: [`•`, `◦`, `▪`][lv],
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 480 + lv * 360, hanging: 240 } } },
        })),
      },
      {
        reference: `md-decimal`,
        levels: [0, 1, 2].map((lv) => ({
          level: lv,
          format: LevelFormat.DECIMAL,
          text: `%` + (lv + 1) + `.`,
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 480 + lv * 360, hanging: 300 } } },
        })),
      },
    ],
  },
  sections: [{
    properties: {
      page: {
        size: { width: 11906, height: 16838 },
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 },
      },
    },
    headers: headerText ? {
      default: new Header({
        children: [new Paragraph({
          alignment: AlignmentType.RIGHT,
          children: [new TextRun({ text: headerText, size: FS.foot, color: NEUTRAL.muted, font: FONT.body })],
        })],
      }),
    } : undefined,
    footers: {
      default: new Footer({
        children: [new Paragraph({
          alignment: AlignmentType.CENTER,
          children: [
            new TextRun({ text: `第 `, size: FS.foot, color: NEUTRAL.muted }),
            new TextRun({ children: [PageNumber.CURRENT], size: FS.foot, color: NEUTRAL.muted }),
            new TextRun({ text: ` 页，共 `, size: FS.foot, color: NEUTRAL.muted }),
            new TextRun({ children: [PageNumber.TOTAL_PAGES], size: FS.foot, color: NEUTRAL.muted }),
            new TextRun({ text: ` 页`, size: FS.foot, color: NEUTRAL.muted }),
          ],
        })],
      }),
    },
    children: children,
  }],
};

if (Object.keys(FOOTNOTES).length > 0) docOptions.footnotes = FOOTNOTES;

const doc = new Document(docOptions);

Packer.toBuffer(doc).then((buffer) => {
  fs.writeFileSync(outPath, buffer);
  console.log(`saved: ` + outPath);
  console.log(`引用样式: ` + CITE_STYLE + ` | 识别策略: ` + CITE_DETECT + ` | 主题: ` + THEME_NAME);
  console.log(`统计 → 段落 ` + stats.paragraphs + `，标题 ` + stats.headings + `，表格 ` + stats.tables
    + `，图片 ` + stats.images + `，引用标记 ` + stats.citeMarks + `（其中显式脚注 ` + stats.footRefs + `）`
    + `，参考文献 ` + CITES.size + `（无 URL ` + Array.from(CITES.values()).filter((e) => !e.url).length + ` 条）`
    + `，正文链接 ` + stats.inlineLinks + `，延伸阅读 ` + extra.length);
  if (stats.unresolved > 0) {
    console.error(`[md2docx] 警告：` + stats.unresolved + ` 处 [^id] 引用找不到对应的 [^id]: 定义，已原样保留文字。`);
  }
}).catch((e) => {
  console.error(`[md2docx] 生成失败: ` + e.message);
  process.exit(1);
});
