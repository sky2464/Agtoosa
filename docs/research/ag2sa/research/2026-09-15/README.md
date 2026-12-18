# Second research pass: a smaller core with stronger reasoning

Research date: **2026-09-15**. Scope: challenge and improve the previous successor plan around modularity, simplicity, scalability and sound mathematical reasoning. This is research and design, not product implementation.

Start with the [revised plan](PLAN.md). It replaces broad feature-led sequencing with a small decision core, explicit evidence semantics, conservative dependency tracking and measured expansion.

| File | Purpose |
|---|---|
| [PLAN.md](PLAN.md) | Revised recommendation, contracts, product experience, scale path and delivery gates |
| [SOURCES.md](SOURCES.md) | Primary sources, access limits and their influence on decisions |
| [Kernel and authority](notes/kernel-and-authority.md) | Evidence admission, ownership, invariants, durable state and trust boundaries |
| [Incremental computation and scale](notes/incremental-and-scale.md) | Artifact contracts, three graph meanings, snapshots and measured optimization |
| [Decision and evaluation](notes/decision-and-evaluation.md) | Useful next checks, conditional optimization and defensible benefit evaluation |
| [Logic model](evidence/logic-model.py) / [output](evidence/logic-model.json) | Reproducible finite reasoning exercise; not application verification |
| [Revision context](evidence/revision-context.json) | Historical input hashes and scope |
| [Validation](evidence/validation.json) | Local links, model replay and research-file integrity checks |
| [File manifest](evidence/file-manifest.json) | SHA-256 records for the revision's research artifacts |

The [first dossier](../2026-09-14/README.md) retains source snapshots, repository findings, commands and limitations for Agtoosa2, AgToosa, Spec Kit and the reference tool. This revision does not refresh their heads or reinterpret historical test results as current upstream behavior.

Reproduce the illustrative model from the workspace root:

```sh
python3 research/2026-09-15/evidence/logic-model.py
```

The principal proposal is a local product that can explain **what changed, what remains uncertain, which action matters next, and what justifies completion**. No application code, external messages, commits or deployment were part of this pass.
