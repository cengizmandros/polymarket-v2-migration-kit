"""Ready-to-copy V1 → V2 migration patches.

Each patch shows a V1 code fragment and the equivalent V2 rewrite.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Patch:
    title: str
    description: str
    v1_code: str
    v2_code: str


PATCHES: list[Patch] = [
    Patch(
        title="Install V2 package",
        description="Replace the legacy py-clob-client with py-clob-client-v2.",
        v1_code="""pip install py-clob-client""",
        v2_code="""pip install py-clob-client-v2""",
    ),
    Patch(
        title="requirements.txt",
        description="Update the pinned package name.",
        v1_code="""py-clob-client>=0.20""",
        v2_code="""py-clob-client-v2>=0.1""",
    ),
    Patch(
        title="Import paths",
        description="Module root renamed from py_clob_client to py_clob_client_v2.",
        v1_code="""from py_clob_client.client import ClobClient
from py_clob_client.clob_types import OrderArgs, ApiCreds
from py_clob_client.constants import POLYGON""",
        v2_code="""from py_clob_client_v2.client import ClobClient
from py_clob_client_v2.clob_types import OrderArgs, ApiCreds
from py_clob_client_v2.constants import POLYGON""",
    ),
    Patch(
        title="Client constructor (positional → options object)",
        description="V2 takes a single options dict/object. 'chainId' is renamed to 'chain'. 'tickSizeTtlMs' is gone.",
        v1_code="""client = ClobClient(
    host="https://clob.polymarket.com",
    key=PRIVATE_KEY,
    chainId=POLYGON,
    creds=ApiCreds(
        api_key=API_KEY,
        api_secret=API_SECRET,
        api_passphrase=API_PASSPHRASE,
    ),
    tickSizeTtlMs=30000,  # REMOVED in V2
)""",
        v2_code="""client = ClobClient(options={
    "host": "https://clob.polymarket.com",
    "key": PRIVATE_KEY,
    "chain": POLYGON,   # renamed from chainId
    "creds": ApiCreds(
        api_key=API_KEY,
        api_secret=API_SECRET,
        api_passphrase=API_PASSPHRASE,
    ),
    # tickSizeTtlMs is no longer configurable
})""",
    ),
    Patch(
        title="Order struct: drop removed fields, add new ones",
        description=(
            "V1 fields nonce/expiration/taker/feeRateBps are removed. "
            "V2 introduces timestamp, metadata, and builder (bytes32)."
        ),
        v1_code="""order_args = OrderArgs(
    price=0.50,
    size=100,
    side="BUY",
    token_id=TOKEN_ID,
    nonce=12345,              # REMOVED
    expiration=int(time.time()) + 3600,  # REMOVED
    taker="0x0000000000000000000000000000000000000000",  # REMOVED
    feeRateBps=0,             # REMOVED (protocol-set now)
)""",
        v2_code="""# V2: no nonce / expiration / taker / feeRateBps
# Timestamp (ms) replaces nonce for uniqueness
# metadata and builder are new bytes32 fields (can be zero/0x00...)
order_args = OrderArgs(
    price=0.50,
    size=100,
    side="BUY",
    token_id=TOKEN_ID,
    # timestamp will be set automatically by the SDK
    # metadata=b"\\x00" * 32,  # optional
    # builder=b"\\x00" * 32,   # optional builder attribution
)""",
    ),
    Patch(
        title="EIP-712 Exchange domain version",
        description=(
            "The Exchange (and CTFExchange/NegRiskCTFExchange) domain version jumps from '1' to '2'. "
            "The ClobAuthDomain used for L1 API auth stays at '1' — do NOT change it."
        ),
        v1_code="""EXCHANGE_DOMAIN = {
    "name": "Polymarket CTF Exchange",
    "version": "1",               # V1
    "chainId": 137,
    "verifyingContract": "0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E",  # V1 standard exchange
}""",
        v2_code="""EXCHANGE_DOMAIN = {
    "name": "Polymarket CTF Exchange",
    "version": "2",               # V2
    "chainId": 137,
    "verifyingContract": "0xE111180000d2663C0091e4f400237545B87B996B",  # V2 standard exchange
}

# NegRisk V2 verifyingContract: 0xe2222d279d744050d28e00520010520000310F59
# ClobAuthDomain (L1 API auth) stays at version "1" — unchanged""",
    ),
    Patch(
        title="Collateral: USDC.e → pUSD",
        description=(
            "pUSD is a standard ERC-20 on Polygon, 1:1 backed by USDC. "
            "polymarket.com wraps automatically; API-only traders must call "
            "CollateralOnramp.wrap() themselves."
        ),
        v1_code="""# V1: direct USDC.e deposits
USDC_E = "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"
usdc = web3.eth.contract(address=USDC_E, abi=ERC20_ABI)
usdc.functions.approve(EXCHANGE, amount).transact({"from": wallet})""",
        v2_code="""# V2: wrap USDC to pUSD via Collateral Onramp, then approve pUSD to exchange
# Approve USDC.e to the onramp, call wrap(), approve pUSD to the exchange

onramp = web3.eth.contract(address=COLLATERAL_ONRAMP_ADDRESS, abi=ONRAMP_ABI)

# 1. Approve onramp to take USDC
usdc.functions.approve(COLLATERAL_ONRAMP_ADDRESS, amount).transact({"from": wallet})
# 2. Wrap into pUSD
onramp.functions.wrap(amount).transact({"from": wallet})
# 3. Approve pUSD to exchange (use the V2 exchange address)
pusd.functions.approve(V2_STANDARD_EXCHANGE, amount).transact({"from": wallet})""",
    ),
    Patch(
        title="Builder attribution: HMAC headers → signed field",
        description=(
            "V2 deprecates the POLY_BUILDER_* HMAC headers. Builder identity is now "
            "baked into the signed Order struct via a 32-byte `builderCode` issued "
            "per Builder Profile."
        ),
        v1_code="""# V1: HMAC-based builder signing (deprecated)
from polymarket.builder_signing_sdk import sign_builder_headers

headers = {
    "POLY_ADDRESS": address,
    "POLY_SIGNATURE": sig,
    "POLY_TIMESTAMP": ts,
    "POLY_API_KEY": api_key,
    "POLY_PASSPHRASE": passphrase,
    "POLY_BUILDER_API_KEY": builder_api_key,
    "POLY_BUILDER_SECRET": builder_secret,
    "POLY_BUILDER_PASSPHRASE": builder_passphrase,
    "POLY_BUILDER_SIGNATURE": builder_signature,
}""",
        v2_code="""# V2: builderCode (bytes32) embedded in signed order
client = ClobClient(options={
    ...,
    "builderConfig": {"builderCode": BUILDER_CODE},  # from your Builder Profile
})

# Or per-order:
order_args = OrderArgs(
    price=0.50, size=100, side="BUY", token_id=TOKEN_ID,
    builder=BUILDER_CODE,  # bytes32
)

# Only standard API headers are needed:
# POLY_ADDRESS, POLY_SIGNATURE, POLY_TIMESTAMP, POLY_API_KEY, POLY_PASSPHRASE""",
    ),
    Patch(
        title="Per-market fee / tick / min-size lookup",
        description=(
            "Fees are protocol-set at match time (not embedded in signed order). "
            "Use getClobMarketInfo() to fetch current mts (min tick), mos (min order size), "
            "fd (fee details), t (tokens), rfqe (RFQ enabled)."
        ),
        v1_code="""# V1: fees were embedded in order via feeRateBps
order = OrderArgs(..., feeRateBps=100)  # REMOVED""",
        v2_code="""# V2: fetch current market params
market_info = await client.get_clob_market_info(condition_id)
min_tick = market_info["mts"]
min_size = market_info["mos"]
fee_rate = market_info["fd"]["rate"]
taker_only = market_info["fd"]["takerOnly"]   # makers never pay fees in V2
# fee = C * feeRate * p * (1-p)  —  formula used at match time""",
    ),
    Patch(
        title="Staging environment for pre-cutover testing",
        description=(
            "Test your V2 migration against the staging URL before April 22. "
            "After cutover the production URL is unchanged."
        ),
        v1_code="""client = ClobClient(options={
    "host": "https://clob.polymarket.com",  # V1 production
    ...
})""",
        v2_code="""# Testing V2 before April 22:
client = ClobClient(options={
    "host": "https://clob-v2.polymarket.com",  # staging
    ...
})

# Production (post-cutover):
# "host": "https://clob.polymarket.com"  # URL unchanged""",
    ),
]
