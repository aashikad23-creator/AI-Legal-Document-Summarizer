# AI Legal Document Summariser & Risk Analyzer

Upload a contract (PDF, DOCX or TXT) and get back a plain-English summary, the key facts (parties, dates, amounts, notice periods, governing law) and a clause-by-clause risk assessment, with a suggested negotiation point for every flagged clause.

It ships as a **web app**, a **REST API** and a **CLI**, all backed by the same analysis engine.

> **Not legal advice.** This is an automated, rule-based screening tool. It can miss issues and flag harmless text. Have a qualified lawyer review anything that matters.

## Why it's built this way

Legal review is a setting where "the model said so" is not good enough. The core engine is deliberately **explainable and deterministic** rather than a black box:

- Every finding points to the exact clause and sentence, names the rule that fired, explains why it matters, and suggests what to ask for instead.
- The full rule catalogue is public (`GET /api/rules`, and the table below), so you can audit exactly what is and isn't checked.
- Same input, same output. No model to download, no GPU, no network calls, and the document never leaves your machine.
- An **optional** LLM step can add a short plain-English overview on top (off by default, see [Optional LLM overview](#optional-llm-overview)).

## Features

- **Text extraction** from PDF (pypdf), DOCX (python-docx, tables kept in reading order) and plain text, with clear errors for scanned, encrypted or corrupt files.
- **Clause segmentation** for numbered (`1.`, `1.1`), `Section N` / `Article N` and ALL-CAPS headings, with fallbacks to paragraphs and sentence groups for unstructured text.
- **Extractive summary**: a pure-Python TextRank (TF-IDF cosine similarity + PageRank), boosted for obligation and risk vocabulary and numbers, and spread across clauses so one topic doesn't dominate.
- **Risk engine**: 21 clause-level rules plus 6 missing-protection checks, each with a severity, explanation and recommendation.
- **Mitigation-aware**: balancing language in the same clause ("either party", a written-notice period, a liability cap) lowers a finding by one severity level instead of ignoring it.
- **0-100 risk score** with diminishing returns, so a single bad clause doesn't max it out.
- **Key facts**: parties and roles, effective date, term, governing law, monetary amounts, notice periods (digits or words: "thirty (30) days").
- **Outputs**: interactive web UI (filterable findings), JSON, Markdown report, terminal report.
- **CI-friendly CLI**: `--fail-above 60` exits non-zero when a document is riskier than your threshold.

## Quick start

```bash
git clone <your-repo-url> && cd legal-doc-analyzer
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m legal_analyzer serve                          # web app at http://127.0.0.1:8000
```

Open the page and click **Try the sample contract**, or drop in your own file.

### CLI

```bash
python -m legal_analyzer analyze samples/sample_contract.txt                 # terminal report
python -m legal_analyzer analyze contract.pdf -f md -o report.md             # Markdown report
python -m legal_analyzer analyze contract.docx -f json                       # JSON
python -m legal_analyzer analyze contract.pdf --fail-above 60 || echo "too risky"   # exit code 3
```

Exit codes: `0` ok, `1` unreadable document, `2` file not found, `3` score above `--fail-above`.

### REST API

Interactive docs are at `/docs` when the server is running.

```bash
curl -F "file=@contract.pdf" http://127.0.0.1:8000/api/analyze
curl -F "file=@contract.pdf" "http://127.0.0.1:8000/api/analyze?format=md"
curl -X POST http://127.0.0.1:8000/api/analyze/text \
     -H "Content-Type: application/json" \
     -d '{"text": "The Provider may terminate this agreement at any time for any reason. ..."}'
```

| Endpoint | Purpose |
|---|---|
| `POST /api/analyze` | Multipart upload (`file`). Max 10 MB; `.pdf .docx .txt .md`. |
| `POST /api/analyze/text` | JSON body `{text, filename?}`; up to 500,000 characters. |
| `GET /api/rules` | The full rule catalogue. |
| `GET /api/sample` | The bundled sample contract. |
| `GET /api/health` | Liveness check. |

Both analyse endpoints accept `?format=json` (default) or `?format=md`.

### Docker

```bash
docker build -t legal-analyzer . && docker run -p 8000:8000 legal-analyzer
```

## How it works

```mermaid
flowchart LR
    A[PDF / DOCX / TXT] --> B[extract.py<br/>text extraction]
    B --> C[segment.py<br/>clause splitting]
    C --> D[risk.py + risk_rules.py<br/>rules, mitigators, scoring]
    C --> E[summarize.py<br/>TextRank summary, topics, key facts]
    D --> F[pipeline.py<br/>AnalysisResult]
    E --> F
    F --> G[Web UI]
    F --> H[REST API]
    F --> I[CLI / Markdown]
    F -. optional .-> J[llm.py<br/>executive overview]
```

**Scoring.** Each finding has a weight (low 1, medium 3, high 6, critical 10). The score is `100 × (1 − e^(−total / 40))`: it rises quickly at first and flattens out, so a long contract with many small issues and a short one with one catastrophic clause are both ranked sensibly. Levels: Low < 20 ≤ Moderate < 45 ≤ High < 70 ≤ Critical.

**Mitigators.** "The Provider may terminate at any time" is high risk. "Either party may terminate at any time on 30 days' written notice" matches the same pattern but is dropped to medium and marked *partly mitigated*, because the clause is balanced.

**Missing protections.** For documents of 150+ words the engine also checks for what is *absent*: no limitation of liability, governing law, termination, dispute resolution, force majeure or confidentiality clause.

## Rule catalogue

| Rule | Category | Severity | What it catches |
|---|---|---|---|
| Unlimited liability | Liability | critical | One party is exposed to losses with no ceiling, which can far exceed the value of the contract. |
| Personal guarantee / joint and several liability | Liability | high | Individuals, not just the company, can be pursued for the obligations in this agreement. |
| Broad one-sided indemnity | Liability | high | You may have to cover the other side's losses and legal costs, even for things you did not cause. |
| One-sided termination right | Termination | high | One party can end the agreement whenever it likes while the other may be locked in. |
| Terms or prices can be changed unilaterally | Amendments | high | The other party can rewrite the deal after you have signed, including prices and obligations. |
| Non-compete / restrictive covenant | Restrictions | high | Limits who you can work with or which markets you can serve, sometimes long after the contract ends. |
| Non-solicitation of staff or customers | Restrictions | medium | Restricts hiring or approaching the other party's employees or customers. |
| Exclusivity obligation | Restrictions | medium | You may be unable to use alternative suppliers or customers, reducing your leverage. |
| Automatic renewal | Term | medium | The contract rolls over on its own and you may miss a narrow cancellation window. |
| Broad intellectual-property assignment | Intellectual property | medium | Ownership of what you create (or already own) may transfer to the other party. |
| Perpetual / irrevocable licence | Intellectual property | medium | Rights you grant cannot be taken back and may be used for purposes you did not expect. |
| Mandatory binding arbitration | Disputes | medium | Disputes go to a private arbitrator instead of court, with limited appeal rights and sometimes high fees. |
| Waiver of legal rights (class action / jury trial) | Disputes | medium | You give up rights you would normally have if something goes wrong. |
| Confidentiality with no end date | Confidentiality | medium | Secrecy duties that never expire are hard to manage and can become a compliance burden. |
| Penalties / early-termination fees | Payment | medium | Pre-set charges may be out of proportion to any real loss. |
| Harsh payment terms | Payment | medium | Non-refundable fees or steep late-payment interest (a monthly rate compounds to a high annual rate). |
| Warranties disclaimed ("as is") | Warranties | medium | You get no promise that the product or service works or is fit for your purpose. |
| Assignment without consent | Assignment | medium | Your counterparty could pass the contract to a company you did not choose. |
| Personal data shared with third parties | Data & privacy | medium | Customer or personal data may be passed on, which can create privacy-law exposure for you. |
| Exclusive court jurisdiction | Disputes | low | You may have to litigate in a distant or inconvenient court. |
| Wide discretion language | Vagueness | low | Decisions are left entirely to one party with no objective standard. |

Adding a rule is one entry in `legal_analyzer/risk_rules.py`: a few regexes, a severity, an explanation and a recommendation. A test checks that every rule has a trigger test.

## Optional LLM overview

Off by default. To add a 3-4 sentence plain-English overview on top of the offline analysis:

```bash
pip install anthropic
export ENABLE_LLM=1
export ANTHROPIC_API_KEY=...
python -m legal_analyzer analyze contract.pdf --llm
```

Only the extracted key sentences and the titles/excerpts of flagged clauses are sent, never the whole document. If the call fails for any reason, the tool silently falls back to the offline result. The model can be changed with `LEGAL_ANALYZER_LLM_MODEL`.

## Project structure

```
legal_analyzer/
  extract.py      PDF / DOCX / TXT -> normalised text
  segment.py      text -> clauses
  risk_rules.py   the rule catalogue (patterns, severities, advice, mitigators)
  risk.py         applies rules, builds excerpts, scores
  summarize.py    TextRank summary, clause topics, document type, key facts
  pipeline.py     orchestrates everything into an AnalysisResult
  report.py       Markdown / terminal rendering
  api.py          FastAPI app
  cli.py          command-line interface
  llm.py          optional LLM overview
  static/         single-page web UI (no build step, no dependencies)
samples/          fictional sample contract
tests/            108 tests
```

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

The suite covers segmentation edge cases, every rule (including mitigators and false-positive guards), scoring, key-fact extraction, PDF/DOCX/TXT extraction, the API (uploads, size and type limits, filename sanitisation), the CLI exit codes, and the optional LLM step using a fake client (no network or key needed).

## Limitations

- **Rule-based, English only.** It finds patterns, not meaning. Unusual phrasing can slip past, and a clause can match a pattern while being fine in context.
- **No OCR.** Scanned PDFs need to be run through OCR first.
- **Not jurisdiction-aware.** Whether a non-compete or a late-fee rate is enforceable depends on where you are. The tool flags it; it doesn't judge it.
- **Document type is a heuristic.** The "missing protection" checks apply the same list to every contract type.

## Ideas for next steps

- Per-document-type rule sets (NDA, employment, lease, SaaS).
- A labelled evaluation set to measure precision/recall per rule.
- Clause-level comparison against a company's standard template.
- OCR for scanned documents.

## License

MIT, see [LICENSE](LICENSE).
