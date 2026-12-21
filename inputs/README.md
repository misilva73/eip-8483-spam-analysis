# Pinned inputs

Small, committed files that steps 1 and 2 produce and steps 3 and 4 read. Each is written by one script in `scripts/`; rerun that script to regenerate it. Every file carries a `provenance` block (source, commit or snapshot date, script). Step 1's downloaded sources are pinned by URL and SHA-256 in `scripts/sources.py`.

| File | Produced by | Contents |
| --- | --- | --- |
| `eip8483_pin.json` | `scripts/s1a_pin_protocol.py` | contract revisions (current `hegota-devnet-1` contract, dynamic-fee and constant-fee references), the leanXMSS verifier, bytecode hashes, execution-specs commit, fork rules |
| `contracts/*.hex` | `scripts/s1a_pin_protocol.py` | runtime bytecode of each pinned revision and of the leanXMSS verifier |
| `registration_gas.json` | `scripts/s1b_measure_gas.py` | gas per registration for each policy and storage case, measured on the execution-specs EVM |
| `demand_cases.csv` | `scripts/s1c_glamsterdam_inputs.py` | one row per Glamsterdam demand case: starting base fee, utilisation, regime |
| `demand_anchors.json` | `scripts/s1c_glamsterdam_inputs.py` | $E_0, S_0, P_0, N_B$, tips $\tau_A, \tau_H$, base-fee floor |
| `tip_distribution.csv` | `scripts/s1c_glamsterdam_inputs.py` | gas-weighted ordinary tip distribution (quantiles) |
| `validators.json` | `scripts/s1d_validator_count.py` | dated eligible-validator count |
| `references/glamsterdam_*` | `scripts/s1e_block_calibration.py` | block-model calibration: arrivals per unit demand, $\kappa$, headroom classes, tip curve |
| `references/adversarial-analysis_f7bab75.md` | copied | the EIP's own adversarial analysis, for cross-checks |
| `scenarios.json` | `scripts/s2_scenarios.py` | budgets, $C_H$ values with the miss costs behind them and justification, targets, timelines, share of validators registering before activation, fee grid and the periods it is also run at, pre-registration sweep |

## Schemas

Units: gas in gas units, prices in gwei per gas, fees and budgets in ETH, durations in blocks (12 s) unless a key name says otherwise.

### `registration_gas.json`

```json
{
  "provenance": {"script": "...", "execution_specs_commit": "...", "contract": "...", "bytecode_keccak256": "...", "verifier_keccak256": "..."},
  "units": "...",
  "cases": {"<case>": "description"},
  "policies": {
    "constant": {"<case>": {"g": 0, "s": 0, "e": 0}},
    "gas_only": {"<case>": {"g": 0, "s": 0, "e": 0}},
    "dynamic":  {"<case>": {"g": 0, "s": 0, "e": 0}}
  },
  "dynamic_overhead": {"honest_e": 0, "attacker_e": 0, "count_slot_state": 97920},
  "replays_per_transaction": {"n_max": 767, "ok": true}
}
```

`g` is what the sender pays, `s` the state-gas part, `e` what counts against the block's execution budget. Honest cases are signed 2,394-byte registrations sent one per transaction: `honest_new` (before activation, all five words new), `honest` (after activation, over an old record), `honest_first_queue_empty` (the usual post-activation case: alone in its block with the queue empty, so it re-creates the tail slot, and the count slot under the dynamic fee), `consolidation_first_queue_empty` (a 128-byte honest consolidation in the same position), `tail_extra` (and `first_extra` for the dynamic fee). Junk is the cheapest accepted request, a consolidation of 128 zero bytes: `attacker_new` (into empty slots), `attacker_own` (over the attacker's own identical records), `attacker_honest` (over honest registration records). Attacker cases are per replay through a relay contract, marginal over the transaction overhead. Gas-only is the current bytecode with the fee constant set to zero, called without value. The dynamic policy adds the measured overhead of the dynamic-fee bytecode to the constant-fee measurement: to the pre-refund execution gas, with the calldata floor re-applied, for honest requests, and to the marginal gas for junk.

### `demand_cases.csv`

Columns: `case`, `L`, `epsilon`, `regime` (`near_target` or `floor`), `B0_gwei` (settled median base fee), `util_exec`, `util_state`, `util_max`, `demand_multiplier`, `mean_tip_sim_gwei`, `source`.

### `demand_anchors.json`

Keys: `E0`, `S0`, `P0_gwei`, `N_B`, `tau_A_gwei`, `tau_H_gwei`, `base_fee_floor_gwei`, `H_blocks`, `r_min`, `r_max`, `provenance`.

### `scenarios.json`

Keys: `budgets_eth`; `C_H_eth` (`low`, `central`, `high`) with `C_H_central`, `C_H_justification` and `C_H_evidence` (`normal_registration_cost`; `miss_cost`, whose `lost_rewards_eth_by_balance` gives the $C_H$ values); `lead_time_targets_blocks` with `lead_time_central`; `timelines` (`deploy_to_activation_days`, `activation_to_deadline_days`, `central`); `demand_cases` with `demand_central`; `pre_activation_share` (0.5, the share of $N_H$ registering before activation: it sets the honest records junk can overwrite and weights the honest cost); `F_const_reference_eth` (0.0005) and `F_const_grid_eth`; `pre_registration_days` (deployment-to-activation periods of the pre-registration sweep, 7 to 60 days); `fee_sweep_pre_registration_days` (periods, each one of `pre_registration_days`, at which the constant-fee grid is also run: 14 days); `N_H`.
