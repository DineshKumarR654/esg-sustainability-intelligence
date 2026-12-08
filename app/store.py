from __future__ import annotations
import json, os, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = os.getenv("DATABASE_PATH", "data/esg.db")

def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, filename TEXT, mime_type TEXT, uploaded_at TEXT, text TEXT);
        CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, document_id TEXT, metric TEXT, value REAL, unit TEXT, year TEXT, excerpt TEXT, source TEXT, confidence REAL, reference TEXT);
        CREATE TABLE IF NOT EXISTS questions(id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, created_at TEXT, status TEXT, result TEXT);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, agent TEXT, status TEXT, detail TEXT, created_at TEXT);
        """)

def now(): return datetime.now(timezone.utc).isoformat()
def add_document(filename, mime_type, text, evidence):
    doc_id = str(uuid.uuid4())
    with connect() as db:
        db.execute("INSERT INTO documents VALUES(?,?,?,?,?)", (doc_id, filename, mime_type, now(), text))
        for e in evidence:
            db.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?,?)", (str(uuid.uuid4()), doc_id, e.metric, e.value, e.unit, e.year, e.excerpt, filename, e.confidence, e.reference))
    return doc_id

def list_documents():
    with connect() as db: return [dict(r) for r in db.execute("SELECT id,filename,mime_type,uploaded_at FROM documents ORDER BY uploaded_at DESC")]
def list_evidence():
    with connect() as db: return [dict(r) for r in db.execute("SELECT id,metric,value,unit,year,excerpt,source,confidence,reference FROM evidence ORDER BY rowid DESC")]
def set_questions(questions):
    with connect() as db:
        db.execute("DELETE FROM questions")
        db.executemany("INSERT INTO questions(question) VALUES(?)", [(q.strip(),) for q in questions if q.strip()])
def list_questions():
    with connect() as db: return [r[0] for r in db.execute("SELECT question FROM questions ORDER BY id")]
def save_run(result):
    run_id = str(uuid.uuid4())
    with connect() as db:
        db.execute("INSERT INTO runs VALUES(?,?,?,?)", (run_id, now(), "completed", json.dumps(result)))
        for e in result["trace"]:
            db.execute("INSERT INTO events(run_id,agent,status,detail,created_at) VALUES(?,?,?,?,?)", (run_id,e["agent"],e["status"],e["detail"],now()))
    return run_id
def list_runs():
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT id,created_at,status,result FROM runs ORDER BY created_at DESC LIMIT 50")]
def get_events(run_id):
    with connect() as db: return [dict(r) for r in db.execute("SELECT agent,status,detail,created_at FROM events WHERE run_id=? ORDER BY id", (run_id,))]
