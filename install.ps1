# ==============================================================================
# AgToosa Universal Installer for Windows (PowerShell)
# Installs AgToosa cleanly on Windows with zero dependency conflicts.
# Usage:
#   irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Onboard
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Ref v0.0.6
#   OR inside repo: .\install.ps1 [-Onboard] [-Ref vX.Y.Z | -Main] [-DryRun]
# ==============================================================================

param(
    [switch]$Onboard,
    # Install this release after checking its SHA-256 (default: the newest release).
    [string]$Ref,
    # Install the current main branch, which can hold unreleased changes.
    [switch]$Main,
    # Show what would be installed and change nothing.
    [switch]$DryRun
)
$Pinned = $PSBoundParameters.ContainsKey("Ref")

$ErrorActionPreference = "Stop"
if ($env:AGTOOSA_ONBOARD -eq "1") { $Onboard = $true }

$RepoUrl = "git+https://github.com/sky2464/Agtoosa.git"
$LatestUrl = "https://api.github.com/repos/sky2464/Agtoosa/releases/latest"
$ReleasesUrl = "https://github.com/sky2464/Agtoosa/releases/download"
$InstallDir = Join-Path $HOME ".local\bin"

Write-Host ""
Write-Host "🚀 AgToosa Universal Installer (Windows)" -ForegroundColor Cyan
Write-Host "   Checking environment..."
Write-Host ""

# 1. Locate compatible Python runtime (>= 3.11 required)
$PythonCmd = $null
$CandidateCmds = @("py", "python", "python3")

foreach ($cmd in $CandidateCmds) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) {
        try {
            $verOutput = & $cmd -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($verOutput) {
                $parts = $verOutput.Trim().Split(".")
                $major = [int]$parts[0]
                $minor = [int]$parts[1]
                if ($major -ge 3 -and $minor -ge 11) {
                    $PythonCmd = $cmd
                    $PythonVer = "$major.$minor"
                    break
                }
            }
        } catch {}
    }
}

if (-not $PythonCmd) {
    Write-Host "❌ Python 3.11 or higher is required." -ForegroundColor Red
    Write-Host "   Please install Python 3.11+ from https://www.python.org/downloads/windows/"
    Write-Host "   or via winget: winget install Python.Python.3.12"
    exit 1
}

Write-Host "   • Found Python: $PythonCmd ($PythonVer) (uv or pipx may run Agtoosa with another version)" -ForegroundColor Green

# Errors are thrown, not 'exit': exit would close the window of a one-line install.
function Get-ReleaseAsset($Url, $File, $MissingMessage) {
    $ProgressPreference = "SilentlyContinue"
    try {
        Invoke-WebRequest -Uri $Url -OutFile $File -UseBasicParsing -TimeoutSec 300
    } catch {
        $response = $_.Exception.Response
        if ($response -and [int]$response.StatusCode -eq 404) {
            throw "$MissingMessage Nothing was installed or changed."
        }
        throw "Could not download ${Url}: $($_.Exception.Message) Nothing was installed or changed."
    }
}

# Without -Ref or -Main, outside a checkout: install the newest release (DEV-379).
$InCheckout = (Test-Path "pyproject.toml") -and ((Get-Content "pyproject.toml" -Raw) -match 'name\s*=\s*"agtoosa"')
if ($Pinned -and $Main) { throw "Use -Ref or -Main, not both. Nothing was installed or changed." }
if (-not $Pinned -and -not $Main -and -not $InCheckout) {
    try { $Ref = (Invoke-RestMethod -Uri $LatestUrl).tag_name } catch { $Ref = "" }
    if (-not $Ref) { throw "Could not find the newest release. Try again, or name one with -Ref vX.Y.Z. Nothing was installed or changed." }
    $Pinned = $true
}

# Determine package target (release, local repo or main)
$PkgSpec = $RepoUrl
if ($Pinned) {
    $Version = $Ref -replace "^v", ""
    if ($Version -notmatch "^[0-9]+\.[0-9]+\.[0-9]+((a|b|rc)[0-9]+)?$") {
        throw "'$Ref' is not a release. Use -Ref vX.Y.Z, or leave -Ref out to install the newest release. Nothing was installed or changed."
    }
    $Wheel = "agtoosa-$Version-py3-none-any.whl"
    $DownloadDir = Join-Path ([System.IO.Path]::GetTempPath()) ("agtoosa-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $DownloadDir -Force | Out-Null
    try {
        $WheelFile = Join-Path $DownloadDir $Wheel
        Write-Host "   • Downloading release v$Version" -ForegroundColor Green
        Get-ReleaseAsset "$ReleasesUrl/v$Version/$Wheel" $WheelFile "There is no release v$Version with a wheel. See https://github.com/sky2464/Agtoosa/releases."
        Get-ReleaseAsset "$ReleasesUrl/v$Version/$Wheel.sha256" "$WheelFile.sha256" "Release v$Version has no checksum for $Wheel, so it cannot be checked."
        $Expected = ("" + (Get-Content "$WheelFile.sha256" -Raw)).Trim().Split()[0]
        $Actual = (Get-FileHash -Algorithm SHA256 -Path $WheelFile).Hash
        if (-not $Expected -or $Expected -ne $Actual) {
            throw "The checksum of $Wheel does not match the one in release v$Version. Nothing was installed or changed."
        }
        Write-Host "   • Checksum matches: $($Actual.ToLower())"
        # uv and pipx remember where a package came from, so the checked wheel is kept.
        $KeepDir = Join-Path (Join-Path $HOME ".agtoosa") "releases"
        $PkgSpec = Join-Path $KeepDir $Wheel
        if (-not $DryRun) {
            New-Item -ItemType Directory -Path $KeepDir -Force | Out-Null
            Move-Item -Path $WheelFile -Destination $PkgSpec -Force
        }
    } finally {
        Remove-Item -Path $DownloadDir -Recurse -Force -ErrorAction SilentlyContinue
    }
} elseif ($InCheckout -and -not $Main) {
    $PkgSpec = (Get-Location).Path
    Write-Host "   • Detected local repository: $PkgSpec" -ForegroundColor Green
} else {
    Write-Host "   • Package source: $PkgSpec (main, may hold unreleased changes)" -ForegroundColor Green
}

if ($DryRun) {
    if (Get-Command "uv" -ErrorAction SilentlyContinue) { $Tool = "uv tool" }
    elseif (Get-Command "pipx" -ErrorAction SilentlyContinue) { $Tool = "pipx" }
    else { $Tool = "a virtual environment in ~\.agtoosa\venv" }
    Write-Host ""
    Write-Host "Dry run: would install $PkgSpec with $Tool."
    if ($Onboard) { Write-Host "Dry run: would then run 'agtoosa onboard' in $(Get-Location)." }
    Write-Host "Nothing was installed or changed."
    return
}

if (-not (Test-Path $InstallDir)) {
    New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
}

# 2. Installation order: uv -> pipx -> isolated venv
$InstalledVia = ""
# A pinned release replaces an installed copy that has the same version number.
$UvPin = @()
$PipPin = @()
if ($Pinned) {
    $UvPin = @("--reinstall")
    $PipPin = @("--force-reinstall")
}

if (Get-Command "uv" -ErrorAction SilentlyContinue) {
    Write-Host "   • Installing via uv tool (fastest)..." -ForegroundColor Cyan
    & uv tool install --force @UvPin "$PkgSpec"
    $InstalledVia = "uv"
} elseif (Get-Command "pipx" -ErrorAction SilentlyContinue) {
    Write-Host "   • Installing via pipx..." -ForegroundColor Cyan
    & pipx install --force "$PkgSpec"
    $InstalledVia = "pipx"
} else {
    Write-Host "   • Installing into isolated user environment ($HOME\.agtoosa\venv)..." -ForegroundColor Cyan
    $VenvDir = Join-Path $HOME ".agtoosa\venv"
    if (-not (Test-Path (Join-Path $HOME ".agtoosa"))) {
        New-Item -ItemType Directory -Path (Join-Path $HOME ".agtoosa") -Force | Out-Null
    }
    & $PythonCmd -m venv "$VenvDir"
    $VenvPython = Join-Path $VenvDir "Scripts\python.exe"
    $VenvPip = Join-Path $VenvDir "Scripts\pip.exe"
    & $VenvPython -m pip install --quiet --upgrade pip
    & $VenvPip install --quiet --upgrade @PipPin "$PkgSpec"

    # Create agtoosa.cmd in ~/.local/bin
    $BatchWrapper = Join-Path $InstallDir "agtoosa.cmd"
    $VenvAgtoosa = Join-Path $VenvDir "Scripts\agtoosa.exe"
    Set-Content -Path $BatchWrapper -Value "@echo off`r`n`"$VenvAgtoosa`" %*"
    $InstalledVia = "venv"
}

if ($Pinned -and $LASTEXITCODE) {
    throw "Installing $PkgSpec failed (exit code $LASTEXITCODE)."
}

# 3. Verify PATH availability
Write-Host ""
$InPath = $false
if (Get-Command "agtoosa" -ErrorAction SilentlyContinue) {
    $InPath = $true
} else {
    $EnvPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
    if ($EnvPath -like "*$InstallDir*") {
        $InPath = $true
    }
}

if (-not $InPath) {
    Write-Host "⚠️  Note: $InstallDir is not yet in your PATH." -ForegroundColor Yellow
    Write-Host "   To add it permanently for your user, run:"
    Write-Host "     [Environment]::SetEnvironmentVariable('Path', [Environment]::GetEnvironmentVariable('Path', 'User') + ';$InstallDir', 'User')" -ForegroundColor Cyan
    Write-Host ""
}

Write-Host "═══════════════════════════════════════════════════════════════════════════" -ForegroundColor Green
Write-Host "✅ AgToosa installed successfully via $InstalledVia!" -ForegroundColor Green
Write-Host "═══════════════════════════════════════════════════════════════════════════" -ForegroundColor Green
Write-Host ""

# 4. Show the installed version. It also names older or broken copies and how to remove them.
# Only Windows can run a .cmd file: macOS and Linux would open it in an editor instead.
$InstalledNames = @("agtoosa")
if ($env:OS -eq "Windows_NT") { $InstalledNames = @("agtoosa.exe", "agtoosa.cmd") }
foreach ($name in $InstalledNames) {
    $installed = Join-Path $InstallDir $name
    if (Test-Path $installed) {
        try { & $installed version } catch {}
        Write-Host ""
        break
    }
}

if ($Onboard) {
    Write-Host "🚀 Onboarding current directory: $(Get-Location)" -ForegroundColor Cyan
    $AgtoosaCmd = $null
    foreach ($name in ($InstalledNames + "agtoosa")) {
        $candidate = Join-Path $InstallDir $name
        if (Test-Path $candidate) { $AgtoosaCmd = $candidate; break }
    }
    if (-not $AgtoosaCmd -and (Get-Command "agtoosa" -ErrorAction SilentlyContinue)) {
        $AgtoosaCmd = "agtoosa"
    }
    if ($AgtoosaCmd) {
        & $AgtoosaCmd onboard
        if ($LASTEXITCODE -eq 0) {
            Write-Host ""
            Write-Host "✨ Ready! Try: agtoosa graph view --serve --open" -ForegroundColor Green
            Write-Host ""
            exit 0
        }
    }
    Write-Host "⚠️  Could not run onboarding automatically. Run it manually: agtoosa onboard" -ForegroundColor Yellow
}

Write-Host "🚀 Set up your repo in one command:"
Write-Host "   1. cd C:\path\to\your\repo"
Write-Host "   2. agtoosa onboard               # Context, agent rules, hooks, .mcp.json and graph"
Write-Host "   3. agtoosa graph view --serve    # Launch Studio in default browser"
Write-Host ""
Write-Host "   One line install + setup (PowerShell, inside your repo):"
Write-Host "   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Onboard"
Write-Host ""
Write-Host "   Re-run agtoosa onboard in any new or existing repo; it never overwrites your files."
Write-Host ""
