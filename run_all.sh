#!/usr/bin/env bash
# Reproduce the inputs, results and report (steps 1-4).
#
#   bash run_all.sh          # from the committed inputs/: scenarios (step 2), exposure windows (step 3),
#                            # answers, tables and figures (step 4), tests
#   bash run_all.sh --all    # also regenerate inputs/ from their sources (step 1)
#
# --all needs: ~/Documents/ef/EIPs and ~/Documents/ef/execution-specs (local clones, read only),
# ~/Documents/ef/Pricing/glamsterdam-gas-limit-sim with run 20260907T122124Z, uv, and network
# access to a public beacon node. Paths can be overridden, see each script's --help.
set -euo pipefail
cd "$(dirname "$0")"
export MPLCONFIGDIR="${MPLCONFIGDIR:-${TMPDIR:-/tmp}/mpl}"

[ -x .venv/bin/python ] || { python3.12 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
PY=.venv/bin/python

if [ "${1:-}" = "--all" ]; then
  echo "== step 1a: pin EIP-8483 revision, bytecode and fork rules"
  $PY scripts/s1a_pin_protocol.py
  echo "== step 1b: measure gas per registration on the execution-specs EVM"
  [ -x .venv-evm/bin/python ] || bash scripts/evm/setup_evm_venv.sh
  .venv-evm/bin/python scripts/s1b_measure_gas.py
  echo "== step 1c: Glamsterdam demand inputs"
  $PY scripts/s1c_glamsterdam_inputs.py
  echo "== step 1d: eligible-validator snapshot (pinned slot)"
  $PY scripts/s1d_validator_count.py --slot 15852928
  echo "== step 1e: block-model calibration from the Glamsterdam simulator"
  $PY scripts/s1e_block_calibration.py
fi

echo "== step 2: scenarios"
$PY scripts/s2_scenarios.py
echo "== step 3: exposure windows (block model, about 5 minutes)"
$PY scripts/s3_windows.py
echo "== step 4: answers, tables and figures"
$PY scripts/s4_report.py
echo "== tests"
$PY -m pytest -q
[ -x .venv-evm/bin/python ] && .venv-evm/bin/python -m pytest -q tests/test_dynamic_fee.py tests/test_registration_gas.py || true
