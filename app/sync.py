"""Daily official source collection. Run once with python -m app.sync."""
import re, json, logging, hashlib, base64, threading, time
from datetime import datetime
from zoneinfo import ZoneInfo
from io import BytesIO
from urllib.parse import urljoin, urlsplit, parse_qs
import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader
from . import repository as repo, documents, namakku, rural

BASE = "https://tnrd.tn.gov.in/rdweb_newsite/project/reports/Public/"
LATEST = "https://tnrd.tn.gov.in/latest_gos.php"
PDFS = {
    "MNRE-GOV": ("Government building rooftop solar", "https://mnre.gov.in/static/uploads/2025/08/750c2f168bbe12ab2bb1e4621b44c4e6.pdf", "77d8d84a28be2daa0644d16e1b9dfa8e4f2f266db48435682218fd63494b2388"),
    "MNRE-MSV": ("Model Solar Village", "https://mnre.gov.in/static/uploads/2025/08/12e605fbb4f28e392af5102662257576.pdf", "8551ad68bbd9dbea643522761d71c8727f2e13f2d8b08e7864c2e08901a59bd9")
}

MAPPED = set(PDFS) | set(namakku.MODES) | set(rural.SOURCES)
REFRESH_LOCK=threading.Lock()
INDEXES={
 "JJM":("https://jaljeevanmission.gov.in/guidelines","Department of Drinking Water and Sanitation"),
 "SBMG":("https://swachhbharatmission.ddws.gov.in/guidelines","Department of Drinking Water and Sanitation"),
}
SANITATION="https://swachhbharatmission.ddws.gov.in/sites/default/files/Guidelines/SBMG%20Phase-II%20Operational%20Guidelines.pdf"
LARGE_URLS={rural.SOURCES[rural.WATER]["url"],SANITATION}
ALLOWED_HOSTS={"tnrd.tn.gov.in","mnre.gov.in","jaljeevanmission.gov.in",
               "swachhbharatmission.ddws.gov.in","pmayg.dord.gov.in"}
EXTRA_PDFS={
 "DDWS-SBMG-PERIOD":dict(name="SBM-G Phase II · DDWS 2026 programme note",
   url="https://ejalshakti.gov.in/iwc_2026/images/Note_SBM.pdf",
   expected="93a88236accb32d38dd722641aefc513466853d02bc59fdbf0d0b7dcd8e9e1aa",
   issuer="Department of Drinking Water and Sanitation")
}
PINNED_URLS={v["url"] for v in rural.SOURCES.values()} | {v["url"] for v in EXTRA_PDFS.values()}

def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()

def init():
    repo.initialize()
    documents.init()
    with repo.conn() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS sources (
          id TEXT, version INTEGER, record TEXT, checked TEXT, created TEXT,
          PRIMARY KEY(id,version));
        CREATE TABLE IF NOT EXISTS sync_log (started TEXT PRIMARY KEY, result TEXT);
        CREATE TABLE IF NOT EXISTS document_attempts(id TEXT PRIMARY KEY, attempted TEXT, error TEXT);
        """)

def state(item):
    if item.get("withdrawn"):
        return "withdrawn"
    if item.get("superseded_by"):
        return "superseded"
    if item.get("blocked_by"):
        return "needs_review"
    if item.get("expires") and today()>item["expires"]:
        return "expired"
    if item.get("starts") and today()<item["starts"]:
        return "upcoming"
    return "active" if item.get("scheme") else "needs_review"

def records(key=None):
    with repo.conn() as db:
        rows=db.execute("SELECT * FROM sources WHERE id=? ORDER BY version DESC",(key,)) if key else db.execute(
            "SELECT * FROM sources WHERE (id,version) IN (SELECT id,max(version) FROM sources GROUP BY id) ORDER BY id")
        result=[]
        for row in rows:
            s=json.loads(row["record"])
            attempt=db.execute("SELECT attempted,error FROM document_attempts WHERE id=?",(s["id"],)).fetchone()
            result.append(dict(s,version=row["version"],checked=row["checked"],updated_at=row["created"],
                               status=state(s),last_download_attempt=attempt["attempted"] if attempt else None,
                               download_error=attempt["error"] if attempt else None))
        return result

def save(item):
    return save_batch([item])

def save_batch(items):
    with repo.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        return sum(_save(db,item) for item in items)

def _save(db,item):
    item=dict(item)
    key=item["id"]
    old=db.execute("SELECT * FROM sources WHERE id=? ORDER BY version DESC LIMIT 1",(key,)).fetchone()
    if old:
        previous=json.loads(old["record"])
        if item.get("sha256") and previous.get("sha256")==item["sha256"]:
            if previous.get("review") and not item.get("review"):
                for field in ("scheme","starts","expires","period_reference","review"):
                    if field in previous:item[field]=previous[field]
            for field in ("withdrawn","superseded_by","blocked_by"):
                if field in previous and field not in item and (not item.get("review") or item.get("review")==previous.get("review")):
                    item[field]=previous[field]
    raw=json.dumps(item,ensure_ascii=False,sort_keys=True)
    if old and old["record"]==raw:
        db.execute("UPDATE sources SET checked=? WHERE id=? AND version=?",(repo.now(),key,old["version"]))
        return 0
    version=old["version"]+1 if old else 1
    db.execute("INSERT INTO sources VALUES(?,?,?,?,?)",(key,version,raw,repo.now(),repo.now()))
    if item.get("scheme"):
        db.execute("INSERT INTO schemes VALUES(?,?,?,?)",(key,version,json.dumps(item["scheme"]),repo.now()))
    return 1


def fetch(client,url):
    u=urlsplit(url)
    if u.scheme!="https" or u.username or u.password or (u.netloc not in ALLOWED_HOSTS and url not in PINNED_URLS):
        raise ValueError("Unexpected government host")
    limit=35_000_000 if url in LARGE_URLS else 12_000_000
    deadline=time.monotonic()+120
    for attempt in range(3):
        try:
            if time.monotonic()>deadline:raise httpx.ReadTimeout("Download time budget exceeded")
            with client.stream("GET",url,follow_redirects=False) as r:
                r.raise_for_status()
                data=bytearray()
                for chunk in r.iter_bytes(65536):
                    if time.monotonic()>deadline:raise httpx.ReadTimeout("Download time budget exceeded")
                    data.extend(chunk)
                    if len(data)>limit:
                        raise ValueError("Response too large")
                return bytes(data)
        except (httpx.TransportError,httpx.HTTPStatusError) as exc:
            if isinstance(exc,httpx.HTTPStatusError) and exc.response.status_code not in (408,429,500,502,503,504):
                raise
            if attempt==2:raise
            time.sleep(0.25*(2**attempt))

def index_documents(html,index_url,issuer,prefix):
    """Discover bounded same-government-host PDF links with stable URL identities."""
    found={}
    for a in BeautifulSoup(html,"html.parser").select("table a[href]"):
        url=urljoin(index_url,a["href"]).split("#")[0]
        if not urlsplit(url).path.lower().endswith(".pdf"):continue
        if urlsplit(url).netloc!=urlsplit(index_url).netloc:continue
        row=a.find_parent("tr")
        title=clean(row or a)
        # Avoid volatile download-size counters in the title.
        title=re.sub(r"^\d+\s+","",re.sub(r"Download.*$","",title,flags=re.I).strip()) or clean(a)
        key=prefix+"-DOC-"+hashlib.sha256(url.encode()).hexdigest()[:16]
        found[url]=dict(id=key,name=title,url=url,level="Union",issuer=issuer,
                        provenance_url=index_url,summary="Official document awaiting scope, period and rule review.")
    return list(found.values())[:20]

def clean(tag):
    return " ".join(tag.get_text(" ",strip=True).split())

def directory(html,level):
    items=[]
    for a in BeautifulSoup(html,"html.parser").select('tbody a[href*="public_page_table_content_details_view.php"]'):
        url=urljoin(BASE,a["href"])
        if urlsplit(url)._replace(query="").geturl()!=BASE+"public_page_table_content_details_view.php":
            raise ValueError("Unexpected directory link")
        token=parse_qs(urlsplit(url).query)["tabular_content_id"][0]
        number=int(base64.b64decode(token,validate=True))
        row=a.find_parent("tr")
        go=row.select_one('a[href*="ListOfGO.php"]')
        items.append(dict(id=f"TNRD-{level}-{number}",name=clean(a),level=level,url=url,
                          orders=urljoin(BASE,go["href"]) if go else None))
    if not items:
        raise ValueError("Empty directory")
    return items

def details(item,html):
    body=BeautifulSoup(html,"html.parser").select_one("span.normal_content_black")
    if not body or not clean(body):
        raise ValueError("Missing scheme description")
    text=clean(body)
    item.update(search_text=text,summary=text[:450],sha256=hashlib.sha256(text.encode()).hexdigest())
    period=re.search(r"\bimplementation from (\d\d\.\d\d\.\d{4}) to (\d\d\.\d\d\.\d{4})\b",text,re.I)
    if period:
        start,end=[datetime.strptime(v,"%d.%m.%Y").date().isoformat() for v in period.groups()]
        if end<start:
            raise ValueError("Invalid implementation dates")
        item.update(starts=start,expires=end,period_reference=period.group())
    else:
        fiscal=re.search(r"implemented in a phased manner.{0,90}?from (20\d\d)-\d\d to (20\d\d)-\d\d",text,re.I)
        if fiscal:
            item.update(starts=fiscal[1]+"-04-01",expires=f"{int(fiscal[2])+1}-03-31",period_reference=fiscal.group())
    return item

def orders(html):
    rows=[]
    for row in BeautifulSoup(html,"html.parser").select(".rowGroup .row"):
        cells=row.select(".cell")
        link=row.select_one("a[href]")
        if len(cells)==5 and link:
            url=urljoin(LATEST,link["href"])
            if url.startswith("https://tnrd.tn.gov.in/project/go_files/"):
                rows.append(dict(id="GO-"+url.split("/")[-1],name="G.O. "+clean(cells[1])+" · "+clean(cells[2]),
                                 summary=clean(cells[4]),level="Tamil Nadu order",url=url))
    if not rows:
        raise ValueError("Empty order register")
    return rows

def guideline(key,data):
    from .guidelines import build
    name,url,expected=PDFS[key]
    if not data.startswith(b"%PDF-"):
        raise ValueError("Expected PDF")
    digest=hashlib.sha256(data).hexdigest()
    item=dict(id=key,name="PM Surya Ghar · "+name,url=url,level="Union",sha256=digest)
    if digest!=expected:
        return dict(item,summary="Document changed. Previous checks suspended until rules are reviewed.")
    pdf=PdfReader(BytesIO(data))
    pages={i:" ".join(pdf.pages[i-1].extract_text().split()) for i in range(2,9)}
    if "implemented till FY 2026-27" not in pages[2]:
        raise ValueError("Missing scheme period")
    scheme=build(item,pages)
    return dict(item,summary=scheme["summary"],scheme=scheme,starts=scheme["effective_date"],
                expires="2027-03-31",period_reference="§ 1.1, PDF page 2 · FY 2026–27")

def state_routes(digest):
    for key,mode in namakku.MODES.items():
        record=dict(id=key,name="Namakku Naame Thittam · "+mode,level="State",url=namakku.URL,sha256=digest)
        if digest != namakku.SHA256:
            yield dict(record, summary="Order changed. Both NNT routes suspended pending review.")
        else:
            scheme=namakku.build(key)
            yield dict(record, scheme=scheme,summary=scheme["summary"],starts=scheme["effective_date"],
                       expires="2031-03-31",period_reference="G.O. 175, annexure B.ii and C, PDF p. 4")

def _refresh():
    started=repo.now()
    report=dict(started=started,changed=0,errors=[])
    payloads={}
    def download(client,url):
        if url not in payloads:
            logging.info("Checking %s",url)
            payloads[url]=fetch(client,url)
        return payloads[url]
    def error(url,e):
        report["errors"].append(f"{url} · {e}")
    with httpx.Client(timeout=httpx.Timeout(60,connect=10),headers={"User-Agent":"Mozilla/5.0 (compatible; KKH26DSS/0.2)"}) as client:
        for key,(_,url,_) in PDFS.items():
            try:
                data=download(client,url)
                item=guideline(key,data)
                report["changed"]+=save(item)
                documents.archive(data)
            except Exception as e:
                error(url,e)
        for key,source in rural.SOURCES.items():
            try:
                data=download(client,source["url"])
                if not data.startswith(b"%PDF-"):raise ValueError("Expected government PDF")
                digest=hashlib.sha256(data).hexdigest()
                report["changed"]+=save(rural.record(key,digest))
                documents.archive(data,preferred=[c["page"] for c in rural.build(key)["clauses"]])
            except Exception as e:
                error(source["url"],e)
        for key,src in EXTRA_PDFS.items():
            try:
                data=download(client,src["url"])
                meta=documents.archive(data,ocr_limit=0)
                item=dict(id=key,name=src["name"],url=src["url"],issuer=src["issuer"],
                          level="Union",provenance_url="https://ejalshakti.gov.in/iwc_2026/",**meta)
                if meta["sha256"]==src["expected"]:
                    item.update(summary="DDWS confirms Phase II through FY 2026–27. Operational eligibility rules require separate review.",
                                starts="2020-04-01",expires="2027-03-31",
                                period_reference="2026 DDWS programme note, Background, PDF page 1")
                else:item["summary"]="Programme note changed. Recheck its scope and dates."
                report["changed"]+=save(item)
            except Exception as e:error(src["url"],e)
        # Official indexes discover amendments and new document URLs without
        # interpreting them as verified eligibility rules.
        for prefix,(url,issuer) in INDEXES.items():
            try:
                entries=index_documents(download(client,url),url,issuer,prefix)
                if not entries:raise ValueError("No guideline documents found")
                work=[]
                for entry in entries:
                    existing=records(entry["id"])
                    if not existing:
                        report["changed"]+=save(dict(entry,archive_status="queued"))
                    else:
                        previous=existing[0]
                        if previous["name"]!=entry["name"]:
                            record={k:v for k,v in previous.items() if k not in ("version","checked","updated_at","status","last_download_attempt","download_error")}
                            report["changed"]+=save(dict(record,name=entry["name"]))
                    with repo.conn() as db:
                        attempt=db.execute("SELECT attempted FROM document_attempts WHERE id=?",(entry["id"],)).fetchone()
                    work.append((attempt[0] if attempt else "",entry))
                # New and least-recently-attempted documents move through a
                # bounded archive batch. Reviewed route PDFs above always run.
                for _,entry in sorted(work,key=lambda pair:pair[0])[:4]:
                    failure=None
                    try:
                        data=download(client,entry["url"])
                        meta=documents.archive(data,ocr_limit=0)
                        report["changed"]+=save(dict(entry,**meta,archive_status="stored"))
                    except Exception as e:
                        failure=str(e)
                        error(entry["url"],e)
                    finally:
                        with repo.conn() as db:
                            db.execute("INSERT OR REPLACE INTO document_attempts VALUES(?,?,?)",
                                       (entry["id"],repo.now(),failure))
                report.setdefault("indexed_documents",0)
                report["indexed_documents"]+=len(entries)
            except Exception as e:error(url,e)
        # Check the reviewed order even after it rolls off the recent-orders feed.
        nnt_data=None
        try:
            data=download(client,namakku.URL)
            if not data.startswith(b"%PDF-"):
                raise ValueError("Expected NNT PDF")
            report["changed"]+=save_batch(state_routes(hashlib.sha256(data).hexdigest()))
            nnt_data=data
        except Exception as e:
            error(namakku.URL,e)
        for level in ("State","Central"):
            url=BASE+level+"Schemes.php"
            try:
                items=directory(download(client,url),level)
            except Exception as e:
                error(url,e)
                continue
            for item in items:
                try:
                    report["changed"]+=save(details(item,download(client,item["url"])))
                except Exception as e:
                    error(item["url"],e)
                    if not records(item["id"]):
                        report["changed"]+=save(dict(item,summary="Details unavailable. Check official listing."))
        try:
            recent=orders(download(client,LATEST))
        except Exception as e:
            error(LATEST,e)
            recent=[]
        if nnt_data and not any(r["url"]==namakku.URL for r in recent):
            try:
                documents.archive(nnt_data)
            except Exception as e:
                error(namakku.URL,e)
        for item in recent:
            try:
                data=nnt_data if item["url"]==namakku.URL and nnt_data else fetch(client,item["url"])
                item.update(documents.archive(data))
                report["changed"]+=save(item)
            except Exception as e:
                error(item["url"],e)
                if not records(item["id"]):
                    report["changed"]+=save(dict(item,document_error="PDF unavailable"))
                elif isinstance(e,httpx.HTTPStatusError) and e.response.status_code==404:
                    previous=records(item["id"])[0]
                    for k in ("sha256","page_count","ocr_pages","unreadable_pages"):
                        if k in previous:item[k]=previous[k]
                    report["changed"]+=save(dict(item,document_error="PDF missing at source (HTTP 404)"))
    report["changed"]+=flag_related_notices()
    report["finished"]=repo.now()
    with repo.conn() as db:
        db.execute("INSERT INTO sync_log VALUES(?,?)",(started,json.dumps(report)))
    return report

def refresh():
    if not REFRESH_LOCK.acquire(blocking=False):
        return dict(started=repo.now(),finished=repo.now(),changed=0,errors=[],skipped="Refresh already running")
    handle=None
    acquired=False
    try:
        repo.DB.parent.mkdir(parents=True,exist_ok=True)
        handle=repo.DB.with_suffix(".sync.lock").open("a+b")
        if handle.tell()==0:
            handle.write(b"0")
            handle.flush()
        try:
            if __import__("os").name=="nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            acquired=True
        except (BlockingIOError,OSError):
            return dict(started=repo.now(),finished=repo.now(),changed=0,errors=[],skipped="Another collector process is running")
        return _refresh()
    finally:
        if handle:
            if acquired and __import__("os").name=="nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
            handle.close()
        REFRESH_LOCK.release()

def last():
    with repo.conn() as db:
        row=db.execute("SELECT result FROM sync_log ORDER BY started DESC LIMIT 1").fetchone()
        return json.loads(row[0]) if row else None

def active():
    from .engine import classify
    return [dict(r["scheme"],categories=classify(r)["categories"],source_checked=r["checked"],version=r["version"],updated_at=r["updated_at"],expires=r.get("expires"),sha256=r["sha256"])
            for r in records() if r["status"]=="active"]



def review_mapping(key,body):
    """A local officer records a reviewed mapping against an immutable PDF."""
    from fastapi import HTTPException
    with repo.conn() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT * FROM sources WHERE id=? ORDER BY version DESC LIMIT 1",(key,)).fetchone()
        if not row:raise HTTPException(404,"Official source not found")
        item=json.loads(row["record"])
        if row["version"]!=body.expected_version or item.get("sha256")!=body.sha256:
            raise HTTPException(409,"Source changed. Reload before reviewing.")
        if body.scheme.id!=key or body.scheme.source_type!="official" or body.scheme.source_url!=item["url"]:
            raise HTTPException(422,"Mapping must identify this exact official source")
        if body.expires<body.starts or body.scheme.effective_date>body.expires:
            raise HTTPException(422,"Invalid implementation period")
        archived=db.execute("SELECT pages FROM documents WHERE sha256=?",(body.sha256,)).fetchone()
        if not archived:raise HTTPException(422,"Archive the official PDF before reviewing it")
        pages={p["number"]:p for p in json.loads(archived["pages"])}
        if any(c.page not in pages for c in body.scheme.clauses):
            raise HTTPException(422,"A cited page is outside the archived document")
        scheme=body.scheme.model_dump(mode="json")
        for clause in scheme["clauses"]:
            clause["url"]=item["url"]+"#page="+str(clause["page"])
        item.update(scheme=scheme,starts=body.starts.isoformat(),expires=body.expires.isoformat(),
            period_reference=body.period_reference,
            review=dict(officer=body.officer,notes=body.notes,sha256=body.sha256,at=repo.now(),
                        acknowledged_notices=item.get("blocked_by",[])))
        item.pop("blocked_by",None)
        _save(db,item)
    return records(key)[0]


def flag_related_notices():
    """Suspend a reviewed route when another official URL explicitly signals a
    potentially relevant revision. Ambiguous changes require review, never
    an automatic interpretation of new legal conditions."""
    routes={
        "MNRE-MSV":r"model solar village",
        "MNRE-GOV":r"government buildings?.{0,40}solar|solar.{0,40}government buildings?",
        namakku.PUBLIC:r"namakku naame|namakku name|நமக்கு நாமே",
        namakku.PARTNER:r"namakku naame|partners in development|நமக்கு நாமே",
        rural.HOUSING:r"pmay.?g|pradhan mantri awaas",
        rural.ROAD:r"pmgsy.?iv|pmgsy.?4",
        rural.WATER:r"jal jeevan mission 2|jjm 2",
    }
    items=records()
    updates=[]
    for target in items:
        pattern=routes.get(target["id"])
        if not pattern or not target.get("scheme"):continue
        acknowledged=target.get("review",{}).get("acknowledged_notices",[])
        blocking=set(target.get("blocked_by",[]))
        for notice in items:
            if notice.get("url")==target.get("url") or notice.get("scheme"):continue
            text=notice.get("name","")+" "+notice.get("summary","")
            if not re.search(pattern,text,re.I) or not re.search(r"amend|revis|supersed|withdraw|cancel|extend|extension",text,re.I):continue
            token=notice["id"]+"@"+notice.get("sha256",str(notice["version"]))
            if token not in acknowledged:blocking.add(token)
        if blocking and sorted(blocking)!=sorted(target.get("blocked_by",[])):
            item={k:v for k,v in target.items() if k not in ("version","checked","updated_at","status","last_download_attempt","download_error")}
            updates.append(dict(item,blocked_by=sorted(blocking)))
    return save_batch(updates) if updates else 0

if __name__=="__main__":
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(message)s")
    init()
    print(json.dumps(refresh(),indent=2))
