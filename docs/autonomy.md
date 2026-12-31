# Automation controls

Use `agtoosa autonomy status` to see the effective policy as JSON. Without
an operator setting, a run can only observe. Each mode includes the previous
capabilities: observe (inspect), assist (suggest), build (execute a task),
supervised (advance with oversight), autonomous (unattended work), full-auto
(eligible for explicit integration or publication). Delivery checks still apply.

    agtoosa autonomy set assist --scope global
    agtoosa autonomy set build
    agtoosa autonomy set supervised --scope story --story DEV-388
    agtoosa autonomy set full-auto --scope run --run trial --allow integrate
    agtoosa autonomy status --story DEV-388 --run trial
    agtoosa autonomy pause --run trial
    agtoosa autonomy checkpoint --run trial
    agtoosa autonomy resume --run trial
    agtoosa autonomy stop --run trial
    agtoosa autonomy notifications --run trial

The most specific setting wins: run, story, repository (default for set),
then global. Each setting replaces all grants at its scope. Publication needs
its own `--allow publish`; omit grants when resetting a scope to observe.
Run names are repository-wide, default to `default`, and override any story
setting. Use a fresh name for a new job. Stop is terminal for that name.

The local SQLite store in `~/.agtoosa-autonomy` is outside the workspace.
Repository files are never policy inputs. The operating system user is trusted;
this does not sandbox code running as that user. Each checkpoint write and
its UTC notification commit together. Use nonempty JSON objects up to 64 KiB,
without credentials. Consumers must validate their own revision and task
fields and call `allowed` before each action. Pause blocks new actions and
checkpoint writes, not a subprocess already running.
