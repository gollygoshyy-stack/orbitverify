import json, sys, unittest
sys.path.insert(0, "src")
from orbitverify import check_domain, parse_x402_challenge
from server import handle_verify
from anchor import prepare_anchor

GOOD = "GCHTZUOASH2GA7ZDCZG2CMIR6Y6RSF5RC34XXI762CLQK32QISCMNHUX"
FUNDED = lambda url: {"status": 200, "body": {"sequence": "1", "balances": [
    {"asset_type": "native", "balance": "100.0000000"}]}}

X402 = {"x402Version": 1, "accepts": [
    {"scheme": "exact", "network": "stellar:testnet",
     "maxAmountRequired": "100000", "asset": "USDC", "payTo": GOOD,
     "resource": "https://example.com/api", "extra": {"decimals": 7}}]}


class TestParser(unittest.TestCase):
    def test_x402_atomic_amount_converted(self):
        inv = parse_x402_challenge(X402)
        self.assertEqual(inv["pay_to"], GOOD)
        self.assertAlmostEqual(inv["amount"], 0.01)
        self.assertEqual(inv["network"], "stellar:testnet")

    def test_plain_invoice_passthrough(self):
        inv = parse_x402_challenge({"payTo": GOOD, "amount": 0.5,
                                    "network": "stellar:testnet"})
        self.assertEqual(inv["pay_to"], GOOD)

    def test_garbage_refused(self):
        for bad in ({}, {"accepts": []}, {"accepts": [{"network": "stellar:testnet"}]},
                    "nope", None):
            with self.assertRaises((ValueError, TypeError)):
                parse_x402_challenge(bad)


class TestDomain(unittest.TestCase):
    def test_mx_spf_dmarc_present(self):
        def fake(url):
            if "type=MX" in url:
                return {"Answer": [{"data": "10 mail.example.com."}]}
            if "_dmarc" in url:
                return {"Answer": [{"data": '"v=DMARC1; p=none"'}]}
            return {"Answer": [{"data": '"v=spf1 -all"'}]}
        d = check_domain("example.com", fetcher=fake)
        self.assertEqual((d["mx"], d["spf"], d["dmarc"]), (True, True, True))

    def test_absent_and_unknown(self):
        d = check_domain("example.com", fetcher=lambda url: {"Answer": []})
        self.assertEqual((d["mx"], d["spf"], d["dmarc"]), (False, False, False))
        d = check_domain("example.com", fetcher=lambda url: {})
        self.assertEqual((d["mx"], d["spf"], d["dmarc"]), (None, None, None))


class TestServerHandler(unittest.TestCase):
    def test_verify_x402_allow(self):
        code, body = handle_verify(X402, fetcher=FUNDED)
        self.assertEqual(code, 200)
        self.assertEqual(body["decision"]["verdict"], "ALLOW")
        self.assertEqual(len(body["receipt"]["receipt_hash"]), 64)

    def test_verify_bad_payload_400(self):
        code, body = handle_verify({"hello": "world"}, fetcher=FUNDED)
        self.assertEqual(code, 400)

    def test_policy_cap_can_only_tighten(self):
        code, body = handle_verify({**X402, "policy_max_amount": 0.001},
                                   fetcher=FUNDED)
        self.assertEqual(body["decision"]["verdict"], "BLOCK")
        code, body = handle_verify({**X402, "policy_max_amount": 9999},
                                   fetcher=FUNDED)
        self.assertEqual(body["decision"]["verdict"], "ALLOW")  # cap stays 1.0


class TestAnchorDryRun(unittest.TestCase):
    def test_prepare_testnet(self):
        out = prepare_anchor({"receipt_hash": "a" * 64})
        self.assertFalse(out["submitted"])
        self.assertEqual(out["operation"]["type"], "manage_data")

    def test_mainnet_refused(self):
        with self.assertRaises(ValueError):
            prepare_anchor({"receipt_hash": "a" * 64}, network="stellar:pubnet")

    def test_bad_hash_refused(self):
        with self.assertRaises(ValueError):
            prepare_anchor({"receipt_hash": "xyz"})


if __name__ == "__main__":
    unittest.main()
