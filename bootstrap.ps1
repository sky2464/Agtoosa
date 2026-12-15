# AgToosa bootstrap (compatibility shim).
# Older docs install AgToosa from .../sky2464/AgToosa/<ref>/bootstrap.ps1.
# That now installs the current AgToosa through install.ps1. Legacy parameters are ignored.
# The legacy Bash/PowerShell generator lives at https://github.com/sky2464/AgToosa-legacy
param([Parameter(ValueFromRemainingArguments = $true)] $Rest)
Write-Host "Installing the current AgToosa. Looking for the legacy generator? See https://github.com/sky2464/AgToosa-legacy"
Invoke-RestMethod https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.ps1 | Invoke-Expression
