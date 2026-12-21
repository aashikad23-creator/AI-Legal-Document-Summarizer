"""FastAPI app: JSON API plus the single-page web UI.

Documents are processed in memory and never written to disk or logged.
"""
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import __version__
from .extract import SUPPORTED_EXTENSIONS, ExtractionError
from .pipeline import analyze_bytes, analyze_text
from .report import to_markdown
from .risk_rules import MISSING_CHECKS, RULES

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_TEXT_CHARS = 500_000

_PACKAGE_DIR = Path(__file__).resolve().parent
_INDEX_HTML = _PACKAGE_DIR / "static" / "index.html"
_SAMPLE_FILE = _PACKAGE_DIR.parent / "samples" / "sample_contract.txt"

app = FastAPI(
    title="AI Legal Document Summariser & Risk Analyzer",
    version=__version__,
    description="Upload a contract and get a summary, key facts and a clause-by-clause risk assessment.",
)


class TextIn(BaseModel):
    text: str = Field(min_length=20, max_length=MAX_TEXT_CHARS)
    filename: str = Field(default="pasted-text.txt", max_length=200)


def _safe_name(name: str) -> str:
    return Path(name or "document").name[:200] or "document"


def _render(result, output_format: str):
    if output_format == "md":
        return PlainTextResponse(to_markdown(result), media_type="text/markdown; charset=utf-8")
    return result.to_dict()


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(_INDEX_HTML, media_type="text/html")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/rules")
def list_rules():
    """The full rule catalogue, so the analysis is transparent and auditable."""
    return {
        "rules": [
            {"id": r.id, "title": r.title, "category": r.category, "severity": r.severity, "why": r.explanation}
            for r in RULES
        ],
        "missing_protection_checks": [
            {"id": c.id, "title": c.title, "severity": c.severity, "why": c.explanation} for c in MISSING_CHECKS
        ],
    }


@app.get("/api/sample", response_class=PlainTextResponse)
def sample_contract():
    if not _SAMPLE_FILE.is_file():
        raise HTTPException(status_code=404, detail="Sample contract not found.")
    return _SAMPLE_FILE.read_text(encoding="utf-8")


@app.post("/api/analyze")
async def analyze_upload(
    file: UploadFile = File(...),
    output_format: str = Query("json", alias="format", pattern="^(json|md)$"),
):
    name = _safe_name(file.filename)
    extension = Path(name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise HTTPException(status_code=415, detail=f"Unsupported file type '{extension or 'unknown'}'. Use one of: {allowed}.")

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"File is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")

    try:
        result = await run_in_threadpool(analyze_bytes, data, name)
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _render(result, output_format)


@app.post("/api/analyze/text")
async def analyze_pasted_text(
    body: TextIn,
    output_format: str = Query("json", alias="format", pattern="^(json|md)$"),
):
    try:
        result = await run_in_threadpool(analyze_text, body.text, _safe_name(body.filename))
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _render(result, output_format)
