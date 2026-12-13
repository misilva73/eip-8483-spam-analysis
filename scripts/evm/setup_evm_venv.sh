#!/usr/bin/env bash
# Create .venv-evm (Python 3.12) with the execution-specs EIP-8483 branch installed.
# Usage, from the repo root:  bash scripts/evm/setup_evm_venv.sh
# Needs network access to pypi.org and files.pythonhosted.org, and uv (https://docs.astral.sh/uv/).
set -euo pipefail
ES_REPO="${ES_REPO:-$HOME/Documents/ef/execution-specs}"
ES_COMMIT="a8fb5d463ba3aee0d8df4f7838699997d0a04d60"   # origin/eips/bogota/eip-8483
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
VENV="$ROOT/.venv-evm"
SRC="$VENV/src/execution-specs-$ES_COMMIT"
export UV_CACHE_DIR="${UV_CACHE_DIR:-${TMPDIR:-/tmp}/uv-cache}"

[ -x "$VENV/bin/python" ] || python3.12 -m venv "$VENV"
mkdir -p "$SRC"
# Read-only extraction from the local clone (no checkout); git dotfiles are skipped.
git -C "$ES_REPO" archive "$ES_COMMIT" | tar -x -C "$SRC" --exclude=".git*"
uv pip install --python "$VENV/bin/python" "$SRC" pytest numpy matplotlib seaborn
echo "$ES_COMMIT" > "$VENV/ES_COMMIT"
echo "ok: $VENV ($ES_COMMIT)"
