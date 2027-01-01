# Release planning: every story belongs to a version (DEV-343)

Agtoosa ties the Master-Plan to version numbers from the first spec to the release. Each fact has one home:

| Fact | Where it lives | Changed with |
|---|---|---|
| How this project numbers releases | `## Versioning` in `docs/constitution.md` | `agtoosa release rule` |
| Which version a story belongs to | `> **Target version:**` in its spec | `agtoosa release plan <version> DEV-n` |
| Which versions are planned or released | `## Releases` in `docs/Master-Plan.md` | `agtoosa release plan`, `agtoosa ship <version>` |

Tasks belong to the version of their spec. Work meant for different versions goes in separate specs.

## Set the rule

`agtoosa onboard` and `agtoosa init` ask for the first version and the test stages, or take `--first-version`, `--stages` and `--before-one`. Without an answer they say what to ask, and `/ag-plan` asks before the first spec. Later:

```bash
agtoosa release rule --first 0.1.0 --stages alpha,beta,rc --before-one minor
```

The suggestion follows what the project already does: its changelog, git tags or package version. Until a rule is set, nothing else on this page applies and specs and shipping work as before.

Typed forms are read the same way: `1.0.0a`, `1.00alpha` and `v1.0.0-alpha` are all `1.0.0-alpha`; `1.0.0 prod` is `1.0.0`. The order is alpha, beta, rc, final.

## Which number goes up

| Change | From 1.0 on | Before 1.0, `patch` rule | Before 1.0, `minor` rule |
|---|---|---|---|
| fix | 1.4.2 to 1.4.3 | 0.0.6 to 0.0.7 | 0.3.1 to 0.3.2 |
| feature | 1.4.2 to 1.5.0 | 0.0.6 to 0.0.7 | 0.3.1 to 0.4.0 |
| breaking | 1.4.2 to 2.0.0 | 0.0.6 to 0.1.0 | 0.3.1 to 0.4.0 |

The size comes from the spec's `> **Change:**` line (`agtoosa spec new --change breaking`). Without one it is guessed from the title and goal, and the reason is always shown. The largest open change decides the proposed version.

## Plan and move stories

- `agtoosa release` shows the released version, each planned version with its stories and tasks, stories that need attention, and the next version by the rule.
- `agtoosa spec new` puts a story in the lowest planned version that is large enough for it, plans a new version if none is, and says which. `--target-version` chooses one.
- `agtoosa release plan next DEV-7 DEV-8` plans the proposed version with those stories; `--step` and `--stage` override the proposal.
- `agtoosa release drop <version>` removes an empty planned version.

Moving a story does not void its signed approval. A version too small for a story is refused, for example a breaking change in a patch release.

## Ship

1. `agtoosa ship DEV-n --release` writes the changelog line under `## <version> (unreleased)`. It refuses a story whose version is missing, too small or already released. `--release-version` is refused here, because the plan decides.
2. When every story of the lowest planned version is finished, `agtoosa next` points to `agtoosa ship <version> --readiness`. It lists unfinished stories and package files that still name another version.
3. `agtoosa ship <version>` dates the changelog section, moves `## Unreleased` entries into it and marks the version released in the plan. The command never tags, pushes or publishes; it prints the tag command. `/ag-ship` or `/ag ship` pushes the tag after green merged CI and returns. Use `--wait` to confirm publication and finish [release steps](releasing.md) in one session.

`agtoosa status plan` adds a check, "stories have a release", to the plan health score.
