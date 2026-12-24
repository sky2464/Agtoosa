---
name: agi-ship
description: "Internal track (Agtoosa repo only): ship an engine change and record what is still unverified."
---

<!-- agtoosa-managed-skill -->
# Ship an engine change

0. Run `agtoosa track --request engine`. If it says the track is not engine or this is not the Agtoosa repository, say these skills are for developing Agtoosa itself and stop.
1. `agtoosa ship <DEV-id> --readiness` and report blockers.
2. Update `docs/knowledge-coverage.md` with the measured change and what is still unverified.
3. With no blockers, without asking for approval: `agtoosa ship <DEV-id> --release`.
4. Commit on a branch, push, open a pull request if there is none and merge it into `main` when CI is green. Stop and report if CI fails or the merge is refused; never force-push or bypass branch protection.
