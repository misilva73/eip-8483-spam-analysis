# EIP-8483 spam analysis

How much can an attacker delay post-quantum key registrations under EIP-8483, and does the registration fee help? The analysis measures gas on the pinned contract bytecode, runs an aggregate Glamsterdam fee-market model under one family of attacks (ramp the base fee, then hold it, optionally filling blocks with junk registrations), and compares the EIP's constant 0.0005 ETH fee with charging only gas and with the earlier dynamic fee.

- [report/final_report.md](report/final_report.md): the findings.
- [report/ethresearch_post.md](report/ethresearch_post.md): draft ethresear.ch post.
- [MODEL.md](MODEL.md): the model.
- [inputs/README.md](inputs/README.md): the pinned inputs and their schemas.

## Steps

| Step | Script | Output |
| --- | --- | --- |
| 1a. Pin the EIP revisions and fork rules | `scripts/s1a_pin_protocol.py` | `inputs/eip8483_pin.json`, `inputs/contracts/` |
| 1b. Measure gas per registration on the EVM | `scripts/s1b_measure_gas.py` (in `.venv-evm`) | `inputs/registration_gas.json` |
| 1c. Glamsterdam demand inputs | `scripts/s1c_glamsterdam_inputs.py` | `inputs/demand_*`, `inputs/tip_distribution.csv` |
| 1d. Eligible-validator count | `scripts/s1d_validator_count.py` | `inputs/validators.json` |
| 1e. Block-model calibration | `scripts/s1e_block_calibration.py` | `inputs/references/glamsterdam_*` |
| 2. Scenarios | `scripts/s2_scenarios.py` | `inputs/scenarios.json` |
| 3. Exposure windows (block model) | `scripts/s3_windows.py` | `results/s3_*.csv` |
| 4. Answers, tables and figures | `scripts/s4_report.py` | `results/s4_*.csv`, `report/tables/`, `report/figures/` |

The code is in `eip8483/`: `inputs.py` (loader), `block_model.py` (fee market and hold runs), `windows.py` (attacks and exposure windows), `dynamic_fee.py`, `arrivals.py` and `answers.py`.

To reproduce: `bash run_all.sh` (steps 2–4 and tests from the committed inputs, about 6 minutes), or `bash run_all.sh --all` to also regenerate the inputs. Python 3.12. Step 1 downloads its sources, checks their SHA-256 and caches them in `data/` (pinned in `scripts/sources.py`):

- EIP-8483 from `ethereum/EIPs` at pinned commits.
- An `ethereum/execution-specs` snapshot at commit `a8fb5d46` ([release](https://github.com/misilva73/eip-8483-spam-analysis/releases/tag/execution-specs-a8fb5d46)); `scripts/evm/setup_evm_venv.sh` builds the EVM environment from it.
- The Glamsterdam simulator output, run `20260907T122124Z` ([release](https://github.com/misilva73/glamsterdam-gas-limit-sim/releases/tag/run-20260907T122124Z), about 400 MB).
- The eligible-validator count, from a public beacon node.
