from contextlib import asynccontextmanager
from typing import Any, Literal
from pathlib import Path
import re, math
from datetime import date
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from . import documents
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from . import repository as repo, engine, sync
import asyncio, os, logging

async def auto_refresh():
    while True:
        try:
            result=await asyncio.to_thread(sync.refresh)
            if result["errors"]:
                logging.warning("Scheme refresh: %s",result["errors"])
        except Exception:
            logging.exception("Scheme refresh failed")
        await asyncio.sleep(86400)

def automatic():
    return os.getenv("DSS_AUTO_SYNC","1" if repo.DB==repo.ROOT/"data/dss.sqlite3" else "0")=="1"

def catalogue():
    if automatic() or sync.last() or sync.records():
        return sync.active()
    return [s for s in repo.list_schemes() if s["source_type"]=="demo"]


class PlanInput(BaseModel):
    objective:str=Field(min_length=2,max_length=2000,pattern=r".*\w.*")
    budget:float|None=Field(default=None,ge=1,le=1e12,allow_inf_nan=False)
    location:str=""
    beneficiary:str=""
    baseline:dict[str,str]=Field(default_factory=dict)
class CheckInput(BaseModel):
    scheme_id:str
    version:int=Field(ge=1)
    answers:dict[str,Any]
    evidence:dict[str,str]=Field(default_factory=dict)
    officer:str=Field(default="Demo officer",max_length=120)

class Clause(BaseModel):
    id:str
    text:str=Field(min_length=1)
    page:int|None=Field(default=None,ge=1,le=220)
    url:str=""
class Rule(BaseModel):
    id:str
    label:str
    field:str
    operator:Literal["in","none_of","eq","lte","lt","gt","gte","nonnegative","positive"]
    value:Any
    clause:str
    category:str
    kind:Literal["select","multi","boolean","number","text"]
    evidence:str|None=None
    planning:bool=False
    whole:bool=False
    manual:bool=False
    @model_validator(mode="after")
    def valid(self):
        if self.operator in ("in","none_of") and (not isinstance(self.value,list) or not all(isinstance(x,str) for x in self.value)):raise ValueError("List rule requires string options")
        if self.operator in ("lte","lt","gt","gte","nonnegative","positive") and (isinstance(self.value,bool) or not isinstance(self.value,(float,int)) or not math.isfinite(self.value)):raise ValueError("Numeric limit required")
        expected={"in":"select","none_of":"multi"}
        if self.operator in expected and self.kind!=expected[self.operator]:
            raise ValueError("Rule input kind does not match its operator")
        if self.operator in ("lte","lt","gt","gte","positive","nonnegative") and self.kind!="number":
            raise ValueError("Numeric rules require a numeric input")
        if self.operator=="in" and not self.value:raise ValueError("Select options cannot be empty")
        return self
class Step(BaseModel):
    stage:str
    action:str
    document:str
    format:str
    authority:str
    clause:str
class Scheme(BaseModel):
    id:str=Field(pattern=r"^[A-Za-z0-9_-]{1,60}$")
    name:str
    government_level:str
    agency:str
    summary:str
    tags:list[str]
    work_types:list[str]=Field(min_length=1)
    prohibited:list[str]
    beneficiaries:list[str]=Field(min_length=1)
    locations:list[str]=Field(min_length=1)
    ceiling:int|None=Field(default=None,ge=0)
    share_percent:int|None=Field(default=None,ge=0,le=100)
    funding_pattern:str=""
    references:dict[str,str]=Field(default_factory=dict)
    work_clauses:dict[str,str]=Field(default_factory=dict)
    work_aliases:dict[str,list[str]]=Field(default_factory=dict)
    unit_assistance:int|None=Field(default=None,ge=0)
    timeline:str
    convergence:list[str]
    documents:list[str]
    survey:list[str]
    portal:str
    guideline_title:str
    source_url:str=""
    source_type:Literal["demo","official","unverified"]
    effective_date:date
    clauses:list[Clause]=Field(min_length=1)
    rules:list[Rule]=Field(min_length=1)
    pathway:list[Step]
    @model_validator(mode="after")
    def validate_record(self):
        ids={c.id for c in self.clauses}
        if len(ids)!=len(self.clauses):raise ValueError("Duplicate clause IDs")
        if any(x.clause not in ids for x in [*self.rules,*self.pathway]):raise ValueError("All rule and pathway clauses must exist")
        if self.source_type!="official" and not {"3.1","4.2","6.1","7.1"}.issubset(ids):raise ValueError("Map clauses 3.1, 4.2, 6.1, 7.1 in the canonical schema")
        if len({r.id for r in self.rules})!=len(self.rules):raise ValueError("Duplicate rule IDs")
        if any(ref not in ids for ref in self.work_clauses.values()):raise ValueError("Unknown work provision")
        if any(work not in self.work_types for work in self.work_aliases):raise ValueError("Unknown work alias")
        if len({r.field for r in self.rules})!=len(self.rules):raise ValueError("Duplicate rule fields")
        required={"work","location","beneficiary","components","requested_funding","eligible_cost","other_contribution","technical_approval"}
        if self.source_type=="official":
            required={"work","location","beneficiary","components","eligible_cost","requested_funding"}
            if not {"work","survey","finance"}<=self.references.keys() or any(v not in ids for v in self.references.values()):
                raise ValueError("Map work, survey and finance references to real source provisions")
            if any(c.page is None for c in self.clauses):raise ValueError("Reviewed provisions require PDF page numbers")
        elif self.ceiling is None or self.share_percent is None:
            raise ValueError("Demo records require funding limits")
        if not required.issubset({r.field for r in self.rules}):raise ValueError("Missing core checklist fields")
        by_field={r.field:r for r in self.rules}
        for field,options in (("work",self.work_types),("location",self.locations),("beneficiary",self.beneficiaries)):
            if by_field[field].operator!="in" or by_field[field].value!=options:
                raise ValueError("Checklist options must match scheme "+field+" scope")
        if by_field["components"].operator!="none_of" or by_field["components"].value!=self.prohibited:
            raise ValueError("Checklist exclusions must match the prohibited list")
        if [x.stage for x in self.pathway]!=["Concept","Survey","DPR","Approvals","Application","Funding","Implementation"]:raise ValueError("Required seven-stage pathway must be in order")
        if self.source_type=="official" and not self.source_url.startswith("https://"):raise ValueError("Official source requires a HTTPS reference; submitter must verify authenticity")
        return self
class UpdateInput(BaseModel):
    expected_version:int=Field(ge=0)
    scheme:Scheme

@asynccontextmanager
async def lifespan(app):
    repo.initialize()
    sync.init()
    app.state.refresh_tasks=set()
    task=asyncio.create_task(auto_refresh()) if automatic() else None
    try:
        yield
    finally:
        await asyncio.gather(*app.state.refresh_tasks,return_exceptions=True)
        if task:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

app=FastAPI(title="GovScheme DSS",version="0.1.0",lifespan=lifespan)
static=Path(__file__).with_name("static")
app.mount("/static",StaticFiles(directory=static),name="static")

@app.get("/",include_in_schema=False)
def home():return FileResponse(static/"index.html")
@app.get("/api/health")
def health():return {"status":"ok","schemes":len(catalogue())}
@app.get("/api/schemes")
def schemes():return catalogue()

@app.get("/api/sources")
def sources():
    return dict(automatic=automatic(),running=sync.REFRESH_LOCK.locked(),archive_batch_per_index=4,last=sync.last(),items=[{k:v for k,v in engine.classify(r).items() if k not in ("scheme","search_text")} for r in sync.records()])

@app.get("/api/documents/{digest}/pages")
def document_pages(digest:str,q:str=""):
    pages=documents.review(digest,q)
    if pages is None:raise HTTPException(404,"Document unavailable")
    return pages

@app.get("/api/documents/{digest}/pdf")
def document_pdf(digest:str):
    with repo.conn() as db:
        row=db.execute("SELECT pdf FROM documents WHERE sha256=?",(digest,)).fetchone()
    if not row:raise HTTPException(404,"Document unavailable")
    return Response(row[0],media_type="application/pdf",headers={"X-Content-Type-Options":"nosniff","Content-Disposition":"attachment; filename=guideline.pdf"})

@app.get("/api/sources/{key}/history")
def source_history(key:str):
    return sync.records(key)
@app.get("/api/schemes/{id}")
def scheme(id:str,version:int|None=None):
    if id in sync.MAPPED or sync.records(id):
        for r in sync.records(id):
            if version is None or r["version"]==version:
                if r.get("scheme"):
                    return dict(r["scheme"],version=r["version"],updated_at=r["updated_at"],expires=r["expires"],sha256=r["sha256"])
                break
        raise HTTPException(404,"No mapped revision")
    s=repo.get(id,version)
    if not s:raise HTTPException(404,"Scheme not found")
    return s
@app.get("/api/schemes/{id}/history")
def history(id:str):
    if id in sync.MAPPED or sync.records(id):
        return [dict(r["scheme"],version=r["version"],updated_at=r["updated_at"],sha256=r["sha256"]) for r in sync.records(id) if r.get("scheme")]
    return repo.history(id)
@app.post("/api/schemes")
def update(body:UpdateInput):
    if body.scheme.source_type=="official" or body.scheme.id in sync.MAPPED or sync.records(body.scheme.id):
        raise HTTPException(422,"Official records are managed by the source collector")
    try:return repo.save(body.scheme.model_dump(mode="json"),body.expected_version)
    except ValueError as e:raise HTTPException(409,str(e))
@app.post("/api/plan")
def planning(body:PlanInput):
    plan=engine.plan(body.objective,body.budget,body.location,body.beneficiary,body.baseline,catalogue())
    return engine.discover(plan,sync.records())
@app.post("/api/check")
def check(body:CheckInput):
    if body.scheme_id in sync.MAPPED or sync.records(body.scheme_id):
        s=next((r for r in sync.active() if r["id"]==body.scheme_id and r["version"]==body.version),None)
        if not s:raise HTTPException(409,"Expired, superseded or unreviewed guideline. Refresh the repository.")
    else:
        if automatic() or sync.last() or sync.records():raise HTTPException(409,"Only current mapped official schemes can be checked")
        s=repo.get(body.scheme_id,body.version)
        current=repo.get(body.scheme_id)
        if s and (s["source_type"]!="demo" or current["version"]!=body.version):
            raise HTTPException(409,"Only the current reviewed revision can be checked")
    if not s:raise HTTPException(404,"Scheme revision not found")
    try:
        return engine.evaluate(s,body.answers,body.evidence,body.officer)
    except ValueError as exc:
        raise HTTPException(409,str(exc))
@app.get("/api/audits")
def audits():return repo.list_audits()
@app.get("/api/audits/{id}")
def audit(id:str):
    result=repo.read_audit(id)
    if not result:raise HTTPException(404,"Audit not found")
    return result

class ReviewInput(BaseModel):
    expected_version:int=Field(ge=1)
    sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    officer:str=Field(min_length=2,max_length=120)
    notes:str=Field(min_length=10,max_length=4000)
    starts:date
    expires:date
    period_reference:str=Field(min_length=5,max_length=1000)
    scheme:Scheme

@app.post("/api/sources/{key}/review")
def review_source(key:str,body:ReviewInput):
    return sync.review_mapping(key,body)

@app.post("/api/sources/refresh",status_code=202)
async def request_refresh():
    if sync.REFRESH_LOCK.locked():
        return {"status":"running"}
    task=asyncio.create_task(asyncio.to_thread(sync.refresh))
    app.state.refresh_tasks.add(task)
    task.add_done_callback(app.state.refresh_tasks.discard)
    return {"status":"started"}
