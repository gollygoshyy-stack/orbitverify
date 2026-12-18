# OrbitVerify — a pre-payment trust gate for AI agents paying on Stellar

**Stellar Hacks: Full Orbit entry (draft, not yet submitted).**
Built with AI assistance: Teddy, an AI agent, wrote this code under human
(HAL's) direction and approval. Disclosed openly, as the rules ask for honesty
about what is finished and what is mocked.

## The problem
In 2026 agents got wallets: x402/MPP payments are live on Stellar. But an agent
that can pay can also be scammed — a spoofed invoice, a lookalike payee address
with a broken checksum, an unfunded account, a disposable-email counterparty,
or an amount quietly above policy. Wallets sign; nobody checks *whether the
agent should pay at all*.

## What it does
Before paying an x402-shaped invoice, the agent asks OrbitVerify, which checks:
1. **Payee address** — full Stellar StrKey validation (base32, version byte, CRC16-XModem checksum), not just a regex.
2. **Payee on-chain** — read-only Horizon (testnet) lookup: exists? funded? trustlines?
3. **Counterparty** — email syntax + disposable-domain detection, IBAN mod-97 + country length (adapted from our existing Teddy Tools verification APIs; the Stellar gate itself is new hackathon-period work).
4. **Agent's own policy** — per-payment cap, network allowlist (`stellar:testnet` by default).

It returns **ALLOW / REVIEW / BLOCK** with a 0–100 trust score and human-readable
reasons, plus a hash-chained receipt the agent can log for audit. A Horizon
lookup failure yields REVIEW, never a silent ALLOW.

## Safety model
Read-only by design: **no keys, no signing, no funds, no submission of
transactions.** OrbitVerify can only advise; the agent's wallet still signs.
The receipt includes an optional `manage_data` anchor payload, but anchoring is
deliberately left to the operator (see ARCHITECTURE.md).

## How to run (one command, stdlib-only Python 3.10+)
```bash
python3 src/orbitverify.py --demo         # offline demo, mocked Horizon snapshot
python3 src/orbitverify.py --demo-cases   # ALLOW / REVIEW / BLOCK walkthrough
python3 -m unittest discover -s tests -v  # 21 tests
python3 src/server.py --offline-demo      # HTTP POST /verify, GET /health
python3 src/orbitverify.py --live-lookup <G-address>   # live Horizon testnet
```
`POST /verify` accepts a plain invoice or a real x402 challenge body
(`accepts[].payTo/maxAmountRequired/network/asset`); see AGENTS.md.
Live mode (read-only): call `evaluate(invoice)` without a `fetcher` and it
queries `https://horizon-testnet.stellar.org/accounts/<pay_to>`.

## Honest status
- ✅ Working: StrKey/CRC16, email, IBAN, domain MX/SPF/DMARC (opt-in, DNS-over-HTTPS), policy gate, receipt chain, x402 challenge parser, HTTP endpoint, anchor dry-run (`src/anchor.py`, refuses non-testnet), 21 tests, offline demo + demo cases.
- 🔶 Mocked in demo only: the Horizon response (fixture), so judges need no network. Live lookup code is real and used when no fetcher is injected.
- ⏳ Remaining before deadline: DoraHacks submission (public repo is live; testnet receipt anchor submitted 2026-12-18, see ANCHOR.md).
- Stellar evidence: live testnet account verification via Horizon (read-only), transcript below, plus a testnet receipt-anchor transaction: hash `1fe14ba29e947efeab35ebc7a3ada17b7f6b88ae78a158e5e5226284e21b0a73`, ledger 6317732 — https://horizon-testnet.stellar.org/transactions/1fe14ba29e947efeab35ebc7a3ada17b7f6b88ae78a158e5e5226284e21b0a73 (manage_data `orbitverify` = demo receipt hash; disposable Friendbot-funded testnet account, no real funds).

## Live Horizon testnet transcript (2026-12-18, read-only)
```
$ python3 src/orbitverify.py --live-lookup GCHTZUOASH2GA7ZDCZG2CMIR6Y6RSF5RC34XXI762CLQK32QISCMNHUX
{"horizon": "https://horizon-testnet.stellar.org", "http_status": 200,
 "summary": {"exists": true, "funded": true, "xlm_balance": 9999.999,
             "trustlines": 0, "sequence": "23852663519051776"}}
```
(Address is a public testnet example; no keys/funds involved.)

## Who it's for
Any developer shipping an agent that pays per API call on Stellar and needs a
cheap, auditable "should I pay this?" check in front of the wallet.

## Licence
MIT — see LICENSE.
