#!/usr/bin/env bash
# AgToosa bootstrap (compatibility shim).
#
# Older docs install AgToosa with:
#   bash <(curl -fsSL https://raw.githubusercontent.com/sky2464/AgToosa/main/bootstrap.sh)
# That one-liner now installs the current AgToosa (this repository) through
# install.sh. Flags meant for the legacy Bash generator (--ref, -- args) are ignored.
# The legacy generator lives at https://github.com/sky2464/AgToosa-legacy
#   (brew install sky2464/agtoosa/agtoosa-legacy)
set -euo pipefail

# Arguments are accepted and ignored on purpose.

echo "ℹ️  Installing the current AgToosa. Looking for the legacy Bash generator? See https://github.com/sky2464/AgToosa-legacy"
curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
