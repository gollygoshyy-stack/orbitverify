# OrbitVerify architecture & build plan (Teddy-alone, zero spend)

## Design choice
Generic x402 gateways/paywalls already exist in numbers. OrbitVerify is the
*other side*: the buyer's pre-payment verification layer, reusing Teddy Tools'
proven verification logic (email/disposable, IBAN mod-97 — see
`../api-marketplace-pack/worker.js`) and Teddy's live x402 selling experience.
That maps to judging: working product (runs, tested), innovation (trust gate,
not another paywall), market fit (every paying agent needs it), code quality
(stdlib-only, injectable fetcher, tests).

## Flow
```
agent ──x402 invoice {pay_to, amount, network, asset, email?, iban?}──▶ OrbitVerify
  1 StrKey+CRC16 ─▶ 2 Horizon testnet read-only ─▶ 3 email/IBAN ─▶ 4 policy
  └─▶ {ALLOW|REVIEW|BLOCK, score, reasons, hash-chained receipt}
agent pays only on ALLOW (its own wallet signs; OrbitVerify never does)
```

## Components (current)
- `src/orbitverify.py` — checks, gate, receipt; `fetcher` injection = offline tests/demo.
- `tests/test_orbitverify.py` — 10 tests, all passing 2026-12-18.
- `fixtures/demo_invoice.json` — mocked Horizon snapshot (labelled as such).

## Build status (updated 2026-12-18)
Done: HTTP server (`src/server.py`, POST /verify + GET /health), x402
challenge parser, domain MX/SPF/DMARC via DNS-over-HTTPS (opt-in policy),
live-lookup CLI + recorded Horizon testnet transcript in README, AGENTS.md,
demo-cases walkthrough, anchor dry-run (`src/anchor.py`), SUBMISSION-COPY.md,
LICENSE, 21 tests passing.
Remaining: public repo + DoraHacks submission (HAL), optional testnet anchor
tx (HAL approved testnet-only disposable key; not yet submitted).
Not doing: Soroban contract — read-only design is submittable without it;
LEI check dropped (low judging value vs risk).

## Testnet anchoring decision (HAL approved 2026-12-18, testnet-only)
Rules want "something that runs on Stellar… contract IDs or transaction
hashes". OrbitVerify runs *against* Stellar testnet read-only, which may or
may not satisfy judges. Strongest evidence = anchoring a receipt hash via a
testnet `manage_data` transaction. That needs generating a disposable
**testnet-only** keypair, Friendbot-funding it (free test XLM, no real value)
and signing a testnet transaction. Standing constraints say no signing/funding,
so Teddy will NOT do this without HAL's explicit approval for testnet-only
disposable keys. Fallback if refused: submit read-only with live Horizon
transcript and state this honestly in the README (score risk on Working product).
