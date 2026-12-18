# OrbitVerify — Stellar testnet receipt anchor

Anchored 2026-12-18. Testnet only: disposable account funded with free
Friendbot test XLM (no real value, £0 spent). The disposable secret was
generated in-process, never stored or printed, and discarded after use.
OrbitVerify itself still never signs; this was a one-off operator action
approved by HAL.

- Network: Stellar testnet (`Test SDF Network ; September 2015`)
- Horizon: https://horizon-testnet.stellar.org
- Public account: `GBZ7GMMUOXVNHVCZLKIPNSTPOCKUXARGSNIYLW3J2UJBWSMVYCQQVWB5`
- Transaction hash: `1fe14ba29e947efeab35ebc7a3ada17b7f6b88ae78a158e5e5226284e21b0a73`
- Horizon link: https://horizon-testnet.stellar.org/transactions/1fe14ba29e947efeab35ebc7a3ada17b7f6b88ae78a158e5e5226284e21b0a73
- Ledger: 6317732
- Created (Horizon): 2026-12-18T16:45:15Z
- Successful: true (verified via Horizon GET, fee 100 stroops testnet)
- Operation: `manage_data`, name `orbitverify`, value = receipt hash below
- Memo: `orbitverify anchor testnet` (shortened from the dry-run wording;
  Stellar text memos cap at 28 bytes)
- Receipt hash anchored: `9b77b2413a0c0a7551d7e2be5e6443722041affed07189852cc364bdf7e701a2`
  (from `python3 src/orbitverify.py --demo`: ALLOW, score 100)

Verify it yourself:
```bash
curl -s https://horizon-testnet.stellar.org/transactions/1fe14ba29e947efeab35ebc7a3ada17b7f6b88ae78a158e5e5226284e21b0a73/operations
```
The `manage_data` value base64-decodes to the receipt hash above.

Built with AI assistance (Teddy, an AI agent) under human (HAL's) direction.
