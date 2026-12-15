#!/usr/bin/env bash
# Create .venv-evm (Python 3.12) with the execution-specs EIP-8483 branch installed.
# Usage, from the repo root:  bash scripts/evm/setup_evm_venv.sh
# Needs network access to github.com (the pinned execution-specs tarball, see scripts/sources.py),
# pypi.org and files.pythonhosted.org, and uv (https://docs.astral.sh/uv/).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
VENV="$ROOT/.venv-evm"
export UV_CACHE_DIR="${UV_CACHE_DIR:-${TMPDIR:-/tmp}/uv-cache}"

TARBALL="$(python3 "$ROOT/scripts/sources.py" | tail -1)"   # downloads and checks it once
SRC="$VENV/src/$(basename "$TARBALL" .tar.gz)"

[ -x "$VENV/bin/python" ] || python3.12 -m venv "$VENV"
mkdir -p "$VENV/src"
tar -xzf "$TARBALL" -C "$VENV/src" --exclude=".git*"   # git dotfiles are not needed
uv pip install --python "$VENV/bin/python" "$SRC" pytest numpy matplotlib seaborn
echo "${SRC##*execution-specs-}" > "$VENV/ES_COMMIT"
echo "ok: $VENV (${SRC##*execution-specs-})"
