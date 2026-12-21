import json
import os
import sys
import urllib.request
from pathlib import Path
from orders.wdl.skill_tool import wdl_to_page

SKILL_PATH = Path(__file__).parent / "SKILL.md"
SYSTEM_PROMPT = SKILL_PATH.read_text(encoding="utf-8")

def generate_wdl(prompt: str, api_url: str, api_key: str, model: str) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Build this UI in WDL v1.0 only:\n{prompt}"},
        ],
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = data["choices"][0]["message"]["content"].strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
    return text.strip()

def main():
    if len(sys.argv) < 2:
        print('Usage: python3 -m orders.wdl.ai_gen "landing page with login modal"')
        sys.exit(1)

    prompt = " ".join(sys.argv[1:])
    api_url = os.getenv("WDL_API_URL", "https://api.openai.com/v1/chat/completions")
    api_key = os.getenv("WDL_API_KEY") or os.getenv("OPENAI_API_KEY", "ollama")
    model = os.getenv("WDL_MODEL", "gpt-4o-mini")

    wdl_code = generate_wdl(prompt, api_url, api_key, model)
    print("=== GENERATED WDL ===\n" + wdl_code)

    out_html = Path("orders/wdl/preview.html")
    out_html.write_text(wdl_to_page(wdl_code, title=prompt[:40]), encoding="utf-8")
    print(f"\nSaved preview to: {out_html.resolve()}")

if __name__ == "__main__":
    main()
