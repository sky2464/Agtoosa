#!/usr/bin/env bash
# ==============================================================================
# AgToosa Universal Installer
# Installs AgToosa cleanly on macOS and Linux with zero dependency conflicts.
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --onboard
#   curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --ref v0.0.6
#   OR inside repo: ./install.sh [--onboard] [--ref vX.Y.Z] [--dry-run]
# ==============================================================================

set -euo pipefail

ONBOARD=false
DRY_RUN=false
PINNED=false
MAIN=false
REF=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --onboard) ONBOARD=true ;;
        --dry-run) DRY_RUN=true ;;
        --main) MAIN=true ;;
        --ref=*) PINNED=true; REF="${1#--ref=}" ;;
        --ref)
            PINNED=true
            if [ "$#" -gt 1 ]; then REF="$2"; shift; fi
            ;;
        -h|--help)
            echo "Usage: install.sh [--onboard] [--ref vX.Y.Z | --main] [--dry-run]"
            echo "  --onboard     After installing, run 'agtoosa onboard' in the current directory."
            echo "  --ref vX.Y.Z  Install that release after checking its SHA-256 (default: the newest release)."
            echo "  --main        Install the current main branch, which can hold unreleased changes."
            echo "  --dry-run     Show what would be installed and change nothing."
            exit 0
            ;;
    esac
    shift
done

REPO_URL="git+https://github.com/sky2464/Agtoosa.git"
LATEST_URL="https://github.com/sky2464/Agtoosa/releases/latest"
RELEASES_URL="https://github.com/sky2464/Agtoosa/releases/download"
INSTALL_DIR="$HOME/.local/bin"

BOLD="\033[1m"
GREEN="\033[32m"
YELLOW="\033[33m"
BLUE="\033[34m"
CYAN="\033[36m"
RED="\033[31m"
RESET="\033[0m"

echo -e "${BOLD}${BLUE}🚀 AgToosa Universal Installer${RESET}"
echo -e "   Checking environment...\n"

# 1. Check Python runtime (>= 3.11 required)
PYTHON_BIN=""
for cmd in python3 python python3.13 python3.12 python3.11; do
    if command -v "$cmd" >/dev/null 2>&1; then
        VER=$("$cmd" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null || true)
        MAJOR=$(echo "$VER" | cut -d. -f1)
        MINOR=$(echo "$VER" | cut -d. -f2)
        if [ "${MAJOR:-0}" -ge 3 ] && [ "${MINOR:-0}" -ge 11 ]; then
            PYTHON_BIN="$cmd"
            break
        fi
    fi
done

if [ -z "$PYTHON_BIN" ]; then
    echo -e "${RED}❌ Python 3.11 or higher is required.${RESET}"
    echo "   Please install Python 3.11+ via:"
    echo "     macOS: brew install python@3.12"
    echo "     Linux: sudo apt install python3 python3-venv"
    exit 1
fi

echo -e "   • Found Python: ${GREEN}$PYTHON_BIN ($VER)${RESET} (uv or pipx may run Agtoosa with another version)"

refuse() {
    echo -e "${RED}❌ $1${RESET}" >&2
    echo "   Nothing was installed or changed." >&2
    exit 1
}

# fetch_asset <url> <file> <message when the file does not exist>
fetch_asset() {
    local status=0
    curl -fsSL --proto '=https' --max-time 300 --max-filesize 104857600 -o "$2" "$1" || status=$?
    if [ "$status" -eq 22 ]; then refuse "$3"; fi
    if [ "$status" -ne 0 ]; then refuse "Could not download $1 (curl error $status)."; fi
}

# Without --ref or --main, outside a checkout: install the newest release (DEV-379).
IN_CHECKOUT=false
if [ -f "pyproject.toml" ] && grep -q 'name = "agtoosa"' pyproject.toml 2>/dev/null; then IN_CHECKOUT=true; fi
if [ "$PINNED" = true ] && [ "$MAIN" = true ]; then refuse "Use --ref or --main, not both."; fi
if [ "$PINNED" = false ] && [ "$MAIN" = false ] && [ "$IN_CHECKOUT" = false ]; then
    LATEST="$(curl -fsSL --proto '=https' --max-time 30 -o /dev/null -w '%{url_effective}' "$LATEST_URL")" \
        || refuse "Could not find the newest release. Try again, or name one with --ref vX.Y.Z."
    REF="${LATEST##*/}"
    PINNED=true
fi

# Determine package target (release, local repo or main)
PKG_SPEC="$REPO_URL"
if [ "$PINNED" = true ]; then
    VERSION="${REF#v}"
    if ! [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+((a|b|rc)[0-9]+)?$ ]]; then
        refuse "'$REF' is not a release. Use --ref vX.Y.Z, or leave --ref out to install the newest release."
    fi
    WHEEL="agtoosa-$VERSION-py3-none-any.whl"
    DOWNLOAD_DIR="$(mktemp -d)"
    trap 'rm -rf "$DOWNLOAD_DIR"' EXIT
    echo -e "   • Downloading release ${GREEN}v$VERSION${RESET}"
    fetch_asset "$RELEASES_URL/v$VERSION/$WHEEL" "$DOWNLOAD_DIR/$WHEEL" \
        "There is no release v$VERSION with a wheel. See https://github.com/sky2464/Agtoosa/releases"
    fetch_asset "$RELEASES_URL/v$VERSION/$WHEEL.sha256" "$DOWNLOAD_DIR/$WHEEL.sha256" \
        "Release v$VERSION has no checksum for $WHEEL, so it cannot be checked."
    EXPECTED="$(awk 'NR == 1 { print tolower($1) }' "$DOWNLOAD_DIR/$WHEEL.sha256" | tr -d '\r')"
    ACTUAL="$("$PYTHON_BIN" -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$DOWNLOAD_DIR/$WHEEL")"
    if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
        refuse "The checksum of $WHEEL does not match the one in release v$VERSION."
    fi
    echo -e "   • Checksum matches: $ACTUAL"
    # uv and pipx remember where a package came from, so the checked wheel is kept.
    PKG_SPEC="$HOME/.agtoosa/releases/$WHEEL"
    if [ "$DRY_RUN" = false ]; then
        mkdir -p "$HOME/.agtoosa/releases"
        mv -f "$DOWNLOAD_DIR/$WHEEL" "$PKG_SPEC"
    fi
elif [ "$IN_CHECKOUT" = true ] && [ "$MAIN" = false ]; then
    PKG_SPEC="$(pwd)"
    echo -e "   • Detected local repository: ${GREEN}$PKG_SPEC${RESET}"
else
    echo -e "   • Package source: ${GREEN}$PKG_SPEC${RESET} (main, may hold unreleased changes)"
fi

if [ "$DRY_RUN" = true ]; then
    if command -v uv >/dev/null 2>&1; then TOOL="uv tool"
    elif command -v pipx >/dev/null 2>&1; then TOOL="pipx"
    else TOOL="a virtual environment in ~/.agtoosa/venv"; fi
    echo ""
    echo "Dry run: would install $PKG_SPEC with $TOOL."
    if [ "$ONBOARD" = true ]; then echo "Dry run: would then run 'agtoosa onboard' in $(pwd)."; fi
    echo "Nothing was installed or changed."
    exit 0
fi

mkdir -p "$INSTALL_DIR"

# Clean up any existing broken symlinks or conflicting files safely
if [ -e "$INSTALL_DIR/agtoosa" ] || [ -L "$INSTALL_DIR/agtoosa" ]; then
    echo -e "   • Refreshing existing binary at $INSTALL_DIR/agtoosa"
    rm -f "$INSTALL_DIR/agtoosa"
fi

# 2. Preferred installation tool order: uv -> pipx -> isolated venv
INSTALLED_VIA=""
# A pinned release replaces an installed copy that has the same version number.
UV_PIN=""
PIP_PIN=""
if [ "$PINNED" = true ]; then
    UV_PIN="--reinstall"
    PIP_PIN="--force-reinstall"
fi

if command -v uv >/dev/null 2>&1; then
    echo -e "   • Installing via ${BOLD}uv tool${RESET} (fastest)..."
    uv tool install --force $UV_PIN "$PKG_SPEC"
    INSTALLED_VIA="uv"
elif command -v pipx >/dev/null 2>&1; then
    echo -e "   • Installing via ${BOLD}pipx${RESET}..."
    pipx install --force "$PKG_SPEC"
    INSTALLED_VIA="pipx"
else
    echo -e "   • Installing into isolated user environment (~/.agtoosa/venv)..."
    VENV_DIR="$HOME/.agtoosa/venv"
    mkdir -p "$HOME/.agtoosa"
    "$PYTHON_BIN" -m venv "$VENV_DIR"
    "$VENV_DIR/bin/python" -m pip install --quiet --upgrade pip
    "$VENV_DIR/bin/pip" install --quiet --upgrade $PIP_PIN "$PKG_SPEC"
    ln -sf "$VENV_DIR/bin/agtoosa" "$INSTALL_DIR/agtoosa"
    INSTALLED_VIA="venv"
fi

# 3. Verify PATH availability
echo ""
IN_PATH=false
if command -v agtoosa >/dev/null 2>&1; then
    IN_PATH=true
elif echo "$PATH" | tr ':' '\n' | grep -qx "$INSTALL_DIR"; then
    IN_PATH=true
fi

if [ "$IN_PATH" = false ]; then
    echo -e "${YELLOW}⚠️  Note: $INSTALL_DIR is not yet in your PATH.${RESET}"
    echo "   Add it to your shell configuration file (~/.zshrc or ~/.bashrc):"
    echo -e "     ${BOLD}export PATH=\"\$HOME/.local/bin:\$PATH\"${RESET}\n"
fi

# 4. Verify installation (prefer the freshly installed binary over any older one on PATH)
AGTOOSA_CMD="$INSTALL_DIR/agtoosa"
if [ ! -x "$AGTOOSA_CMD" ] && command -v agtoosa >/dev/null 2>&1; then
    AGTOOSA_CMD="$(command -v agtoosa)"
fi

echo -e "${BOLD}${GREEN}✅ AgToosa installed successfully!${RESET}"
# 'version' also names older or broken copies and how to remove them; it removes nothing.
"$AGTOOSA_CMD" version 2>/dev/null || true

ACTIVE_DIR="$(pwd)"
ACTIVE_NAME="$(basename "$ACTIVE_DIR")"

if [ "$ONBOARD" = true ]; then
    echo -e "\n${BOLD}${GREEN}🚀 Onboarding current directory:${RESET} ${BOLD}${CYAN}$ACTIVE_DIR${RESET}"
    ONBOARD_OK=false
    if command -v "$AGTOOSA_CMD" >/dev/null 2>&1; then
        "$AGTOOSA_CMD" onboard && ONBOARD_OK=true
    elif command -v agtoosa >/dev/null 2>&1; then
        agtoosa onboard && ONBOARD_OK=true
    elif command -v uv >/dev/null 2>&1; then
        uv tool run agtoosa onboard && ONBOARD_OK=true
    fi
    if [ "$ONBOARD_OK" = true ]; then
        echo -e "\n${BOLD}${GREEN}✨ Ready!${RESET} Try ${BOLD}agtoosa graph view --serve --open${RESET} to open Studio."
        echo ""
        exit 0
    fi
    echo -e "${YELLOW}⚠️  Could not run onboarding automatically. Run it manually:${RESET} ${BOLD}agtoosa onboard${RESET}"
fi

echo -e "\n${BOLD}${GREEN}🎯 Set up your repo in one command:${RESET} ${BOLD}${CYAN}$ACTIVE_DIR${RESET}"
if [ -f "$ACTIVE_DIR/.agtoosa/graph.db" ]; then
    echo -e "   ${GREEN}• Knowledge graph already indexed!${RESET}"
    echo -e "   1. Refresh setup:         ${BOLD}agtoosa onboard${RESET}  (agent rules, MCP config, graph)"
    echo -e "   2. Launch Visual Studio:  ${BOLD}agtoosa graph view --serve --open${RESET}"
    echo -e "   3. Architecture Review:   ${BOLD}agtoosa review${RESET}"
else
    echo -e "   ${BOLD}Run this in your project directory:${RESET}"
    echo -e "   ${BOLD}cd /path/to/your/repo && agtoosa onboard${RESET}"
    echo -e "   That creates context files, installs agent rules and hooks, writes .mcp.json"
    echo -e "   and builds .agtoosa/graph.db. Then open Studio:"
    echo -e "   ${BOLD}agtoosa graph view --serve --open${RESET}"
fi

echo ""
echo -e "   ${YELLOW}💡 Tip:${RESET} Install and set up in one line from a repo:"
echo -e "      ${BOLD}curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --onboard${RESET}"
echo ""
