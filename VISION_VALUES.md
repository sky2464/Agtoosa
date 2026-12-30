# Vision and values

**Vision.** An AI coding assistant should know a project before it changes it. Agtoosa gives it a local map of the code, the plan and the proof, and a simple plan, build, ship routine.

**Values.**

- **Local and private.** Your code stays on your machine. Network use is opt-in and named.
- **Measured, not claimed.** Every number in the docs comes from a command you can rerun, recorded in the claims ledger; what is not measured is said plainly ([BENCHMARKS.md](BENCHMARKS.md), [knowledge coverage](docs/knowledge-coverage.md)).
- **Zero required dependencies.** The core installs with the Python standard library alone; heavier features are optional extras.
- **Proof over trust.** A goal is done when a test proves it, and the architecture gate blocks changes that break the rules.
- **Plain words.** Commands and docs should be clear to someone new.
