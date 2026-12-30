import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from app import documents, namakku as nnt, repository as repo, sync
from app.main import app


class StateRoutes(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(repo, "DB", Path(folder)/"test.sqlite"))
        self.enterContext(patch.object(sync, "today", return_value="2026-12-30"))
        self.client = self.enterContext(TestClient(app))
        sync.save_batch(sync.state_routes(nnt.SHA256))

    def plan(self, key=nnt.PUBLIC, **overrides):
        answers = dict(work="Cement concrete road", public_use="true",
                       habitation=nnt.STANDARD, donor_allowed="true")
        if key == nnt.PARTNER:
            answers = dict(work="Community hall or public square", public_use="true",
                           assigned="true", delivery="Entrusted to DRDA", maintenance="3 years",
                           partner_funds="1000000")
        answers.update(overrides)
        body = dict(objective="road" if key==nnt.PUBLIC else "community hall",
                    budget=1000000, location=nnt.LOCATIONS[0], beneficiary=nnt.OWNERS[0],
                    baseline={f"{key}.{k}":v for k,v in answers.items()})
        return self.client.post("/api/plan",json=body).json()

    def check(self, key, answers):
        result = self.client.post("/api/check",json=dict(scheme_id=key,version=1,answers=answers))
        self.assertEqual(result.status_code,200,result.text)
        return {c["rule_id"]:c for c in result.json()["checks"]}

    def test_minimum_and_pathway(self):
        for habitation, public in [(nnt.STANDARD,333334),(nnt.SPECIAL,200000)]:
            plan=self.plan(habitation=habitation)
            hit=plan["comparisons"][0]
            self.assertEqual(hit["minimum_public_contribution"],public)
            self.assertEqual(hit["max_funding"],1000000-public)
            self.assertEqual(hit["balance"],public)
            self.assertEqual(plan["recommended"],nnt.PUBLIC)
            self.assertEqual(len(plan["pathway"]),7)
            self.assertTrue(all(step["reference"]["page"] for step in plan["pathway"]))
            self.assertEqual(plan["convergence"][0]["clauses"][0]["id"],"F.6.i")

    def test_unconfirmed_or_disallowed(self):
        for field in [dict(donor_allowed="false"),dict(public_use="false"),
                      dict(habitation=""),dict(work="Private driveway")]:
            self.assertIsNone(self.plan(**field)["comparisons"][0]["max_funding"])

    def test_financial_and_evidence_checks(self):
        answers=self.plan()["comparisons"][0]["prefill"]
        answers.update(public_contribution=333333,requested_funding=666668,
                       proposed_components=[answers["work"]],components=["Recurring expenditure"],application=True)
        rows=self.check(nnt.PUBLIC,answers)
        for rule in ["minimum","grant","components"]:
            self.assertEqual(rows[rule]["status"],"fail")
        self.assertEqual(rows["application"]["status"],"pending")
        self.assertEqual(rows["work"]["clause"]["id"],"F.3.iv")
        self.assertEqual(rows["work"]["clause"]["page"],7)
        answers.update(public_contribution=333334,requested_funding=666666,components=[])
        self.assertEqual(self.check(nnt.PUBLIC,answers)["minimum"]["status"],"pass")

    def test_partner_route(self):
        hit=next(h for h in self.plan(nnt.PARTNER)["comparisons"] if h["scheme"]["id"]==nnt.PARTNER)
        self.assertEqual(hit["max_funding"],0)
        self.assertEqual(hit["balance"],0)
        answers=dict(hit["prefill"],partner_funds=999999,maintenance="4 years",agreement=False,requested_funding=1)
        rows=self.check(nnt.PARTNER,answers)
        for rule in ["capital","maintenance","agreement","requested_funding"]:
            self.assertEqual(rows[rule]["status"],"fail")

    def test_changed_scan_suspends_both_routes_and_preserves_audit(self):
        self.check(nnt.PUBLIC,{})
        self.assertEqual(sync.save_batch(sync.state_routes(nnt.SHA256)),0)
        self.assertEqual(sync.save_batch(sync.state_routes("changed")),2)
        self.assertFalse(sync.active())
        for key in nnt.MODES:
            self.assertEqual(self.client.post("/api/check",json=dict(scheme_id=key,version=1,answers={})).status_code,409)
        self.assertEqual(repo.list_audits()[0]["sha256"],nnt.SHA256)

    def test_fiscal_end(self):
        with patch.object(sync,"today",return_value="2031-04-01"):
            self.assertFalse(sync.active())
        record=sync.details({},b'<span class="normal_content_black">implemented in a phased manner over five years, from 2021-22 to 2025-26.</span>')
        self.assertEqual(sync.state(record),"expired")

    def test_archive_and_page_search(self):
        buf=BytesIO()
        writer=PdfWriter()
        writer.add_blank_page(72,72)
        writer.write(buf)
        with patch.object(documents,"scan",return_value={"1":"Financial contribution and eligibility"}) as scan:
            meta=documents.archive(buf.getvalue())
            self.assertEqual(documents.archive(buf.getvalue()),meta)
            scan.assert_called_once()
        url="/api/documents/"+meta["sha256"]
        pages=self.client.get(url+"/pages?q=contribution").json()
        self.assertEqual(pages[0]["number"],1)
        self.assertEqual(pages[0]["method"],"ocr")
        self.assertIn("Funding",pages[0]["topics"])
        self.assertEqual(self.client.get(url+"/pages?q=railway").json(),[])
        self.assertEqual(self.client.get(url+"/pdf").content,buf.getvalue())
        self.assertEqual(self.client.get("/api/documents/unknown/pages").status_code,404)

