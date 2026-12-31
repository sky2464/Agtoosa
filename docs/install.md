# Install Agtoosa

You need [Python 3.11 or newer](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads). The installers put the `agtoosa` command in `~/.local/bin`, for your user only, and never ask for administrator rights.

## The newest version

This installs the newest [release](https://github.com/sky2464/Agtoosa/releases) after checking its SHA-256. To try unreleased changes from the `main` branch, add `--main` (Windows: `-Main`).

**macOS / Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
```

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
```

## One exact version

Pick a version from the [releases page](https://github.com/sky2464/Agtoosa/releases).

**macOS / Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --ref v0.0.6
```

**Windows (PowerShell)**

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Ref v0.0.6
```

The installer downloads that release's wheel and checks its SHA-256 against the `.sha256` file in the same release. If the release does not exist, or its checksum is missing or different, it stops and leaves your installed copy as it was. The check catches a damaged or altered download. Releases are not signed, so it cannot protect you if the GitHub account itself is taken over.

The checked wheel is kept in `~/.agtoosa/releases/`, because `uv` and `pipx` remember where a package came from.

## Options

| macOS / Linux | Windows | What it does |
|---|---|---|
| `--ref v0.0.6` | `-Ref v0.0.6` | Install that release |
| `--main` | `-Main` | Install the current `main` branch, which can hold unreleased changes |
| `--dry-run` | `-DryRun` | Check the release, show what would be installed, and change nothing |
| `--onboard` | `-Onboard` | Also set up the project in the current folder |

The installer uses `uv` when you have it, then `pipx`, and otherwise its own virtual environment in `~/.agtoosa/venv`.

Older instructions use `bootstrap.sh` or `bootstrap.ps1`. Both still work, and pass `--ref` or `-Ref` on to the installers above.
