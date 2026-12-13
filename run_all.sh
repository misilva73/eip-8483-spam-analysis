#!/usr/bin/env bash
# Reproduce the reports (PLAN steps 1-6).
#
#   bash run_all.sh          # from the committed inputs/: scenarios (step 2), bounds (step 3),
#                            # block-model refinement and validation (steps 4, 6), answers (step 5), tests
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
  echo "== step 4 calibration: block-model calibration from the Glamsterdam simulator"
  $PY scripts/s4_calibration.py
fi

echo "== step 2: scenarios"
$PY scripts/s2_scenarios.py
echo "== step 3: bound each attack"
$PY scripts/s3_bounds.py --inputs-dir inputs
echo "== steps 4 and 6: refine with the block model, validate"
$PY scripts/s4_refine.py --inputs-dir inputs
$PY scripts/s4_elasticity.py
echo "== step 5: answers"
$PY scripts/s5_answers.py
echo "== final report figure: burst path"
$PY scripts/s7_final_figures.py
echo "== tests"
$PY -m pytest -q
[ -x .venv-evm/bin/python ] && .venv-evm/bin/python -m pytest -q tests/test_dynamic_fee.py tests/test_registration_gas.py || true
