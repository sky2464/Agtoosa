# ==============================================================================
# AgToosa Universal Installer for Windows (PowerShell)
# Installs AgToosa cleanly on Windows with zero dependency conflicts.
# Usage:
#   irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | iex
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))) -Onboard
#   OR inside repo: .\install.ps1 [-Onboard]
# ==============================================================================

param(
    [switch]$Onboard,
    [string]$Ref = "",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
if ($env:AGTOOSA_ONBOARD -eq "1") { $Onboard = $true }
if (-not $Ref -and $env:AGTOOSA_REF) { $Ref = $env:AGTOOSA_REF }
# DEV-325: releases are read over HTTPS; AGTOOSA_RELEASE_BASE may point at a local file:// copy for tests.
$ReleaseBase = if ($env:AGTOOSA_RELEASE_BASE) { $env:AGTOOSA_RELEASE_BASE } else { "https://github.com/sky2464/Agtoosa/releases/download" }

function Get-ReleaseFile([string]$Url, [string]$Dest) {
    try {
        if ($Url.StartsWith("file://")) {
            Copy-Item -LiteralPath ([System.Uri]$Url).LocalPath -Destination $Dest -ErrorAction Stop
        } else {
            Invoke-WebRequest -Uri $Url -OutFile $Dest -UseBasicParsing -TimeoutSec 120 -ErrorAction Stop | Out-Null
        }
        return $true
    } catch { return $false }
}

$RepoUrl = "git+https://github.com/sky2464/Agtoosa.git"
$InstallDir = Join-Path $HOME ".local\bin"

if (-not (Test-Path $InstallDir)) {
    New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
}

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

Write-Host "   • Found Python: $PythonCmd ($PythonVer)" -ForegroundColor Green

# Determine package target (local repo or GitHub)
$PkgSpec = $RepoUrl
if (-not $Ref -and (Test-Path "pyproject.toml")) {
    $tomlContent = Get-Content "pyproject.toml" -Raw
    if ($tomlContent -match 'name\s*=\s*"agtoosa"') {
        $PkgSpec = (Get-Location).Path
        Write-Host "   • Detected local repository: $PkgSpec" -ForegroundColor Green
    }
} else {
    Write-Host "   • Package source: $PkgSpec" -ForegroundColor Green
}

# Pinned release (DEV-325): download the wheel, check its SHA-256, refuse anything else.
if ($Ref) {
    if ($Ref -notmatch '^v\d+\.\d+\.\d+') {
        Write-Host "❌ -Ref must look like vX.Y.Z (got '$Ref'). Nothing was installed." -ForegroundColor Red
        exit 2
    }
    if (-not ($ReleaseBase.StartsWith("https://") -or $ReleaseBase.StartsWith("file://"))) {
        Write-Host "❌ Releases are only read over HTTPS. Nothing was installed." -ForegroundColor Red
        exit 2
    }
    $Version = $Ref.Substring(1)
    $Wheel = "agtoosa-$Version-py3-none-any.whl"
    $WorkDir = Join-Path ([System.IO.Path]::GetTempPath()) ("agtoosa-" + [System.Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $WorkDir -Force | Out-Null
    $Url = "$ReleaseBase/$Ref/$Wheel"
    Write-Host "   • Release: $Ref ($Url)" -ForegroundColor Green
    $WheelPath = Join-Path $WorkDir $Wheel
    if (-not (Get-ReleaseFile $Url $WheelPath)) {
        Write-Host "❌ No release $Ref with $Wheel was found. Nothing was installed." -ForegroundColor Red
        exit 3
    }
    $SumPath = "$WheelPath.sha256"
    if (-not (Get-ReleaseFile "$Url.sha256" $SumPath)) {
        Write-Host "❌ $Ref has no $Wheel.sha256 checksum. Nothing was installed." -ForegroundColor Red
        exit 4
    }
    $Expected = ((Get-Content -LiteralPath $SumPath -TotalCount 1) -split '\s+')[0].ToLower()
    $Actual = (Get-FileHash -LiteralPath $WheelPath -Algorithm SHA256).Hash.ToLower()
    if (-not $Expected -or $Expected -ne $Actual) {
        Write-Host "❌ Checksum mismatch for $Wheel (expected $Expected, got $Actual). Nothing was installed." -ForegroundColor Red
        exit 4
    }
    Write-Host "   • SHA-256 verified: $Actual" -ForegroundColor Green
    $PkgSpec = $WheelPath
}

if ($DryRun) {
    $Via = if (Get-Command "uv" -ErrorAction SilentlyContinue) { "uv tool" } elseif (Get-Command "pipx" -ErrorAction SilentlyContinue) { "pipx" } else { "venv ($HOME\.agtoosa\venv)" }
    Write-Host "Dry run: would install $PkgSpec via $Via. Nothing was installed."
    exit 0
}

# 2. Installation order: uv -> pipx -> isolated venv
$InstalledVia = ""

if (Get-Command "uv" -ErrorAction SilentlyContinue) {
    Write-Host "   • Installing via uv tool (fastest)..." -ForegroundColor Cyan
    & uv tool install --force "$PkgSpec"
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
    & $VenvPip install --quiet --upgrade "$PkgSpec"

    # Create agtoosa.cmd in ~/.local/bin
    $BatchWrapper = Join-Path $InstallDir "agtoosa.cmd"
    $VenvAgtoosa = Join-Path $VenvDir "Scripts\agtoosa.exe"
    Set-Content -Path $BatchWrapper -Value "@echo off`r`n`"$VenvAgtoosa`" %*"
    $InstalledVia = "venv"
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
foreach ($name in @("agtoosa.exe", "agtoosa.cmd")) {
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
    foreach ($name in @("agtoosa.exe", "agtoosa.cmd", "agtoosa")) {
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
