import html as _html
import os
from typing import List, Tuple

from orders.wdl.compiler import Diagnostic, compile_wdl_ex
from orders.wdl.runtime import RUNTIME_JS

_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: Inter, system-ui, sans-serif; background: #f8fafc; color: #0f172a; min-height: 100vh; position: relative; padding: 24px; }}
    :focus-visible {{ outline: 2px solid #2563eb; outline-offset: 2px; }}
    {css}
  </style>
</head>
<body>
{html}
{script}
</body>
</html>"""


def wdl_to_page_ex(wdl_code: str, title: str = "WDL App") -> Tuple[str, List[Diagnostic]]:
    """Compile WDL into a standalone HTML page. Also returns the diagnostics."""
    res = compile_wdl_ex(wdl_code)
    script = f"<script>{RUNTIME_JS}</script>" if "window.__yzed." in res.html else ""
    page = _PAGE.format(title=_html.escape(title), css=res.css, html=res.html, script=script)
    return page, res.diagnostics


def wdl_to_page(wdl_code: str, title: str = "WDL App") -> str:
    """AI Skill Tool: Compiles WDL v1.0 code into a standalone HTML page."""
    return wdl_to_page_ex(wdl_code, title)[0]


if __name__ == "__main__":
    sample = '''
    BT1#buy="Buy" {bl, 2, , wT bl80H} ->page.checkout
    SH3="50%" {bl, 2, cu30, tc=w ts=3 tw=b}
    '''
    os.makedirs("projects", exist_ok=True)
    out = wdl_to_page(sample, "WDL v1.0 Demo")
    open("projects/wdl_demo.html", "w", encoding="utf-8").write(out)
    print("Generated projects/wdl_demo.html!")
