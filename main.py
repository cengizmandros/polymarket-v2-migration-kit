"""polymarket-v2-check — CLI that audits Python codebases for V1 Polymarket API usage.

Usage:
    polymarket-v2-check /path/to/project
    polymarket-v2-check . --markdown audit.md
    polymarket-v2-check patches
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Windows UTF-8 fix
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from src.report import console, render_markdown, render_patches, render_terminal
from src.scanner import scan_project

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(message)s",
    datefmt="%H:%M:%S",
)


def cmd_scan(args: argparse.Namespace) -> int:
    path = Path(args.path).resolve()
    if not path.exists():
        console.print(f"[red]Path not found: {path}[/]")
        return 2

    console.print(f"[dim]Scanning {path}...[/]\n")
    result = scan_project(path)

    render_terminal(result)

    if args.markdown:
        out = Path(args.markdown)
        render_markdown(result, out)
        console.print(f"\n[green]Markdown report written to:[/] {out}")

    if args.fail_on_critical and result.critical_count > 0:
        return 1

    return 0


def cmd_patches(_args: argparse.Namespace) -> int:
    render_patches()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="polymarket-v2-check",
        description=(
            "Audit a Python codebase for Polymarket V1 API usage that will "
            "break after the April 22, 2026 V2 cutover."
        ),
    )
    sub = parser.add_subparsers(dest="command")

    p_scan = sub.add_parser("scan", help="Scan a project directory (default)")
    p_scan.add_argument("path", nargs="?", default=".", help="Project root to scan")
    p_scan.add_argument(
        "--markdown", metavar="FILE",
        help="Also write a detailed Markdown report to FILE",
    )
    p_scan.add_argument(
        "--fail-on-critical", action="store_true",
        help="Exit with status 1 if any CRITICAL issues are found (useful in CI)",
    )

    p_patches = sub.add_parser(
        "patches",
        help="Print the library of V1→V2 code patches (no scan)",
    )

    args = parser.parse_args()

    # Default command is "scan ."
    if args.command is None:
        args = parser.parse_args(["scan", "."])

    if args.command == "scan":
        sys.exit(cmd_scan(args))
    elif args.command == "patches":
        sys.exit(cmd_patches(args))


if __name__ == "__main__":
    main()
