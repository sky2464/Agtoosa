# AgToosa bootstrap (compatibility shim).
# Older docs install AgToosa from .../sky2464/AgToosa/<ref>/bootstrap.ps1.
# That now installs the current AgToosa through install.ps1. '-Ref vX.Y.Z' is passed on, so it
# installs that release. Other legacy parameters are ignored.
[CmdletBinding(PositionalBinding = $false)]
param(
    [string]$Ref,
    [Parameter(ValueFromRemainingArguments = $true)] $Rest
)
$Installer = [scriptblock]::Create((Invoke-RestMethod https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1))
if ($PSBoundParameters.ContainsKey("Ref")) {
    Write-Host "Installing AgToosa $Ref."
    & $Installer -Ref $Ref
} else {
    Write-Host "Installing the current AgToosa."
    & $Installer
}
