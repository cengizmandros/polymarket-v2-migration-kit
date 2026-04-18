# polymarket-v2-migration-kit

![Scanner output](docs/screenshot.png)

> ⏰ **Polymarket migrates from V1 to V2 on April 22, 2026 at ~11:00 UTC.** After the cutover, the legacy `py-clob-client` package stops working. Every Python bot that trades on Polymarket needs to migrate.

This kit **audits your codebase** for V1 API usage and tells you exactly what to change, with ready-to-copy patches for every common migration pattern.

## What it detects

- Imports of the legacy `py_clob_client` package
- `py-clob-client` pinned in `requirements.txt` / `pyproject.toml`
- Positional `ClobClient(...)` calls (V2 requires an options object)
- Renamed constructor parameter `chainId` → `chain`
- Removed parameter `tickSizeTtlMs`
- Removed order fields: `nonce`, `expiration`, `taker`, `feeRateBps`
- Hard-coded V1 exchange contract addresses (standard + NegRisk)
- Deprecated `POLY_BUILDER_*` HMAC headers (builder attribution moved into the signed `Order`)
- Deprecated `@polymarket/builder-signing-sdk` references
- Hard-coded USDC.e collateral address (V2 uses pUSD via Collateral Onramp)
- EIP-712 Exchange domain `"version": "1"` (must become `"2"` — but `ClobAuthDomain` stays at `"1"`)

Each issue is classified **CRITICAL / HIGH / MEDIUM / INFO** with the exact file, line, and a suggested fix.

## Why this exists

Polymarket's V2 upgrade is a **breaking change**:
- New SDK packages (`py-clob-client-v2`, `@polymarket/clob-client-v2`)
- New exchange contract addresses
- New order struct (adds `timestamp`, `metadata`, `builder`; removes `nonce`, `expiration`, `taker`, `feeRateBps`)
- New collateral token: `pUSD` (ERC-20 on Polygon, wraps USDC via `CollateralOnramp.wrap()`)
- EIP-712 Exchange domain version bumped from `"1"` to `"2"`
- Builder signing HMAC headers replaced by a signed `builderCode` field
- Protocol-set fees (`fee = C × feeRate × p × (1 − p)`, makers never pay)

Many Python bots scatter V1 assumptions across config files, type stubs, and contract addresses. An automated scan catches all of them in one pass.

## Install

```bash
git clone https://github.com/cengizmandros/polymarket-v2-migration-kit.git
cd polymarket-v2-migration-kit
pip install -r requirements.txt
```

## Usage

```bash
# Scan a project (defaults to current directory)
python main.py scan /path/to/your/polymarket-bot

# Generate a Markdown audit report
python main.py scan . --markdown audit.md

# Exit code 1 if any CRITICAL issues (useful in CI)
python main.py scan . --fail-on-critical

# Print the full library of V1 → V2 migration patches
python main.py patches
```

## Example scan

Running against a real project (`polymarket-arb`):

```
Polymarket V1 → V2 Migration Audit

Project: /Users/dev/polymarket-arb
Python files scanned: 15
Issues: 4 (4 critical, 0 high)

Issue Summary by Category
  CRITICAL  import    3
  CRITICAL  package   1

IMPORT (3 issues)
  CRITICAL  src/poly_trader.py:8   imports legacy `py_clob_client.client`
  CRITICAL  src/poly_trader.py:9   imports legacy `py_clob_client.clob_types`
  CRITICAL  src/poly_trader.py:10  imports legacy `py_clob_client.constants`

  → src/poly_trader.py:8  `from py_clob_client.client import ClobClient`
    SUGGESTION: from py_clob_client_v2.client import ClobClient
```

## What `patches` prints

A copy-paste-ready library of V1 → V2 code diffs:

1. **Install V2 package** — `pip install py-clob-client-v2`
2. **`requirements.txt`** update
3. **Import paths** rewrite
4. **Constructor** (positional → options object, `chainId` → `chain`)
5. **Order struct** (drop `nonce`/`expiration`/`taker`/`feeRateBps`; add `timestamp`/`metadata`/`builder`)
6. **EIP-712 Exchange domain** (`version: "1"` → `"2"`; note `ClobAuthDomain` is unchanged)
7. **Collateral** (USDC.e → pUSD via Collateral Onramp)
8. **Builder attribution** (HMAC headers → signed `builderCode` bytes32)
9. **Per-market fee / tick / min-size** via `getClobMarketInfo()`
10. **Staging environment** (`https://clob-v2.polymarket.com`) for testing pre-cutover

## V2 quick reference

| Item | V1 | V2 |
|------|-----|-----|
| Python SDK | `py-clob-client` | `py-clob-client-v2` |
| TypeScript SDK | `@polymarket/clob-client` | `@polymarket/clob-client-v2` |
| Exchange (standard) | `0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E` | `0xE111180000d2663C0091e4f400237545B87B996B` |
| Exchange (NegRisk) | `0xC5d563A36AE78145C45a50134d48A1215220f80a` | `0xe2222d279d744050d28e00520010520000310F59` |
| EIP-712 Exchange version | `"1"` | `"2"` |
| EIP-712 Auth version | `"1"` | `"1"` (unchanged) |
| Collateral | USDC.e | pUSD (wrap via Collateral Onramp) |
| Builder attribution | HMAC headers | Signed `builderCode` (bytes32) |
| Fees | Embedded `feeRateBps` | Protocol-set at match time, takers only |
| Staging URL | n/a | `https://clob-v2.polymarket.com` |

## Tech

- Pure Python 3.10+, AST + regex (no runtime Polymarket dependency)
- Rich terminal output
- Zero network calls — fully local static analysis

## Roadmap

- [ ] Auto-rewrite mode (`--fix` applies safe patches directly)
- [ ] TypeScript/JavaScript support
- [ ] Pre-commit hook integration
- [ ] Solidity scanner for on-chain integrations

## License

MIT — use at your own risk, always test against `clob-v2.polymarket.com` staging before cutover.

## Source

All migration facts cross-referenced against the official Polymarket docs at <https://docs.polymarket.com/v2-migration> and the developer announcement on April 2026.
