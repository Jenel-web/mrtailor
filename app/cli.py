"""Developer command: run the pipeline on a JD text file.

    python -m app.cli run <jd.txt> [--profile PATH] [--replay | --record]

`--replay` answers every model call from tests/recorded/ (no key, no network).
`--record` calls Gemini and saves each reply there. Prints the PDF path and every warning.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.config import load_config
from app.llm import LLMClient, LLMError, RecordedLLM, RecordingLLM
from app.pipeline.orchestrator import PipelineCancelled, StageError, run_pipeline
from app.profile import ProfileError, load_profile

__all__ = ["main"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="tailor a resume to a job description file")
    run.add_argument("jd", type=Path, help="text file with the pasted job description")
    run.add_argument("--profile", type=Path, help="profile JSON (default: paths.profile)")
    mode = run.add_mutually_exclusive_group()
    mode.add_argument("--replay", action="store_true", help="use recorded replies only")
    mode.add_argument("--record", action="store_true", help="call Gemini and record replies")
    args = parser.parse_args(argv)

    cfg = load_config()
    try:
        jd_text = args.jd.read_text(encoding="utf-8")
        profile = load_profile(args.profile or cfg.paths.profile, cfg)
    except (OSError, ProfileError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if args.replay:
        llm = RecordedLLM(cfg.paths.recorded_dir)
    elif args.record:
        llm = RecordingLLM(LLMClient(cfg), cfg.paths.recorded_dir)
    else:
        llm = LLMClient(cfg)

    try:
        result = run_pipeline(jd_text, profile, llm, cfg, on_step=lambda s: print(f"... {s}"))
    except StageError as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        if isinstance(exc.cause, LLMError):
            print("(Gemini problem; the run folder keeps your JD.)", file=sys.stderr)
        return 1
    except PipelineCancelled as exc:
        print(f"\n{exc}", file=sys.stderr)
        return 1

    print(f"\nPDF:   {result.pdf_path}")
    print(f"Fill:  {result.fill:.1%}  Pages: {result.pages}  Spacing: {result.spacing_pt}pt")
    print(f"Run:   {result.run_dir}")
    flags = result.rewrite.report.flags
    print(
        f"Flags: {len(flags)} on bullets/summary ({sum(f.severity == 'danger' for f in flags)} danger)"
    )
    for w in result.warnings:
        print(f"WARNING {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
