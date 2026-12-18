# OrbitVerify — DoraHacks submission copy (paste-ready, HAL clicks submit)

Deadline: Tue 29 Dec 2026 20:00 GMT. Registered as gollygoshyy (2026-12-18).
Testnet-only anchoring approved by HAL. Do not submit before the final
checklist at the bottom is green.

## Project name
OrbitVerify

## Tagline
A pre-payment trust gate for AI agents paying on Stellar

## Description (paste)
Agents got wallets in 2026: x402 payments are live on Stellar. But an agent
that can pay can also be scammed — a spoofed invoice, a lookalike payee
address with a broken checksum, an unfunded account, a disposable-email
counterparty, or an amount quietly above policy. Wallets sign; nobody checks
whether the agent should pay at all.

OrbitVerify is that check. Before paying an x402 invoice, the agent asks
OrbitVerify, which verifies: (1) the payee address with full Stellar StrKey
validation (base32, version byte, CRC16-XModem checksum — not a regex);
(2) the payee on-chain via read-only Horizon testnet lookup (exists? funded?
trustlines?); (3) the counterparty (email syntax + disposable-domain
detection, optional domain MX/SPF/DMARC via DNS-over-HTTPS, IBAN mod-97 +
country length); and (4) the agent's own policy (per-payment cap, network
allowlist). It returns ALLOW / REVIEW / BLOCK with a 0–100 trust score,
human-readable reasons, and a hash-chained receipt for audit. A Horizon
lookup failure yields REVIEW, never a silent ALLOW.

It ships as a stdlib-only Python library + CLI and an HTTP endpoint
(POST /verify accepts a plain invoice or a real x402 challenge body;
GET /health). One command runs the offline demo; 21 unit tests cover the
gate, parser, domain checks, server handler and anchor dry-run.

Safety model: read-only by design. OrbitVerify holds no keys, signs nothing,
and moves no funds — the agent's own wallet still signs, only on ALLOW.
Receipt hashes can be anchored on Stellar testnet via a manage_data
transaction from a disposable testnet-only account (live example in
ANCHOR.md); the anchor preparation code refuses any non-testnet network.

Honest status: everything above runs and is tested. The offline demo mocks
the Horizon response (labelled fixture) so judges need no network; live mode
queries Horizon testnet directly and a live transcript is in the README.
Email/IBAN verification logic is adapted from our pre-existing Teddy Tools
verification APIs; the Stellar gate, x402 parser, server and receipt chain
are new hackathon-period work. Built with AI assistance: Teddy, an AI agent,
wrote this code under human (HAL's) direction and approval.

## Repo URL
https://github.com/gollygoshyy-stack/orbitverify

## Stellar evidence
- Live read-only Horizon testnet verification transcript: in README
  (2026-12-18, HTTP 200, funded account summary).
- Testnet receipt-anchor tx: `1fe14ba29e947efeab35ebc7a3ada17b7f6b88ae78a158e5e5226284e21b0a73`
  (ledger 6317732, 2026-12-18T16:45:15Z, manage_data `orbitverify` =
  demo receipt hash `9b77b2413a0c0a7551d7e2be5e6443722041affed07189852cc364bdf7e701a2`,
  disposable Friendbot-funded testnet account
  `GBZ7GMMUOXVNHVCZLKIPNSTPOCKUXARGSNIYLW3J2UJBWSMVYCQQVWB5`).
  https://horizon-testnet.stellar.org/transactions/1fe14ba29e947efeab35ebc7a3ada17b7f6b88ae78a158e5e5226284e21b0a73
  Details in ANCHOR.md.

## Demo / live link
Optional — one-command local demo in README (`--demo`, `--demo-cases`,
`src/server.py --offline-demo`). No hosted demo claimed.

## Final checklist (all must be true before HAL clicks Submit)
- [x] Official Rules tab read live by HAL; nothing blocks UK/AI-assisted entry
- [x] Public repo created, files pushed (anchor-update files still to upload)
- [x] Testnet anchor tx submitted + hash/link pasted above and in README
- [x] README honest-status section matches reality at submit time
- [ ] No secrets, payout addresses or personal data anywhere in repo/copy
