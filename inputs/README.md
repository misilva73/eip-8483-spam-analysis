# Pinned inputs

Small, committed files that steps 1 and 2 produce and step 3 reads. Each is written by one script in `scripts/`; rerun that script to regenerate it. Every file carries a `provenance` block (source, commit or snapshot date, script that produced it).

| File | Produced by | Contents |
| --- | --- | --- |
| `eip8483_pin.json` | `scripts/s1a_pin_protocol.py` | EIP revision, bytecode hashes, execution-specs commit, fork rules in force |
| `registration_gas.json` | `scripts/s1b_measure_gas.py` | gas per registration by storage case, block capacity, batching check |
| `demand_cases.csv` | `scripts/s1c_glamsterdam_inputs.py` | one row per Glamsterdam demand case: starting base fee, utilisation, regime |
| `demand_anchors.json` | `scripts/s1c_glamsterdam_inputs.py` | $E_0, S_0, P_0, N_B$, tips $\tau_A, \tau_H$, base-fee floor |
| `tip_distribution.csv` | `scripts/s1c_glamsterdam_inputs.py` | gas-weighted ordinary tip distribution (quantiles) |
| `validators.json` | `scripts/s1d_validator_count.py` | dated eligible-validator count and projected $N_H$ |
| `scenarios.json` | `scripts/s2_scenarios.py` | budgets, $C_H$ values with justification, $\Delta^*$ targets, timelines, arrival profiles, fee grid |

## Schemas

Units: gas in gas units, prices in gwei per gas, fees and budgets in ETH, durations in blocks (12 s) unless a key name says otherwise.

### `registration_gas.json`

```json
{
  "provenance": {"...": "..."},
  "cases": {
    "new_slots":            {"g_R": 0, "s_R": 0, "e_R": 0, "f_R": 0, "exec_gas_raw": 0, "description": "all 5 queue words written to empty slots (pre-activation, or queue past its high-water mark)"},
    "reused_slots":         {"g_R": 0, "s_R": 0, "e_R": 0, "f_R": 0, "exec_gas_raw": 0, "description": "queue words overwrite old non-zero data (after the first reset, below the high-water mark)"},
    "first_in_block_extra": {"g_R": 0, "s_R": 0, "e_R": 0, "f_R": 0, "exec_gas_raw": 0, "description": "extra cost of the first registration of a block, e.g. count slot written from zero"},
    "attacker_new_slots":    {"g_R": 0, "s_R": 0, "e_R": 0, "f_R": 0, "exec_gas_raw": 0, "nonzero_words": 0, "description": "cheapest junk request that still verifies, writing into empty slots: words the attacker can make zero are not new state"},
    "attacker_reused_slots": {"g_R": 0, "s_R": 0, "e_R": 0, "f_R": 0, "exec_gas_raw": 0, "nonzero_words": 0, "description": "cheapest junk request overwriting old data (after the first reset)"}
  },
  "attacker_word_analysis": {"word_0": "...", "word_1": "...", "word_2": "...", "word_3": "...", "word_4": "...", "min_nonzero_words": 0},
  "per_block_capacity": {"new_slots": 0, "reused_slots": 0},
  "margin_condition": {"T_G_over_M_R": 97656, "e_R_reused": 0, "holds": true},
  "batching": {"per_registration_saving_gas": 0, "material": false, "note": "..."},
  "notes": ["..."]
}
```

`g_R` is what the sender pays (`gas_used`), `s_R` the state-gas part, `e_R` what counts against the block's execution budget, `f_R` the calldata floor, `exec_gas_raw` the execution gas before the floor. The first three cases are what an honest registration (real BLS key, real PQ material) pays; the `attacker_*` cases are the cheapest request an attacker can submit that the contract still accepts. Attacks use the `attacker_*` cases for attacker costs and capacity, and the honest cases for honest costs (e.g. $C_H$ thresholds). `per_block_capacity` is $\lfloor G / \max(e_R, s_R) \rfloor$ including any first-in-block extra.

### `demand_cases.csv`

Columns: `case` (e.g. low, central, high), `L`, `epsilon`, `regime` (`near_target` or `floor`), `B0_gwei` (settled median base fee), `util_exec`, `util_state`, `util_max` (settled median utilisation as a fraction of $G$), `source` (file and column it came from).

### `demand_anchors.json`

Keys: `E0`, `S0` (gas per source block), `P0_gwei`, `N_B`, `tau_A_gwei`, `tau_H_gwei`, `base_fee_floor_gwei`, `H_blocks`, `r_min`, `r_max`, `provenance`.

### `tip_distribution.csv`

Columns: `quantile`, `tip_gwei` (gas-weighted).

### `validators.json`

Keys: `snapshot_date`, `snapshot_slot` or `epoch`, `eligible_validators`, `definition` (what counts as eligible), `N_H_central`, `N_H_projection_note`, `provenance`.

### `scenarios.json`

Keys:

- `budgets_eth`: list of attacker budgets (100 to 5,000 ETH, about 12 log-spaced points, including 100, 500, 1000, 5000).
- `C_H_eth`: `{"low": x, "central": y, "high": z}` spanning about 100x; `C_H_justification`: text.
- `lead_time_targets_blocks`: `{"1 hour": 300, "1 day": 7200, "1 week": 50400}`; `lead_time_central`: `"1 day"`.
- `timelines`: list of `{"name": "30/90", "deploy_to_activation_days": 30, "activation_to_deadline_days": 90, "central": true}`.
- `demand_cases`: list of case names from `demand_cases.csv`, with `demand_central`.
- `arrival_profiles`: list of `{"name": ..., "description": ..., "params": {...}}`, implemented in `eip8483/arrivals.py`.
- `F_const_reference_eth`: 0.0005; `F_const_grid_eth`: list of constant fees to sweep (0 to about 0.1 ETH, log-spaced).
- `N_H`: copied from `validators.json`.
