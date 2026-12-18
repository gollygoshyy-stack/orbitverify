#!/usr/bin/env python3
"""Prepare (never submit) a testnet receipt-anchor transaction description.

OrbitVerify itself never signs. Anchoring a receipt hash on Stellar testnet
is an operator action with a disposable testnet-only keypair, approved by
HAL on 2026-12-18 for testnet only. This script is the dry-run half: it
validates a receipt, refuses anything mainnet-shaped, and prints the exact
manage_data operation to submit. It contains no keys and makes no network
calls; the signing/submission step is deliberately separate and manual.

  python3 src/anchor.py --receipt receipt.json [--network stellar:testnet]
"""
from __future__ import annotations
import json, sys

TESTNET_PASSPHRASE = "Test SDF Network ; September 2015"


def prepare_anchor(receipt: dict, network: str = "stellar:testnet") -> dict:
    if network != "stellar:testnet":
        raise ValueError(f"refusing non-testnet network {network!r}: "
                         "anchoring is testnet-only by policy")
    digest = receipt.get("receipt_hash", "")
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("receipt_hash must be 64 lowercase hex chars (sha256)")
    return {
        "network": network,
        "network_passphrase": TESTNET_PASSPHRASE,
        "operation": {
            "type": "manage_data",
            "data_name": "orbitverify",
            # manage_data values are capped at 64 bytes; the hex digest fits.
            "data_value_hex": digest,
        },
        "memo": "orbitverify receipt anchor (testnet)",
        "next_steps_operator_only": [
            "Generate a disposable testnet-only keypair (never a real wallet).",
            "Fund it from Friendbot (free test XLM, no real value).",
            "Build/sign/submit ONE manage_data tx with the operation above, "
            "network passphrase as shown.",
            "Record the tx hash + Horizon testnet link in the README/submission.",
            "Discard the disposable secret; it must never hold real funds.",
        ],
        "submitted": False,
    }


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--receipt" not in args:
        print("usage: anchor.py --receipt <receipt.json> [--network stellar:testnet]")
        sys.exit(2)
    receipt = json.load(open(args[args.index("--receipt") + 1]))
    network = args[args.index("--network") + 1] if "--network" in args else "stellar:testnet"
    try:
        print(json.dumps(prepare_anchor(receipt, network), indent=2))
    except ValueError as e:
        print(f"REFUSED: {e}"); sys.exit(1)
