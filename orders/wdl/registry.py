"""Central Component Registry for YZED / WDL (Milestone M2)."""
from dataclasses import dataclass, field
from typing import Dict, Optional, Set


@dataclass(frozen=True)
class ComponentSpec:
    code: str
    tag: str
    defaults: Dict[str, str] = field(default_factory=dict)
    hover_defaults: Dict[str, str] = field(default_factory=dict)
    accepts_children: bool = True
    is_void: bool = False
    requires_alt: bool = False
    requires_src: bool = False
    requires_name_warn: bool = False
    size_px: Optional[Dict[int, str]] = None


COMPONENTS: Dict[str, ComponentSpec] = {
    "BT": ComponentSpec(
        code="BT", tag="button",
        defaults={
            "height": "40px", "padding": "0 16px", "background": "#1f2937",
            "color": "#ffffff", "border-radius": "8px", "border": "none",
            "cursor": "pointer", "display": "inline-flex", "align-items": "center",
            "justify-content": "center", "text-decoration": "none", "transition": "background 150ms",
        },
        hover_defaults={"background": "#111827"},
        size_px={1: "32px", 2: "40px", 3: "48px", 4: "56px"},
    ),
    "IN": ComponentSpec(
        code="IN", tag="input", accepts_children=False, is_void=True,
        defaults={
            "height": "40px", "padding": "0 12px", "background": "#ffffff",
            "color": "#0f172a", "border": "1px solid #cbd5e1", "border-radius": "8px",
            "font-size": "14px", "width": "100%", "outline": "none",
        },
        size_px={1: "32px", 2: "40px", 3: "48px", 4: "56px"},
    ),
    "MD": ComponentSpec(
        code="MD", tag="div", requires_name_warn=True,
        defaults={
            "background": "#ffffff", "border": "1px solid #e2e8f0", "border-radius": "12px",
            "padding": "24px", "display": "flex", "flex-direction": "column", "gap": "12px",
            "min-width": "320px", "max-width": "90vw", "box-shadow": "0 20px 25px -5px rgba(0,0,0,0.2)",
        },
    ),
    "RW": ComponentSpec(
        code="RW", tag="div",
        defaults={"display": "flex", "flex-direction": "row", "gap": "16px",
                  "align-items": "center", "justify-content": "space-between", "flex-wrap": "wrap"},
    ),
    "NV": ComponentSpec(
        code="NV", tag="nav",
        defaults={"display": "flex", "flex-direction": "row", "gap": "16px",
                  "align-items": "center", "justify-content": "space-between"},
    ),
    "CO": ComponentSpec(
        code="CO", tag="div",
        defaults={"display": "flex", "flex-direction": "column", "gap": "16px"},
    ),
    "GD": ComponentSpec(
        code="GD", tag="div",
        defaults={"display": "grid", "gap": "16px"},
    ),
    "CD": ComponentSpec(
        code="CD", tag="div",
        defaults={"background": "#ffffff", "border": "1px solid #e2e8f0", "border-radius": "12px",
                  "padding": "16px", "display": "flex", "flex-direction": "column", "gap": "12px"},
    ),
    "SH": ComponentSpec(
        code="SH", tag="div",
        defaults={"width": "72px", "height": "72px", "background": "#1f2937",
                  "display": "flex", "align-items": "center", "justify-content": "center"},
        size_px={1: "48px", 2: "72px", 3: "96px", 4: "144px"},
    ),
    "TX": ComponentSpec(code="TX", tag="p"),
    "IM": ComponentSpec(code="IM", tag="img", is_void=True, requires_alt=True, requires_src=True),
    "AV": ComponentSpec(code="AV", tag="img", is_void=True, requires_alt=True, requires_src=True),
    "LN": ComponentSpec(code="LN", tag="hr", is_void=True),
    "BG": ComponentSpec(code="BG", tag="span"),
    "BX": ComponentSpec(code="BX", tag="div"),
    "SC": ComponentSpec(code="SC", tag="section"),
}

COMPONENT_TAGS: Dict[str, str] = {k: v.tag for k, v in COMPONENTS.items()}
SUPPORTED_CODES: Set[str] = set(COMPONENTS.keys())


def get_component(code: str) -> Optional[ComponentSpec]:
    return COMPONENTS.get(code)
