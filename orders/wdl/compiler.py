"""WDL compiler, milestone M1.

Pipeline:  source text -> _Parser (scanner + recursive descent, tracks line/col)
           -> Element tree (AST) -> _render_element -> HTML + CSS.

Every problem is reported as a Diagnostic (code, line, column, hint) instead of
being silently dropped. Public API:

    compile_wdl_ex(source) -> CompileResult(html, css, diagnostics)
    compile_wdl(source)    -> (html, css)            # old signature, unchanged
    parse_elements(source) -> List[Element]          # old signature, unchanged

Diagnostic codes (spec 2.11):
    E1xx syntax      E2xx references      W5xx warnings      I5xx notes
"""
import bisect
import difflib
import html as _html
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple

from orders.wdl.colors import resolve_color
from orders.wdl.registry import COMPONENT_TAGS, get_component
from orders.wdl.semantic import check_link_scheme, check_references
from orders.wdl.runtime import RUNTIME_JS, STATE_ACTIONS

# --------------------------------------------------------------------------
# Scales and tables
# --------------------------------------------------------------------------
SPACING_SCALE = {1: 4, 2: 8, 3: 16, 4: 24, 5: 32, 6: 48}
TEXT_SCALE = {1: "12px", 2: "14px", 3: "16px", 4: "32px", 5: "160px", 6: "clamp(16px, 8vw, 120px)"}
RADIUS_SCALE = {1: "4px", 2: "8px", 3: "12px", 4: "16px", 5: "24px", 6: "50%"}
WEIGHT_MAP = {"n": "400", "m": "500", "b": "700"}
JUST_MAP = {"start": "flex-start", "c": "center", "end": "flex-end", "sb": "space-between", "ev": "space-evenly"}
ALIN_MAP = {"start": "flex-start", "c": "center", "end": "flex-end", "stretch": "stretch"}

# COMPONENT_TAGS imported from orders.wdl.registry

# Codes that exist in spec v1.0 PART 4 but this compiler does not implement yet.
SPEC_CODES = set(
    "BX RW CO GD SC SZ SB NV HR FT PB TX LK LS QT CB BT TG TA FM IN TE SE CK RD SL RT TI RA "
    "BC PG SP DD MD PO TP TS AL PR SK BG CD TT CH CA TR KB TM AC CR CM NL IM VD AU EM SV CV "
    "LT G3 MP PD IC AV SH LN".split()
)

KNOWN_KEYS = "tc ts tw w h g pad bw e rd just alin alt wrap bind"
KNOWN_ACTIONS = ("open", "close", "alert") + STATE_ACTIONS
_CSS_LEN = re.compile(r"-?\d+(?:\.\d+)?(?:px|%|vh|vw|rem|em)")
_CSS_WORDS = {"auto", "fit-content", "min-content", "max-content"}

_HEAD = re.compile(r"([A-Za-z]+)(\d*)")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
_LOOP = re.compile(r"\*(\d+)(h|v|g\d+)?")
_LINK = re.compile(r"[^\s\[\]{}]+")
_EVT = re.compile(r"!([a-z]+)")
_TOK = re.compile(r'(?:"[^"]*"|[^\s"])+')
_POS = re.compile(r"([lcr])?([umd])?(\d+)?")


def _level_or_px(val: str, scale: dict) -> Optional[str]:
    """Level 1-6 -> scale value, bigger numbers -> px, valid CSS length -> as is.
    Returns None when the value is not usable (caller reports W504)."""
    val = val.strip()
    if val.isdigit():
        n = int(val)
        if 1 <= n <= 6 and n in scale:
            v = scale[n]
            return f"{v}px" if isinstance(v, int) else v
        return f"{n}px"
    if _CSS_LEN.fullmatch(val) or val in _CSS_WORDS:
        return val
    return None


# --------------------------------------------------------------------------
# Diagnostics
# --------------------------------------------------------------------------
@dataclass
class Diagnostic:
    level: str  # "error" | "warning" | "info"
    code: str
    message: str
    line: int
    col: int
    hint: str = ""

    def format(self, filename: str = "<wdl>") -> str:
        s = f"[{self.code}] {filename} line {self.line} col {self.col}: {self.message}"
        return s + (f"\n    {self.hint}" if self.hint else "")

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class CompileResult:
    html: str
    css: str
    diagnostics: List[Diagnostic]

    @property
    def errors(self) -> List[Diagnostic]:
        return [d for d in self.diagnostics if d.level == "error"]

    @property
    def warnings(self) -> List[Diagnostic]:
        return [d for d in self.diagnostics if d.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors


# --------------------------------------------------------------------------
# AST
# --------------------------------------------------------------------------
@dataclass
class Element:
    code: str
    variant: str = "1"
    name: Optional[str] = None
    content: Optional[str] = None
    slots_raw: str = ""
    link: Optional[str] = None
    event: Optional[str] = None
    loop_count: int = 1
    loop_layout: Optional[str] = None
    children: List["Element"] = field(default_factory=list)
    styles: Dict[str, str] = field(default_factory=dict)
    hover_styles: Dict[str, str] = field(default_factory=dict)
    # new in M1
    attrs: Dict[str, str] = field(default_factory=dict)
    line: int = 0
    col: int = 0
    slots_idx: int = 0
    event_idx: int = 0
    link_idx: int = 0
    wrap_set: bool = False


def _apply_defaults(el: Element):
    spec = get_component(el.code)
    if not spec:
        return
    if spec.defaults:
        el.styles.update(spec.defaults)
    if spec.hover_defaults:
        el.hover_styles.update(spec.hover_defaults)
    if el.code == "SH":
        if el.variant == "3":
            el.styles["border-radius"] = "50%"
        elif el.variant == "11":
            el.styles["border-radius"] = "9999px"

def _split_commas(raw: str) -> List[Tuple[int, str]]:
    """Split a slot body on top-level commas (not inside quotes or parentheses)."""
    parts, depth, quoted, start = [], 0, False, 0
    for i, c in enumerate(raw):
        if c == '"':
            quoted = not quoted
        elif not quoted:
            if c == "(":
                depth += 1
            elif c == ")":
                depth = max(0, depth - 1)
            elif c == "," and depth == 0:
                parts.append((start, raw[start:i]))
                start = i + 1
    parts.append((start, raw[start:]))
    return parts


def _radius(v: str) -> Optional[str]:
    """e=1:12 | e=0 | e=1:16/1:16/0/0 (4 corners) | e=1:20/0 (diagonal pairs)."""
    out = []
    for p in v.split("/"):
        kind, size = p.split(":", 1) if ":" in p else ("0" if p == "0" else "1", p)
        if kind == "0":
            out.append("0")
            continue
        r = _level_or_px(size, RADIUS_SCALE)
        if r is None:
            return None
        out.append(r)
    return " ".join(out) if len(out) in (1, 2, 4) else None


# --------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------
class _Parser:
    def __init__(self, src: str):
        self.src = src
        self.n = len(src)
        self.i = 0
        self.diags: List[Diagnostic] = []
        self._starts = [0] + [m.end() for m in re.finditer(r"\n", src)]
        self.names: Dict[str, Element] = {}
        self.size_ignored: Dict[str, List[int]] = {}

    # ---- diagnostics ----
    def _pos(self, idx: int) -> Tuple[int, int]:
        line = bisect.bisect_right(self._starts, idx)
        return line, idx - self._starts[line - 1] + 1

    def report(self, level: str, code: str, msg: str, idx: int, hint: str = ""):
        line, col = self._pos(max(0, min(idx, self.n)))
        self.diags.append(Diagnostic(level, code, msg, line, col, hint))

    def err(self, code, msg, idx, hint=""):
        self.report("error", code, msg, idx, hint)

    def warn(self, code, msg, idx, hint=""):
        self.report("warning", code, msg, idx, hint)

    def note(self, code, msg, idx, hint=""):
        self.report("info", code, msg, idx, hint)

    # ---- low level scanning ----
    def skip_hspace(self):
        while self.i < self.n and self.src[self.i] in " \t\r":
            self.i += 1

    def skip_ws(self):
        s = self.src
        while self.i < self.n:
            c = s[self.i]
            if c in " \t\r\n":
                self.i += 1
            elif s.startswith("//", self.i):
                j = s.find("\n", self.i)
                self.i = self.n if j == -1 else j
            elif s.startswith("/*", self.i):
                j = s.find("*/", self.i + 2)
                if j == -1:
                    self.err("E112", "unterminated /* comment", self.i, "close it with */")
                    self.i = self.n
                else:
                    self.i = j + 2
            else:
                break

    def skip_token(self, start: int):
        j = start + 1
        while j < self.n and self.src[j] not in " \t\r\n[]":
            j += 1
        self.i = j

    def read_string(self, q: int) -> Tuple[str, int]:
        s, j, buf = self.src, q + 1, []
        while j < self.n:
            c = s[j]
            if c == "\\" and j + 1 < self.n and s[j + 1] in '"\\{}':
                buf.append(s[j + 1])
                j += 2
                continue
            if c == '"':
                return "".join(buf), j + 1
            if c == "\n":
                break
            buf.append(c)
            j += 1
        self.err("E104", "unterminated string", q, 'add the closing "')
        return "".join(buf), j

    def read_braces(self, i: int) -> Tuple[int, int, int]:
        """s[i] == '{'. Returns (inner_start, inner_end, next_index)."""
        s, depth = self.src, 0
        for j in range(i, self.n):
            if s[j] == "{":
                depth += 1
            elif s[j] == "}":
                depth -= 1
                if depth == 0:
                    return i + 1, j, j + 1
        eol = s.find("\n", i)
        eol = self.n if eol == -1 else eol
        self.err("E105", "unclosed '{'", i, "add the matching '}'")
        return i + 1, eol, eol

    # ---- grammar ----
    def parse(self) -> List[Element]:
        roots: List[Element] = []
        while True:
            self.skip_ws()
            if self.i >= self.n:
                break
            if self.src[self.i] == "]":
                self.err("E103", "unmatched ']'", self.i, "there is no open '[' to close")
                self.i += 1
                continue
            self.parse_element(roots)
        return roots

    def parse_element(self, siblings: List[Element]):
        s, n = self.src, self.n
        start = self.i
        m = _HEAD.match(s, start)
        if not m:
            self.err("E106", f"unexpected {s[start]!r}", start, "expected a component code such as BT1, RW or CD1")
            self.skip_token(start)
            return

        code, var = m.group(1), m.group(2)
        self.i = m.end()
        line, col = self._pos(start)
        el = Element(code=code, variant=var or "1", line=line, col=col)
        seen = set()

        def dup(kind: str, idx: int):
            if kind in seen:
                self.warn("W509", f"duplicate {kind}; the last one wins", idx)
            seen.add(kind)

        while True:
            self.skip_hspace()
            if self.i >= n:
                break
            at, c = self.i, s[self.i]
            if c == "#":
                nm = _NAME.match(s, at + 1)
                if not nm:
                    self.err("E108", "missing or invalid name after '#'", at, "names start with a letter, e.g. BT1#buy")
                    self.i = at + 1
                    continue
                dup("name", at)
                el.name = nm.group()
                self.i = nm.end()
            elif c == "*":
                lm = _LOOP.match(s, at)
                if not lm:
                    self.err("E109", "bad loop", at, "use *N, *Nh, *Nv or *NgC, e.g. CD1*3g3")
                    self.i = at + 1
                    continue
                dup("loop", at)
                cnt = int(lm.group(1))
                if not 1 <= cnt <= 500:
                    self.err("E109", "loop count must be between 1 and 500", at)
                    cnt = 1
                el.loop_count, el.loop_layout = cnt, lm.group(2)
                self.i = lm.end()
            elif c == "=":
                if at + 1 < n and s[at + 1] == '"':
                    dup("content", at)
                    el.content, self.i = self.read_string(at + 1)
                else:
                    self.err("E114", "expected a quoted string after '='", at, 'write ="text"')
                    self.i = at + 1
            elif c == "{":
                dup("slots", at)
                a, b, self.i = self.read_braces(at)
                el.slots_raw, el.slots_idx = s[a:b], a
            elif s.startswith("->", at):
                lm = _LINK.match(s, at + 2)
                if not lm:
                    self.err("E115", "missing link target after '->'", at, "e.g. ->page.home or ->url:https://example.com")
                    self.i = at + 2
                    continue
                dup("link", at)
                el.link, el.link_idx = lm.group(), at + 2
                self.i = lm.end()
            elif c == "!":
                em = _EVT.match(s, at)
                if not em or em.end() >= n or s[em.end()] != "{":
                    self.err("E116", "malformed event", at, "write !c{open:id}, !c{close:id} or !c{alert:text}")
                    self.skip_token(at)
                    continue
                a, b, self.i = self.read_braces(em.end())
                ev_type = em.group(1)
                if ev_type not in ("c", "i", "s", "h"):
                    self.warn("W505", f"event !{ev_type} is not supported (use !c, !i, !s, !h)", at)
                    continue
                dup("event", at)
                ev_body = s[a:b].strip()
                el.event, el.event_idx = (ev_body if ev_type == "c" else f"__{ev_type}__{ev_body}"), a
            else:
                break

        valid = self._check_code(el, start)
        if valid:
            self._analyze(el, start)

        # children
        resume = self.i
        self.skip_ws()
        if self.i < n and s[self.i] == "[":
            open_idx = self.i
            self.i += 1
            while True:
                self.skip_ws()
                if self.i >= n:
                    self.err("E102", f"unclosed '[' of {code}{el.variant}", open_idx, "add a matching ']'")
                    break
                if s[self.i] == "]":
                    self.i += 1
                    break
                self.parse_element(el.children)
        else:
            self.i = resume

        if valid:
            siblings.append(el)

    # ---- semantic checks ----
    def _check_code(self, el: Element, idx: int) -> bool:
        if el.code in COMPONENT_TAGS:
            return True
        if el.code in SPEC_CODES:
            self.err("E101", f"component {el.code} is part of WDL v1.0 but not implemented yet", idx,
                     "implemented: " + " ".join(sorted(COMPONENT_TAGS)))
            return False
        close = difflib.get_close_matches(el.code.upper(), list(COMPONENT_TAGS), n=1, cutoff=0.5)
        self.err("E101", f'unknown component "{el.code}"', idx,
                 f'did you mean "{close[0]}"?' if close else "implemented: " + " ".join(sorted(COMPONENT_TAGS)))
        return False

    def _analyze(self, el: Element, idx: int):
        if el.name:
            if el.name in self.names:
                self.err("E202", f'duplicate name "#{el.name}"', idx, f"first used on line {self.names[el.name].line}")
            else:
                self.names[el.name] = el
        _apply_defaults(el)
        self._slots(el)
        self._event(el)
        if el.link:
            self._link(el)
        if el.code == "MD" and not el.name:
            self.warn("W510", "modal has no #name, so nothing can open it", idx, "write MD1#login")
        if el.name and el.loop_count > 1:
            self.warn("W512", f'name "#{el.name}" cannot be repeated with *{el.loop_count}; omit #name on looped elements', idx)
        if el.code == "IN" and el.children:
            self.warn("W507", "IN cannot have children; they are ignored", idx)
        if el.code in ("IM", "AV"):
            if not el.content:
                self.warn("W511", f"{el.code} has no source", idx, f'write {el.code}1="path/to/file.png"')
            if "alt" not in el.attrs:
                self.warn("W508", f"{el.code} is missing alt text", idx, '{..., alt="description"}')

    def _slots(self, el: Element):
        if not el.slots_raw.strip():
            return
        base = el.slots_idx
        parts = _split_commas(el.slots_raw)
        texts = [("", base)] * 3
        tokens: List[Tuple[int, str]] = []

        for k, (off, t) in enumerate(parts[:3]):
            lead = len(t) - len(t.lstrip())
            idx, t2 = base + off + lead, t.strip()
            if "=" in t2:
                self.warn("W503", f"named key '{t2}' in positional slot {k + 1}; treated as an extra", idx,
                          "named keys go after the 3rd comma: {color, size, pos, key=value}")
                tokens += [(idx + m.start(), m.group()) for m in _TOK.finditer(t2)]
            else:
                texts[k] = (t2, idx)
        for off, t in parts[3:]:
            tokens += [(base + off + m.start(), m.group()) for m in _TOK.finditer(t)]

        # slot 1: color
        txt, idx = texts[0]
        if txt:
            css, target, blur = resolve_color(txt)
            if css is None:
                self.warn("W501", f"unknown color '{txt}'", idx, "examples: bl, gy90, bl70@80, w@30~5, hex(ff8800)")
            else:
                if target == "B": el.styles["border-color"] = css
                elif target == "T": el.styles["color"] = css
                elif target == "H": el.hover_styles["background"] = css
                elif el.code == "TX": el.styles["color"] = css
                else:
                    el.styles["background"] = css
                    if el.code == "CD" and css.lower() not in ("#fff", "#ffffff"):
                        el.styles["border-color"] = "rgba(255,255,255,0.16)"
                if blur:
                    el.styles["backdrop-filter"] = f"blur({blur}px)"

        # slot 2: size
        txt, idx = texts[1]
        if txt:
            if not txt.isdigit():
                self.warn("W501", f"invalid size '{txt}'", idx, "size is a level 1-4, e.g. {bl, 2}")
            elif el.code in ("BT", "IN"):
                el.styles["height"] = {1: "32px", 2: "40px", 3: "48px", 4: "56px"}.get(int(txt), "40px")
            elif el.code == "SH":
                px = {1: "48px", 2: "72px", 3: "96px", 4: "144px"}.get(int(txt), "72px")
                el.styles["width"] = px
                el.styles["height"] = px
            else:
                self.size_ignored.setdefault(el.code, []).append(idx)

        # slot 3: position
        txt, idx = texts[2]
        if txt:
            pm = _POS.fullmatch(txt)
            if not pm or not (pm.group(1) or pm.group(2)):
                self.warn("W501", f"invalid position '{txt}'", idx, "position is [l|c|r][u|m|d][offset%], e.g. c, cu30, ld10")
            else:
                self._position(txt, pm, el.styles)

        for idx, tok in tokens:
            if "=" in tok:
                k, v = tok.split("=", 1)
                self._key(el, k, v, idx)
            elif tok == "wrap":
                el.styles["flex-wrap"] = "wrap"
            else:
                css, target, _ = resolve_color(tok)
                if css is None:
                    self.warn("W501", f"unknown token '{tok}'", idx, "keys: " + KNOWN_KEYS)
                elif target == "T": el.styles["color"] = css
                elif target == "B":
                    el.styles["border-color"] = css
                    el.styles.setdefault("border-style", "solid")
                    el.styles.setdefault("border-width", "1px")
                elif target == "H": el.hover_styles["background"] = css
                else:
                    self.warn("W501", f"color '{tok}' needs a target in extras", idx, "add T (text), B (border) or H (hover): wT, gy90B, bl80H")

    @staticmethod
    def _position(pos: str, m, styles: Dict[str, str]):
        h, v, off = m.groups()
        styles["position"] = "absolute"
        if pos in ("c", "cm"):
            styles.update({"left": "50%", "top": "50%", "transform": "translate(-50%, -50%)"})
            return
        if h == "c":
            styles["left"] = "50%"
            styles["transform"] = "translateX(-50%)"
        elif h == "l":
            styles["left"] = f"{off}%" if off else "0"
        elif h == "r":
            styles["right"] = f"{off}%" if off else "0"
        if v == "u":
            styles["top"] = f"{off}%" if off else "0"
        elif v == "d":
            styles["bottom"] = f"{off}%" if off else "0"
        elif v == "m" and "top" not in styles:
            styles["top"] = "50%"

    def _key(self, el: Element, k: str, v: str, idx: int):
        st = el.styles

        def put(prop: str, scale: dict):
            r = _level_or_px(v, scale)
            if r is None:
                self.warn("W504", f"invalid value '{v}' for {k}=", idx, "use a level 1-6, a number (px), or a length like 50% / 10vh")
            else:
                st[prop] = r

        if k == "tc":
            css, _, _ = resolve_color(v)
            if css is not None:
                st["color"] = css
            elif re.fullmatch(r"[A-Za-z]+|#[0-9a-fA-F]{3,8}", v):
                st["color"] = v
            else:
                self.warn("W504", f"invalid color '{v}' for tc=", idx)
        elif k == "ts": put("font-size", TEXT_SCALE)
        elif k == "tw":
            if v in WEIGHT_MAP: st["font-weight"] = WEIGHT_MAP[v]
            elif re.fullmatch(r"[1-9]00", v): st["font-weight"] = v
            else: self.warn("W504", f"invalid weight '{v}'", idx, "use n, m, b or 100-900")
        elif k == "w": put("width", {})
        elif k == "h": put("height", {})
        elif k == "g": put("gap", SPACING_SCALE)
        elif k == "pad":
            vals = [_level_or_px(p, SPACING_SCALE) for p in v.split("/")]
            if None in vals or len(vals) not in (1, 2, 4):
                self.warn("W504", f"invalid value '{v}' for pad=", idx, "use pad=16, pad=8/16 (vertical/horizontal) or four values")
            else:
                st["padding"] = " ".join(vals)
        elif k == "bw":
            r = _level_or_px(v, {})
            if r is None:
                self.warn("W504", f"invalid value '{v}' for bw=", idx)
            else:
                st["border-width"] = r
                st.setdefault("border-style", "solid")
        elif k in ("e", "rd"):
            r = _radius(v)
            if r is None:
                self.warn("W504", f"invalid value '{v}' for {k}=", idx, "use e=1:12, e=0, or per-corner e=1:16/1:16/0/0")
            else:
                st["border-radius"] = r
        elif k == "just":
            if v in JUST_MAP: st["justify-content"] = JUST_MAP[v]
            else: self.warn("W504", f"invalid value '{v}' for just=", idx, "use " + "|".join(JUST_MAP))
        elif k == "alin":
            if v in ALIN_MAP:
                st["align-items"] = ALIN_MAP[v]
                el.attrs["alin"] = "1"
            else: self.warn("W504", f"invalid value '{v}' for alin=", idx, "use " + "|".join(ALIN_MAP))
        elif k == "alt":
            el.attrs["alt"] = v.strip('"')
        elif k == "bind":
            el.attrs["data-bind"] = v.strip('"')
        else:
            self.warn("W501", f"unknown key '{k}='", idx, "keys: " + KNOWN_KEYS)

    def _event(self, el: Element):
        if el.event is None:
            return
        raw_ev = el.event[5:] if el.event.startswith(("__i__", "__s__", "__h__")) else el.event
        first_cmd = raw_ev.split(";", 1)[0].strip()
        action, _, arg = first_cmd.partition(":")
        action, arg = action.strip(), arg.strip()
        wdl_actions = ("tog", "act", "filt", "toast", "copy", "add", "theme", "open", "close", "set")
        if action not in KNOWN_ACTIONS and action not in wdl_actions:
            self.warn("W506", f"unknown action '{action}'", el.event_idx, "actions: " + " ".join(KNOWN_ACTIONS))
        elif action in ("open", "close") and not arg:
            self.err("E205", f"{action} needs a target id", el.event_idx, f"write !c{{{action}:login}}")

    def _link(self, el: Element):
        check_link_scheme(el, self.err)

    def check_refs(self, roots: List[Element]):
        check_references(roots, self.names, self.err)

def parse_elements(source: str) -> List[Element]:
    return _Parser(source).parse()


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------
_CD_FLEX = {"flex": "1 1 240px", "min-width": "0"}
_CARD_GRID = {"display": "grid", "grid-template-columns": "repeat(auto-fit, minmax(200px, 1fr))"}


def _esc(text: str) -> str:
    return _html.escape(text, quote=True)


def _event_to_js(event: Optional[str]) -> str:
    if not event:
        return ""
    action, _, arg = event.partition(":")
    action, arg = action.strip(), arg.strip()
    js = None
    if action == "open":
        js = f"document.getElementById({json.dumps(arg)}).style.display='flex'"
    elif action == "close":
        js = f"document.getElementById({json.dumps(arg)}).style.display='none'"
    elif action == "alert":
        js = f"alert({json.dumps(arg)})"
    elif action == "toggle":
        js = f"window.__yzed.toggle({json.dumps(arg)})"
    elif action == "set" and "=" in arg:
        k, v = arg.split("=", 1)
        js = f"window.__yzed.set({json.dumps(k.strip())},{json.dumps(v.strip())})"
    elif action == "inc":
        js = f"window.__yzed.inc({json.dumps(arg)})"
    elif action == "dec":
        js = f"window.__yzed.dec({json.dumps(arg)})"
    if js:
        return f' onclick="{_esc(js)}"'
    if event.startswith(("__i__", "__s__", "__h__")):
        ev_t = event[2]
        return f' data-wdl-{ev_t}="{_esc(event[5:])}"'
    return f' data-wdl-c="{_esc(event)}"' 


def _href(link: str) -> Tuple[str, bool]:
    if link.startswith("url:"):
        return link[4:], True
    if link.startswith("page."):
        return "/" + link[5:], False
    return link, False


def _render_element(el: Element, counter: List[int], css_parts: List[str],
                    extra: Optional[Dict[str, str]] = None) -> str:
    counter[0] += 1
    cls = f"{el.code.lower()}{el.variant}"
    uid = el.name or f"{cls}_{counter[0]}"
    selector = f".{uid}"

    styles = dict(el.styles)
    for k, v in (extra or {}).items():
        styles.setdefault(k, v)

    # A row that holds only cards (2+, no explicit width) becomes an even grid;
    # a mixed row lets its cards share the space instead.
    flex_ids = set()
    if el.code == "RW":
        cards = [c for c in el.children if c.code == "CD" and "width" not in c.styles]
        if len(cards) >= 2 and len(cards) == len(el.children):
            styles.update(_CARD_GRID)
            styles.pop("flex-wrap", None)
            if "alin" not in el.attrs:
                styles["align-items"] = "stretch"
        elif len(cards) >= 2:
            flex_ids = {id(c) for c in cards}
    decls = "; ".join(f"{k}:{v}" for k, v in styles.items())
    css_parts.append(f"{selector}{{ {decls} }}")
    if el.hover_styles:
        hdecls = "; ".join(f"{k}:{v}" for k, v in el.hover_styles.items())
        css_parts.append(f"{selector}:hover{{ {hdecls} }}")

    onclick = _event_to_js(el.event)
    content = _esc(el.content or "")

    if el.code == "IN":
        return f'<input class="{cls} {uid}" type="text" placeholder="{content}"{onclick} />'
    if el.code in ("IM", "AV"):
        alt = _esc(el.attrs.get("alt", ""))
        return f'<img class="{cls} {uid}" src="{content}" alt="{alt}"{onclick}>'
    if el.code == "LN":
        return f'<hr class="{cls} {uid}">'

    inner = content
    for ch in el.children:
        inner += _render_element(ch, counter, css_parts, _CD_FLEX if id(ch) in flex_ids else None)

    if el.code == "MD":
        return (
            f'<div id="{uid}" role="dialog" aria-modal="true" style="display:none;position:fixed;inset:0;background:rgba(15,23,42,0.55);'
            f'align-items:center;justify-content:center;z-index:50">'
            f'<div class="{cls} {uid}">{inner}</div></div>'
        )

    if el.link:
        href, external = _href(el.link)
        ext = ' target="_blank" rel="noopener noreferrer"' if external else ""
        item_html = f'<a class="{cls} {uid}" href="{_esc(href)}"{ext}{onclick}>{inner}</a>'
    else:
        tag = COMPONENT_TAGS.get(el.code, "div")
        bind_attr = f' data-bind="{_esc(el.attrs["data-bind"])}"' if "data-bind" in el.attrs else ""
        item_html = f'<{tag} class="{cls} {uid}"{bind_attr}{onclick}>{inner}</{tag}>'

    if el.loop_count > 1:
        repeated = item_html * el.loop_count
        if el.loop_layout == "h":
            return f'<div style="display:flex;gap:16px;flex-wrap:wrap;margin-top:16px">{repeated}</div>'
        if el.loop_layout and el.loop_layout.startswith("g"):
            cols = el.loop_layout[1:]
            return f'<div class="wdl-grid" style="--wdl-cols:{cols}">{repeated}</div>'
        return f'<div style="display:flex;flex-direction:column;gap:16px;margin-top:16px">{repeated}</div>'
    return item_html


def compile_wdl_ex(source: str) -> CompileResult:
    parser = _Parser(source)
    roots = parser.parse()
    parser.check_refs(roots)
    for code, idxs in parser.size_ignored.items():
        where = f" ({len(idxs)} places)" if len(idxs) > 1 else ""
        parser.note("I501", f"size slot has no effect on {code} yet{where}", idxs[0],
                    "size only changes BT, IN and SH today")
    css_parts: List[str] = []
    counter = [0]
    html_parts = [_render_element(el, counter, css_parts) for el in roots]

    seen, diags = set(), []
    for d in sorted(parser.diags, key=lambda d: (d.line, d.col, d.code)):
        key = (d.code, d.line, d.col, d.message)
        if key not in seen:
            seen.add(key)
            diags.append(d)
    responsive_base = (
        "*,*::before,*::after{box-sizing:border-box}"
        "img,video,svg{max-width:100%;height:auto}"
        ".wdl-grid{display:grid;grid-template-columns:repeat(var(--wdl-cols,3),minmax(0,1fr));gap:16px;margin-top:16px}"
        "@media (max-width:1024px){.wdl-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}"
        "@media (max-width:640px){.wdl-grid{grid-template-columns:minmax(0,1fr);gap:12px}}"
    )
    return CompileResult("\n".join(html_parts), responsive_base + "\n" + "\n".join(css_parts), diags)


def compile_wdl(source: str) -> Tuple[str, str]:
    r = compile_wdl_ex(source)
    return r.html, r.css


# --------------------------------------------------------------------------
# CLI:  python3 -m orders.wdl.compiler input.wdl [output.html]
# --------------------------------------------------------------------------
def main(argv: List[str]) -> int:
    if not argv:
        print("usage: python3 -m orders.wdl.compiler input.wdl [output.html]")
        return 2
    from orders.wdl.skill_tool import wdl_to_page_ex
    with open(argv[0], encoding="utf-8") as f:
        src = f.read()
    page, diags = wdl_to_page_ex(src, title=argv[0])
    for d in diags:
        print(d.format(argv[0]))
    errors = sum(d.level == "error" for d in diags)
    if len(argv) > 1:
        with open(argv[1], "w", encoding="utf-8") as f:
            f.write(page)
        print(f"wrote {argv[1]}  ({errors} errors, {sum(d.level == 'warning' for d in diags)} warnings)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
