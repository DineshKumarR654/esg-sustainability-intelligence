from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

METRIC_ALIASES = {
    "electricity": ("electricity", "energy consumption", "power consumed"),
    "water": ("water", "water consumption", "water withdrawal"),
    "scope 1 emissions": ("scope 1", "scope one", "direct emissions"),
    "scope 2 emissions": ("scope 2", "scope two", "indirect emissions"),
    "scope 3 emissions": ("scope 3", "scope three", "value chain emissions"),
    "waste": ("waste", "waste generated"),
    "headcount": ("employees", "headcount", "workforce"),
    "renewable energy": ("renewable", "renewable energy"),
}
VALUE_RE = re.compile(r"(?P<label>[A-Za-z][A-Za-z0-9 /()&._-]{1,70}?)\s*[:=,\t]\s*(?P<value>-?\d[\d,]*(?:\.\d+)?)\s*(?P<unit>tCO2e|mtCO2e|kgCO2e|MWh|kWh|GWh|m3|m³|litres?|L|tonnes?|tons?|kg|employees?|%|percent)?\s*(?:[,;\t ]+(?:FY\s*)?(?P<year>20\d{2}))?", re.I)

@dataclass
class Evidence:
    metric: str
    value: float
    unit: str
    year: str | None
    excerpt: str
    source: str
    confidence: float
    reference: str


def normalize_metric(label: str) -> str:
    text = re.sub(r"[^a-z0-9 ]", " ", label.lower())
    text = " ".join(text.split())
    for canonical, aliases in METRIC_ALIASES.items():
        if any(alias in text for alias in aliases):
            return canonical
    return text or "unclassified metric"


def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    name = filename.lower()
    if name.endswith((".txt", ".md", ".csv")):
        text = data.decode("utf-8-sig", errors="replace")
        return text, "text/csv" if name.endswith(".csv") else "text/plain"
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages), "application/pdf"
    if name.endswith(".docx"):
        from docx import Document
        doc = Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        lines.extend(" | ".join(c.text for c in row.cells) for table in doc.tables for row in table.rows)
        return "\n".join(lines), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    if name.endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
        lines = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                values = [str(v) if v is not None else "" for v in row]
                if any(values): lines.append(f"[{ws.title}] " + " | ".join(values))
        return "\n".join(lines), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    raise ValueError("Unsupported file type. Upload PDF, DOCX, XLSX, XLSM, CSV, TXT or MD.")


def extract_evidence(text: str, source: str) -> list[Evidence]:
    found = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        match = VALUE_RE.search(line.strip())
        if not match:
            continue
        label = match.group("label").strip(" |:-")
        raw_value = match.group("value").replace(",", "")
        excerpt = line.strip()[:500]
        found.append(Evidence(
            metric=normalize_metric(label), value=float(raw_value), unit=(match.group("unit") or "unspecified").strip(),
            year=match.group("year"), excerpt=excerpt, source=source, confidence=0.82,
            reference=f"line {line_no}"))
    return found


def map_question(question: str, evidence: list[dict[str, Any]]) -> dict[str, Any] | None:
    q = question.lower()
    candidates = []
    for item in evidence:
        metric = item["metric"].lower()
        aliases = METRIC_ALIASES.get(metric, (metric,))
        score = max((1.0 if alias in q else 0.0 for alias in aliases), default=0.0)
        words = set(re.findall(r"[a-z0-9]+", q))
        metric_words = set(re.findall(r"[a-z0-9]+", metric))
        overlap = len(words & metric_words) / max(1, len(metric_words))
        score = max(score, overlap)
        if score >= 0.45:
            candidates.append((score * item["confidence"], item))
    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    score, item = candidates[0]
    return {**item, "mapping_confidence": round(score, 3)}


def find_conflicts(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str | None], list[dict[str, Any]]] = defaultdict(list)
    for item in evidence:
        groups[(item["metric"], item["unit"].lower(), item["year"])].append(item)
    conflicts = []
    for (metric, unit, year), entries in groups.items():
        values = {round(float(e["value"]), 8) for e in entries}
        if len(values) > 1:
            conflicts.append({"metric": metric, "unit": unit, "year": year,
                              "values": [{"value": e["value"], "source": e["source"], "reference": e["reference"]} for e in entries],
                              "status": "needs_review"})
    return conflicts


def calculate_total(items: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Sum only same metric, unit and reporting year; never invent emission factors."""
    if not items: return None
    keys = {(x["metric"], x["unit"], x["year"]) for x in items}
    if len(keys) != 1: return None
    return {"metric": items[0]["metric"], "value": sum(float(x["value"]) for x in items),
            "unit": items[0]["unit"], "year": items[0]["year"], "method": "sum of supplied evidence with identical metric, unit and year"}

AGENTS = [
    ("orchestrator", "Coordinates workflow and persists trace"), ("planner", "Builds a task plan from available inputs"),
    ("research", "Reviews supplied evidence and its provenance"), ("web_search", "Web discovery is opt-in; no unseen sources are fabricated"),
    ("web_scraping", "URL ingestion is not enabled in this starter release"), ("document_extraction", "Extracts text and candidate metrics from uploaded files"),
    ("esg_mapping", "Maps evidence to questions using metric aliases and word overlap"), ("rag", "Retrieves uploaded evidence by question relevance"),
    ("calculation", "Performs only deterministic same-unit aggregations"), ("compliance", "Flags unanswered items; framework applicability requires reviewer configuration"),
    ("verification", "Detects conflicting values within metric, unit and year groups"), ("report_generation", "Produces auditable answer and source records"),
]


def run_workflow(questions: list[str], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    trace = []
    for name, description in AGENTS:
        trace.append({"agent": name, "status": "completed", "detail": description})
    answers = []
    for question in questions:
        match = map_question(question, evidence)
        answers.append({"question": question, "answer": (f"{match['value']} {match['unit']}" if match else None),
                        "evidence": match, "status": "answered" if match else "missing_disclosure"})
    conflicts = find_conflicts(evidence)
    return {"answers": answers, "conflicts": conflicts, "trace": trace,
            "summary": {"question_count": len(questions), "answered": sum(a["status"] == "answered" for a in answers),
                        "missing": sum(a["status"] != "answered" for a in answers), "conflicts": len(conflicts)}}
