import os,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app import repository as repo

class DSS(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=repo.DB
        repo.DB=Path(self.tmp.name)/"test.sqlite3"
        self.client=TestClient(app)
        self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None)
        repo.DB=self.old
        self.tmp.cleanup()
    def call(self,url,data):
        r=self.client.post(url,json=data)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()
    def plan(self,objective="Solarise all government buildings in this Village Panchayat",**kw):
        return self.call("/api/plan",{"objective":objective,"budget":1000000,"location":"Rural Village Panchayat","beneficiary":"Government / Panchayat",**kw})
    def test_planning(self):
        p=self.plan()
        self.assertEqual(p["recommended"],"DEMO-01")
        self.assertEqual([x["scheme"]["id"] for x in p["comparisons"]],["DEMO-01","DEMO-02"])
        self.assertEqual(p["comparisons"][0]["max_funding"],700000)
        self.assertEqual(p["convergence"][0]["schemes"],["DEMO-01","DEMO-02"])
        self.assertEqual(len(p["pathway"]),7)
        self.assertTrue(p["survey"])
    def test_other_domains(self):
        for objective,id in [("Repair village road and improve connectivity","DEMO-05"),("Drinking water pipeline and supply","DEMO-03"),("Community waste segregation and composting","DEMO-06")]:
            self.assertIn(id,[x["scheme"]["id"] for x in self.plan(objective)["comparisons"]])
    def test_no_match(self):
        self.assertIsNone(self.plan("quantum particle accelerator")["recommended"])
    def test_ineligible(self):
        self.assertIsNone(self.plan(location="Urban municipality")["recommended"])
    def test_ineligible_plan_has_no_funding_claim(self):
        result=self.plan(location="Urban municipality")
        self.assertTrue(result["comparisons"])
        self.assertTrue(all(row["max_funding"] is None and row["balance"] is None
                            for row in result["comparisons"]))

    def test_missing_location_suppresses_funding(self):
        result=self.plan(location="")
        self.assertIsNone(result["recommended"])
        self.assertTrue(all(row["max_funding"] is None for row in result["comparisons"]))

    def test_selected_work_must_be_in_components(self):
        from copy import deepcopy
        from unittest.mock import patch
        from app import engine
        scheme=deepcopy(repo.list_schemes()[0])
        scheme["work_types"]=["Primary work", "Other permitted work"]
        with patch.object(repo,"write_audit"):
            result=engine.evaluate(scheme,{"work":"Primary work",
                "proposed_components":["Other permitted work"]},{},"Test officer")
        self.assertEqual(next(row["status"] for row in result["checks"]
                              if row["rule_id"]=="consistent_work"),"fail")

    def test_baseline(self):
        p=self.plan(baseline={"Building inventory":"8 public buildings"})
        self.assertTrue(next(q for q in p["survey"] if q["question"]=="Building inventory")["complete"])
    def check(self,answers=None,evidence=None,version=1):
        return self.call("/api/check",{"scheme_id":"DEMO-01","version":version,"answers":answers or {},"evidence":evidence or {}})
    def complete_answers(self):
        return {"work":"Rooftop solar installation","location":"Rural Village Panchayat","beneficiary":"Government / Panchayat","components":[],"proposed_components":["Rooftop solar installation"],"requested_funding":700000,"eligible_cost":1000000,"other_contribution":300000,"technical_approval":True,"document_1":True,"document_2":True,"document_3":True}
    def test_no_answers(self):
        a=self.check()
        self.assertEqual(a["status"],"incomplete")
        self.assertGreater(a["counts"]["pending"],0)
    def test_violation(self):
        answers=self.complete_answers()
        answers.update(requested_funding=1100000,components=["Land purchase"],location="Urban municipality")
        a=self.check(answers)
        self.assertEqual(a["status"],"non_compliant")
        failures={x["rule_id"] for x in a["checks"] if x["status"]=="fail"}
        self.assertTrue({"location","funding","components","share","balance"}.issubset(failures))
        self.assertTrue(all(x["clause"]["text"] for x in a["checks"]))
    def test_prohibited_component(self):
        a=self.check({**self.complete_answers(),"proposed_components":["Unknown unapproved work"]})
        self.assertEqual(next(x["status"] for x in a["checks"] if x["rule_id"]=="permissible"),"fail")
    def test_evidence(self):
        a=self.check(self.complete_answers())
        self.assertEqual(a["status"],"incomplete")
        ev={field:field+".pdf" for field in ["technical_approval","document_1","document_2","document_3"]}
        b=self.check(self.complete_answers(),ev)
        self.assertEqual(b["status"],"requires_review")
        self.assertEqual(b["counts"]["review"],4)
        self.assertEqual(b["counts"]["fail"],0)
    def test_guideline_version_and_audit(self):
        a=self.check()
        s=self.client.get("/api/schemes/DEMO-01").json()
        s["timeline"]="Updated sample timeline"
        v=self.call("/api/schemes",{"expected_version":1,"scheme":s})
        self.assertEqual(v["version"],2)
        self.assertEqual(self.client.get("/api/schemes/DEMO-01?version=1").json()["timeline"],"4–6 months (sample)")
        self.assertEqual(self.client.get("/api/audits/"+a["id"]).json()["scheme_version"],1)
        self.assertEqual(self.client.post("/api/schemes",json={"expected_version":1,"scheme":s}).status_code,409)
    def test_invalid_rule_ref(self):
        s=self.client.get("/api/schemes/DEMO-01").json()
        s["rules"][0]["clause"]="nonexistent"
        self.assertEqual(self.client.post("/api/schemes",json={"expected_version":1,"scheme":s}).status_code,422)
if __name__=="__main__":unittest.main()
