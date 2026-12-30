"""Offline acceptance checks for source-backed planning and compliance."""
import hashlib
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from app import documents, engine, repository as repo, rural, sync
from app.main import app

class Completion(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(repo,"DB",Path(folder)/"dss.sqlite"))
        self.enterContext(patch.dict("os.environ",DSS_AUTO_SYNC="0"))
        self.enterContext(patch.object(sync,"today",return_value="2026-12-30"))
        self.client=self.enterContext(TestClient(app))
        for key,src in rural.SOURCES.items():
            sync.save(rural.record(key,src["sha256"]))

    def plan(self,key,objective,**overrides):
        fields={
            rural.HOUSING:dict(work=rural.build(key)["work_types"][0],listed="true",single_household="true",
                exclusions_clear="true",kcc="49999",monthly_income="15000",irrigated_acres="2.49",unirrigated_acres="4.99"),
            rural.ROAD:dict(work=rural.build(key)["work_types"][0],plains="true",population="500",
                distance="500",never_connected="true",no_duplicate="true"),
            rural.WATER:dict(work=rural.build(key)["work_types"][0],approved_2024="true",not_retrofit="true",cirp="true"),
        }[key]
        fields.update(overrides)
        result=self.client.post("/api/plan",json=dict(objective=objective,budget=200000,
            location="Rural Village Panchayat",beneficiary="Private individual" if key==rural.HOUSING else "Government / Panchayat",
            baseline={key+"."+k:v for k,v in fields.items()}))
        self.assertEqual(result.status_code,200,result.text)
        return result.json()

    def check(self,key,answers,version=1):
        return self.client.post("/api/check",json=dict(scheme_id=key,version=version,answers=answers,
            evidence={},officer="Acceptance test"))

    def test_housing_exact_exclusion_boundaries(self):
        result=self.plan(rural.HOUSING,"new rural house")
        self.assertEqual(result["recommended"],rural.HOUSING)
        self.assertEqual(result["comparisons"][0]["max_funding"],120000)
        self.assertEqual(len(result["pathways"][rural.HOUSING]),7)
        for change in [dict(kcc="50000"),dict(monthly_income="15001"),
                       dict(irrigated_acres="2.5"),dict(unirrigated_acres="5"),
                       dict(listed="false"),dict(single_household="false")]:
            with self.subTest(change=change):
                plan=self.plan(rural.HOUSING,"new rural house",**change)
                self.assertIsNone(plan["recommended"])
                self.assertIsNone(plan["comparisons"][0]["max_funding"])

    def test_roads_need_new_connectivity_and_certified_population(self):
        result=self.plan(rural.ROAD,"all-weather connectivity to an unconnected habitation")
        self.assertEqual(result["recommended"],rural.ROAD)
        self.assertIsNone(result["comparisons"][0]["max_funding"])
        for fields in [dict(population="499"),dict(population="500.5"),dict(distance="499"),dict(never_connected="false")]:
            self.assertIsNone(self.plan(rural.ROAD,"unconnected habitation",**fields)["recommended"])
        for objective in ["Repair an existing road","renew road surface","road maintenance"]:
            plan=self.client.post("/api/plan",json={"objective":objective}).json()
            self.assertFalse(any(r["scheme"]["id"]==rural.ROAD for r in plan["comparisons"]))

    def test_water_requires_original_sanction_and_current_plan(self):
        self.assertEqual(self.plan(rural.WATER,"drinking water supply")["recommended"],rural.WATER)
        for fields in [dict(approved_2024="false"),dict(not_retrofit="false"),dict(cirp="")]:
            self.assertIsNone(self.plan(rural.WATER,"drinking water supply",**fields)["recommended"])

    def test_housing_assistance_and_cost_overclaims(self):
        result=self.check(rural.HOUSING,dict(requested_funding=120001,eligible_cost=120000)).json()
        rows={r["rule_id"]:r for r in result["checks"]}
        self.assertEqual(rows["unit_limit"]["status"],"fail")
        self.assertEqual(rows["request_cost"]["status"],"fail")
        for rule in rows.values():
            self.assertNotEqual(rule["clause"]["text"],"Reference unavailable")

    def test_water_allocation_needs_evidence_and_financial_consistency(self):
        response=self.check(rural.WATER,dict(eligible_cost=100,requested_funding=101,allocation_verified=True))
        rows={r["rule_id"]:r for r in response.json()["checks"]}
        self.assertEqual(rows["allocation_verified"]["status"],"pending")
        self.assertEqual(rows["request_cost"]["status"],"fail")

    def test_changed_document_and_expiry_preserve_audit(self):
        audit=self.check(rural.HOUSING,{}).json()
        self.assertIn("rule_snapshot",audit)
        sync.save(rural.record(rural.HOUSING,"replacement"))
        self.assertEqual(self.check(rural.HOUSING,{}).status_code,409)
        saved=self.client.get("/api/audits/"+audit["id"]).json()
        self.assertEqual(saved["sha256"],rural.SOURCES[rural.HOUSING]["sha256"])
        self.assertEqual(self.client.get("/api/schemes/"+rural.HOUSING+"?version=1").status_code,200)
        with patch.object(sync,"today",return_value="2029-04-01"):
            self.assertEqual(self.check(rural.ROAD,{}).status_code,409)

    def test_atomic_audit_rejects_source_changed_during_validation(self):
        write=repo.write_audit
        def concurrent(record):
            sync.save(rural.record(rural.WATER,"changed-after-reading"))
            return write(record)
        with patch.object(repo,"write_audit",side_effect=concurrent):
            self.assertEqual(self.check(rural.WATER,{}).status_code,409)
        self.assertEqual(repo.list_audits(),[])

    def test_source_review_and_later_refresh(self):
        writer=PdfWriter()
        writer.add_blank_page(100,100)
        data=BytesIO();writer.write(data)
        with patch.object(documents,"scan",return_value={"1":"Verified source for review"}):
            meta=documents.archive(data.getvalue())
        key="TEST-REVIEW"
        url="https://tnrd.tn.gov.in/project/go_files/test.pdf"
        source=dict(id=key,name="Review fixture",url=url,level="State",summary="Awaiting review",**meta)
        sync.save(source)
        scheme=rural.build(rural.HOUSING)
        scheme.update(id=key,source_url=url)
        body=dict(expected_version=1,sha256=meta["sha256"],officer="Test officer",
            notes="Verified every provision against the archived fixture for this acceptance test.",
            starts="2024-08-14",expires="2029-03-31",period_reference="Test programme period",scheme=scheme)
        result=self.client.post("/api/sources/"+key+"/review",json=body)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["version"],2)
        self.assertEqual(result.json()["status"],"active")
        self.assertEqual(self.check(key,{},version=2).status_code,200)
        sync.save(source)
        self.assertEqual(sync.records(key)[0]["version"],2)
        self.assertEqual(sync.records(key)[0]["review"]["officer"],"Test officer")
        self.assertEqual(self.client.post("/api/sources/"+key+"/review",json=body).status_code,409)
        sync.save(dict(source,sha256="a"*64))
        self.assertEqual(self.check(key,{},version=2).status_code,409)
        self.assertEqual(sync.records(key)[0]["status"],"needs_review")

    def test_review_rejects_nonexistent_source_pages(self):
        key=rural.HOUSING
        scheme=rural.build(key)
        body=dict(expected_version=1,sha256=rural.SOURCES[key]["sha256"],officer="Test officer",
            notes="Review attempt without an archived document",starts="2024-08-14",expires="2029-03-31",
            period_reference="Revision I",scheme=scheme)
        self.assertEqual(self.client.post("/api/sources/"+key+"/review",json=body).status_code,422)

    def test_official_index_identity_and_untrusted_links(self):
        url=sync.INDEXES["JJM"][0]
        html=b'<table><tr><td>Amended guideline</td><td><a href="/new.pdf">Download 20 MB</a></td></tr></table>'
        a=sync.index_documents(html,url,"DDWS","JJM")
        b=sync.index_documents(html.replace(b"20 MB",b"21 MB"),url,"DDWS","JJM")
        self.assertEqual(a,b)
        self.assertEqual(len(a),1)
        self.assertEqual(sync.index_documents(b'<a href="https://evil.example/a.pdf">Scheme</a>',url,"DDWS","JJM"),[])

    def test_transient_fetch_retry(self):
        attempts=[]
        def handler(request):
            attempts.append(1)
            return httpx.Response(503 if len(attempts)==1 else 200,content=b"official",request=request)
        with httpx.Client(transport=httpx.MockTransport(handler)) as client,patch.object(sync.time,"sleep"):
            self.assertEqual(sync.fetch(client,"https://tnrd.tn.gov.in/a.pdf"),b"official")
        self.assertEqual(len(attempts),2)

    def test_missing_cost_and_empty_objective(self):
        self.assertEqual(self.client.post("/api/plan",json={"objective":"  "}).status_code,422)
        plan=self.client.post("/api/plan",json={"objective":"new rural house"}).json()
        self.assertIsNone(plan["recommended"])
        self.assertFalse(plan["pathway"])

    def test_unverified_import_cannot_be_used_for_checks(self):
        scheme=repo.get("DEMO-01")
        scheme["id"]="UNREVIEWED"
        scheme["source_type"]="unverified"
        response=self.client.post("/api/schemes",json=dict(expected_version=0,scheme=scheme))
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.check("UNREVIEWED",{}).status_code,409)

    def test_housing_water_convergence_requires_both_current_sources(self):
        plan=self.plan(rural.HOUSING,"new rural house")
        self.assertTrue(any(r["schemes"]==[rural.HOUSING,rural.WATER] for r in plan["review_pairs"]))
        sync.save(rural.record(rural.WATER,"changed"))
        self.assertFalse(self.plan(rural.HOUSING,"new rural house")["review_pairs"])


    def test_new_url_revision_suspends_the_old_mapping(self):
        sync.save(dict(id="JJM-NEW",name="Revised Jal Jeevan Mission 2.0 guidelines",
            url="https://jaljeevanmission.gov.in/revised.pdf",level="Union",summary="Revised guidelines",
            sha256="f"*64))
        self.assertEqual(sync.flag_related_notices(),1)
        current=sync.records(rural.WATER)[0]
        self.assertEqual(current["status"],"needs_review")
        self.assertEqual(self.check(rural.WATER,{}).status_code,409)
        self.assertEqual(sync.flag_related_notices(),0)
        sync.save(rural.record(rural.WATER,rural.SOURCES[rural.WATER]["sha256"]))
        self.assertEqual(sync.records(rural.WATER)[0]["status"],"needs_review")

    def test_changed_demo_version_cannot_be_rechecked(self):
        scheme=repo.get("DEMO-01")
        repo.save(dict(scheme,timeline="Revised fixture"),1)
        # Test the same restriction in explicit demo mode.
        with repo.conn() as db:db.execute("DELETE FROM sources")
        response=self.check("DEMO-01",{},version=1)
        self.assertEqual(response.status_code,409)

    def test_numerical_rule_types_are_not_coerced(self):
        for answer in [True,"500",float("inf"),[],{}]:
            self.assertEqual(engine.check(dict(operator="gte",value=500),answer)[0],"pending")
        self.assertEqual(engine.check(dict(operator="lt",value=2.5),2.49)[0],"pass")
        self.assertEqual(engine.check(dict(operator="lt",value=2.5),2.5)[0],"fail")

    def test_partner_funding_is_compared_using_remaining_balance(self):
        from app import namakku
        public=namakku.build(namakku.PUBLIC)
        partner=namakku.build(namakku.PARTNER)
        baseline={namakku.PUBLIC+"."+k:v for k,v in dict(work="Community hall with kitchen and dining hall",
            public_use="true",habitation=namakku.STANDARD,donor_allowed="true").items()}
        baseline.update({namakku.PARTNER+"."+k:v for k,v in dict(work="Community hall or public square",
            public_use="true",assigned="true",delivery="Entrusted to DRDA",maintenance="3 years",
            partner_funds="1000000").items()})
        result=engine.plan("community hall",1000000,"Rural Village Panchayat","Government / Panchayat",
                          baseline,[public,partner])
        self.assertEqual(result["recommended"],namakku.PARTNER)
        self.assertEqual(len(result["pathways"]),2)

    def test_huge_numeric_answers_remain_pending(self):
        self.assertIsNone(engine.as_number(10**1000))
        result=engine.check(dict(operator="lte",value=100),10**1000)
        self.assertEqual(result[0],"pending")

    @unittest.skipIf(__import__("os").name=="nt","POSIX advisory-lock scenario")
    def test_another_collector_process_lock_is_respected(self):
        import fcntl
        handle=self.enterContext(repo.DB.with_suffix(".sync.lock").open("a+b"))
        fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        with patch.object(sync,"_refresh") as run:
            self.assertIn("skipped",sync.refresh())
            run.assert_not_called()

    def test_complete_housing_walkthrough_preserves_original_audit(self):
        plan=self.plan(rural.HOUSING,"new rural house")
        candidate=next(x for x in plan["comparisons"] if x["scheme"]["id"]==rural.HOUSING)
        scheme=self.client.get("/api/schemes/"+rural.HOUSING).json()
        answers=dict(candidate["prefill"],components=[],proposed_components=[candidate["prefill"]["work"]],
                     requested_funding=120000,selection=True,first_time=True)
        evidence={r["field"]:"TEST-ONLY/"+r["field"] for r in scheme["rules"] if r.get("evidence")}
        response=self.client.post("/api/check",json=dict(scheme_id=scheme["id"],version=scheme["version"],
            answers=answers,evidence=evidence,officer="Synthetic offline walkthrough"))
        self.assertEqual(response.status_code,200,response.text)
        audit=response.json()
        self.assertEqual(audit["status"],"requires_review")
        self.assertEqual(audit["counts"]["pending"],0)
        self.assertEqual(audit["counts"]["fail"],0)
        sync.save(rural.record(rural.HOUSING,"new-guideline"))
        self.assertEqual(self.client.get("/api/audits/"+audit["id"]).json(),audit)
        self.assertEqual(self.check(rural.HOUSING,answers,version=scheme["version"]).status_code,409)

    def test_index_archives_rotate_without_hiding_discovered_documents(self):
        root="https://jaljeevanmission.gov.in/guidelines"
        html=("<table>"+"".join(f'<tr><td>Document {i}</td><td><a href="/fixture-{i}.pdf">Download</a></td></tr>' for i in range(6))+"</table>").encode()
        tried=[]
        def fetch(client,url):
            if url==root:return html
            if "/fixture-" in url:
                tried.append(url)
                return b"%PDF-fixture"
            raise TimeoutError("Offline fixture")
        with patch.dict(sync.INDEXES,{"FIX":(root,"DDWS")},clear=True),patch.object(sync,"fetch",side_effect=fetch),patch.object(documents,"archive",return_value={"sha256":"a"*64,"page_count":1,"ocr_pages":0,"unreadable_pages":0}):
            sync.refresh()
            rows=[r for r in sync.records() if r["id"].startswith("FIX-DOC-")]
            self.assertEqual(len(rows),6)
            self.assertEqual(sum(r["archive_status"]=="stored" for r in rows),4)
            sync.refresh()
        self.assertEqual(len(set(tried)),6)
