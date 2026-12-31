"""Work handoffs, proof, contracts and delivery."""


def register(add) -> None:
    ho_p = add("handoff", help="Export a handoff capsule for a story, or write a session handoff (--session)")
    ho_p.add_argument("story", nargs="?")
    ho_p.add_argument("--session", action="store_true", help="Write docs/handoffs/SESSION.md so a fresh AI session can resume")
    ho_p.add_argument("--note", action="append", help="With --session: a session-only note; repeat for more")
    ho_p.add_argument("--files", action="append", help="Owned file or glob (default: from the spec's work packages)")
    ho_p.add_argument("--max-files", type=int, default=50)
    ho_p.add_argument("--max-minutes", type=int, default=60)
    ho_p.add_argument("-o", "--output", type=str)
    ho_p.add_argument("--json", action="store_true", help="With --session: output the handoff summary as JSON")

    cap_p = add("capsule", help="Pack a story for another agent, take its result back, and verify both are unchanged")
    cap_p.add_argument("capsule_action", choices=["pack", "return", "verify"])
    cap_p.add_argument("story")
    cap_p.add_argument("result", nargs="?", help="With return: the JSON result the agent wrote")
    cap_p.add_argument("--format", choices=["json", "markdown"], default="json", help="With pack: what to export")
    cap_p.add_argument("--files", action="append", help="With pack: owned file or glob (default: from the spec's work packages)")
    cap_p.add_argument("--max-files", type=int, default=50)
    cap_p.add_argument("--max-minutes", type=int, default=60)
    cap_p.add_argument("-o", "--output", type=str, help="With pack: where to write the export")
    cap_p.add_argument("--json", action="store_true", help="Output the outcome as JSON")

    scn_p = add("scenario", help="Run the scenario corpus against this workspace, or verify the saved run")
    scn_p.add_argument("scenario_action", choices=["run", "verify"])
    scn_p.add_argument("--corpus", type=str, help="Another corpus file (default: the one in the package)")
    scn_p.add_argument("--json", action="store_true", help="Output as JSON")

    prf_p = add("proof", help="Rebuild a story's proof graph and compare every recorded hash with the files now")
    prf_p.add_argument("proof_action", choices=["verify"])
    prf_p.add_argument("story")
    prf_p.add_argument("--strict", action="store_true", help="Also require a current passing run for every criterion")
    prf_p.add_argument("--json", action="store_true", help="Output as JSON")

    trt_p = add("product-truth", help="Check the claims in docs/product-truth.json against the code they name")
    trt_p.add_argument("truth_action", choices=["check", "accept"])
    trt_p.add_argument("claim", nargs="?", help="With accept: the claim you have read again")
    trt_p.add_argument("--json", action="store_true", help="Output as JSON")

    imp_p = add("import", help="Check or accept a handed-off result against its capsule")
    imp_p.add_argument("import_action", choices=["check", "run"])
    imp_p.add_argument("capsule")
    imp_p.add_argument("result")

    lane_p = add("lane", help="Work-package lanes on git worktrees, with sequential fallback")
    lane_p.add_argument("lane_action", choices=["plan", "create", "status", "merge"])
    lane_p.add_argument("story")
    lane_p.add_argument("--cleanup", action="store_true", help="With merge: remove lanes afterwards")

    reg_p = add("registry", help="Verified pack registry (offline by default)")
    reg_p.add_argument("registry_action", choices=["list", "search", "show", "install", "validate"])
    reg_p.add_argument("name", nargs="?", help="Pack name; with validate, a pack name or a folder (default: every official pack)")
    reg_p.add_argument("--json", action="store_true", help="With validate: output as JSON")
    reg_p.add_argument("--yes", action="store_true", help="Consent to the previewed writes")
    reg_p.add_argument("--online", action="store_true", help="Use a remote index (needs --index-url and policy approval)")
    reg_p.add_argument("--index-url", type=str)
    reg_p.add_argument("--all", action="store_true", help="With list: show the whole index")

    add("catalog", help="Browse extensions and presets")

    trk_p = add("tracker", help="Keep GitHub Issues matching the plan (opt-in /ag-sync); export and import stories")
    trk_p.add_argument("tracker_action", choices=["export", "sync", "import", "enable"])
    trk_p.add_argument("file", nargs="?", help="With import: the neutral JSON file")
    trk_p.add_argument("-o", "--output", type=str)
    trk_p.add_argument("--existing", type=str, help="With sync: preview against a JSON list of issues instead of GitHub")
    trk_p.add_argument("--apply", action="store_true", help="With sync: write the previewed changes through the gh CLI")
    trk_p.add_argument("--repo", type=str)
    trk_p.add_argument("--decline", action="append", default=[], metavar="DEV-n", help="With sync: reject GitHub's change; push the plan's value")
    trk_p.add_argument("--link", action="append", default=[], metavar="DEV-n=NUMBER", help="With sync: this issue is that story")
    trk_p.add_argument("--create", action="append", default=[], metavar="DEV-n", help="With sync: create an issue despite similar ones")

    bl_p = add("baseline", help="Freeze an allowlist baseline of the working tree")
    bl_p.add_argument("baseline_action", choices=["freeze"])

    dr_p = add("drift", help="Assess drift since the baseline and suggest test rigor")
    dr_p.add_argument("drift_action", choices=["assess"])
    dr_p.add_argument("--provider", choices=["git-inventory"],
                      help="Measure with git's file list instead of every file on disk, and save the report in .agtoosa/drift-report.json")
    dr_p.add_argument("--json", action="store_true")

    ct_p = add("contracts", help="Published file formats: list them, or check a file against its schema")
    ct_p.add_argument("contracts_action", choices=["list", "check"])
    ct_p.add_argument("file", nargs="?", help="With check: the JSON file (default: every file Agtoosa wrote here)")
    ct_p.add_argument("--contract", type=str, help="With check FILE: the format, when it cannot be told from the content")
    ct_p.add_argument("--json", action="store_true", help="Output as JSON")

    ix_p = add("interchange", help="Export or propose-import specs for Spec Kit, OpenSpec, BMAD and Kiro")
    ix_p.add_argument("interchange_action", choices=["export", "import"])
    ix_p.add_argument("framework", choices=["speckit", "openspec", "bmad", "kiro"])
    ix_p.add_argument("target", help="export: story id; import: directory")
    ix_p.add_argument("-o", "--output", type=str, help="export: output directory")


def dispatch(args, workspace_root):
    if args.command in ("handoff", "capsule", "import", "lane", "registry", "catalog", "tracker", "baseline", "drift", "interchange"):
        from agtoosa.cli import delivery_cmds
        return {"handoff": delivery_cmds.cmd_handoff, "capsule": delivery_cmds.cmd_capsule, "import": delivery_cmds.cmd_import, "lane": delivery_cmds.cmd_lane,
                "registry": delivery_cmds.cmd_registry, "catalog": delivery_cmds.cmd_catalog, "tracker": delivery_cmds.cmd_tracker,
                "baseline": delivery_cmds.cmd_baseline, "drift": delivery_cmds.cmd_drift,
                "interchange": delivery_cmds.cmd_interchange}[args.command](args, workspace_root)
    elif args.command in ("scenario", "proof", "product-truth"):
        from agtoosa.cli import proof_cmds
        return {"scenario": proof_cmds.cmd_scenario, "proof": proof_cmds.cmd_proof,
                "product-truth": proof_cmds.cmd_product_truth}[args.command](args, workspace_root)
    elif args.command == "contracts":
        from agtoosa.cli.contracts_cmd import cmd_contracts
        return cmd_contracts(args, workspace_root)
    return NotImplemented
