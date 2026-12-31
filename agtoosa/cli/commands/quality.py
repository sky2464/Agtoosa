"""Context, review, CI and benchmarks."""

import argparse
import sys

from agtoosa.cli.output import add_format_args


def _positive_iterations(value: str) -> int:
    count = int(value)
    if count < 1:
        raise argparse.ArgumentTypeError("iterations must be at least 1")
    return count


def register(add) -> None:
    # agtoosa context compile <target>
    context_parser = add("context", help="Context Compilation v2 (Graph RAG for AI Agents)")
    context_sub = context_parser.add_subparsers(dest="context_action", required=True)
    compile_p = context_sub.add_parser("compile", help="Compile bounded context pack for task/story")
    compile_p.add_argument("target", type=str, help="Target Story, Task, or Symbol name")
    compile_p.add_argument("-r", "--radius", type=int, default=2, help="Context extraction radius (default: 2)")
    compile_p.add_argument("-o", "--output", type=str, help="Write context pack to file")
    compile_p.add_argument("-b", "--budget", type=int, default=1500, help="Token budget for the whole pack (default: 1500)")
    compile_p.add_argument("--hybrid", action="store_true", help="Enable Hybrid GraphRAG v2 combining lexical FTS5, vector similarity, and structural graph traversal")
    compile_p.add_argument("--no-refresh", action="store_true", help="Skip the changed-file check and answer from the stored snapshot")

    explain_p = context_sub.add_parser("explain", help="Show what a context pack included, excluded and why, with freshness and coverage")
    explain_p.add_argument("target", type=str, help="Target Story, Task, or Symbol name")
    explain_p.add_argument("-r", "--radius", type=int, default=2, help="Context extraction radius (default: 2)")
    explain_p.add_argument("--hybrid", action="store_true", help="Use Hybrid GraphRAG v2 selection")
    explain_p.add_argument("-b", "--budget", type=int, default=1500, help="Token budget for the whole pack (default: 1500)")
    explain_p.add_argument("--json", action="store_true", help="Output as JSON")
    eval_p = context_sub.add_parser("eval", help="Compare pack tokens and recall with a plain-search baseline over a task rubric")
    eval_p.add_argument("--rubric", type=str, default="docs/context-rubric.json", help="Rubric JSON (default: docs/context-rubric.json)")
    eval_p.add_argument("--hybrid", action="store_true", help="Use Hybrid GraphRAG v2 selection")
    eval_p.add_argument("--json", action="store_true", help="Output as JSON")

    # agtoosa review ...
    review_parser = add("review", help="Review working tree changes against graph invariants")
    review_parser.add_argument("--diff", type=str, help="Diff against Git base ref (e.g. main, HEAD~1)")
    review_parser.add_argument("--strict", action="store_true", help="Fail with non-zero exit code on any drift warning")
    review_parser.add_argument("--junit", type=str, help="JUnit XML results for the spec drift gate (a failing proving test fails its criterion)")
    review_parser.add_argument("--json", action="store_true", help="Output review report as JSON")
    review_parser.add_argument("--cross-model", action="store_true",
                               help="Print a review prompt for a second model, with secrets redacted. Nothing is sent and no verdict is given")
    review_parser.add_argument("--result", type=str, metavar="FILE", help="With --cross-model: record the second model's reply as evidence")
    review_parser.add_argument("--story", type=str, metavar="DEV-n", help="With --cross-model: include this story's acceptance criteria")
    add_format_args(review_parser)
    review_sub = review_parser.add_subparsers(dest="review_action")

    remember_p = review_sub.add_parser("remember", help="Record architectural decision into project memory")
    remember_p.add_argument("rule", type=str, help="Architectural rule or invariant to remember")
    remember_p.add_argument("-d", "--domain", type=str, help="Associated domain or subsystem")
    remember_p.add_argument("-t", "--tags", type=str, help="Comma-separated tags")
    remember_p.add_argument("-p", "--paths", action="append", help="Apply only to files matching this glob (repeatable)")

    reflect_p = review_sub.add_parser("reflect", help="View stored architectural rules and memory")
    reflect_p.add_argument("-d", "--domain", type=str, help="Filter by domain")

    promote_p = review_sub.add_parser("promote", help="Turn a remembered rule into an enforced policy check (needs a person)")
    promote_p.add_argument("rule_id", type=str, help="Rule ID shown by remember or reflect")
    promote_what = promote_p.add_mutually_exclusive_group(required=True)
    promote_what.add_argument("--deny-path", type=str, help="Glob of files agents must not write")
    promote_what.add_argument("--deny-command", type=str, help="Pattern of shell commands agents must not run")

    boundaries_p = review_sub.add_parser("boundaries", help="Enforce monorepo package encapsulation and import boundaries")
    boundaries_p.add_argument("--path", type=str, default=".", help="Workspace root path (default: current dir)")
    boundaries_p.add_argument("--strict", action="store_true", help="Fail if any warnings are detected")
    boundaries_p.add_argument("--json", action="store_true", help="Output boundaries report as JSON")

    # agtoosa ci ...
    ci_parser = add("ci", help="CI/CD Quality Gate & automated PR verification")
    ci_sub = ci_parser.add_subparsers(dest="ci_action", required=True)

    ci_review_p = ci_sub.add_parser("review", help="Run CI architectural drift review and generate PR comment")
    ci_review_p.add_argument("--base-ref", type=str, default="origin/main", help="Base git ref for PR diff (default: origin/main)")
    ci_review_p.add_argument("--strict", action="store_true", help="Fail with non-zero exit code if warnings or alarms are present")
    ci_review_p.add_argument("--output-comment", type=str, help="Path to write GitHub PR Markdown comment (e.g. pr-comment.md)")
    ci_review_p.add_argument("--post-comment", action="store_true", help="Post or update sticky PR comment via GitHub REST API")
    ci_review_p.add_argument("--github-token", type=str, help="GitHub token for PR comment posting (defaults to $GITHUB_TOKEN)")
    ci_review_p.add_argument("--pr-number", type=int, help="Pull Request number (defaults to $PR_NUMBER or CI detection)")
    ci_review_p.add_argument("--repo", type=str, help="GitHub repository owner/repo (defaults to $GITHUB_REPOSITORY)")

    ci_check_p = ci_sub.add_parser("check", help="Fast CI gate check returning 0 on clean architecture, 1 on violation")
    ci_check_p.add_argument("--base-ref", type=str, default="origin/main", help="Base git ref for diff")
    ci_check_p.add_argument("--strict", action="store_true", help="Treat warnings as failures")

    ci_pr_bot_p = ci_sub.add_parser("pr-bot", help="Run PR Blast Radius & Breaking Schema Review Bot")
    ci_pr_bot_p.add_argument("--base", type=str, default="origin/main", help="Base git ref for PR diff (default: origin/main)")
    ci_pr_bot_p.add_argument("--pr", type=int, help="Pull Request number (defaults to $PR_NUMBER or CI detection)")
    ci_pr_bot_p.add_argument("--post-comment", action="store_true", help="Post or update sticky PR comment via GitHub REST API")
    ci_pr_bot_p.add_argument("-o", "--output", type=str, help="Path to write GitHub PR Markdown comment")
    ci_pr_bot_p.add_argument("--json", action="store_true", help="Output analysis data as JSON")
    ci_pr_bot_p.add_argument("--fail-on-p0", action="store_true", help="Fail if P0_CRITICAL production traffic is impacted")
    ci_pr_bot_p.add_argument("--strict", action="store_true", help="Fail if any warnings or errors are present")

    ci_guard_p = ci_sub.add_parser("guard", help="Untrusted-input safety: fork detection, credential check, publish revalidation")
    ci_guard_p.add_argument("guard_action", choices=["fork", "record", "publish"])
    ci_guard_p.add_argument("--event", type=str, help="fork: GitHub event JSON (default $GITHUB_EVENT_PATH)")
    ci_guard_p.add_argument("--head", type=str, help="record/publish: head commit sha")
    ci_guard_p.add_argument("--base", type=str, help="record/publish: base commit sha")
    ci_guard_p.add_argument("--recorded", type=str, help="publish: file written by 'guard record'")
    ci_guard_p.add_argument("-o", "--output", type=str, help="record: where to write the record")
    ci_guard_p.add_argument("--json", action="store_true", help="Output as JSON")

    ci_repair_p = ci_sub.add_parser("repair", help="Autonomous AI repair agent diagnosing and healing architectural violations")
    ci_repair_p.add_argument("--apply", action="store_true", help="Apply refactor patch and verify invariants")
    ci_repair_p.add_argument("--dry-run", action="store_true", help="Preview unified repair diff without modifying files")
    ci_repair_p.add_argument("--base", type=str, help="Base git ref for diff evaluation")
    ci_repair_p.add_argument("--branch", type=str, help="Create and commit to a new git branch (e.g. fix/arch-repair)")
    ci_repair_p.add_argument("--json", action="store_true", help="Output repair plan as JSON")
    ci_repair_p.add_argument("--maintainer-approved", action="store_true", help="Allow repair on a fork PR (a maintainer has reviewed it)")

    ci_benchmark_p = ci_sub.add_parser("benchmark", help="Run automated CI continuous performance regression benchmark against baseline")
    ci_benchmark_p.add_argument("--base", type=str, default="origin/main", help="Base git ref for diff evaluation")
    ci_benchmark_p.add_argument("--threshold", type=float, default=10.0, help="Regression threshold percentage (default: 10.0%%)")
    ci_benchmark_p.add_argument("--strict", action="store_true", help="Fail with non-zero exit code if performance regressions are detected")
    ci_benchmark_p.add_argument("--save-baseline", action="store_true", help="Save current measurements as the new baseline")
    ci_benchmark_p.add_argument("-o", "--output", type=str, help="Path to write GitHub PR Markdown comment")
    ci_benchmark_p.add_argument("--json", action="store_true", help="Output benchmark results as JSON")

    # agtoosa benchmark ...
    bench_parser = add("benchmark", help="Continuous performance benchmarking & regression detection")
    bench_sub = bench_parser.add_subparsers(dest="benchmark_action", required=True)

    bench_run_p = bench_sub.add_parser("run", help="Run micro-benchmarks on specified target symbol or path")
    bench_run_p.add_argument("--target", type=str, help="Target symbol name, node ID, or file path to benchmark")
    bench_run_p.add_argument("--iterations", type=_positive_iterations, default=100, help="Number of benchmark iterations (default: 100)")
    bench_run_p.add_argument("--threshold", type=float, default=10.0, help="Regression threshold percentage (default: 10.0%%)")
    bench_run_p.add_argument("--save-baseline", action="store_true", help="Save current measurements to baseline")
    bench_run_p.add_argument("--json", action="store_true", help="Output benchmark results as JSON")

    bench_ctx_p = bench_sub.add_parser("context", help="Measure graph context packets against raw file reading on a pinned task set")
    bench_ctx_p.add_argument("--tasks", type=str, default="docs/evidence/context-bench/tasks.json", help="Pinned task set JSON")
    bench_ctx_p.add_argument("--transcripts", type=str, help="Recorded agent runs (JSON list) instead of the offline simulated agent")
    bench_ctx_p.add_argument("--price-per-mtok", type=float, default=3.0, help="USD per million input tokens used for cost (default: 3.0)")
    bench_ctx_p.add_argument("--top-k", type=int, default=3, help="Packet files counted in the hit rate (default: 3)")
    bench_ctx_p.add_argument("--check-claims", action="store_true", help="Also fail when a README/docs claim is unmeasured or stale")
    bench_ctx_p.add_argument("--json", action="store_true", help="Output the report as JSON")

    bench_ret_p = bench_sub.add_parser("retrieval", help="Recall@k on LoCoMo or LongMemEval-S (fixed seed, pinned dataset hash)")
    bench_ret_p.add_argument("--dataset", required=True, choices=["locomo", "longmemeval"])
    bench_ret_p.add_argument("--k", type=int, default=10, help="Cut-off for recall@k (default: 10)")
    bench_ret_p.add_argument("--n", type=int, default=None, help="Questions to sample (default: 300 locomo, 50 longmemeval)")
    bench_ret_p.add_argument("--seed", type=int, default=42, help="Sampling seed (default: 42)")
    bench_ret_p.add_argument("--cache", type=str, help="Dataset cache (default: ~/.cache/agtoosa/datasets)")
    bench_ret_p.add_argument("--path", type=str, help="Use a local dataset file instead of the cache")
    bench_ret_p.add_argument("--judgments", type=str, help="QA mode: JSON {qid: {judge_a: bool, judge_b: bool}}")
    bench_ret_p.add_argument("--output", type=str, help="Report directory (default: docs/evidence/retrieval-bench)")
    bench_ret_p.add_argument("--json", action="store_true", help="Output the report summary as JSON")

    bench_snapshot_p = bench_sub.add_parser("snapshot", help="Capture and persist current performance baseline snapshot")
    bench_snapshot_p.add_argument("--name", type=str, default="latest", help="Baseline snapshot tag/name (default: latest)")
    bench_snapshot_p.add_argument("--json", action="store_true", help="Output snapshot status as JSON")


def dispatch(args, workspace_root):
    if args.command == "context":
        from agtoosa.cli import lifecycle_cmd
        if args.context_action == "explain":
            return lifecycle_cmd.cmd_context_explain(args, workspace_root)
        if args.context_action == "eval":
            return lifecycle_cmd.cmd_context_eval(args, workspace_root)
        return lifecycle_cmd.cmd_context_compile(args, workspace_root)
    elif args.command == "review":
        if getattr(args, "review_action", None) == "remember":
            from agtoosa.cli.lifecycle_cmd import cmd_review_remember
            return cmd_review_remember(args, workspace_root)
        elif getattr(args, "review_action", None) == "reflect":
            from agtoosa.cli.lifecycle_cmd import cmd_review_reflect
            return cmd_review_reflect(args, workspace_root)
        elif getattr(args, "review_action", None) == "promote":
            from agtoosa.cli.lifecycle_cmd import cmd_review_promote
            return cmd_review_promote(args, workspace_root)
        elif getattr(args, "review_action", None) == "boundaries":
            from agtoosa.cli.lifecycle_cmd import cmd_review_boundaries
            return cmd_review_boundaries(args, workspace_root)
        elif args.cross_model:
            from agtoosa.cli.phase_cmds import cmd_cross_review
            return cmd_cross_review(args, workspace_root)
        elif args.result or args.story:
            print("❌ --result and --story go with --cross-model", file=sys.stderr)
            return 3
        else:
            from agtoosa.cli.lifecycle_cmd import cmd_lifecycle_review
            return cmd_lifecycle_review(args, workspace_root)
    elif args.command == "ci":
        if args.ci_action == "review":
            from agtoosa.cli.lifecycle_cmd import cmd_ci_review
            return cmd_ci_review(args, workspace_root)
        elif args.ci_action == "check":
            from agtoosa.cli.lifecycle_cmd import cmd_ci_check
            return cmd_ci_check(args, workspace_root)
        elif args.ci_action == "pr-bot":
            from agtoosa.cli.lifecycle_cmd import cmd_ci_pr_bot
            return cmd_ci_pr_bot(args, workspace_root)
        elif args.ci_action == "guard":
            from agtoosa.cli.hygiene_cmds import cmd_ci_guard
            return cmd_ci_guard(args, workspace_root)
        elif args.ci_action == "repair":
            from agtoosa.cli.hygiene_cmds import refuse_fork_repair
            if refuse_fork_repair(args):
                return 1
            from agtoosa.cli.lifecycle_cmd import cmd_ci_repair
            return cmd_ci_repair(args, workspace_root)
        elif args.ci_action == "benchmark":
            from agtoosa.cli.lifecycle_cmd import cmd_ci_benchmark
            return cmd_ci_benchmark(args, workspace_root)
    elif args.command == "benchmark":
        if args.benchmark_action == "run":
            from agtoosa.cli.lifecycle_cmd import cmd_benchmark_run
            return cmd_benchmark_run(args, workspace_root)
        elif args.benchmark_action == "context":
            from agtoosa.cli.lifecycle_cmd import cmd_benchmark_context
            return cmd_benchmark_context(args, workspace_root)
        elif args.benchmark_action == "retrieval":
            from agtoosa.cli import tooling_cmds
            return tooling_cmds.cmd_benchmark_retrieval(args, workspace_root)
        elif args.benchmark_action == "snapshot":
            from agtoosa.cli.lifecycle_cmd import cmd_benchmark_snapshot
            return cmd_benchmark_snapshot(args, workspace_root)
    return NotImplemented
