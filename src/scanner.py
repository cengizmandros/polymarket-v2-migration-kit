"""Codebase scanner — detects Polymarket V1 API usage patterns in Python projects.

Uses AST where possible, falls back to regex for strings/imports.
"""

from __future__ import annotations

import ast
import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from .constants import (
    V1_BUILDER_HEADERS,
    V1_NEG_RISK_EXCHANGE,
    V1_STANDARD_EXCHANGE,
    V2_NEG_RISK_EXCHANGE,
    V2_STANDARD_EXCHANGE,
    REMOVED_ORDER_FIELDS,
)

logger = logging.getLogger(__name__)


class Severity(Enum):
    CRITICAL = "CRITICAL"   # will break after migration
    HIGH = "HIGH"           # probably breaks
    MEDIUM = "MEDIUM"       # needs attention
    INFO = "INFO"           # FYI, still works


@dataclass
class Issue:
    """A single migration issue detected in the codebase."""

    file: Path
    line: int
    column: int
    severity: Severity
    category: str          # "import" | "constructor" | "order-struct" | "address" | "header" | "package"
    message: str
    snippet: str           # ≤100 char excerpt
    suggestion: str = ""


@dataclass
class ScanResult:
    """Full scan output."""

    root: Path
    files_scanned: int = 0
    python_files: int = 0
    issues: list[Issue] = field(default_factory=list)

    def by_severity(self, severity: Severity) -> list[Issue]:
        return [i for i in self.issues if i.severity == severity]

    @property
    def critical_count(self) -> int:
        return len(self.by_severity(Severity.CRITICAL))

    @property
    def high_count(self) -> int:
        return len(self.by_severity(Severity.HIGH))


def scan_project(root: Path) -> ScanResult:
    """Scan a project directory for V1 Polymarket API usage."""
    root = Path(root).resolve()
    if not root.exists():
        raise FileNotFoundError(f"{root} does not exist")

    result = ScanResult(root=root)

    for py_file in _iter_python_files(root):
        result.files_scanned += 1
        result.python_files += 1
        try:
            text = py_file.read_text(encoding="utf-8", errors="replace")
        except (OSError, UnicodeDecodeError):
            continue

        result.issues.extend(_scan_file(py_file, text))

    # Also scan requirements files for V1 package
    for req_name in ("requirements.txt", "requirements-dev.txt", "pyproject.toml"):
        req_path = root / req_name
        if req_path.exists():
            result.files_scanned += 1
            try:
                text = req_path.read_text(encoding="utf-8", errors="replace")
            except (OSError, UnicodeDecodeError):
                continue
            result.issues.extend(_scan_requirements(req_path, text))

    # Deduplicate by (file, line, category)
    seen = set()
    deduped: list[Issue] = []
    for i in result.issues:
        key = (i.file, i.line, i.category, i.message[:50])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(i)
    result.issues = deduped

    return result


def _iter_python_files(root: Path):
    """Yield every .py file under root, excluding common venv/cache dirs."""
    skip_dirs = {"__pycache__", ".venv", "venv", ".git", "node_modules", ".tox", "build", "dist"}
    for p in root.rglob("*.py"):
        if any(part in skip_dirs for part in p.parts):
            continue
        yield p


def _scan_file(path: Path, text: str) -> list[Issue]:
    """Scan a single Python file, return list of issues."""
    issues: list[Issue] = []

    # Run AST-based checks
    try:
        tree = ast.parse(text)
    except SyntaxError:
        tree = None

    if tree:
        issues.extend(_ast_import_checks(path, text, tree))
        issues.extend(_ast_call_checks(path, text, tree))

    # Regex-based checks (strings, comments, addresses, headers)
    issues.extend(_regex_checks(path, text))

    return issues


def _line_text(text: str, lineno: int) -> str:
    lines = text.splitlines()
    if 0 < lineno <= len(lines):
        return lines[lineno - 1].strip()[:100]
    return ""


# ── AST checks ──────────────────────────────────────────────────────────────

def _ast_import_checks(path: Path, text: str, tree: ast.AST) -> list[Issue]:
    issues: list[Issue] = []

    for node in ast.walk(tree):
        # import py_clob_client...
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "py_clob_client" or alias.name.startswith("py_clob_client."):
                    issues.append(Issue(
                        file=path,
                        line=node.lineno,
                        column=node.col_offset,
                        severity=Severity.CRITICAL,
                        category="import",
                        message=f"imports legacy `{alias.name}` — replace with `py_clob_client_v2`",
                        snippet=_line_text(text, node.lineno),
                        suggestion=f"import {alias.name.replace('py_clob_client', 'py_clob_client_v2')}",
                    ))

        # from py_clob_client import ...
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod == "py_clob_client" or mod.startswith("py_clob_client."):
                new_mod = mod.replace("py_clob_client", "py_clob_client_v2")
                names = ", ".join(a.name for a in node.names)
                issues.append(Issue(
                    file=path,
                    line=node.lineno,
                    column=node.col_offset,
                    severity=Severity.CRITICAL,
                    category="import",
                    message=f"imports legacy `{mod}` — replace with `{new_mod}`",
                    snippet=_line_text(text, node.lineno),
                    suggestion=f"from {new_mod} import {names}",
                ))

    return issues


def _ast_call_checks(path: Path, text: str, tree: ast.AST) -> list[Issue]:
    issues: list[Issue] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            # ClobClient(...) — check for positional args (V1 style)
            if isinstance(node.func, ast.Name) and node.func.id == "ClobClient":
                if node.args:
                    issues.append(Issue(
                        file=path,
                        line=node.lineno,
                        column=node.col_offset,
                        severity=Severity.HIGH,
                        category="constructor",
                        message=(
                            f"ClobClient uses positional args (V1 style) — "
                            f"V2 takes a single options dict/object"
                        ),
                        snippet=_line_text(text, node.lineno),
                        suggestion=(
                            "ClobClient(options={'host': ..., 'chain': POLYGON, 'key': ..., 'creds': ApiCreds(...)})"
                        ),
                    ))
                # chainId kwarg → chain
                for kw in node.keywords:
                    if kw.arg == "chainId":
                        issues.append(Issue(
                            file=path,
                            line=kw.value.lineno if hasattr(kw.value, "lineno") else node.lineno,
                            column=node.col_offset,
                            severity=Severity.HIGH,
                            category="constructor",
                            message="constructor param `chainId` renamed to `chain` in V2",
                            snippet=_line_text(text, node.lineno),
                            suggestion="chain=POLYGON  (was chainId=POLYGON)",
                        ))
                    if kw.arg == "tickSizeTtlMs":
                        issues.append(Issue(
                            file=path,
                            line=kw.value.lineno if hasattr(kw.value, "lineno") else node.lineno,
                            column=node.col_offset,
                            severity=Severity.MEDIUM,
                            category="constructor",
                            message="`tickSizeTtlMs` removed in V2 — drop this parameter",
                            snippet=_line_text(text, node.lineno),
                            suggestion="(remove this parameter)",
                        ))

            # OrderArgs(...) — check for V1-only fields
            if isinstance(node.func, ast.Name) and node.func.id in ("OrderArgs", "Order"):
                for kw in node.keywords:
                    if kw.arg in REMOVED_ORDER_FIELDS:
                        issues.append(Issue(
                            file=path,
                            line=node.lineno,
                            column=node.col_offset,
                            severity=Severity.HIGH,
                            category="order-struct",
                            message=(
                                f"order field `{kw.arg}` removed in V2 — "
                                f"V2 order struct uses timestamp/metadata/builder instead"
                            ),
                            snippet=_line_text(text, node.lineno),
                            suggestion=f"drop {kw.arg}; V2 handles fees/expiration at protocol level",
                        ))

    return issues


# ── Regex checks ────────────────────────────────────────────────────────────

_V1_ADDR_RE = re.compile(
    r"(" + re.escape(V1_STANDARD_EXCHANGE) + r"|" + re.escape(V1_NEG_RISK_EXCHANGE) + r")",
    re.IGNORECASE,
)

_V1_BUILDER_HEADER_RE = re.compile(
    r"\b(" + "|".join(re.escape(h) for h in V1_BUILDER_HEADERS) + r")\b"
)

_BUILDER_SDK_RE = re.compile(r"@polymarket/builder-signing-sdk")

_USDC_COLLATERAL_RE = re.compile(
    r"0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174",
    re.IGNORECASE,
)


def _regex_checks(path: Path, text: str) -> list[Issue]:
    issues: list[Issue] = []
    lines = text.splitlines()

    for i, line in enumerate(lines, 1):
        # V1 exchange contract address hardcoded
        m = _V1_ADDR_RE.search(line)
        if m:
            addr = m.group(1)
            is_standard = addr.lower() == V1_STANDARD_EXCHANGE.lower()
            new_addr = V2_STANDARD_EXCHANGE if is_standard else V2_NEG_RISK_EXCHANGE
            kind = "standard" if is_standard else "negRisk"
            issues.append(Issue(
                file=path,
                line=i,
                column=m.start(),
                severity=Severity.CRITICAL,
                category="address",
                message=(
                    f"hardcoded V1 {kind} exchange address — "
                    f"will fail after April 22 cutover"
                ),
                snippet=line.strip()[:100],
                suggestion=f"replace with V2 address: {new_addr}",
            ))

        # Deprecated HMAC builder headers
        m = _V1_BUILDER_HEADER_RE.search(line)
        if m:
            issues.append(Issue(
                file=path,
                line=i,
                column=m.start(),
                severity=Severity.HIGH,
                category="header",
                message=(
                    f"deprecated builder HMAC header `{m.group(1)}` — "
                    f"V2 uses signed `builder` field inside the Order struct"
                ),
                snippet=line.strip()[:100],
                suggestion="remove; pass `builderCode` (bytes32) at client construction or per-order",
            ))

        # Deprecated TS builder SDK reference
        if _BUILDER_SDK_RE.search(line):
            issues.append(Issue(
                file=path,
                line=i,
                column=0,
                severity=Severity.HIGH,
                category="package",
                message=(
                    "reference to deprecated `@polymarket/builder-signing-sdk` — "
                    "V2 builders use signed `builder` field, not HMAC"
                ),
                snippet=line.strip()[:100],
                suggestion="remove package and switch to V2 builderCode flow",
            ))

        # USDC.e collateral address hardcoded
        if _USDC_COLLATERAL_RE.search(line):
            issues.append(Issue(
                file=path,
                line=i,
                column=0,
                severity=Severity.MEDIUM,
                category="collateral",
                message=(
                    "hardcoded USDC.e Polygon address — V2 uses pUSD "
                    "(wrap via CollateralOnramp.wrap() for API traders)"
                ),
                snippet=line.strip()[:100],
                suggestion="use pUSD address (after wrapping your USDC via CollateralOnramp)",
            ))

        # EIP-712 domain version literal "1" for Exchange domain
        # (best-effort: look for version fields near "Exchange" or "CTFExchange")
        if re.search(r'"version"\s*:\s*"1"', line) and re.search(
            r"(Exchange|CTF|verifyingContract)", line, re.IGNORECASE,
        ):
            issues.append(Issue(
                file=path,
                line=i,
                column=0,
                severity=Severity.HIGH,
                category="eip712",
                message=(
                    "Exchange domain version '1' — V2 requires version '2'. "
                    "ClobAuthDomain stays at '1'"
                ),
                snippet=line.strip()[:100],
                suggestion='"version": "2"  (only for Exchange domain, NOT for ClobAuthDomain)',
            ))

    return issues


def _scan_requirements(path: Path, text: str) -> list[Issue]:
    """Check requirements.txt / pyproject.toml for legacy py-clob-client package."""
    issues: list[Issue] = []
    for i, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        # Match py-clob-client but not py-clob-client-v2
        if re.match(r"^\s*['\"]?py[-_]clob[-_]client(?![-_]v2)\b", stripped):
            issues.append(Issue(
                file=path,
                line=i,
                column=0,
                severity=Severity.CRITICAL,
                category="package",
                message=(
                    "requirements pin the legacy `py-clob-client` package — "
                    "this will stop working after April 22, 2026"
                ),
                snippet=stripped[:100],
                suggestion="replace with: py-clob-client-v2",
            ))
    return issues
