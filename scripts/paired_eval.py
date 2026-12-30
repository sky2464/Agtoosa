#!/usr/bin/env python3
"""Owner-run driver for the paired evaluation (DEV-275). See docs/evidence/paired-comparison-protocol.md.

  freeze   --reference-commit SHA   record the cohort on the machine that will run the evaluation
  measure                           run Agtoosa-side cold/warm index and query timings; writes raw samples
  ledger                            print whether a release version may be assigned
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agtoosa.graph.store import GraphStore  # noqa: E402
from agtoosa.parser import ParserEngine  # noqa: E402
from agtoosa.workflow import evidence_cohort as ec  # noqa: E402

EVIDENCE = ROOT / "docs" / "evidence"
FREEZE = EVIDENCE / "cohort-freeze.json"
CORPORA = {"development": ROOT / "tests" / "fixtures" / "trusted_graph", "held_out": ROOT / "tests" / "fixtures" / "heldout_graph"}


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout.strip()


def cmd_freeze(a: argparse.Namespace) -> int:
    cohort = ec.freeze_cohort(
        commits={"agtoosa": _git("rev-parse", "HEAD"), "reference": a.reference_commit},
        install_profiles=a.profile or ["core", "grammars"], corpora=CORPORA,
        ignore_rules=["default scanner ignores"], provider_config={"provider": "offline", "allow_cloud_egress": False},
        budgets={"repeats": a.repeats, "max_cost_usd": 0})
    problems = ec.validate_cohort(cohort)
    if problems:
        print("not frozen: " + "; ".join(problems), file=sys.stderr)
        return 1
    FREEZE.write_text(json.dumps(cohort, indent=2), encoding="utf-8")
    print(f"froze cohort at {FREEZE}")
    return 0


def cmd_measure(_: argparse.Namespace) -> int:
    cohort = json.loads(FREEZE.read_text(encoding="utf-8"))
    corpus = Path(cohort["corpus_paths"]["held_out"])
    work = Path(tempfile.mkdtemp())
    db = work / "g.db"

    def cold():
        ParserEngine().index_workspace(corpus, GraphStore(work / f"c{len(list(work.iterdir()))}.db"), clean=True)

    store = GraphStore(db)
    ParserEngine().index_workspace(corpus, store, clean=True)
    result = ec.measure(cohort, {"cold_index": cold,
                                 "warm_index": lambda: ParserEngine().index_workspace(corpus, store, clean=False),
                                 "query_fts": lambda: store.query_fts("main", limit=10)}, repeats=cohort["budgets"]["repeats"])
    out = EVIDENCE / "raw" / f"agtoosa-{cohort['commits']['agtoosa'][:8]}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"cohort": cohort["commits"], "result": result}, indent=2), encoding="utf-8")
    print(f"wrote raw samples to {out}")
    return 0


def cmd_ledger(_: argparse.Namespace) -> int:
    cohort = json.loads(FREEZE.read_text(encoding="utf-8")) if FREEZE.is_file() else None
    runs = json.loads((EVIDENCE / "paired-runs.json").read_text(encoding="utf-8")).get("runs", [])
    checks_file = EVIDENCE / "install-checks.json"
    checks = json.loads(checks_file.read_text(encoding="utf-8")) if checks_file.is_file() else {}
    led = ec.release_ledger(cohort, runs, checks)
    print(json.dumps(led, indent=2))
    return 0 if led["version_assignable"] else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--reference-commit", required=True)
    f.add_argument("--profile", action="append")
    f.add_argument("--repeats", type=int, default=5)
    sub.add_parser("measure")
    sub.add_parser("ledger")
    a = p.parse_args(argv)
    return {"freeze": cmd_freeze, "measure": cmd_measure, "ledger": cmd_ledger}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
