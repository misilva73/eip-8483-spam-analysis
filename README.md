# EIP-8483 spam analysis

How much can an attacker delay post-quantum key registrations under EIP-8483, and does the registration fee help? The analysis measures gas on the `hegota-devnet-1` contract bytecode (ethereum/sys-asm#62, implementing ethereum/EIPs#12927: registrations and PoP-less consolidations in one queue), runs an aggregate Glamsterdam fee-market model under one family of attacks (ramp the base fee, then hold it, optionally filling blocks with junk registrations, some of them pre-spammed before activation at a base fee the attacker chooses), and compares the EIP's constant 0.0005 ETH fee with charging only gas and with the earlier dynamic fee.

- [report/final_report.md](report/final_report.md): the findings.
- [MODEL.md](MODEL.md): the model.
- [inputs/README.md](inputs/README.md): the pinned inputs and their schemas.

## Steps

| Step | Script | Output |
| --- | --- | --- |
| 1a. Pin the contract bytecode and fork rules | `scripts/s1a_pin_protocol.py` | `inputs/eip8483_pin.json`, `inputs/contracts/` |
| 1b. Measure gas per registration on the EVM | `scripts/s1b_measure_gas.py` (in `.venv-evm`) | `inputs/registration_gas.json` |
| 1c. Glamsterdam demand inputs | `scripts/s1c_glamsterdam_inputs.py` | `inputs/demand_*`, `inputs/tip_distribution.csv` |
| 1d. Eligible-validator count | `scripts/s1d_validator_count.py` | `inputs/validators.json` |
| 1e. Block-model calibration | `scripts/s1e_block_calibration.py` | `inputs/references/glamsterdam_*` |
| 2. Scenarios | `scripts/s2_scenarios.py` | `inputs/scenarios.json` |
| 3. Exposure windows (block model) | `scripts/s3_windows.py` | `results/s3_*.csv` |
| 4. Answers, tables and figures | `scripts/s4_report.py` | `results/s4_*.csv`, `report/tables/`, `report/figures/` |

The code is in `eip8483/`: `inputs.py` (loader), `block_model.py` (fee market and hold runs), `windows.py` (attacks and exposure windows), `dynamic_fee.py` and `answers.py`.

To reproduce: `bash run_all.sh` (steps 2–4 and tests from the committed inputs; step 3 takes about 10 minutes and runs the demand cases in parallel processes), or `bash run_all.sh --all` to also regenerate the inputs. Python 3.12. Step 1 downloads its sources, checks their SHA-256 and caches them in `data/` (pinned in `scripts/sources.py`):

- An `ethereum/execution-specs` snapshot at commit `9f2d1177` (ethereum/execution-specs#4183, [release](https://github.com/misilva73/eip-8483-spam-analysis/releases/tag/execution-specs-9f2d1177)). It carries the `hegota-devnet-1` contract bytecode from ethereum/sys-asm#62 and the standalone leanXMSS verifier; `scripts/evm/setup_evm_venv.sh` builds the EVM environment from it.
- The leanXMSS reference signer, `evm/xmss.py` of `ethereum/lean-xmss` at `68163947`, which signs the honest registrations.
- Two earlier EIP-8483 revisions from `ethereum/EIPs`, whose bytecode gives the dynamic-fee comparison.
- The Glamsterdam simulator output, run `20260907T122124Z` ([release](https://github.com/misilva73/glamsterdam-gas-limit-sim/releases/tag/run-20260907T122124Z), about 400 MB).
- The eligible-validator count, from a public beacon node.
