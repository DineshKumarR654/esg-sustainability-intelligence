from __future__ import annotations
import csv, io, json
from contextlib import asynccontextmanager
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app import store
from app.core import AGENTS, extract_evidence, extract_text, run_workflow

@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init_db()
    yield

app = FastAPI(title="ESG Sustainability Intelligence", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")

class QuestionRequest(BaseModel):
    questions: list[str] = Field(min_length=1, max_length=1000)

@app.get("/", include_in_schema=False)
def dashboard(): return FileResponse("static/index.html")

@app.get("/health")
def health(): return {"status":"ok", "service":"esg-sustainability-intelligence"}

@app.get("/api/agents")
def agents(): return [{"name":n,"description":d,"status":"ready"} for n,d in AGENTS]

@app.post("/api/documents")
async def upload_document(file: UploadFile = File(...)):
    name = file.filename or "upload"
    try:
        raw = await file.read()
        if len(raw) > 25 * 1024 * 1024: raise HTTPException(413, "Maximum upload size is 25 MiB.")
        text, mime = extract_text(name, raw)
        evidence = extract_evidence(text, name)
        doc_id = store.add_document(name, mime, text, evidence)
        return {"id":doc_id,"filename":name,"characters":len(text),"evidence_count":len(evidence),"evidence":[e.__dict__ for e in evidence]}
    except ValueError as exc: raise HTTPException(415, str(exc)) from exc
    except HTTPException: raise
    except Exception as exc: raise HTTPException(400, f"Could not parse document: {exc}") from exc

@app.get("/api/documents")
def documents(): return store.list_documents()
@app.get("/api/evidence")
def evidence(): return store.list_evidence()

@app.post("/api/questions")
def upload_questions(request: QuestionRequest):
    store.set_questions(request.questions)
    return {"count":len(request.questions),"questions":store.list_questions()}

@app.post("/api/questions/csv")
async def upload_question_csv(file: UploadFile = File(...)):
    text = (await file.read()).decode("utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    questions = [row[0].strip() for row in rows if row and row[0].strip()]
    if questions and questions[0].lower() in ("question", "questions"): questions = questions[1:]
    if not questions: raise HTTPException(400,"CSV must have a question in its first column.")
    store.set_questions(questions)
    return {"count":len(questions),"questions":questions}

@app.get("/api/questions")
def questions(): return store.list_questions()

@app.post("/api/workflows/run")
def run():
    qs = store.list_questions()
    if not qs: raise HTTPException(400,"Add questionnaire questions before running the workflow.")
    result = run_workflow(qs, store.list_evidence())
    run_id = store.save_run(result)
    return {"id":run_id, **result}

@app.get("/api/workflows")
def workflows():
    rows = store.list_runs()
    for row in rows: row["result"] = json.loads(row["result"])
    return rows
@app.get("/api/workflows/{run_id}/events")
def workflow_events(run_id: str): return store.get_events(run_id)

@app.get("/api/metrics")
def metrics():
    runs = store.list_runs()
    docs = store.list_documents()
    ev = store.list_evidence()
    latest = json.loads(runs[0]["result"]) if runs else None
    total = latest["summary"]["question_count"] if latest else 0
    answered = latest["summary"]["answered"] if latest else 0
    # No ground-truth labels are present, so accuracy is intentionally not fabricated.
    return {"documents":len(docs),"evidence_items":len(ev),"latest_run":latest["summary"] if latest else None,
            "evidence_coverage":round(answered/total,3) if total else None,"extraction_accuracy":None,"autofill_accuracy":None,
            "validation_pass_rate":None,"accuracy_note":"Accuracy requires a human-labelled ground-truth benchmark; coverage is not accuracy."}

@app.get("/api/report/latest")
def report():
    runs = store.list_runs()
    if not runs: raise HTTPException(404,"No workflow has been run yet.")
    return json.loads(runs[0]["result"])

@app.get("/robots.txt", include_in_schema=False)
def robots(): return PlainTextResponse("User-agent: *\nDisallow: /api/\n")
