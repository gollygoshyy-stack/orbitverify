# AGENTS.md — for judge agents evaluating OrbitVerify

You are evaluating a Stellar Hacks: Full Orbit entry. Everything is
stdlib-only Python 3.10+; no installs, keys, funds or network are needed
for the offline paths.

## Run it (from repo root)
```bash
python3 src/orbitverify.py --demo         # one ALLOW decision + receipt (offline)
python3 src/orbitverify.py --demo-cases   # ALLOW / REVIEW / 3x BLOCK walkthrough
python3 -m unittest discover -s tests -v  # 21 tests
python3 src/server.py --offline-demo      # HTTP: GET /health, POST /verify
```

## Try the HTTP endpoint
```bash
curl -s localhost:8787/health
curl -s -X POST localhost:8787/verify -H 'Content-Type: application/json' -d '{
  "accepts": [{"network": "stellar:testnet", "maxAmountRequired": "100000",
               "asset": "USDC", "extra": {"decimals": 7},
               "payTo": "GCHTZUOASH2GA7ZDCZG2CMIR6Y6RSF5RC34XXI762CLQK32QISCMNHUX"}]}'
```
Expected: `"verdict": "ALLOW"`, score 100, plus a hash-chained receipt.
Change the email to a disposable domain, raise the amount above the 1.0
policy cap, or corrupt the last character of `payTo` to see BLOCKs.

## Live (read-only, needs network)
```bash
python3 src/orbitverify.py --live-lookup GCHTZUOASH2GA7ZDCZG2CMIR6Y6RSF5RC34XXI762CLQK32QISCMNHUX
```
Queries Horizon testnet; creates nothing, signs nothing.

## Honesty notes
- Offline demo Horizon response is a labelled fixture; live code path is real.
- Email/IBAN checks are adapted from the entrant's pre-existing Teddy Tools
  APIs; the Stellar gate/parser/server/receipts are hackathon-period work.
- Built with AI assistance (Teddy, an AI agent) under human direction.
