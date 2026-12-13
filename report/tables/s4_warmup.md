**Warm-up without the attacker against Glamsterdam's settled values (blocks 3,000–7,199 of a 7,200-block run from the simulator's start: base fee 0.0847 gwei, gas limit ramping from 60M, price signal at P0)**

| quantity | low | central | high |
| --- | --- | --- | --- |
| case | low | central | high |
| regime | floor | near_target | near_target |
| B0 Glamsterdam (gwei) | 2e-08 | 0.002133 | 0.3723 |
| B0 model (gwei) | 3.3e-08 | 0.002026 | 0.3661 |
| model / Glamsterdam | 1.65 | 0.9501 | 0.9834 |
| Glamsterdam B0 p10–p90 (gwei) | 1.9e-08–2.2e-08 | 0.00135–0.00302 | 0.235–0.501 |
| binding usage / G, Glamsterdam (median max(E,S)) | 0.3865 | 0.4973 | 0.4972 |
| binding usage / G, model (κ-adjusted) | 0.3826 | 0.5 | 0.5 |
| mean exec / G, Glamsterdam | 0.3651 | 0.4728 | 0.473 |
| exec / G, model | 0.3615 | 0.4725 | 0.4725 |
| demand multiplier, Glamsterdam | 1.954 | 2.537 | 2.536 |
| demand multiplier, model | 1.937 | 2.531 | 2.531 |
| price signal, Glamsterdam (gwei) | 0.03554 | 0.07323 | 0.9436 |
| price signal, model (gwei) | 0.03716 | 0.07406 | 0.9524 |

Glamsterdam values are medians over 50 stochastic runs (demand_cases.csv; mean exec from the per-step files). The model is deterministic, so its median is its settled value. Binding usage: the model adds (κ − 1) × ordinary exec gas with κ = 1.058, the simulator's mean max(E,S)/mean E (inputs/references/glamsterdam_block_calibration.json). Low case: the integer EIP-1559 decrement is zero below 8T/(T − U) ≈ 34 wei, so the floor-regime base fee sticks where it first lands; the simulator's noise lands it lower.
