import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import repository as repo, sync
from app.main import app
from app.guidelines import build

class Collection(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(repo,"DB",Path(tmp.name)/"test.sqlite"))
        self.enterContext(patch.object(sync,"today",return_value="2026-12-30"))
        self.client=self.enterContext(TestClient(app))

    def test_discovery_and_versions(self):
        html=b'<table><tbody><tr><td><a href="./public_page_table_content_details_view.php?tabular_content_id=NA==&page_id=Ng==">New scheme</a></td></tr></tbody></table>'
        item=sync.directory(html,"State")[0]
        sync.details(item,b'<span class="normal_content_black">implementation from 01.04.2025 to 31.03.2026</span>')
        self.assertEqual(sync.save(item),1)
        self.assertEqual(sync.save(item),0)
        self.assertEqual(sync.records()[0]["status"],"expired")
        sync.details(dict(item),b'<span class="normal_content_black">new</span>')
        sync.save(dict(item,expires="2027-03-31"))
        self.assertEqual([r["status"] for r in sync.records(item["id"])],["needs_review","expired"])

    def test_untrusted(self):
        with self.assertRaises(ValueError):
            sync.fetch(None,"https://tnrd.tn.gov.in.example.org/x")
        with self.assertRaises(ValueError):
            sync.directory(b"unavailable","State")
        with self.assertRaises(ValueError):
            sync.guideline("MNRE-MSV",b"not pdf")
        self.assertNotIn("scheme",sync.guideline("MNRE-MSV",b"%PDF-changed"))

    def test_outage_preserves_data(self):
        sync.save(dict(id="sample",name="old"))
        with patch.object(sync,"fetch",side_effect=TimeoutError()):
            self.assertTrue(sync.refresh()["errors"])
        self.assertEqual(sync.records()[0]["name"],"old")

    def test_mapped_rules_and_expiry(self):
        from unittest.mock import MagicMock
        pages=MagicMock()
        pages.__getitem__.return_value.__contains__.return_value=True
        item=dict(id="MNRE-MSV",name="Model Solar Village",url=sync.PDFS["MNRE-MSV"][1],sha256="test")
        item.update(scheme=build(item,pages),expires="2026-12-30")
        sync.save(item)
        def plan(**values):
            response=self.client.post("/api/plan",json=dict(objective="solar",budget=1000000,
                location="Rural Village Panchayat",beneficiary="Government / Panchayat",
                baseline={"MNRE-MSV."+key:str(value) for key,value in values.items()}))
            return response.json()
        self.assertIsNone(plan()["comparisons"][0]["max_funding"])
        fields=dict(ownership="true",revenue="true",population=5001,selected="true",allocated=9700000)
        result=plan(**fields)["comparisons"][0]
        self.assertEqual(result["max_funding"],300000)
        self.assertEqual(result["balance"],700000)
        self.assertTrue(result["prefill"]["selected"])
        self.assertEqual(result["prefill"]["allocated"],9700000)
        for change in [dict(population=5000),dict(selected="false"),dict(allocated=10000001)]:
            rejected=plan(**{**fields,**change})
            self.assertIsNone(rejected["recommended"])
            self.assertIsNone(rejected["comparisons"][0]["max_funding"])
            self.assertEqual(len(rejected["questions"]),5)
        body=dict(scheme_id=item["id"],version=1,answers=dict(population=5000,requested_funding=500000,allocated=9900000,eligible_cost=400000))
        audit=self.client.post("/api/check",json=body).json()
        failures={c["rule_id"] for c in audit["checks"] if c["status"]=="fail"}
        self.assertTrue({"population","total","share"}<=failures)
        with patch.object(sync,"today",return_value="2026-12-31"):
            self.assertEqual(sync.active(),[])
            self.assertEqual(self.client.post("/api/check",json=body).status_code,409)
        sync.save(sync.guideline(item["id"],b"%PDF-changed"))
        self.assertEqual(self.client.post("/api/check",json=body).status_code,409)
        self.assertEqual(repo.read_audit(audit["id"])["scheme_version"],1)


    def test_discovery_categories_and_convergence(self):
        from app.engine import discover
        def row(key,name,level="Central",text=""):
            return dict(id=key,name=name,level=level,summary=text,search_text=text,status="needs_review")
        pool=[row("TNRD-Central-14","Jal Jeevan Mission",text="TWAD implements water supply"),
              row("TNRD-Central-11","PMAY-G"),row("TNRD-Central-196","Swachh Bharat Mission"),
              row("GO-123","Order","Tamil Nadu order","Capital Grant Fund")]
        def search(q):
            return discover(dict(objective=q),pool)
        self.assertEqual(search("TWAD")["leads"][0]["categories"],["Union","Mission","Board"])
        self.assertIn("Special fund",search("capital grant fund")["leads"][0]["categories"])
        self.assertEqual(len(search("housing")["review_pairs"]),1)
        pool[2]["status"]="expired"
        self.assertFalse(search("housing")["review_pairs"])
