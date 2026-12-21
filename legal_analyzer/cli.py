"""Command-line interface: `python -m legal_analyzer analyze contract.pdf`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .extract import ExtractionError
from .pipeline import analyze_bytes
from .report import to_markdown, to_text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="legal-analyzer", description="Summarise a legal document and flag risky clauses."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="Analyse a PDF, DOCX or TXT file")
    analyze.add_argument("path", type=Path, help="Path to the document")
    analyze.add_argument("-f", "--format", choices=["text", "json", "md"], default="text")
    analyze.add_argument("-o", "--output", type=Path, help="Write the report to a file instead of stdout")
    analyze.add_argument("--llm", action="store_true", help="Add an LLM executive summary (needs ENABLE_LLM=1 and ANTHROPIC_API_KEY)")
    analyze.add_argument(
        "--fail-above",
        type=int,
        metavar="SCORE",
        help="Exit with status 3 if the risk score is above SCORE (handy in CI / review gates)",
    )

    serve = sub.add_parser("serve", help="Start the web app and API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    return parser


def _cmd_analyze(args: argparse.Namespace) -> int:
    try:
        data = args.path.read_bytes()
    except OSError as exc:
        print(f"error: cannot read {args.path}: {exc.strerror}", file=sys.stderr)
        return 2
    try:
        result = analyze_bytes(data, args.path.name, use_llm=args.llm)
    except ExtractionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        rendered = json.dumps(result.to_dict(), indent=2, ensure_ascii=False)
    elif args.format == "md":
        rendered = to_markdown(result)
    else:
        rendered = to_text(result)

    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
        print(f"Report written to {args.output}")
    else:
        print(rendered)

    if args.fail_above is not None and result.risk_score > args.fail_above:
        return 3
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("legal_analyzer.api:app", host=args.host, port=args.port)
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return _cmd_analyze(args) if args.command == "analyze" else _cmd_serve(args)


if __name__ == "__main__":
    raise SystemExit(main())
