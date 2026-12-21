import time
from functools import lru_cache

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from orders.wdl.skill_tool import wdl_to_page_ex
from orders.wdl.formatter import format_wdl, get_completions

app = FastAPI(title="WDL v1.0 Studio")
app.add_middleware(GZipMiddleware, minimum_size=1024)

MAX_CODE_CHARS = 200_000


class CompileReq(BaseModel):
    code: str = Field(max_length=MAX_CODE_CHARS)


@lru_cache(maxsize=128)
def _compile_cached(code: str) -> dict:
    t0 = time.perf_counter()
    page, diags = wdl_to_page_ex(code, title="WDL Preview")
    levels = [d.level for d in diags]
    return {
        "html": page,
        "diagnostics": [d.to_dict() for d in diags],
        "errors": levels.count("error"),
        "warnings": levels.count("warning"),
        "ms": round((time.perf_counter() - t0) * 1000, 1),
    }


@lru_cache(maxsize=1)
def _completions_cached() -> dict:
    return get_completions()


@app.post("/compile")
def compile_wdl(req: CompileReq):
    return _compile_cached(req.code)


@app.post("/format")
def format_code(req: CompileReq):
    return {"code": format_wdl(req.code)}


@app.get("/completions")
def completions():
    return _completions_cached()


STUDIO_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WDL v1.0 Studio</title>
<style>
  :root { --bg:#0b1120; --panel:#111a2e; --line:#243049; --text:#e2e8f0; --dim:#8a97b1;
          --accent:#38bdf8; --err:#f87171; --warn:#fbbf24; --info:#7dd3fc; }
  * { box-sizing:border-box; margin:0; padding:0; font-family:system-ui,sans-serif; }
  body { height:100vh; height:100dvh; display:flex; flex-direction:column; background:var(--bg); color:var(--text); }
  header { display:flex; align-items:center; gap:12px; padding:10px 16px; background:var(--panel); border-bottom:1px solid var(--line); flex:0 0 auto; }
  header h1 { font-size:15px; font-weight:700; color:var(--accent); margin-right:auto; }
  .seg { display:flex; border:1px solid var(--line); border-radius:6px; overflow:hidden; }
  .seg button { background:none; border:0; color:var(--dim); padding:6px 12px; font-size:12px; cursor:pointer; }
  .seg button.on { background:var(--line); color:var(--text); }
  select, .btn { background:var(--bg); color:var(--text); border:1px solid var(--line); border-radius:6px; padding:6px 10px; font-size:12px; cursor:pointer; }
  .btn.primary { background:#0ea5e9; border-color:#0ea5e9; color:#fff; font-weight:600; }
  .btn:disabled { opacity:.5; cursor:default; }
  :focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
  main { flex:1; display:flex; min-height:0; }
  .left { width:44%; min-width:220px; max-width:80%; display:flex; flex-direction:column; min-height:0; overflow:hidden; }
  .right { flex:1; min-width:220px; background:#1b2438; display:flex; justify-content:center; min-height:0; padding:0; }
  #resizer-v, #resizer-h { background:var(--line); flex:0 0 6px; touch-action:none; }
  #resizer-v { width:6px; cursor:col-resize; }
  #resizer-h { height:6px; cursor:row-resize; }
  #resizer-v:hover, #resizer-h:hover { background:var(--accent); }
  #yzed-hl-wrap { position:relative; flex:1 1 auto; min-height:0; overflow:hidden; background:#050a16; }
  #yzed-hl-wrap.dragover { outline:2px dashed var(--accent); outline-offset:-4px; background:#0f1d36; }
  #yzed-hl-pre, #code {
    margin:0; padding:14px 14px 74px 14px; border:0;
    font-family:ui-monospace,Menlo,Consolas,monospace;
    font-size:13px; line-height:20px; letter-spacing:0;
    tab-size:2; white-space:pre; overflow:auto;
    box-sizing:border-box; scrollbar-gutter:stable;
    font-variant-ligatures:none;
  }
  #yzed-hl-pre { position:absolute; top:0; left:0; width:100%; height:100%; display:block; pointer-events:none; color:#e2e8f0; }
  #code { position:absolute; top:0; left:0; width:100%; height:100%; display:block; background:transparent; color:transparent;
          caret-color:#f8fafc; resize:none; outline:none; }
  .t-s { color:#86efac } .t-c { color:#c4b5fd } .t-i { color:#fde047 } .t-k { color:#38bdf8; font-weight:400 }
  #yzed-completions { flex:0 0 auto; display:flex; flex-wrap:wrap; gap:4px; padding:6px 8px;
                      background:#0f172a; border-top:1px solid var(--line); font-family:ui-monospace,monospace; font-size:11px; }
  #yzed-completions button { padding:2px 7px; border-radius:4px; border:1px solid #334155;
                             background:#1e293b; color:#e2e8f0; cursor:pointer; }
  #yzed-completions button:hover { background:#334155; }
  #console { flex:0 0 150px; overflow:auto; background:var(--panel); font-size:12px; }
  #status { padding:6px 12px; color:var(--dim); border-bottom:1px solid var(--line); position:sticky; top:0; background:var(--panel); }
  #status.bad { color:var(--err); }
  .diag { display:flex; gap:10px; padding:5px 12px; cursor:pointer; border-bottom:1px solid #18233a; }
  .diag:hover { background:#16213a; }
  .diag .pos { color:var(--dim); min-width:78px; font-family:ui-monospace,monospace; }
  .diag .code { font-family:ui-monospace,monospace; min-width:44px; }
  .diag.error .code { color:var(--err); } .diag.warning .code { color:var(--warn); } .diag.info .code { color:var(--info); }
  .diag .hint { color:var(--dim); display:block; }
  #frame { width:100%; transition:width .15s; background:#fff; }
  .right.framed { padding:16px 0; } .right.framed #frame { border-radius:8px; box-shadow:0 0 0 1px var(--line); }
  iframe { width:100%; height:100%; border:0; background:#fff; border-radius:inherit; }
</style>
</head>
<body>
<header>
  <h1>WDL v1.0 Studio</h1>
  <select id="snip" aria-label="Insert snippet"><option value="">Insert snippet…</option></select>
  <div class="seg" id="vp" role="group" aria-label="Preview width">
    <button data-w="100%" class="on">Desktop</button><button data-w="768px">Tablet</button><button data-w="390px">Mobile</button>
  </div>
  <button class="btn" id="btnFormat">Format</button>
  <button class="btn" id="btnExport" title="Download single standalone index.html">Download HTML</button>
  <button class="btn" id="btn-dl-split" title="Download separate index.html, styles.css, and app.js">Download HTML/CSS/JS</button>
  <button class="btn primary" id="btnRun">Compile</button>
</header>
<main>
  <section class="left">
    <div id="yzed-hl-wrap">
      <pre id="yzed-hl-pre" aria-hidden="true"></pre>
      <textarea id="code" spellcheck="false" wrap="off" aria-label="WDL source"></textarea>
    </div>
    <div id="yzed-completions"></div>
    <div id="resizer-h" title="Drag to resize console"></div>
    <div id="console" aria-live="polite"><div id="status">Ready</div><div id="list"></div></div>
  </section>
  <div id="resizer-v" title="Drag to resize editor / preview"></div>
  <section class="right" id="right"><div id="frame"><iframe id="preview" title="Preview" sandbox="allow-scripts allow-modals"></iframe></div></section>
</main>
<script>
const $ = id => document.getElementById(id);
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch {} }
};

const SNIPPETS = {
  "Navbar": `NV#top_nav {gy90, , , pad=16 g=16} [
  TX2="My App" {w, , , tw=b ts=3}
  BT1="Sign In" {bl, 2, , wT bl80H} !c{open:login}
]
`,
  "Hero": `CD1 {w, , , pad=32} [
  TX1="Build faster" {gy90, , , tw=b ts=4}
  TX3="One line of WDL, one element on the page." {gy60}
  BT1="Get started" {bl, 3, , wT bl80H} !c{alert:Welcome}
]
`,
  "KPI row": `RW#kpis {gy10, , , pad=24 g=16} [
  CD1 {w, , , pad=16} [
    TX3="Users" {gy60, , , tw=m}
    TX2="1,284" {gy90, , , tw=b ts=4}
  ]
  CD1 {w, , , pad=16} [
    TX3="Revenue" {gy60, , , tw=m}
    TX2="48k" {gy90, , , tw=b ts=4}
  ]
  CD1 {w, , , pad=16} [
    TX3="Uptime" {gy60, , , tw=m}
    TX2="99.9%" {gy90, , , tw=b ts=4}
  ]
]
`,
  "Pricing (3 cards)": `RW#pricing {gy10, , , pad=24 g=16} [
  CD1 {w, , , pad=24} [
    TX3="Starter" {gy80, , , tw=m}
    TX2="Free" {gy90, , , tw=b ts=4}
    BT1="Choose" {gy20, 2, , gy90T}
  ]
  CD1 {gy90, , , pad=24} [
    TX3="Pro" {gy20, , , tw=m}
    TX2="19 / mo" {w, , , tw=b ts=4}
    BT1="Choose" {bl, 2, , wT bl80H}
  ]
  CD1 {w, , , pad=24} [
    TX3="Team" {gy80, , , tw=m}
    TX2="79 / mo" {gy90, , , tw=b ts=4}
    BT1="Choose" {gy20, 2, , gy90T}
  ]
]
`,
  "Login modal": `MD1#login {w, , , pad=24} [
  TX2="Sign in" {gy90, , , tw=b ts=3}
  IN1="Email" {w, 2}
  IN1="Password" {w, 2}
  BT1="Continue" {bl, 2, , wT bl80H} !c{alert:Signed in}
  BT1="Close" {gy20, 2, , gy90T} !c{close:login}
]
`
};
const STARTER = SNIPPETS["Navbar"] + SNIPPETS["KPI row"] + SNIPPETS["Login modal"];

const ta = $('code'), pre = $('yzed-hl-pre'), statusEl = $('status'), listEl = $('list');

const ESC = { '&':'&amp;', '<':'&lt;', '>':'&gt;' };
const esc = s => s.replace(/[&<>]/g, c => ESC[c]);
const TOKEN = /("([^"\\\n]|\\.)*"?|!c\{[^}]*\}?|#[A-Za-z_]\w*|\b[A-Z]{2}\d?\b)/g;
const highlight = src => esc(src).replace(TOKEN, m => {
  const c = m[0] === '"' ? 's' : m[0] === '!' ? 'c' : m[0] === '#' ? 'i' : 'k';
  return `<span class="t-${c}">${m}</span>`;
});
const syncScroll = () => { pre.scrollTop = ta.scrollTop; pre.scrollLeft = ta.scrollLeft; };
let hlFrame = 0;
const sync = () => {
  if (hlFrame) return;
  hlFrame = requestAnimationFrame(() => {
    hlFrame = 0;
    const v = ta.value;
    pre.innerHTML = highlight(v) + (v.endsWith('\n') ? ' ' : '');
    syncScroll();
  });
};

let lastHtml = '', timer = 0, ctrl = null, lastSrc = null, activePreviewPage = null;
window.addEventListener('message', e => {
  if (e.data && e.data.type === 'wdl-nav' && e.data.page) {
    activePreviewPage = e.data.page;
    run(true);
  }
});
const cache = new Map();
const CACHE_MAX = 30;
const schedule = () => { clearTimeout(timer); timer = setTimeout(run, 300); };

function setStatus(text, bad) { statusEl.textContent = text; statusEl.className = bad ? 'bad' : ''; }

function render(d) {
  lastHtml = d.html;
  const navScript = '<scr' + 'ipt>' +
    'document.addEventListener("click", function(ev) {' +
    '  var el = ev.target && ev.target.closest ? ev.target.closest("a[href], button[data-href]") : null;' +
    '  if (!el) return;' +
    '  var href = (el.getAttribute("href") || el.getAttribute("data-href") || "").trim();' +
    '  if (!href || href[0] === "#" || href.indexOf("http:") === 0 || href.indexOf("https:") === 0 || href.indexOf("mailto:") === 0 || href.indexOf("tel:") === 0) return;' +
    '  ev.preventDefault();' +
    '  ev.stopPropagation();' +
    '  var page = href.indexOf("./") === 0 ? href.slice(2) : href;' +
    '  if (page && page.indexOf(".html") === -1) page += ".html";' +
    '  parent.postMessage({ type: "wdl-nav", page: page }, "*");' +
    '}, true);' +
    '</scr' + 'ipt>';
  const wdlRuntime = "<script>(() => {\n  const getStore = (p) => p === '!!' ? sessionStorage : p === '!' ? localStorage : null;\n  const timers = new WeakMap();\n\n  const showToast = (msg, ms = 2500) => {\n    let el = document.getElementById('wdl-toast');\n    if (!el) {\n      el = document.createElement('div');\n      el.id = 'wdl-toast';\n      Object.assign(el.style, {\n        position: 'fixed', bottom: '20px', right: '20px', padding: '10px 16px',\n        background: '#0f172a', color: '#fff', borderRadius: '8px',\n        fontSize: '14px', zIndex: 9999, transition: 'opacity .2s'\n      });\n      document.body.appendChild(el);\n    }\n    el.textContent = msg;\n    el.style.opacity = '1';\n    clearTimeout(el._t);\n    el._t = setTimeout(() => { el.style.opacity = '0'; }, ms);\n  };\n\n  const runAction = (raw, triggerEl) => {\n    const persist = raw.endsWith('!!') ? '!!' : raw.endsWith('!') ? '!' : '';\n    const clean = persist ? raw.slice(0, -persist.length) : raw;\n    const store = getStore(persist);\n\n    const mGrp = clean.match(/@([\\w-]+)/);\n    const grp = mGrp ? mGrp[1] : null;\n    const mAnim = clean.match(/~([sf])/);\n    const anim = mAnim ? mAnim[1] : null;\n    const body = clean.replace(/@[\\w-]+|~[sf]/g, '');\n\n    const parts = body.split(':');\n    const action = parts[0];\n    const target = (parts[1] || '').replace(/^\"|\"$/g, '');\n    const arg = parts[2];\n\n    if (action === 'toast') return showToast(target, Number(arg) || 2500);\n    if (action === 'theme') {\n      const dark = document.documentElement.classList.toggle('wdl-dark');\n      if (store) store.setItem('wdl-theme', dark ? 'dark' : 'light');\n      return;\n    }\n    if (action === 'copy') {\n      const el = document.querySelector(target);\n      navigator.clipboard?.writeText(el ? el.innerText.trim() : target);\n      return;\n    }\n\n    const el = target.startsWith('#') || target.startsWith('.') ? document.querySelector(target) : null;\n    if (!el) return;\n\n    if (action === 'filt') {\n      const q = (triggerEl.value || '').toLowerCase();\n      [...el.children].forEach(c => { c.style.display = c.innerText.toLowerCase().includes(q) ? '' : 'none'; });\n      return;\n    }\n    if (action === 'add') {\n      const next = (Number(el.textContent) || 0) + (Number(arg) || 1);\n      el.textContent = next;\n      if (store) store.setItem(`wdl-val:${target}`, String(next));\n      return;\n    }\n    if (action === 'set') {\n      el.textContent = arg ?? '';\n      if (store) store.setItem(`wdl-val:${target}`, String(arg ?? ''));\n      return;\n    }\n\n    if (grp && (action === 'open' || action === 'tog' || action === 'act')) {\n      document.querySelectorAll(`[data-wdl-grp=\"${grp}\"]`).forEach(o => {\n        if (o !== el) { o.classList.remove('wdl-open', 'wdl-act'); o.hidden = action !== 'act'; }\n      });\n      el.setAttribute('data-wdl-grp', grp);\n    }\n    if (anim) el.classList.add(`wdl-anim-${anim}`);\n    if (action === 'open') { el.hidden = false; el.classList.add('wdl-open'); }\n    if (action === 'close') { el.hidden = true; el.classList.remove('wdl-open'); }\n    if (action === 'tog') { el.hidden = !el.hidden; el.classList.toggle('wdl-open', !el.hidden); }\n    if (action === 'act') { el.hidden = false; el.classList.add('wdl-act'); }\n  };\n\n  const bind = (evt, attr) => {\n    document.addEventListener(evt, (e) => {\n      const node = e.target.closest(`[data-wdl-${attr}]`);\n      if (!node) return;\n      if (evt === 'submit') e.preventDefault();\n      const cmds = node.getAttribute(`data-wdl-${attr}`).split(';').map(s => s.trim()).filter(Boolean);\n      const exec = () => cmds.forEach(c => runAction(c, node));\n      const msMatch = attr === 'i' && cmds[0]?.match(/:(\\d+)$/);\n      if (msMatch) {\n        clearTimeout(timers.get(node));\n        timers.set(node, setTimeout(exec, Number(msMatch[1])));\n      } else exec();\n    });\n  };\n\n  [['click', 'c'], ['input', 'i'], ['submit', 's'], ['mouseenter', 'h']].forEach(([e, a]) => bind(e, a));\n\n  if (localStorage.getItem('wdl-theme') === 'dark') document.documentElement.classList.add('wdl-dark');\n  document.querySelectorAll('[id]').forEach(el => {\n    const saved = localStorage.getItem(`wdl-val:#${el.id}`) ?? sessionStorage.getItem(`wdl-val:#${el.id}`);\n    if (saved !== null) el.textContent = saved;\n  });\n})();\n</script>";
  const injectedHtml = d.html.includes('</body>') ? d.html.replace('</body>', navScript + wdlRuntime + '</body>') : d.html + navScript + wdlRuntime;
  $('preview').srcdoc = injectedHtml;
  const plural = n => n === 1 ? '' : 's';
  setStatus(`${d.errors} error${plural(d.errors)} · ${d.warnings} warning${plural(d.warnings)} · ${d.ms} ms`, d.errors);
  const frag = document.createDocumentFragment();
  for (const x of d.diagnostics) {
    const row = document.createElement('div');
    row.className = 'diag ' + x.level; row.tabIndex = 0;
    row.dataset.line = x.line; row.dataset.col = x.col;
    const pos = Object.assign(document.createElement('span'), { className: 'pos', textContent: `line ${x.line}:${x.col}` });
    const code = Object.assign(document.createElement('span'), { className: 'code', textContent: x.code });
    const msg = document.createElement('span'); msg.textContent = x.message;
    if (x.hint) {
      const h = document.createElement('span'); h.className = 'hint'; h.textContent = x.hint; msg.appendChild(h);
    }
    row.append(pos, code, msg);
    frag.appendChild(row);
  }
  listEl.replaceChildren(frag);
}

async function run(force) {
  clearTimeout(timer);
  const fullCode = ta.value;
  store.set('wdl.code', fullCode);
  let code = fullCode;
  let currentLabel = '';
  if (typeof parseMultiPages === 'function') {
    const pages = parseMultiPages(fullCode);
    if (pages && pages.length) {
      let target = pages.find(pg => pg.name === activePreviewPage);
      if (!target) {
        target = pages[0];
        activePreviewPage = target.name;
      }
      code = target.code;
      currentLabel = ` [${target.name} · ${pages.length} pages]`;
    }
  }
  const cacheKey = code;
  if (force !== true && (fullCode + '::' + activePreviewPage) === lastSrc) return;
  ctrl?.abort();
  ctrl = new AbortController();
  let d = cache.get(cacheKey);
  if (d) { cache.delete(cacheKey); }
  else {
    try {
      const r = await fetch('/compile', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code }), signal: ctrl.signal
      });
      if (!r.ok) throw new Error('http ' + r.status);
      d = await r.json();
    } catch (e) {
      if (e.name !== 'AbortError') setStatus('Server not reachable', true);
      return;
    }
  }
  cache.set(cacheKey, d);
  if (cache.size > CACHE_MAX) cache.delete(cache.keys().next().value);
  lastSrc = fullCode + '::' + activePreviewPage;
  render(d);
  if (currentLabel) setStatus(statusEl.textContent + currentLabel, d.errors);
}

function jump(line, col) {
  const lines = ta.value.split('\n');
  let off = 0;
  for (let i = 0; i < line - 1 && i < lines.length; i++) off += lines[i].length + 1;
  off += col - 1;
  ta.focus(); ta.setSelectionRange(off, off + 1);
  ta.scrollTop = Math.max(0, (line - 4) * 20);
  syncScroll();
}

listEl.addEventListener('click', e => {
  const r = e.target.closest('.diag'); if (r) jump(+r.dataset.line, +r.dataset.col);
});
listEl.addEventListener('keydown', e => {
  if (e.key !== 'Enter') return;
  const r = e.target.closest('.diag'); if (r) jump(+r.dataset.line, +r.dataset.col);
});

function insertText(text) {
  ta.focus();
  if (!document.execCommand('insertText', false, text)) {
    ta.setRangeText(text, ta.selectionStart, ta.selectionEnd, 'end');
    sync(); schedule();
  }
}

ta.addEventListener('input', () => { sync(); schedule(); });
ta.addEventListener('scroll', syncScroll, { passive: true });
ta.addEventListener('keydown', e => {
  if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); insertText('  '); }
  else if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); run(true); }
});

/* ---------- drag and drop file loader ---------- */
const hlWrap = $('yzed-hl-wrap');
['dragenter', 'dragover'].forEach(ev => {
  hlWrap.addEventListener(ev, e => {
    e.preventDefault();
    e.stopPropagation();
    hlWrap.classList.add('dragover');
  });
});
['dragleave', 'drop'].forEach(ev => {
  hlWrap.addEventListener(ev, e => {
    e.preventDefault();
    e.stopPropagation();
    hlWrap.classList.remove('dragover');
  });
});
hlWrap.addEventListener('drop', e => {
  const file = e.dataTransfer?.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    if (typeof reader.result !== 'string') return;
    ta.value = reader.result;
    sync();
    run(true);
    setStatus(`Loaded ${file.name}`, false);
  };
  reader.readAsText(file);
});

/* ---------- export HTML / CSS / JS ---------- */
function downloadTextFile(filename, content, mime) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

async function getCompiledHtml() {
  const res = await fetch('/compile', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code: ta.value })
  });
  const data = await res.json();
  return data.html || '';
}

function splitBundle(fullHtml) {
  const parser = new DOMParser();
  const doc = parser.parseFromString(fullHtml, 'text/html');

  const cssParts = [];
  doc.querySelectorAll('style').forEach(el => {
    cssParts.push(el.textContent.trim());
    el.remove();
  });

  const jsParts = [];
  doc.querySelectorAll('script').forEach(el => {
    if (!el.src) {
      jsParts.push(el.textContent.trim());
      el.remove();
    }
  });

  const link = doc.createElement('link');
  link.rel = 'stylesheet';
  link.href = 'styles.css';
  doc.head.appendChild(link);

  const script = doc.createElement('script');
  script.src = 'app.js';
  script.defer = true;
  doc.body.appendChild(script);

  return {
    html: '<!DOCTYPE html>\n' + doc.documentElement.outerHTML,
    css: cssParts.join('\n\n'),
    js: jsParts.join('\n\n')
  };
}

const dlHtmlBtn = $('btn-dl-html');
if (dlHtmlBtn) {
  dlHtmlBtn.addEventListener('click', async () => {
    const html = await getCompiledHtml();
    if (!html) return;
    downloadTextFile('index.html', html, 'text/html;charset=utf-8');
    if (typeof setStatus === 'function') setStatus('Downloaded index.html', false);
  });
}

function parseMultiPages(code) {
  const re = /^\/\/\s*===\s*page:\s*([^=\n]+?)\s*===\s*$/gm;
  const matches = [...code.matchAll(re)];
  if (!matches.length) return null;
  const pages = [];
  for (let i = 0; i < matches.length; i++) {
    let name = matches[i][1].trim();
    if (!name.endsWith('.html')) name += '.html';
    const start = matches[i].index + matches[i][0].length;
    const end = i + 1 < matches.length ? matches[i + 1].index : code.length;
    pages.push({ name, code: code.slice(start, end).trim() });
  }
  return pages;
}

const dlSplitBtn = $('btn-dl-split');
if (dlSplitBtn) {
  dlSplitBtn.addEventListener('click', async () => {
    const pages = parseMultiPages(ta.value);
    if (!pages) {
      const html = await getCompiledHtml();
      if (!html) return;
      const files = splitBundle(html);
      downloadTextFile('index.html', files.html, 'text/html;charset=utf-8');
      setTimeout(() => downloadTextFile('styles.css', files.css, 'text/css;charset=utf-8'), 150);
      setTimeout(() => downloadTextFile('app.js', files.js, 'application/javascript;charset=utf-8'), 300);
      if (typeof setStatus === 'function') setStatus('Downloaded index.html, styles.css, app.js', false);
      return;
    }
    const allCss = [];
    const allJs = [];
    const htmlFiles = [];
    for (const pg of pages) {
      const res = await fetch('/compile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: pg.code })
      });
      if (!res.ok) {
        if (typeof setStatus === 'function') setStatus(`Compile failed for ${pg.name}`, true);
        return;
      }
      const data = await res.json();
      const rawHtml = data.html || data.page || '';
      const files = splitBundle(rawHtml);
      if (files.css && !allCss.includes(files.css)) allCss.push(files.css);
      if (files.js && !allJs.includes(files.js)) allJs.push(files.js);
      htmlFiles.push({ name: pg.name, html: files.html });
    }
    let delay = 0;
    for (const hf of htmlFiles) {
      setTimeout(() => downloadTextFile(hf.name, hf.html, 'text/html;charset=utf-8'), delay);
      delay += 150;
    }
    setTimeout(() => downloadTextFile('styles.css', allCss.join('\n\n'), 'text/css;charset=utf-8'), delay);
    setTimeout(() => downloadTextFile('app.js', allJs.join('\n\n'), 'application/javascript;charset=utf-8'), delay + 150);
    if (typeof setStatus === 'function') {
      setStatus(`Downloaded ${htmlFiles.map(x => x.name).join(', ')}, styles.css, app.js`, false);
    }
  });
}

ta.value = store.get('wdl.code') || STARTER;
sync();
run(true);

const snipSel = $('snip');
snipSel.append(...Object.keys(SNIPPETS).map(k => new Option(k, k)));
snipSel.onchange = e => {
  const s = SNIPPETS[e.target.value]; if (!s) return;
  const before = ta.value.slice(0, ta.selectionStart);
  insertText((before && !before.endsWith('\n') ? '\n' : '') + s);
  e.target.value = '';
};

$('btnRun').onclick = () => run(true);

$('btnFormat').onclick = async e => {
  const btn = e.currentTarget; btn.disabled = true;
  try {
    const res = await fetch('/format', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code: ta.value })
    });
    if (!res.ok) throw new Error();
    const data = await res.json();
    if (typeof data.code === 'string' && data.code !== ta.value) {
      ta.focus(); ta.select();
      if (!document.execCommand('insertText', false, data.code)) { ta.value = data.code; sync(); }
      run();
    }
  } catch { setStatus('Format failed', true); }
  finally { btn.disabled = false; }
};

$('btnExport').onclick = () => {
  const url = URL.createObjectURL(new Blob([lastHtml], { type: 'text/html' }));
  const a = Object.assign(document.createElement('a'), { href: url, download: 'wdl_page.html' });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

$('vp').onclick = e => {
  const b = e.target.closest('button'); if (!b) return;
  for (const x of $('vp').children) x.classList.toggle('on', x === b);
  $('frame').style.width = b.dataset.w;
  $('right').classList.toggle('framed', b.dataset.w !== '100%');
};

const bar = $('yzed-completions');
bar.addEventListener('click', e => {
  const b = e.target.closest('button'); if (b) insertText(b.textContent);
});
fetch('/completions').then(r => r.json()).then(data => {
  const frag = document.createDocumentFragment();
  for (const tok of data.components || []) {
    const b = document.createElement('button');
    b.type = 'button'; b.textContent = tok;
    frag.appendChild(b);
  }
  bar.appendChild(frag);
}).catch(() => {});

function dragger(el, onMove) {
  el.addEventListener('pointerdown', e => {
    e.preventDefault();
    el.setPointerCapture(e.pointerId);
    let f = 0;
    const move = ev => { if (f) return; f = requestAnimationFrame(() => { f = 0; onMove(ev); }); };
    const up = () => {
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerup', up);
      el.removeEventListener('pointercancel', up);
    };
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
  });
}
const mainEl = document.querySelector('main'), leftEl = document.querySelector('.left'), consoleEl = $('console');
dragger($('resizer-v'), ev => {
  const r = mainEl.getBoundingClientRect();
  leftEl.style.width = Math.min(80, Math.max(20, (ev.clientX - r.left) / r.width * 100)) + '%';
});
dragger($('resizer-h'), ev => {
  const h = leftEl.getBoundingClientRect().bottom - ev.clientY;
  consoleEl.style.flex = `0 0 ${Math.min(500, Math.max(60, h))}px`;
});

run(true);
</script>
</body>
</html>"""

_STUDIO_BYTES_HEADERS = {"Cache-Control": "no-cache"}


@app.get("/", response_class=HTMLResponse)
def studio():
    return HTMLResponse(STUDIO_HTML, headers=_STUDIO_BYTES_HEADERS)
