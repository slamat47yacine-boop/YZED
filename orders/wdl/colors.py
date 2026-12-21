import re

BASE_COLORS = {
    "b": "#111111",
    "w": "#FFFFFF",
    "gy": "#6B7280",
    "bl": "#2563EB",
    "g": "#16A34A",
    "r": "#DC2626",
    "y": "#FACC15",
    "o": "#F97316",
    "p": "#9333EA",
    "br": "#8B5E3C",
    "ok": "#16A34A",
    "warn": "#FACC15",
    "err": "#DC2626",
    "info": "#2563EB",
}

def _hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def _rgb_to_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*[max(0, min(255, int(round(c)))) for c in rgb])

def _mix(hex_a: str, hex_b: str, weight: float) -> str:
    ra, ga, ba = _hex_to_rgb(hex_a)
    rb, gb, bb = _hex_to_rgb(hex_b)
    return _rgb_to_hex((
        ra + (rb - ra) * weight,
        ga + (gb - ga) * weight,
        ba + (bb - ba) * weight,
    ))

def resolve_color(token: str):
    """
    Parses WDL color tokens like:
      bl, bl80, bl20, bl70@80, w@30~5, gy90B, hex(ff8800)
    Returns (css_color, target_or_none, blur_px_or_none)
    """
    if not token:
        return None, None, None

    token = token.strip()
    target = None
    if len(token) > 1 and token[-1] in ("B", "T", "S", "H", "G", "A", "D"):
        target = token[-1]
        token = token[:-1]

    # Custom hex()
    m_hex = re.fullmatch(r"hex\(([0-9a-fA-F]{3,6})\)", token)
    if m_hex:
        return f"#{m_hex.group(1)}", target, None

    # Base + shade + @opacity + ~blur
    m = re.fullmatch(r"(gy|bl|br|ok|warn|err|info|b|w|g|r|y|o|p)(\d{1,3})?(?:@(\d{1,3}))?(?:~(\d+))?", token)
    if not m:
        return None, None, None

    base, shade_s, op_s, blur_s = m.groups()
    hx = BASE_COLORS[base]

    if shade_s is not None and base not in ("b", "w"):
        shade = max(0, min(100, int(shade_s)))
        if shade > 50:
            hx = _mix(hx, "#000000", (shade - 50) * 2 / 100.0)
        elif shade < 50:
            hx = _mix(hx, "#FFFFFF", (50 - shade) * 2 / 100.0)

    if op_s is not None:
        alpha = max(0, min(100, int(op_s))) / 100.0
        r, g, b = _hex_to_rgb(hx)
        css = f"rgba({r}, {g}, {b}, {alpha:.2f})"
    else:
        css = hx

    blur_px = int(blur_s) if blur_s is not None else None
    return css, target, blur_px
