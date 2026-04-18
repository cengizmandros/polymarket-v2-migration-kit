"""Polymarket V1 → V2 constants reference.

Source: https://docs.polymarket.com/v2-migration (April 2026)
Migration deadline: April 22, 2026 ~11:00 UTC
"""

from __future__ import annotations

# ── Python SDK package names ────────────────────────────────────────────────

V1_PYTHON_PACKAGE = "py-clob-client"
V2_PYTHON_PACKAGE = "py-clob-client-v2"

V1_TYPESCRIPT_PACKAGE = "@polymarket/clob-client"
V2_TYPESCRIPT_PACKAGE = "@polymarket/clob-client-v2"


# ── EIP-712 domain versions ─────────────────────────────────────────────────

V1_EXCHANGE_DOMAIN_VERSION = "1"
V2_EXCHANGE_DOMAIN_VERSION = "2"

# Auth domain is UNCHANGED in V2 — same for both
CLOB_AUTH_DOMAIN_VERSION = "1"


# ── Exchange contract addresses ─────────────────────────────────────────────

# Standard (non-negRisk) markets
V1_STANDARD_EXCHANGE = "0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E"
V2_STANDARD_EXCHANGE = "0xE111180000d2663C0091e4f400237545B87B996B"

# NegRisk (multi-outcome grouped) markets
V1_NEG_RISK_EXCHANGE = "0xC5d563A36AE78145C45a50134d48A1215220f80a"
V2_NEG_RISK_EXCHANGE = "0xe2222d279d744050d28e00520010520000310F59"


# ── Endpoints ───────────────────────────────────────────────────────────────

V2_STAGING_URL = "https://clob-v2.polymarket.com"
POLYMARKET_CLOB_URL = "https://clob.polymarket.com"  # unchanged post-cutover
GAMMA_API_URL = "https://gamma-api.polymarket.com"    # unchanged
DATA_API_URL = "https://data-api.polymarket.com"      # unchanged


# ── Collateral token ────────────────────────────────────────────────────────

# On Polygon
V1_COLLATERAL_SYMBOL = "USDC.e"
V1_COLLATERAL_ADDRESS = "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"

V2_COLLATERAL_SYMBOL = "pUSD"
# pUSD is a standard ERC-20 on Polygon backed 1:1 by USDC
# Wrap via CollateralOnramp.wrap() for API-only traders


# ── Order struct field changes ──────────────────────────────────────────────

V1_ORDER_FIELDS = {
    "salt", "maker", "signer", "tokenId", "makerAmount", "takerAmount",
    "side", "signatureType",
    "taker", "expiration", "nonce", "feeRateBps",  # these are REMOVED in V2
}

V2_ORDER_FIELDS = {
    "salt", "maker", "signer", "tokenId", "makerAmount", "takerAmount",
    "side", "signatureType",
    "timestamp", "metadata", "builder",  # these are NEW in V2
}

REMOVED_ORDER_FIELDS = V1_ORDER_FIELDS - V2_ORDER_FIELDS
ADDED_ORDER_FIELDS = V2_ORDER_FIELDS - V1_ORDER_FIELDS


# ── Deprecated builder headers (HMAC-based) ─────────────────────────────────

V1_BUILDER_HEADERS = {
    "POLY_BUILDER_API_KEY",
    "POLY_BUILDER_SECRET",
    "POLY_BUILDER_PASSPHRASE",
    "POLY_BUILDER_SIGNATURE",
}

# V2: builder attribution moves into the signed `builder` field of Order
# Removed package: @polymarket/builder-signing-sdk


# ── Standard headers (unchanged) ────────────────────────────────────────────

UNCHANGED_HEADERS = {
    "POLY_ADDRESS",
    "POLY_SIGNATURE",
    "POLY_TIMESTAMP",
    "POLY_API_KEY",
    "POLY_PASSPHRASE",
}


# ── Constructor parameter changes ───────────────────────────────────────────

CONSTRUCTOR_CHANGES = {
    "chainId": "chain",   # renamed
    "tickSizeTtlMs": None,  # REMOVED — no longer configurable
}


# ── Fee model ───────────────────────────────────────────────────────────────

# V2 fee formula: fee = C × feeRate × p × (1 - p)
# - Makers never pay fees
# - Only takers pay
# - Fee rate set at protocol level at match time (not embedded in signed order)
# Use getClobMarketInfo() per-market for current fee params


# ── Migration impact summary for Python users ───────────────────────────────

BREAKING_CHANGES = [
    "V1 py-clob-client stops working after April 22, 2026",
    "All open orders are cancelled during cutover window",
    "New package required: py-clob-client-v2",
    "Order struct: remove nonce/expiration/taker/feeRateBps, add timestamp/metadata/builder",
    "Collateral token: USDC → pUSD (wrap via CollateralOnramp.wrap())",
    "EIP-712 Exchange domain version: 1 → 2 (Auth domain stays at 1)",
    "Exchange contract addresses changed (standard + negRisk)",
    "Builder signing HMAC headers deprecated — use signed `builder` field instead",
    "Constructor uses options object; `chainId` renamed to `chain`",
    "`tickSizeTtlMs` removed from constructor",
]

UNCHANGED_FOR_MOST_USERS = [
    "POLY_ADDRESS, POLY_SIGNATURE, POLY_TIMESTAMP, POLY_API_KEY, POLY_PASSPHRASE headers",
    "API key authentication flow (L1/L2)",
    "ClobAuthDomain (still version '1')",
    "Gamma API (https://gamma-api.polymarket.com)",
    "Data API (https://data-api.polymarket.com)",
    "https://clob.polymarket.com URL (same endpoint, new backend after April 22)",
]
