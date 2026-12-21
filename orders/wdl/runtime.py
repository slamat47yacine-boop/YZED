"""Reactive JS runtime generator for YZED / WDL (Milestone M3.1).

Supports lightweight client-side state actions without external frameworks:
- !c{toggle:id}      -> toggle element display (none <-> flex)
- !c{set:key=val}    -> set state[key] = val and update [data-bind="key"]
- !c{inc:key}        -> increment numeric state[key] and update [data-bind="key"]
- !c{dec:key}        -> decrement numeric state[key] and update [data-bind="key"]
"""

STATE_ACTIONS = ("toggle", "set", "inc", "dec")

RUNTIME_JS = r"""(function(){
  const state = window.__YZED_STATE__ || (window.__YZED_STATE__ = {});
  function sync(k){
    document.querySelectorAll('[data-bind="' + k + '"]').forEach(el => {
      el.textContent = state[k] !== undefined ? String(state[k]) : '';
    });
  }
  window.__yzed = {
    set(k, v){ state[k] = v; sync(k); },
    inc(k){ state[k] = (Number(state[k]) || 0) + 1; sync(k); },
    dec(k){ state[k] = (Number(state[k]) || 0) - 1; sync(k); },
    toggle(id){
      const el = document.getElementById(id);
      if (!el) return;
      el.style.display = (el.style.display === 'none' || !el.style.display) ? 'flex' : 'none';
    }
  };
})();"""
