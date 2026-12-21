(() => {
  const getStore = (p) => p === '!!' ? sessionStorage : p === '!' ? localStorage : null;
  const timers = new WeakMap();

  const showToast = (msg, ms = 2500) => {
    let el = document.getElementById('wdl-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'wdl-toast';
      Object.assign(el.style, {
        position: 'fixed', bottom: '20px', right: '20px', padding: '10px 16px',
        background: '#0f172a', color: '#fff', borderRadius: '8px',
        fontSize: '14px', zIndex: 9999, transition: 'opacity .2s'
      });
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.style.opacity = '1';
    clearTimeout(el._t);
    el._t = setTimeout(() => { el.style.opacity = '0'; }, ms);
  };

  const runAction = (raw, triggerEl) => {
    const persist = raw.endsWith('!!') ? '!!' : raw.endsWith('!') ? '!' : '';
    const clean = persist ? raw.slice(0, -persist.length) : raw;
    const store = getStore(persist);

    const mGrp = clean.match(/@([\w-]+)/);
    const grp = mGrp ? mGrp[1] : null;
    const mAnim = clean.match(/~([sf])/);
    const anim = mAnim ? mAnim[1] : null;
    const body = clean.replace(/@[\w-]+|~[sf]/g, '');

    const parts = body.split(':');
    const action = parts[0];
    const target = (parts[1] || '').replace(/^"|"$/g, '');
    const arg = parts[2];

    if (action === 'toast') return showToast(target, Number(arg) || 2500);
    if (action === 'theme') {
      const dark = document.documentElement.classList.toggle('wdl-dark');
      if (store) store.setItem('wdl-theme', dark ? 'dark' : 'light');
      return;
    }
    if (action === 'copy') {
      const el = document.querySelector(target);
      navigator.clipboard?.writeText(el ? el.innerText.trim() : target);
      return;
    }

    const el = target.startsWith('#') || target.startsWith('.') ? document.querySelector(target) : null;
    if (!el) return;

    if (action === 'filt') {
      const q = (triggerEl.value || '').toLowerCase();
      [...el.children].forEach(c => { c.style.display = c.innerText.toLowerCase().includes(q) ? '' : 'none'; });
      return;
    }
    if (action === 'add') {
      const next = (Number(el.textContent) || 0) + (Number(arg) || 1);
      el.textContent = next;
      if (store) store.setItem(`wdl-val:${target}`, String(next));
      return;
    }
    if (action === 'set') {
      el.textContent = arg ?? '';
      if (store) store.setItem(`wdl-val:${target}`, String(arg ?? ''));
      return;
    }

    if (grp && (action === 'open' || action === 'tog' || action === 'act')) {
      document.querySelectorAll(`[data-wdl-grp="${grp}"]`).forEach(o => {
        if (o !== el) { o.classList.remove('wdl-open', 'wdl-act'); o.hidden = action !== 'act'; }
      });
      el.setAttribute('data-wdl-grp', grp);
    }
    if (anim) el.classList.add(`wdl-anim-${anim}`);
    if (action === 'open') { el.hidden = false; el.classList.add('wdl-open'); }
    if (action === 'close') { el.hidden = true; el.classList.remove('wdl-open'); }
    if (action === 'tog') { el.hidden = !el.hidden; el.classList.toggle('wdl-open', !el.hidden); }
    if (action === 'act') { el.hidden = false; el.classList.add('wdl-act'); }
  };

  const bind = (evt, attr) => {
    document.addEventListener(evt, (e) => {
      const node = e.target.closest(`[data-wdl-${attr}]`);
      if (!node) return;
      if (evt === 'submit') e.preventDefault();
      const cmds = node.getAttribute(`data-wdl-${attr}`).split(';').map(s => s.trim()).filter(Boolean);
      const exec = () => cmds.forEach(c => runAction(c, node));
      const msMatch = attr === 'i' && cmds[0]?.match(/:(\d+)$/);
      if (msMatch) {
        clearTimeout(timers.get(node));
        timers.set(node, setTimeout(exec, Number(msMatch[1])));
      } else exec();
    });
  };

  [['click', 'c'], ['input', 'i'], ['submit', 's'], ['mouseenter', 'h']].forEach(([e, a]) => bind(e, a));

  if (localStorage.getItem('wdl-theme') === 'dark') document.documentElement.classList.add('wdl-dark');
  document.querySelectorAll('[id]').forEach(el => {
    const saved = localStorage.getItem(`wdl-val:#${el.id}`) ?? sessionStorage.getItem(`wdl-val:#${el.id}`);
    if (saved !== null) el.textContent = saved;
  });
})();
