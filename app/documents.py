"""Content-addressed copies of public guidelines and page-level review text."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from . import repository as repo


def init():
    with repo.conn() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS documents(
          sha256 TEXT PRIMARY KEY, pdf BLOB NOT NULL, pages TEXT NOT NULL, created TEXT NOT NULL)""")


def scan(data, numbers):
    if not numbers or sys.platform != "darwin" or not shutil.which("swift"):
        return {}
    try:
        result = subprocess.run(
            ["swift", str(Path(__file__).with_name("scan.swift")), *map(str, numbers)],
            input=data, capture_output=True, timeout=180, check=True)
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}


def extract(data, preferred=(), ocr_limit=30):
    reader = PdfReader(BytesIO(data))
    if not 1 <= len(reader.pages) <= 220 or reader.is_encrypted:
        raise ValueError("Unsupported order length or protection")
    pages = []
    for number, page in enumerate(reader.pages, 1):
        try:
            text = " ".join((page.extract_text() or "").split())
        except (PdfReadError, UnicodeError, ValueError, KeyError, IndexError):
            # A malformed appendix font must not discard all other pages.
            text = ""
        pages.append(dict(number=number, text=text[:30000], method="text" if text else "unreadable"))
    missing = list(dict.fromkeys([n for n in preferred if 1<=n<=len(pages)] + [p["number"] for p in pages if len(p["text"]) < 40]))[:ocr_limit]
    recognized = scan(data, missing)
    for p in pages:
        value = recognized.get(str(p["number"]), "").strip()
        if len(value) > len(p["text"]):
            p.update(text=value[:30000], method="ocr")
    return pages


def archive(data, preferred=(), ocr_limit=30):
    if not data.startswith(b"%PDF-"):
        raise ValueError("Expected government PDF")
    digest = hashlib.sha256(data).hexdigest()
    with repo.conn() as db:
        found = db.execute("SELECT pages FROM documents WHERE sha256=?", (digest,)).fetchone()
    if found:
        pages = json.loads(found[0])
    else:
        pages = extract(data, preferred, ocr_limit)
        with repo.conn() as db:
            db.execute("INSERT OR IGNORE INTO documents VALUES(?,?,?,?)",
                       (digest, data, json.dumps(pages, ensure_ascii=False), repo.now()))
    return dict(sha256=digest, page_count=len(pages),
                ocr_pages=sum(p["method"]=="ocr" for p in pages),
                unreadable_pages=sum(p["method"]=="unreadable" for p in pages))


TOPICS = {
    "Eligibility": r"\b(eligible|eligibility|beneficiaries|rural areas|applicant)\b",
    "Funding": r"\b(contribution|expenditure|grant|funding|instalment|ceiling)\b|[%₹]",
    "Exclusions": r"\b(prohibited|negative list|shall not|not permitted)\b",
    "Approvals": r"\b(sanction|approval|permission|certificate|agreement)\b",
    "Convergence": r"\b(converg\w+|dovetail\w+)\b",
}


def review(digest, query=""):
    with repo.conn() as db:
        row = db.execute("SELECT pages FROM documents WHERE sha256=?", (digest,)).fetchone()
    if not row:
        return None
    words = query.strip().casefold()
    results = []
    for page in json.loads(row[0]):
        text = page["text"]
        if words and words not in text.casefold():
            continue
        topics = [name for name, pattern in TOPICS.items() if re.search(pattern, text, re.I)]
        results.append(dict(**page, topics=topics))
    return results
