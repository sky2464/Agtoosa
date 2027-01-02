#!/usr/bin/env python3
"""Measure workflow friction on this machine (DEV-418). Stdlib only; needs Git and pytest."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agtoosa.benchmark import workflow_friction as wf  # noqa: E402


def _seconds(value, key="median") -> str:
    """``-`` for what was not measured; a spread shows one of its figures."""
    if value is None:
        return "-"
    return f"{value[key] if isinstance(value, dict) else value:.2f}"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--scenario", action="append", choices=sorted(wf.SCENARIOS))
    parser.add_argument("--json", type=Path, help="Also write the full report to this file")
    args = parser.parse_args(argv)
    report = wf.run(args.samples, args.scenario)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    env = report["environment"]
    print(f"Python {env['python']} on {env['system']} {env['machine']}, {report['sample_count']} samples each; seconds")
    print(f"{'scenario':<16}{'path':<9}{'level':<10}{'cold':>7}{'warm':>7}{'median':>8}{'p95':>7}{'first':>7}"
          f"{'overhead':>10}{'target':>8}  passed")
    for row in report["summary"]:
        cells = [_seconds(row["cold_total"]), _seconds(row["warm_total"]), _seconds(row["total"]),
                 _seconds(row["total"], "p95"), _seconds(row["first_result"])]
        print(f"{row['scenario']:<16}{'managed' if row['managed'] else 'direct':<9}{row['level'] or '-':<10}"
              f"{cells[0]:>7}{cells[1]:>7}{cells[2]:>8}{cells[3]:>7}{cells[4]:>7}"
              f"{_seconds(row['overhead']):>10}{row['target_seconds'] or '-':>8}  {row['passed']}")
    return 0 if all(row["passed"] for row in report["summary"]) else 1


if __name__ == "__main__":
    sys.exit(main())
