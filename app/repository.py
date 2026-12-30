import json, sqlite3, os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DB=Path(os.environ.get("DSS_DB",ROOT/"data"/"dss.sqlite3"))
def now(): return datetime.now(timezone.utc).isoformat()
@contextmanager
def conn():
    DB.parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(DB)
    con.row_factory=sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    except:
        con.rollback()
        raise
    finally: con.close()

def initialize():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS schemes(id TEXT,version INTEGER,record TEXT NOT NULL,created TEXT NOT NULL,PRIMARY KEY(id,version));
        CREATE TABLE IF NOT EXISTS audits(id TEXT PRIMARY KEY,scheme_id TEXT,version INTEGER,record TEXT NOT NULL,created TEXT NOT NULL,FOREIGN KEY(scheme_id,version) REFERENCES schemes(id,version));
        """)
        if not c.execute("SELECT 1 FROM schemes LIMIT 1").fetchone():
            for s in json.loads((ROOT/"data/demo_schemes.json").read_text()):
                c.execute("INSERT INTO schemes VALUES(?,1,?,?)",(s["id"],json.dumps(s,ensure_ascii=False),now()))

def decode(row):
    if not row:return None
    return {**json.loads(row["record"]),"version":row["version"],"updated_at":row["created"]}
def list_schemes():
    with conn() as c:
        return [decode(r) for r in c.execute("SELECT s.* FROM schemes s JOIN (SELECT id,MAX(version) version FROM schemes GROUP BY id) v ON s.id=v.id AND s.version=v.version ORDER BY s.id")]
def get(id,version=None):
    with conn() as c:
        q="SELECT * FROM schemes WHERE id=?"
        return decode(c.execute(q+(" AND version=?" if version is not None else " ORDER BY version DESC LIMIT 1"),(id,version) if version is not None else (id,)).fetchone())
def history(id):
    with conn() as c:return [decode(r) for r in c.execute("SELECT * FROM schemes WHERE id=? ORDER BY version DESC",(id,))]
def save(s,expected_version):
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        v=c.execute("SELECT COALESCE(MAX(version),0) FROM schemes WHERE id=?",(s["id"],)).fetchone()[0]
        if v!=expected_version: raise ValueError(f"Version conflict: current version is {v}. Reload the scheme and retry.")
        c.execute("INSERT INTO schemes VALUES(?,?,?,?)",(s["id"],v+1,json.dumps(s,ensure_ascii=False),now()))
    return get(s["id"],v+1)
def write_audit(record):
    with conn() as c:
        c.execute("BEGIN IMMEDIATE")
        if record.get("source_type")=="official":
            from .sync import state
            row=c.execute("SELECT version,record FROM sources WHERE id=? ORDER BY version DESC LIMIT 1",(record["scheme_id"],)).fetchone()
            if not row or row["version"]!=record["scheme_version"] or state(json.loads(row["record"]))!="active":
                raise ValueError("Guideline changed during validation. Reload before checking.")
        c.execute("INSERT INTO audits VALUES(?,?,?,?,?)",(record["id"],record["scheme_id"],record["scheme_version"],json.dumps(record,ensure_ascii=False),record["created_at"]))
def list_audits():
    with conn() as c:return [json.loads(r["record"]) for r in c.execute("SELECT * FROM audits ORDER BY created DESC")]
def read_audit(id):
    with conn() as c:
        r=c.execute("SELECT record FROM audits WHERE id=?",(id,)).fetchone()
        return json.loads(r["record"]) if r else None
