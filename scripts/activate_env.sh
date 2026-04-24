#!/usr/bin/env bash
# Source this file to set all project-local env vars:
#   source scripts/activate_env.sh

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

export VIRTUAL_ENV="$REPO_ROOT/.venv"
export PATH="$VIRTUAL_ENV/Scripts:$PATH"

export TMPDIR="$REPO_ROOT/tmp"
export TEMP="$REPO_ROOT/tmp"
export TMP="$REPO_ROOT/tmp"

export PIP_CACHE_DIR="$REPO_ROOT/.pip_cache"
export MPLCONFIGDIR="$REPO_ROOT/.mpl_config"
export RUFF_CACHE_DIR="$REPO_ROOT/.ruff_cache"
export MYPY_CACHE_DIR="$REPO_ROOT/.mypy_cache"
export PYTEST_CACHE_DIR="$REPO_ROOT/.pytest_cache"

mkdir -p "$REPO_ROOT/tmp" \
         "$REPO_ROOT/.pip_cache" \
         "$REPO_ROOT/.mpl_config" \
         "$REPO_ROOT/.ruff_cache" \
         "$REPO_ROOT/.mypy_cache" \
         "$REPO_ROOT/.pytest_cache"

echo "Project env activated. Python: $(python --version 2>&1)"
echo "All caches/temp dirs rooted at: $REPO_ROOT"
