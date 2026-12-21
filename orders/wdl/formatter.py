"""Code formatter & autocomplete metadata for YZED / WDL (Milestone M5.1)."""
from typing import Dict, List
from orders.wdl.registry import COMPONENTS
from orders.wdl.runtime import STATE_ACTIONS


def format_wdl(source: str, indent_size: int = 2) -> str:
    """Format YZED / WDL source code with consistent indentation for [ ] blocks."""
    lines = source.replace("\r\n", "\n").split("\n")
    out: List[str] = []
    depth = 0
    pad = " " * indent_size

    for raw in lines:
        line = raw.strip()
        if not line:
            continue

        # Dedent before rendering a line that starts with a closing bracket
        if line.startswith("]"):
            depth = max(0, depth - 1)

        out.append(f"{pad * depth}{line}")

        # Update nesting depth based on brackets outside string literals
        in_str = False
        esc = False
        delta = 0
        for ch in line:
            if esc:
                esc = False
                continue
            if ch == "\\":
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str:
                if ch == "[":
                    delta += 1
                elif ch == "]":
                    delta -= 1

        if line.startswith("]"):
            # We already dedented for the leading ']'
            depth = max(0, depth + delta + 1)
        else:
            depth = max(0, depth + delta)

    return "\n".join(out) + ("\n" if out else "")


def get_completions() -> Dict[str, List[str]]:
    """Return registry-backed autocomplete suggestions for WDL Studio."""
    return {
        "components": sorted(COMPONENTS.keys()),
        "actions": sorted(("open", "close", "alert") + STATE_ACTIONS),
        "keys": [
            "tc", "ts", "tw", "w", "h", "g", "pad",
            "bw", "e", "rd", "just", "alin", "alt", "wrap", "bind",
        ],
    }
