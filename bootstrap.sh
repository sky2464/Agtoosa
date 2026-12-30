#!/usr/bin/env bash
# AgToosa bootstrap (compatibility shim).
#
# Older docs install AgToosa with:
#   bash <(curl -fsSL https://raw.githubusercontent.com/sky2464/AgToosa/main/bootstrap.sh)
# That one-liner now installs the current AgToosa (this repository) through install.sh.
# --ref vX.Y.Z is passed on so the named release is installed (DEV-325); other legacy flags are ignored.
set -euo pipefail

PASS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --ref) PASS+=(--ref "${2:-}"); shift ;;
        --ref=*) PASS+=(--ref "${1#--ref=}") ;;
        --dry-run) PASS+=(--dry-run) ;;
    esac
    shift
done

INSTALLER_URL="${AGTOOSA_INSTALLER_URL:-https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh}"
if [ ${#PASS[@]} -gt 0 ]; then
    echo "ℹ️  Installing AgToosa ${PASS[*]}."
    curl -fsSL --proto '=https,file' "$INSTALLER_URL" | bash -s -- "${PASS[@]}"
else
    echo "ℹ️  Installing the current AgToosa."
    curl -fsSL --proto '=https,file' "$INSTALLER_URL" | bash
fi
