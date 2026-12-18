#!/usr/bin/env python3
"""OrbitVerify - a pre-payment trust gate for AI agents paying on Stellar.

An agent about to pay an x402 invoice asks OrbitVerify first:
  1. Is the payee address a structurally valid Stellar account (StrKey+CRC16)?
  2. Does it exist / is it funded on Stellar testnet (read-only Horizon)?
  3. Do the counterparty's email / domain / IBAN pass basic verification?
  4. Is the invoice within the agent's own spend policy (cap, network, asset)?

Output: ALLOW / REVIEW / BLOCK with reasons, plus a hash-chained receipt an
agent can log (and, later, optionally anchor on-chain - see ARCHITECTURE.md).

Safety: read-only. No keys, no signing, no funds, stdlib only.
Built with AI assistance (Teddy, an AI agent) - disclosed per hackathon honesty.
"""
from __future__ import annotations
import base64, binascii, hashlib, json, re, sys, urllib.request, urllib.error
from dataclasses import dataclass, field

HORIZON_TESTNET = "https://horizon-testnet.stellar.org"
DISPOSABLE = {"mailinator.com","guerrillamail.com","10minutemail.com","tempmail.com",
              "throwaway.email","yopmail.com","sharklasers.com","getnada.com",
              "maildrop.cc","temp-mail.org","fakeinbox.com","trashmail.com"}

# ---------- Stellar StrKey validation (account IDs: version byte 0x30, 'G...') ----------
def _crc16_xmodem(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc

def valid_stellar_account(addr: str) -> bool:
    if not isinstance(addr, str) or len(addr) != 56 or not addr.startswith("G"):
        return False
    try:
        raw = base64.b32decode(addr)
    except (binascii.Error, ValueError):
        return False
    if len(raw) != 35 or raw[0] != 0x30:  # 1 version + 32 key + 2 checksum
        return False
    return _crc16_xmodem(raw[:-2]).to_bytes(2, "little") == raw[-2:]

# ---------- Counterparty verification (adapted from Teddy Tools APIs) ----------
def check_email(email: str) -> dict:
    m = re.match(r"^[^@\s]+@([^@\s]+\.[^@\s]+)$", (email or "").strip().lower())
    if not m:
        return {"valid_syntax": False, "disposable": False, "score": 0}
    dom = m.group(1)
    disp = dom in DISPOSABLE
    return {"valid_syntax": True, "domain": dom, "disposable": disp,
            "score": 20 if disp else 80}

_IBAN_LEN = {"GB":22,"DE":22,"FR":27,"ES":24,"IT":27,"NL":18,"CH":21,"IE":22}
def check_iban(iban: str) -> dict:
    s = re.sub(r"[\s-]", "", iban or "").upper()
    if not re.match(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$", s):
        return {"valid": False, "country": s[:2] or None}
    rearranged, rem = s[4:] + s[:4], 0
    for c in rearranged:
        v = ord(c) - 55 if c.isalpha() else int(c)
        rem = (rem * 100 + v) % 97 if v > 9 else (rem * 10 + v) % 97
    expected = _IBAN_LEN.get(s[:2])
    return {"valid": rem == 1 and (expected is None or len(s) == expected),
            "country": s[:2]}

# ---------- Read-only Horizon lookup (injectable fetcher for tests/offline) ----------
def fetch_account(addr: str, horizon: str = HORIZON_TESTNET, fetcher=None) -> dict:
    url = f"{horizon}/accounts/{addr}"
    if fetcher is not None:
        return fetcher(url)
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                               "User-Agent": "OrbitVerify/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return {"status": r.status, "body": json.loads(r.read())}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "body": {}}
    except Exception as e:  # network down etc. -> REVIEW, never silent ALLOW
        return {"status": 0, "body": {}, "error": str(e)}

def summarise_account(resp: dict) -> dict:
    if resp.get("status") == 404:
        return {"exists": False, "funded": False, "xlm_balance": 0.0, "trustlines": 0}
    if resp.get("status") != 200:
        return {"exists": None, "funded": None, "xlm_balance": None,
                "trustlines": None, "lookup_error": resp.get("error", resp.get("status"))}
    balances = resp["body"].get("balances", [])
    xlm = next((float(b["balance"]) for b in balances if b.get("asset_type") == "native"), 0.0)
    return {"exists": True, "funded": xlm > 0, "xlm_balance": xlm,
            "trustlines": sum(1 for b in balances if b.get("asset_type") != "native"),
            "sequence": resp["body"].get("sequence")}

# ---------- Policy gate ----------
@dataclass
class Policy:
    max_amount: float = 1.0                 # per-payment cap, in invoice asset units
    allowed_networks: tuple = ("stellar:testnet",)
    require_funded_payee: bool = True
    block_disposable_email: bool = True
    check_domain_dns: bool = False   # opt-in: DNS-over-HTTPS MX/SPF/DMARC

@dataclass
class Decision:
    verdict: str                            # ALLOW | REVIEW | BLOCK
    score: int                              # 0-100 trust score
    reasons: list = field(default_factory=list)
    checks: dict = field(default_factory=dict)

def evaluate(invoice: dict, policy: Policy = Policy(), fetcher=None,
             horizon: str = HORIZON_TESTNET) -> Decision:
    """invoice: {pay_to, amount, network, asset?, email?, iban?} (x402-shaped)."""
    reasons, checks, score = [], {}, 100
    hard_block = False

    pay_to = invoice.get("pay_to", "")
    checks["address_valid"] = valid_stellar_account(pay_to)
    if not checks["address_valid"]:
        return Decision("BLOCK", 0, ["pay_to is not a valid Stellar account address"], checks)

    amount = invoice.get("amount")
    if not isinstance(amount, (int, float)) or amount <= 0:
        hard_block = True; reasons.append("amount missing or non-positive")
    elif amount > policy.max_amount:
        hard_block = True
        reasons.append(f"amount {amount} exceeds policy cap {policy.max_amount}")
    checks["amount"] = amount

    network = invoice.get("network", "")
    checks["network"] = network
    if network not in policy.allowed_networks:
        hard_block = True; reasons.append(f"network {network!r} not in allowlist")

    acct = summarise_account(fetch_account(pay_to, horizon, fetcher))
    checks["account"] = acct
    if acct["exists"] is None:
        score -= 40; reasons.append("could not verify payee on Horizon (lookup failed)")
    elif not acct["exists"]:
        score -= 60; reasons.append("payee account does not exist on testnet (unfunded)")
        if policy.require_funded_payee: hard_block = True
    elif not acct["funded"]:
        score -= 30; reasons.append("payee account exists but holds no XLM")

    if invoice.get("email"):
        e = check_email(invoice["email"]); checks["email"] = e
        if not e["valid_syntax"]:
            score -= 25; reasons.append("counterparty email syntax invalid")
        elif e["disposable"]:
            score -= 25; reasons.append("counterparty email is disposable")
            if policy.block_disposable_email: hard_block = True
    if policy.check_domain_dns and invoice.get("email"):
        dom = check_email(invoice["email"]).get("domain")
        if dom:
            dc = check_domain(dom, fetcher=invoice.get("_dns_fetcher"))
            checks["domain"] = dc
            if dc["mx"] is False:
                score -= 20; reasons.append("counterparty domain has no MX records")
            if dc["spf"] is False:
                score -= 10; reasons.append("counterparty domain has no SPF record")
            if dc["dmarc"] is False:
                score -= 10; reasons.append("counterparty domain has no DMARC record")
    if invoice.get("iban"):
        i = check_iban(invoice["iban"]); checks["iban"] = i
        if not i["valid"]:
            score -= 25; reasons.append("counterparty IBAN failed mod-97/length check")

    score = max(0, score)
    verdict = "BLOCK" if hard_block or score < 40 else "REVIEW" if score < 80 else "ALLOW"
    if verdict == "ALLOW" and not reasons:
        reasons.append("all checks passed")
    return Decision(verdict, score, reasons, checks)

# ---------- Hash-chained receipt (anchor-ready, nothing is submitted) ----------
def make_receipt(invoice: dict, decision: Decision, prev_hash: str = "") -> dict:
    body = {"invoice": {k: invoice.get(k) for k in
                        ("pay_to", "amount", "network", "asset")},
            "verdict": decision.verdict, "score": decision.score,
            "reasons": decision.reasons, "prev_hash": prev_hash}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return {**body, "receipt_hash": digest,
            "anchor_payload": {"manage_data_key": "orbitverify",
                               "manage_data_value_hex": digest[:64],
                               "note": "payload only - OrbitVerify never signs/submits"}}

# ---------- x402 challenge parser ----------
def parse_x402_challenge(payload: dict) -> dict:
    """Normalise an x402 402-response body (or a plain invoice) to an invoice.

    Accepts the standard shape {accepts: [{network, maxAmountRequired, asset,
    payTo, extra: {decimals}}]}. Atomic amounts are converted using
    extra.decimals (default 7, Stellar's asset precision). Raises ValueError
    on anything unrecognisable - a gate must never guess who to pay.
    """
    if not isinstance(payload, dict):
        raise ValueError("x402 payload must be a JSON object")
    if payload.get("pay_to") or payload.get("payTo"):
        inv = dict(payload)
        inv["pay_to"] = inv.pop("payTo", inv.get("pay_to"))
        return inv
    accepts = payload.get("accepts")
    if not isinstance(accepts, list) or not accepts:
        raise ValueError("x402 payload has no accepts[] entries")
    # Prefer a Stellar entry if several networks are offered.
    entry = next((a for a in accepts if str(a.get("network", "")).startswith("stellar")),
                 accepts[0])
    pay_to = entry.get("payTo") or entry.get("pay_to")
    if not pay_to:
        raise ValueError("x402 accepts entry has no payTo")
    raw_amount = entry.get("maxAmountRequired", entry.get("amount"))
    if raw_amount is None:
        raise ValueError("x402 accepts entry has no amount")
    decimals = int((entry.get("extra") or {}).get("decimals", 7))
    amount = int(raw_amount) / (10 ** decimals) if isinstance(raw_amount, (int, str)) \
        and str(raw_amount).isdigit() else float(raw_amount)
    return {"pay_to": pay_to, "amount": amount,
            "network": entry.get("network", ""), "asset": entry.get("asset", ""),
            "resource": entry.get("resource", ""), "scheme": entry.get("scheme", "")}

# ---------- Domain DNS checks via DNS-over-HTTPS (injectable for tests) ----------
def _doh(name: str, rtype: str, fetcher=None) -> dict:
    url = f"https://dns.google/resolve?name={name}&type={rtype}"
    if fetcher is not None:
        return fetcher(url)
    req = urllib.request.Request(url, headers={"Accept": "application/dns-json",
                                               "User-Agent": "OrbitVerify/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except Exception:
        return {}

def check_domain(domain: str, fetcher=None) -> dict:
    """MX/SPF/DMARC presence. None = lookup failed (unknown, not absent)."""
    def answers(resp):
        return [a.get("data", "") for a in resp.get("Answer", [])] if resp else None
    mx = answers(_doh(domain, "MX", fetcher))
    txt = answers(_doh(domain, "TXT", fetcher))
    dmarc = answers(_doh(f"_dmarc.{domain}", "TXT", fetcher))
    return {"domain": domain,
            "mx": None if mx is None else len(mx) > 0,
            "spf": None if txt is None else any("v=spf1" in t for t in txt),
            "dmarc": None if dmarc is None else any("v=DMARC1" in t for t in dmarc)}


def demo() -> int:
    fixture = json.load(open("fixtures/demo_invoice.json"))
    offline = lambda url: fixture["horizon_response"]  # noqa: E731
    inv = fixture["invoice"]
    d = evaluate(inv, fetcher=offline)
    print(json.dumps({"decision": d.__dict__, "receipt": make_receipt(inv, d)}, indent=2))
    return 0 if d.verdict in ("ALLOW", "REVIEW", "BLOCK") else 1

def demo_cases() -> int:
    """Offline ALLOW / REVIEW / BLOCK walkthrough for judges (mocked Horizon)."""
    fixture = json.load(open("fixtures/demo_invoice.json"))
    funded = lambda url: fixture["horizon_response"]  # noqa: E731
    down = lambda url: {"status": 0, "body": {}, "error": "simulated outage"}  # noqa: E731
    base = fixture["invoice"]
    cases = [("ALLOW  (funded payee, in policy)", base, funded),
             ("REVIEW (Horizon unreachable)", base, down),
             ("BLOCK  (disposable counterparty)", {**base, "email": "x@mailinator.com"}, funded),
             ("BLOCK  (amount over cap)", {**base, "amount": 50}, funded),
             ("BLOCK  (bad checksum address)", {**base, "pay_to": base["pay_to"][:-1] + "A"}, funded)]
    for label, inv, fetch in cases:
        d = evaluate(inv, fetcher=fetch)
        print(f"{label}: verdict={d.verdict} score={d.score} reasons={d.reasons}")
    return 0

def live_lookup(addr: str) -> int:
    """Read-only live Horizon testnet lookup transcript (no keys/funds)."""
    if not valid_stellar_account(addr):
        print(f"{addr} is not a valid Stellar account address"); return 2
    resp = fetch_account(addr)
    print(json.dumps({"address": addr, "horizon": HORIZON_TESTNET,
                      "http_status": resp.get("status"),
                      "summary": summarise_account(resp)}, indent=2))
    return 0

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--demo" in args:
        sys.exit(demo())
    elif "--demo-cases" in args:
        sys.exit(demo_cases())
    elif "--live-lookup" in args:
        sys.exit(live_lookup(args[args.index("--live-lookup") + 1]))
    elif "--parse-x402" in args:
        src = args[args.index("--parse-x402") + 1]
        payload = json.load(sys.stdin if src == "-" else open(src))
        print(json.dumps(parse_x402_challenge(payload), indent=2)); sys.exit(0)
    else:
        print("usage: orbitverify.py --demo | --demo-cases | "
              "--live-lookup <G-address> | --parse-x402 <file|->")
        sys.exit(2)
