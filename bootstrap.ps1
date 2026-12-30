# AgToosa bootstrap (compatibility shim).
# Older docs install AgToosa from .../sky2464/AgToosa/<ref>/bootstrap.ps1.
# That now installs the current AgToosa through install.ps1. -Ref vX.Y.Z is passed on so the named
# release is installed (DEV-325); other legacy parameters are ignored.
param(
    [string]$Ref = "",
    [switch]$DryRun,
    [Parameter(ValueFromRemainingArguments = $true)] $Rest
)
$InstallerUrl = if ($env:AGTOOSA_INSTALLER_URL) { $env:AGTOOSA_INSTALLER_URL } else { "https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1" }
if ($InstallerUrl.StartsWith("file://")) {
    $Script = Get-Content -LiteralPath ([System.Uri]$InstallerUrl).LocalPath -Raw
} else {
    $Script = Invoke-RestMethod $InstallerUrl
}
if ($Ref) { Write-Host "Installing AgToosa $Ref." } else { Write-Host "Installing the current AgToosa." }
& ([scriptblock]::Create($Script)) -Ref $Ref -DryRun:$DryRun
