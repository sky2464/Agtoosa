---
name: ag
description: "Start here (/ag): turn a plain request into a build-ready spec, or do the one next step."
---

<!-- agtoosa-managed-skill -->
# Agtoosa

Use only these six commands: `agtoosa onboard`, `agtoosa spec`, `agtoosa next`, `agtoosa query`, `agtoosa status`, `agtoosa ship`.

1. No `.agtoosa/` folder yet: `agtoosa onboard`.
2. The person asked for a change: look at the code with `agtoosa query "<request>"`, then draft it with `agtoosa spec new "<title>" --goal "<goal>"`. It lists the linked code, callers and tests: read them, then name the files that will really change in the tasks. Fill in checkable acceptance criteria and small tasks. Ask at most two questions.
3. Tell the person the goal, criteria and tasks in a few lines, then run `agtoosa spec approve <DEV-id>`: it checks the spec and marks it ready to build. Do not wait for a signature. If the person objects, change the spec. Only if a command says the policy requires a signed approval, ask the person to run it.
4. Offer `agtoosa next auto`, which builds the story on a branch ready for review. Run it only if they accept.
5. No request: `agtoosa next dry` names the one next step and `agtoosa status` shows where things stand. Say it in one sentence, then do it.
6. Finished work: `agtoosa ship <DEV-id>`.

Do one step per turn.
