"""Render scan results as Rich terminal output and markdown."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .patches import PATCHES, Patch
from .scanner import Issue, ScanResult, Severity

console = Console(width=130)

SEVERITY_COLORS = {
    Severity.CRITICAL: "bold red",
    Severity.HIGH: "bold yellow",
    Severity.MEDIUM: "cyan",
    Severity.INFO: "dim",
}


def render_terminal(result: ScanResult) -> None:
    """Print a full scan report to the terminal."""
    _render_header(result)

    if not result.issues:
        console.print(Panel(
            "[bold green]✓ No V1 Polymarket API usage detected.[/]\n"
            "[dim]Your project appears to already use V2 or doesn't touch the migrating API.[/dim]",
            border_style="green",
        ))
        return

    _render_summary_table(result)
    _render_issues_by_category(result)
    _render_deadline_reminder()


def _render_header(result: ScanResult) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    console.print(Panel(
        f"[bold cyan]Polymarket V1 → V2 Migration Audit[/]\n\n"
        f"[bold]Project:[/] {result.root}\n"
        f"[bold]Python files scanned:[/] {result.python_files}\n"
        f"[bold]Total files scanned:[/] {result.files_scanned}\n"
        f"[bold]Issues found:[/] {len(result.issues)}  "
        f"([red]{result.critical_count} critical[/], "
        f"[yellow]{result.high_count} high[/])\n"
        f"[dim]{now}[/dim]",
        border_style="cyan",
    ))


def _render_summary_table(result: ScanResult) -> None:
    counts = Counter()
    for issue in result.issues:
        counts[(issue.severity, issue.category)] += 1

    t = Table(
        title="[bold]Issue Summary by Category[/]",
        show_header=True, header_style="bold cyan",
    )
    t.add_column("Severity", max_width=12)
    t.add_column("Category", max_width=20)
    t.add_column("Count", justify="right", max_width=10)

    order = [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.INFO]
    for sev in order:
        for (s, cat), cnt in sorted(counts.items()):
            if s != sev:
                continue
            color = SEVERITY_COLORS[s]
            t.add_row(
                f"[{color}]{s.value}[/]",
                cat,
                str(cnt),
            )
    console.print(t)
    console.print()


def _render_issues_by_category(result: ScanResult) -> None:
    grouped: dict[str, list[Issue]] = {}
    for issue in result.issues:
        grouped.setdefault(issue.category, []).append(issue)

    for category in sorted(grouped.keys()):
        issues = sorted(
            grouped[category],
            key=lambda i: (i.severity.value, str(i.file), i.line),
        )
        console.print(f"\n[bold underline cyan]{category.upper()}[/] ({len(issues)} issue(s))\n")

        t = Table(show_header=True, header_style="bold", box=None, expand=True)
        t.add_column("Sev", width=10)
        t.add_column("File:Line", max_width=45)
        t.add_column("Issue", max_width=60)

        for issue in issues:
            rel = _safe_relative(issue.file, result.root)
            color = SEVERITY_COLORS[issue.severity]
            t.add_row(
                f"[{color}]{issue.severity.value}[/]",
                f"{rel}:{issue.line}",
                issue.message,
            )
        console.print(t)

        # Print a few sample snippets
        shown = 0
        for issue in issues:
            if shown >= 3:
                break
            if not issue.snippet:
                continue
            console.print(
                f"  [dim]→ {_safe_relative(issue.file, result.root)}:{issue.line}[/]  "
                f"`{issue.snippet}`"
            )
            if issue.suggestion:
                console.print(f"    [green]SUGGESTION:[/] {issue.suggestion}")
            shown += 1


def _render_deadline_reminder() -> None:
    console.print()
    console.print(Panel(
        "[bold red]⏰ Migration deadline: April 22, 2026 ~11:00 UTC[/]\n\n"
        "After cutover, the legacy py-clob-client ceases functioning.\n"
        "Test against [cyan]https://clob-v2.polymarket.com[/] staging before then.\n\n"
        "[bold]Next steps:[/]\n"
        "  1. [cyan]pip install py-clob-client-v2[/]\n"
        "  2. Update imports (see patches below)\n"
        "  3. Fix critical issues first, then high, then medium\n"
        "  4. Wrap USDC.e → pUSD before placing V2 orders\n"
        "  5. Run your tests against staging\n\n"
        "Show all migration patches: [cyan]polymarket-v2-check patches[/]",
        border_style="red",
    ))


def render_markdown(result: ScanResult, output: Path) -> None:
    """Write a markdown migration report to disk."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines: list[str] = [
        "# Polymarket V1 → V2 Migration Audit",
        "",
        f"**Project:** `{result.root}`  ",
        f"**Scanned:** {result.python_files} Python files + {result.files_scanned - result.python_files} other files  ",
        f"**Issues:** {len(result.issues)} ({result.critical_count} critical, {result.high_count} high)  ",
        f"**Generated:** {now}",
        "",
        "> ⏰ **Migration deadline: April 22, 2026 ~11:00 UTC.** After cutover the legacy `py-clob-client` stops working.",
        "",
    ]

    if not result.issues:
        lines.append("## ✓ No V1 API usage detected")
        lines.append("")
        lines.append("Your project is already V2-compatible, or doesn't use the migrating APIs.")
        output.write_text("\n".join(lines), encoding="utf-8")
        return

    # Summary table
    lines += [
        "## Summary",
        "",
        "| Severity | Category | Count |",
        "|----------|----------|------:|",
    ]
    counts = Counter((i.severity, i.category) for i in result.issues)
    for (s, cat), cnt in sorted(counts.items(), key=lambda x: (x[0][0].value, x[0][1])):
        lines.append(f"| {s.value} | {cat} | {cnt} |")
    lines.append("")

    # Detailed issues
    lines.append("## Issues")
    lines.append("")

    grouped: dict[str, list[Issue]] = {}
    for issue in result.issues:
        grouped.setdefault(issue.category, []).append(issue)

    for category in sorted(grouped.keys()):
        lines.append(f"### `{category}`")
        lines.append("")
        for issue in sorted(grouped[category], key=lambda i: (i.severity.value, str(i.file), i.line)):
            rel = _safe_relative(issue.file, result.root)
            lines.append(f"- **{issue.severity.value}** — `{rel}:{issue.line}`")
            lines.append(f"  - {issue.message}")
            if issue.snippet:
                lines.append(f"  - Code: `{issue.snippet}`")
            if issue.suggestion:
                lines.append(f"  - 💡 Suggestion: `{issue.suggestion}`")
        lines.append("")

    output.write_text("\n".join(lines), encoding="utf-8")


def render_patches() -> None:
    """Print the full library of ready-to-copy migration patches."""
    console.print(Panel(
        "[bold cyan]Polymarket V1 → V2 Migration Patches[/]\n"
        "[dim]Copy-paste-ready diffs for every common V1 pattern.[/]",
        border_style="cyan",
    ))
    for i, patch in enumerate(PATCHES, 1):
        console.print(f"\n[bold]{i}. {patch.title}[/bold]")
        console.print(f"[dim]{patch.description}[/dim]\n")
        console.print("[red]── V1 ──[/]")
        console.print(Panel(patch.v1_code, border_style="red", padding=(0, 2)))
        console.print("[green]── V2 ──[/]")
        console.print(Panel(patch.v2_code, border_style="green", padding=(0, 2)))


def _safe_relative(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)
