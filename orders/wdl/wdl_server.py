import time

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from orders.wdl.skill_tool import wdl_to_page_ex

app = FastAPI(title="WDL v1.0 Studio")


from orders.wdl.formatter import format_wdl, get_completions

class CompileReq(BaseModel):
    code: str


@app.post("/compile")
def compile_wdl(req: CompileReq):
    t0 = time.perf_counter()
    page, diags = wdl_to_page_ex(req.code, title="WDL Preview")
    return {
        "html": page,
        "diagnostics": [d.to_dict() for d in diags],
        "errors": sum(d.level == "error" for d in diags),
        "warnings": sum(d.level == "warning" for d in diags),
        "ms": round((time.perf_counter() - t0) * 1000, 1),
    }


@app.post("/format")
def format_code(req: CompileReq):
    return {"code": format_wdl(req.code)}


@app.get("/completions")
def completions():
    return get_completions()


@app.get("/", response_class=HTMLResponse)
def studio():
    return STUDIO_HTML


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
  body { height:100vh; display:flex; flex-direction:column; background:var(--bg); color:var(--text); }
  header { display:flex; align-items:center; gap:12px; padding:10px 16px; background:var(--panel); border-bottom:1px solid var(--line); }
  header h1 { font-size:15px; font-weight:700; color:var(--accent); margin-right:auto; }
  .seg { display:flex; border:1px solid var(--line); border-radius:6px; overflow:hidden; }
  .seg button { background:none; border:0; color:var(--dim); padding:6px 12px; font-size:12px; cursor:pointer; }
  .seg button.on { background:var(--line); color:var(--text); }
  select, .btn { background:var(--bg); color:var(--text); border:1px solid var(--line); border-radius:6px; padding:6px 10px; font-size:12px; cursor:pointer; }
  .btn.primary { background:#0ea5e9; border-color:#0ea5e9; color:#fff; font-weight:600; }
  :focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
  main { flex:1; display:grid; grid-template-columns:minmax(320px,1fr) 1.3fr; min-height:0; }
  .left { display:flex; flex-direction:column; min-height:0; border-right:1px solid var(--line); }
  textarea { flex:1; min-height:0; width:100%; background:#050a16; color:var(--text); border:0; padding:14px;
             font-family:ui-monospace,Menlo,monospace; font-size:13px; line-height:1.55; resize:none; outline:none; tab-size:2; }
  #console { height:150px; overflow:auto; background:var(--panel); border-top:1px solid var(--line); font-size:12px; }
  #status { padding:6px 12px; color:var(--dim); border-bottom:1px solid var(--line); position:sticky; top:0; background:var(--panel); }
  #status.bad { color:var(--err); }
  .diag { display:flex; gap:10px; padding:5px 12px; cursor:pointer; border-bottom:1px solid #18233a; }
  .diag:hover { background:#16213a; }
  .diag .pos { color:var(--dim); min-width:78px; font-family:ui-monospace,monospace; }
  .diag .code { font-family:ui-monospace,monospace; min-width:44px; }
  .diag.error .code { color:var(--err); } .diag.warning .code { color:var(--warn); } .diag.info .code { color:var(--info); }
  .diag .hint { color:var(--dim); display:block; }
  .right { background:#1b2438; display:flex; justify-content:center; min-height:0; padding:0; }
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
  <button class="btn" id="btnExport">Export HTML</button>
  <button class="btn primary" id="btnRun">Compile</button>
</header>
<main>
  <section class="left">
    <textarea id="code" spellcheck="false" aria-label="WDL source"></textarea>
    <div id="console" aria-live="polite"><div id="status">Ready</div><div id="list"></div></div>
  </section>
  <section class="right" id="right"><div id="frame"><iframe id="preview" title="Preview" sandbox="allow-scripts allow-modals"></iframe></div></section>
</main>
<script>
const $ = id => document.getElementById(id);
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

const ta = $('code');
ta.value = localStorage.getItem('wdl.code') || STARTER;
for (const k of Object.keys(SNIPPETS)) $('snip').add(new Option(k, k));

let lastHtml = '', timer = null, seq = 0;

async function run() {
  const mine = ++seq;
  localStorage.setItem('wdl.code', ta.value);
  let d;
  try {
    const r = await fetch('/compile', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ code: ta.value }) });
    d = await r.json();
  } catch (e) {
    $('status').textContent = 'Server not reachable'; $('status').className = 'bad'; return;
  }
  if (mine !== seq) return;               // a newer compile is already running
  lastHtml = d.html;
  $('preview').srcdoc = d.html;
  const st = $('status');
  st.className = d.errors ? 'bad' : '';
  st.textContent = `${d.errors} error${d.errors === 1 ? '' : 's'} · ${d.warnings} warning${d.warnings === 1 ? '' : 's'} · ${d.ms} ms`;
  const list = $('list'); list.textContent = '';
  for (const x of d.diagnostics) {
    const row = document.createElement('div'); row.className = 'diag ' + x.level; row.tabIndex = 0;
    const pos = Object.assign(document.createElement('span'), { className:'pos', textContent:`line ${x.line}:${x.col}` });
    const code = Object.assign(document.createElement('span'), { className:'code', textContent:x.code });
    const msg = document.createElement('span'); msg.textContent = x.message;
    if (x.hint) { const h = document.createElement('span'); h.className = 'hint'; h.textContent = x.hint; msg.appendChild(h); }
    row.append(pos, code, msg);
    const go = () => jump(x.line, x.col);
    row.onclick = go; row.onkeydown = e => { if (e.key === 'Enter') go(); };
    list.appendChild(row);
  }
}
function jump(line, col) {
  const lines = ta.value.split('\n'); let off = 0;
  for (let i = 0; i < line - 1; i++) off += lines[i].length + 1;
  off += col - 1; ta.focus(); ta.setSelectionRange(off, off + 1);
  const lh = parseFloat(getComputedStyle(ta).lineHeight); ta.scrollTop = Math.max(0, (line - 4) * lh);
}
ta.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(run, 300); });
ta.addEventListener('keydown', e => {
  if (e.key === 'Tab') { e.preventDefault(); ta.setRangeText('  ', ta.selectionStart, ta.selectionEnd, 'end'); }
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); run(); }
});
$('btnRun').onclick = run;
$('btnExport').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([lastHtml], { type:'text/html' }));
  a.download = 'wdl_page.html'; a.click(); URL.revokeObjectURL(a.href);
};
$('snip').onchange = e => {
  const s = SNIPPETS[e.target.value]; if (!s) return;
  const at = ta.selectionStart, pre = ta.value.slice(0, at);
  ta.setRangeText((pre && !pre.endsWith('\n') ? '\n' : '') + s, at, ta.selectionEnd, 'end');
  e.target.value = ''; run();
};
$('vp').onclick = e => {
  const b = e.target.closest('button'); if (!b) return;
  for (const x of $('vp').children) x.classList.toggle('on', x === b);
  $('frame').style.width = b.dataset.w;
  $('right').classList.toggle('framed', b.dataset.w !== '100%');
};
run();
</script>
<script>
document.addEventListener('DOMContentLoaded', () => {
  const ta = document.getElementById('code');
  const btnFormat = document.getElementById('btnFormat');
  if (btnFormat && ta) {
    btnFormat.addEventListener('click', async () => {
      const res = await fetch('/format', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({code: ta.value})
      });
      if (!res.ok) return;
      const data = await res.json();
      if (typeof data.code === 'string') ta.value = data.code;
    });
  }
  if (ta) {
    fetch('/completions').then(r => r.json()).then(data => {
      const bar = document.createElement('div');
      bar.id = 'yzed-completions';
      bar.style.cssText = 'display:flex;flex-wrap:wrap;gap:4px;padding:6px 8px;background:#0f172a;border-top:1px solid #334155;font-family:monospace;font-size:11px;';
      (data.components || []).forEach(tok => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = tok;
        b.style.cssText = 'padding:2px 6px;border-radius:4px;border:1px solid #334155;background:#1e293b;color:#e2e8f0;cursor:pointer;';
        b.onclick = () => {
          const start = ta.selectionStart ?? ta.value.length;
          const end = ta.selectionEnd ?? ta.value.length;
          ta.value = ta.value.slice(0, start) + tok + ta.value.slice(end);
          ta.focus();
          ta.selectionStart = ta.selectionEnd = start + tok.length;
        };
        bar.appendChild(b);
      });
      ta.parentNode.insertBefore(bar, ta.nextSibling);
    }).catch(() => {});
  }
});
</script>
<script>
document.addEventListener('DOMContentLoaded', () => {
  const ta = document.getElementById('code');
  if (!ta || document.getElementById('yzed-hl-wrap')) return;

  const wrap = document.createElement('div');
  wrap.id = 'yzed-hl-wrap';
  wrap.style.cssText = 'position:relative;flex:1;display:flex;min-height:0;overflow:hidden;background:#0b1120;';

  const pre = document.createElement('pre');
  pre.setAttribute('aria-hidden', 'true');
  pre.style.cssText = 'margin:0;padding:12px;position:absolute;inset:0;overflow:auto;pointer-events:none;white-space:pre-wrap;word-wrap:break-word;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px;line-height:1.5;color:#e2e8f0;';

  ta.parentNode.insertBefore(wrap, ta);
  wrap.appendChild(pre);
  wrap.appendChild(ta);

  ta.style.position = 'relative';
  ta.style.flex = '1';
  ta.style.background = 'transparent';
  ta.style.color = 'transparent';
  ta.style.caretColor = '#f8fafc';
  ta.style.padding = '12px';
  ta.style.margin = '0';
  ta.style.fontFamily = 'ui-monospace,SFMono-Regular,Menlo,monospace';
  ta.style.fontSize = '13px';
  ta.style.lineHeight = '1.5';
  ta.style.border = '0';
  ta.style.outline = 'none';
  ta.style.resize = 'none';

  const esc = str => str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  const highlight = src => esc(src)
    .replace(/"([^"\]|\.)*"/g, m => `<span style="color:#86efac">${m}</span>`)
    .replace(/!c\{[^}]*\}/g, m => `<span style="color:#c4b5fd">${m}</span>`)
    .replace(/#[A-Za-z_][A-Za-z0-9_]*/g, m => `<span style="color:#fde047">${m}</span>`)
    .replace(/\b([A-Z]{2}\d?)\b/g, m => `<span style="color:#38bdf8;font-weight:600">${m}</span>`);

  const sync = () => {
    pre.innerHTML = highlight(ta.value) + (ta.value.endsWith('\n') ? ' ' : '');
    pre.scrollTop = ta.scrollTop;
    pre.scrollLeft = ta.scrollLeft;
  };
  ta.addEventListener('input', sync);
  ta.addEventListener('scroll', () => {
    pre.scrollTop = ta.scrollTop;
    pre.scrollLeft = ta.scrollLeft;
  });
  const btnFormat = document.getElementById('btnFormat');
  if (btnFormat) btnFormat.addEventListener('click', () => setTimeout(sync, 120));
  sync();
});
</script>
</body>
</html>"""
