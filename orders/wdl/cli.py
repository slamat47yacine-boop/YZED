"""Zero-dependency CLI for compiling and formatting YZED / WDL files."""
import argparse
from pathlib import Path
from typing import List, Optional

from orders.wdl.compiler import compile_wdl
from orders.wdl.formatter import format_wdl


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yzed",
        description="Compile or format YZED / WDL source files.",
    )
    parser.add_argument("input", help="Path to the .wdl source file")
    parser.add_argument(
        "-o", "--output",
        help="Output HTML file path (default: <input>.html)",
    )
    parser.add_argument(
        "--format",
        action="store_true",
        help="Format the .wdl file in place instead of compiling",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    src_path = Path(args.input)
    if not src_path.exists():
        print(f"Error: file not found: {src_path}")
        return 1

    source = src_path.read_text(encoding="utf-8")
    if args.format:
        formatted = format_wdl(source)
        src_path.write_text(formatted, encoding="utf-8")
        print(f"Formatted: {src_path}")
        return 0

    result = compile_wdl(source)
    html = result[0] if isinstance(result, tuple) else result
    out_path = Path(args.output) if args.output else src_path.with_suffix(".html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    print(f"Exported: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
