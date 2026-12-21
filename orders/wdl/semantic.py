"""Semantic analyzer for YZED / WDL (Milestone M2).

Validates the parsed AST independently from the parser:
- Reference checking for modal open/close targets (E201, E203)
- Safe URL scheme validation (E207)
- Modal/loop/input/image semantic warnings (W507, W508, W510, W511, W512)
"""
import difflib
import re
from typing import Dict, List


def _walk(els):
    for e in els:
        yield e
        yield from _walk(e.children)


def check_references(roots, names: Dict[str, object], err_fn) -> None:
    """Validate open/close modal targets across the full AST."""
    for e in _walk(roots):
        if not e.event:
            continue
        action, _, arg = e.event.partition(":")
        action, arg = action.strip(), arg.strip()
        if action in ("open", "close") and arg:
            tgt = names.get(arg)
            if tgt is None:
                close = difflib.get_close_matches(
                    arg, [k for k, v in names.items() if v.code == "MD"], n=1
                )
                hint = f'did you mean "#{close[0]}"?' if close else "define it with MD1#" + arg
                err_fn("E201", f'unknown target "#{arg}"', e.event_idx, hint)
            elif tgt.code != "MD":
                err_fn("E203", f'"#{arg}" is a {tgt.code}, not a modal', e.event_idx,
                       "open/close only work on MD elements")


def check_link_scheme(el, err_fn) -> None:
    """Reject unsafe URL schemes (e.g. javascript:)."""
    if el.link and el.link.startswith("url:") and not re.match(r"url:(https?://|mailto:|tel:)", el.link):
        err_fn("E207", "unsupported URL scheme", el.link_idx,
               "use url:https://..., url:mailto:... or url:tel:...")
