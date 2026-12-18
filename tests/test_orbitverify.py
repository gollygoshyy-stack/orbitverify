import json, sys, unittest
sys.path.insert(0, "src")
from orbitverify import (Policy, check_email, check_iban, evaluate,
                         make_receipt, valid_stellar_account)

GOOD = "GCHTZUOASH2GA7ZDCZG2CMIR6Y6RSF5RC34XXI762CLQK32QISCMNHUX"
FUNDED = lambda url: {"status": 200, "body": {"sequence": "1", "balances": [
    {"asset_type": "native", "balance": "100.0000000"}]}}
MISSING = lambda url: {"status": 404, "body": {}}
DOWN = lambda url: {"status": 0, "body": {}, "error": "boom"}
BASE = {"pay_to": GOOD, "amount": 0.01, "network": "stellar:testnet", "asset": "XLM"}

class TestChecks(unittest.TestCase):
    def test_strkey_valid_and_checksum(self):
        self.assertTrue(valid_stellar_account(GOOD))
        self.assertFalse(valid_stellar_account(GOOD[:-1] + "A"))  # breaks CRC16
        self.assertFalse(valid_stellar_account("G" + "A" * 55))
        self.assertFalse(valid_stellar_account(""))
    def test_email(self):
        self.assertTrue(check_email("a@example.com")["valid_syntax"])
        self.assertTrue(check_email("a@mailinator.com")["disposable"])
        self.assertFalse(check_email("nope")["valid_syntax"])
    def test_iban(self):
        self.assertTrue(check_iban("GB29 NWBK 6016 1331 9268 19")["valid"])
        self.assertFalse(check_iban("GB29 NWBK 6016 1331 9268 18")["valid"])

class TestGate(unittest.TestCase):
    def test_allow(self):
        d = evaluate({**BASE, "email": "billing@example.com"}, fetcher=FUNDED)
        self.assertEqual((d.verdict, d.score), ("ALLOW", 100))
    def test_block_bad_address(self):
        self.assertEqual(evaluate({**BASE, "pay_to": "GXXX"}, fetcher=FUNDED).verdict, "BLOCK")
    def test_block_over_cap_and_wrong_network(self):
        self.assertEqual(evaluate({**BASE, "amount": 5}, fetcher=FUNDED).verdict, "BLOCK")
        self.assertEqual(evaluate({**BASE, "network": "stellar:pubnet"}, fetcher=FUNDED).verdict, "BLOCK")
    def test_block_unfunded_payee(self):
        self.assertEqual(evaluate(BASE, fetcher=MISSING).verdict, "BLOCK")
    def test_review_when_horizon_down(self):  # never silent-ALLOW on lookup failure
        self.assertEqual(evaluate(BASE, fetcher=DOWN).verdict, "REVIEW")
    def test_block_disposable_email(self):
        d = evaluate({**BASE, "email": "x@mailinator.com"}, fetcher=FUNDED)
        self.assertEqual(d.verdict, "BLOCK")
    def test_receipt_chain_deterministic(self):
        d = evaluate(BASE, fetcher=FUNDED)
        r1, r2 = make_receipt(BASE, d), make_receipt(BASE, d)
        self.assertEqual(r1["receipt_hash"], r2["receipt_hash"])
        self.assertNotEqual(make_receipt(BASE, d, prev_hash=r1["receipt_hash"])["receipt_hash"],
                            r1["receipt_hash"])

if __name__ == "__main__":
    unittest.main()
