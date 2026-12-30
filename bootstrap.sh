#!/usr/bin/env bash
# AgToosa bootstrap (compatibility shim).
#
# Older docs install AgToosa with:
#   bash <(curl -fsSL https://raw.githubusercontent.com/sky2464/AgToosa/main/bootstrap.sh)
# That one-liner now installs the current AgToosa (this repository) through
# install.sh. '--ref vX.Y.Z' is passed on, so it installs that release. Other
# flags meant for the legacy Bash generator (-- args) are ignored on purpose.
set -euo pipefail

INSTALLER_URL="https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh"
PINNED=false
REF=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --) break ;;
        --ref=*) PINNED=true; REF="${1#--ref=}" ;;
        --ref)
            PINNED=true
            if [ "$#" -gt 1 ]; then REF="$2"; shift; fi
            ;;
    esac
    shift
done

if [ "$PINNED" = true ]; then
    echo "ℹ️  Installing AgToosa $REF."
    curl -fsSL "$INSTALLER_URL" | bash -s -- --ref "$REF"
else
    echo "ℹ️  Installing the current AgToosa."
    curl -fsSL "$INSTALLER_URL" | bash
fi
