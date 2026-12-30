"""Regression scenarios from the KKH-26 requirements review. No live network."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app import guidelines, namakku, repository, sync
from app.main import app


class PlannerScenarios(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(repository, "DB", Path(folder) / "planner.sqlite"))
        self.enterContext(patch.object(sync, "today", return_value="2026-12-30"))
        self.enterContext(patch.dict("os.environ", DSS_AUTO_SYNC="0"))
        self.client = self.enterContext(TestClient(app))
        sync.save_batch(sync.state_routes(namakku.SHA256))
        pages = MagicMock()
        pages.__getitem__.return_value.__contains__.return_value = True
        for key, (title, url, digest) in sync.PDFS.items():
            record = dict(id=key, name="PM Surya Ghar · "+title, url=url, sha256=digest, level="Union")
            sync.save(dict(record, scheme=guidelines.build(record, pages), expires="2027-03-31"))
        for code, title in [(14, "Jal Jeevan Mission"), (11, "Pradhan Mantri Awaas Yojana - Gramin"),
                            (196, "Swachh Bharat Mission - Grameen")]:
            sync.save(dict(id=f"TNRD-Central-{code}", name=title, level="Central",
                           url=sync.BASE, summary=title,search_text="TWAD water supply" if code==14 else title))
        sync.save(dict(id="GO-176",name="G.O. 176",url=sync.LATEST,level="Tamil Nadu order",
                       summary="Release under the Capital Grant Fund"))

    def plan(self, objective, **params):
        body = dict(objective=objective, location="Rural Village Panchayat",
                    beneficiary="Government / Panchayat", budget=1000000)
        response = self.client.post("/api/plan", json={**body, **params})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def assert_unselected(self, result):
        self.assertIsNone(result["recommended"])
        for field in ("pathway", "convergence"):
            self.assertEqual(result[field], [])

    def test_pond_is_a_review_lead_only(self):
        plan = self.plan("restore a village pond")
        self.assert_unselected(plan)
        self.assertFalse(plan["comparisons"])
        self.assertFalse(plan["questions"])
        self.assertEqual(plan["leads"][0]["url"], namakku.URL+"#page=13")
        self.assertIn("G.2.v", plan["leads"][0]["summary"])
        sync.save_batch(sync.state_routes("replacement"))
        self.assertFalse(self.plan("restore a village pond")["leads"])

    def test_generic_text_does_not_imply_funded_work(self):
        for objective in ["Repair government buildings", "Clean village streets",
                          "Village Panchayat", "Repair a rooftop", "Restore a village lake"]:
            with self.subTest(objective=objective):
                self.assertFalse(self.plan(objective)["comparisons"])

    def test_water_mission_is_not_a_housing_project(self):
        result = self.plan("Jal Jeevan Mission")
        self.assertEqual([r["id"] for r in result["leads"]], ["TNRD-Central-14"])
        self.assertFalse(result["review_pairs"])
        for objective in ["Waste segregation", "school toilets", "public toilet",
                          "Swachh Bharat Mission", "drinking water supply"]:
            with self.subTest(objective=objective):
                self.assertFalse(self.plan(objective)["review_pairs"])

    def test_housing_convergence_requires_current_sources(self):
        for objective in ["Rural housing and toilets", "PMAY-G", "Household toilet"]:
            self.assertEqual(len(self.plan(objective)["review_pairs"]), 1)
        self.assertFalse(self.plan("Rural housing and toilets",location="Urban municipality")["review_pairs"])
        sync.save(dict(id="TNRD-Central-196",name="SBM-G",level="Central",summary="expired",expires="2026-01-01"))
        self.assertFalse(self.plan("Rural housing and toilets")["review_pairs"])

    def test_incomplete_candidates_retain_questions_only(self):
        for objective, expected in [
            ("Solarise all government buildings in my Village Panchayat", {"MNRE-GOV", "MNRE-MSV"}),
            ("Build a community hall", set(namakku.MODES)),
            ("Build a cement concrete road", {namakku.PUBLIC}),
            ("Install solar streetlights", {"MNRE-MSV",namakku.PARTNER}),
        ]:
            with self.subTest(objective=objective):
                result = self.plan(objective)
                self.assertEqual({h["scheme"]["id"] for h in result["comparisons"]}, expected)
                self.assertTrue(result["questions"])
                self.assertTrue(all(h["max_funding"] is None for h in result["comparisons"]))
                self.assert_unselected(result)

    def test_unrelated_work_cannot_unlock_a_grant(self):
        fields = {"work":"Anganwadi construction", "habitation":namakku.STANDARD,
                  "public_use":"true", "donor_allowed":"true"}
        baseline={namakku.PUBLIC+"."+k:v for k,v in fields.items()}
        self.assert_unselected(self.plan("Build a road",baseline=baseline))
        baseline[namakku.PUBLIC+".work"]="Cement concrete road"
        result=self.plan("Build a road",baseline=baseline)
        self.assertEqual(result["recommended"], namakku.PUBLIC)
        self.assertEqual(len(result["pathway"]),7)

    def test_only_ready_routes_drive_strategy(self):
        objective="Solarise all government buildings"
        gov=self.plan(objective,baseline={"MNRE-GOV.ownership":"true"})
        self.assertEqual(gov["recommended"],"MNRE-GOV")
        self.assertFalse(gov["convergence"])
        fields=dict(revenue="true",ownership="true",population="5001",selected="true",allocated="9700000")
        village=self.plan(objective,baseline={"MNRE-MSV."+k:v for k,v in fields.items()})
        self.assertEqual(village["recommended"],"MNRE-MSV")
        self.assertEqual(village["convergence"][0]["clauses"][0]["id"],"6.6")
        self.assertEqual(len(village["pathway"]),7)

    def test_category_lookup_does_not_approve_work(self):
        for query in ["Agency", "State", "Union", "Mission", "Board", "Special fund"]:
            with self.subTest(query=query):
                plan=self.plan(query)
                self.assert_unselected(plan)
                self.assertTrue(plan["leads"])
                self.assertFalse(plan["review_pairs"])
                self.assertTrue(all(query in r["categories"] for r in plan["leads"]))

    def test_mission_short_title_and_nonhousing_toilets(self):
        result=self.plan("Swachh Bharat Mission")
        self.assertIn("TNRD-Central-196",[r["id"] for r in result["leads"]])
        for objective in ["School toilets","Waste collection from 200 houses","Urban housing and toilets"]:
            self.assertFalse(self.plan(objective)["review_pairs"])

    def test_partner_needs_cost_to_confirm_coverage(self):
        fields=dict(assigned="true", public_use="true", delivery="Entrusted to DRDA",
                    maintenance="3 years", partner_funds="200000", work="Community hall or public square")
        result=self.plan("Community hall", budget=None, baseline={namakku.PARTNER+"."+k:v for k,v in fields.items()})
        self.assert_unselected(result)
