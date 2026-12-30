# Installing Agtoosa (DEV-325)

Agtoosa needs Python 3.11 or newer. The installers use `uv` if it is installed, then `pipx`, then a private venv in `~/.agtoosa/venv`. They never ask for admin rights.

## Newest version (from `main`)

macOS / Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
```

## A pinned release

A pinned install downloads that release's wheel, checks its SHA-256 against the release's `.sha256` file and installs it. It refuses a tag with no release, and a wheel whose checksum is missing or different, and then installs nothing.

macOS / Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --ref v0.0.6
```

Windows (PowerShell):

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Ref v0.0.6
```

Add `--dry-run` (macOS / Linux) or `-DryRun` (Windows) to check the release and print the plan without installing. Add `--onboard` / `-Onboard` to set up the current folder after installing.

The checksum comes from the same GitHub release as the wheel. It catches a damaged or swapped download, not a compromised GitHub account.

## Legacy bootstrap one-liners

The old `bootstrap.sh` and `bootstrap.ps1` commands still work and install the current Agtoosa. `--ref vX.Y.Z` (`-Ref vX.Y.Z` on Windows) is passed on to the installer, so you get that release. Other legacy flags are ignored.

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/bootstrap.sh) --ref v0.0.6
```

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/bootstrap.ps1))) -Ref v0.0.6
```
