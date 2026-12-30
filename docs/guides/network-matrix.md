# What uses the network

Agtoosa works offline once it is installed. The commands below are the exceptions. Anything not listed reads and writes local files only.

| Class | Meaning |
|---|---|
| Needs network | Fails without a connection |
| Optional | Works offline; one option or setting adds a connection |

| Command | Class | What it contacts | How to stay offline |
|---|---|---|---|
| Installing, and `agtoosa update` | Needs network | GitHub, and your package installer's index | install from a wheel you already have |
| `agtoosa scan <git URL>` | Needs network | the host in the URL | scan a local folder |
| `agtoosa scan fleet`, `agtoosa scan rescan` | Optional | hosts of the git URLs in the fleet file | list local folders only |
| `agtoosa graph federate` | Optional | hosts of registered git URLs | register local paths |
| `agtoosa add <URL>`, `agtoosa ingest <URL>` | Needs network | the host in the URL | save the page and ingest the file |
| `agtoosa deps check` | Optional | package registries and the OSV advisory service | `--offline` |
| `agtoosa compliance` | Optional | the same as `deps check` | offline by default; `--online` turns it on |
| `agtoosa registry --online` | Optional | the `https` index you name, if the policy allows the host | leave out `--online` |
| `agtoosa tracker sync` | Optional | GitHub, through the `gh` command | pass saved issues with `--existing` |
| `agtoosa maintainer labels`, `surface-audit`, `branches` | Needs network | GitHub, through the `gh` command | `agtoosa maintainer readiness` works offline |
| `agtoosa ci review --base-ref <ref>` | Optional | the repository's own git remote, only when history is missing | fetch the full history first |
| `agtoosa ci review` and `agtoosa ci pr-bot` when they post a comment | Needs network | the GitHub API | run them without a token |
| `agtoosa live-status record` | Optional | the webhook in `.agtoosa/live-status.webhook` | do not create that file |
| `agtoosa benchmark retrieval` | Optional | the public dataset's host, to download it once | use a dataset you already have |

Three commands sound as if they contact something and do not. `agtoosa review --cross-model` prints a prompt and sends nothing. `agtoosa ship all --readiness` reads local files and git. `agtoosa ship <version>` never tags or publishes.

Limit the hosts with `network.allow_hosts` in the [policy file](../policy.md), which also says where that limit is enforced and where it is only advice.
