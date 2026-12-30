#!/usr/bin/env bash
# ==============================================================================
# AgToosa Universal Installer
# Installs AgToosa cleanly on macOS and Linux with zero dependency conflicts.
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/sky2464/Agtoosa/main/install.sh | bash -s -- --onboard
#   OR inside repo: ./install.sh [--onboard]
# ==============================================================================

set -euo pipefail

ONBOARD=false
REF=""
DRY_RUN=false
while [ $# -gt 0 ]; do
    case "$1" in
        --onboard) ONBOARD=true ;;
        --ref) REF="${2:-}"; shift ;;
        --ref=*) REF="${1#--ref=}" ;;
        --dry-run) DRY_RUN=true ;;
        -h|--help)
            echo "Usage: install.sh [--ref vX.Y.Z] [--dry-run] [--onboard]"
            echo "  --ref      Install that release's wheel after checking its SHA-256 (default: newest main)."
            echo "  --dry-run  Check the release and print the plan; install nothing."
            echo "  --onboard  After installing, run 'agtoosa onboard' in the current directory."
            exit 0
            ;;
    esac
    shift
done
# DEV-325: releases are read over HTTPS; AGTOOSA_RELEASE_BASE may point at a local file:// copy for tests.
RELEASE_BASE="${AGTOOSA_RELEASE_BASE:-https://github.com/sky2464/Agtoosa/releases/download}"

REPO_URL="git+https://github.com/sky2464/Agtoosa.git"
INSTALL_DIR="$HOME/.local/bin"
mkdir -p "$INSTALL_DIR"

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

echo -e "   • Found Python: ${GREEN}$PYTHON_BIN ($VER)${RESET}"

# Determine package target (local repo or GitHub)
PKG_SPEC="$REPO_URL"
if [ -z "$REF" ] && [ -f "pyproject.toml" ] && grep -q 'name = "agtoosa"' pyproject.toml 2>/dev/null; then
    PKG_SPEC="$(pwd)"
    echo -e "   • Detected local repository: ${GREEN}$PKG_SPEC${RESET}"
else
    echo -e "   • Package source: ${GREEN}$PKG_SPEC${RESET}"
fi

# Pinned release (DEV-325): download the wheel, check its SHA-256, refuse anything else.
if [ -n "$REF" ]; then
    case "$REF" in
        v[0-9]*.[0-9]*.[0-9]*) ;;
        *) echo -e "${RED}❌ --ref must look like vX.Y.Z (got '$REF'). Nothing was installed.${RESET}"; exit 2 ;;
    esac
    case "$RELEASE_BASE" in
        https://*|file://*) ;;
        *) echo -e "${RED}❌ Releases are only read over HTTPS. Nothing was installed.${RESET}"; exit 2 ;;
    esac
    VERSION="${REF#v}"
    WHEEL="agtoosa-${VERSION}-py3-none-any.whl"
    WORK_DIR="$(mktemp -d)"
    trap 'rm -rf "$WORK_DIR"' EXIT
    URL="$RELEASE_BASE/$REF/$WHEEL"
    echo -e "   • Release: ${GREEN}$REF${RESET} ($URL)"
    if ! curl -fsSL --proto '=https,file' --max-time 120 -o "$WORK_DIR/$WHEEL" "$URL" 2>/dev/null; then
        echo -e "${RED}❌ No release $REF with $WHEEL was found. Nothing was installed.${RESET}"
        exit 3
    fi
    if ! curl -fsSL --proto '=https,file' --max-time 60 -o "$WORK_DIR/$WHEEL.sha256" "$URL.sha256" 2>/dev/null; then
        echo -e "${RED}❌ $REF has no $WHEEL.sha256 checksum. Nothing was installed.${RESET}"
        exit 4
    fi
    EXPECTED="$(awk 'NR==1 {print tolower($1)}' "$WORK_DIR/$WHEEL.sha256")"
    ACTUAL="$("$PYTHON_BIN" -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$WORK_DIR/$WHEEL")"
    if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
        echo -e "${RED}❌ Checksum mismatch for $WHEEL (expected ${EXPECTED:-none}, got $ACTUAL). Nothing was installed.${RESET}"
        exit 4
    fi
    echo -e "   • SHA-256 verified: ${GREEN}$ACTUAL${RESET}"
    PKG_SPEC="$WORK_DIR/$WHEEL"
fi

if [ "$DRY_RUN" = true ]; then
    if command -v uv >/dev/null 2>&1; then VIA="uv tool"; elif command -v pipx >/dev/null 2>&1; then VIA="pipx"; else VIA="venv (~/.agtoosa/venv)"; fi
    echo "Dry run: would install $PKG_SPEC via $VIA. Nothing was installed."
    exit 0
fi

# Clean up any existing broken symlinks or conflicting files safely
if [ -e "$INSTALL_DIR/agtoosa" ] || [ -L "$INSTALL_DIR/agtoosa" ]; then
    echo -e "   • Refreshing existing binary at $INSTALL_DIR/agtoosa"
    rm -f "$INSTALL_DIR/agtoosa"
fi

# 2. Preferred installation tool order: uv -> pipx -> isolated venv
INSTALLED_VIA=""

if command -v uv >/dev/null 2>&1; then
    echo -e "   • Installing via ${BOLD}uv tool${RESET} (fastest)..."
    uv tool install --force "$PKG_SPEC"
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
    "$VENV_DIR/bin/pip" install --quiet --upgrade "$PKG_SPEC"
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
