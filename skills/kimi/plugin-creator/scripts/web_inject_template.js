// web_inject_template.js — Web-to-Skill injected script template
//
// Usage: this file is a TEMPLATE, not plugin content that can be registered as-is.
// When generating a plugin, copy it to skills/<name>/scripts/<name>.js and rewrite it
// based on real captured network traffic.
//
// At runtime, the agent reads this script, replaces the PARAMS placeholder with the user's
// parameters, and injects it into the target site's tab via the InAppBrowser tool's evaluate
// action. The script runs in the page context: fetch automatically carries the site's login
// cookies, so no credentials are needed.
//
// Performance conventions (do not delete; slowness comes from "too many steps x one LLM round
// trip per step" and from "scripts hanging until the timeout"):
// - every fetch has its own 8s AbortController timeout and fails fast, never waiting for the
//   platform's 15s fallback;
// - any loop fetching N items runs concurrently inside the page (Promise.all / mapLimit) and
//   gets everything in one injection; never let the agent navigate + read_page item by item;
// - return only compact fields; truncate detail bodies to maxChars instead of stuffing full
//   text into the result;
// - do not read document.cookie or write localStorage — it is unnecessary and avoids touching
//   credentials.

(async (PARAMS) => {
  // PARAMS example: { query: "user query", limit: 10, detailUrls: [...] }

  // fetch with timeout: each request aborts itself after 8 seconds
  function fetchT(url, opts, ms) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), ms || 8000);
    return fetch(url, Object.assign({}, opts || {}, { signal: ctrl.signal }))
      .finally(() => clearTimeout(timer));
  }
  // concurrency limiter: run worker over items in batches of conc (fetch all N items in one injection)
  async function mapLimit(items, conc, worker) {
    const out = new Array(items.length);
    let idx = 0;
    await Promise.all(new Array(Math.min(conc, items.length)).fill(0).map(async () => {
      while (idx < items.length) {
        const i = idx++;
        out[i] = await worker(items[i], i);
      }
    }));
    return out;
  }

  const { query, limit = 10 } = PARAMS;

  // TODO(fill in at generation time): replace with the real internal API captured from network traffic.
  // It must come from a real network detail / evaluate verification; never make it up from memory.
  const url = `https://example.com/api/search?q=${encodeURIComponent(query)}&limit=${limit}`;

  const resp = await fetchT(url, {
    headers: { Accept: 'application/json' },
    credentials: 'include', // same-origin requests carry cookies by default; declare it explicitly for cross-origin
  });
  if (!resp.ok) {
    return { ok: false, status: resp.status, hint: 'API error; the login session may have expired or the API may have changed' };
  }

  const data = await resp.json();

  // TODO(fill in at generation time): trim fields to the real response structure and keep the result compact.
  const items = (data.results || []).slice(0, limit).map((it) => ({
    title: it.title,
    url: it.url,
  }));

  // Batch-detail example: if you later need details for N entries, fetch them concurrently inside the page and get everything at once —
  // const details = await mapLimit(PARAMS.detailUrls || [], 4, async (u) => {
  //   const r = await fetchT(u, { credentials: 'include' });
  //   const doc = new DOMParser().parseFromString(await r.text(), 'text/html');
  //   doc.querySelectorAll('script,style,noscript').forEach((n) => n.remove());
  //   return { url: u, text: (doc.body?.innerText || '').slice(0, PARAMS.maxChars || 1200) };
  // });

  return { ok: true, count: items.length, items };
})(/* the agent fills in the params object here at runtime, e.g. {"query":"rust","limit":10} */)
