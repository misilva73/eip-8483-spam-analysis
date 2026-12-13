**Sensitivity of the refined windows to the elasticity ε and the demand floor r_min (central demand level L = 1.5, timeline 30/90)**

Warm-up of each variant. ε = 0.1 and 0.3 start from the simulator's initial conditions and are compared with Glamsterdam's settled values for that cell (inputs/demand_grid.csv). The stress variants have no Glamsterdam cell: they start from the ε = 0.2 settled state, with the demand curve pivoted through it (P0' = P̄_s (m_s/L)^{1/ε}), so only the response to a price change differs.

| variant | regime (Glamsterdam) | B0 Glamsterdam (gwei) | B0 model (gwei) | binding usage / G, Glamsterdam | binding usage / G, model | demand multiplier, Glamsterdam | demand multiplier, model | price signal, Glamsterdam (gwei) | price signal, model (gwei) | pivot P0' (gwei) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ε = 0.1 (calibrated) | floor | 2.5e-08 | 3.8e-08 | 0.4135 | 0.4124 | 2.096 | 2.087 | 0.03571 | 0.03719 | – |
| ε = 0.2 (main) | near_target | 0.002133 | 0.002026 | 0.4973 | 0.5 | 2.537 | 2.531 | 0.07323 | 0.07406 | – |
| ε = 0.3 (calibrated) | near_target | 0.0257 | 0.02599 | 0.4968 | 0.5 | 2.536 | 2.531 | 0.176 | 0.1771 | – |
| ε = 0.5 (stress) | n/a (starts from the ε = 0.2 settled state) | – | 0.002026 | – | – | – | 2.531 | – | 0.07406 | 0.2109 |
| ε = 1.0 (stress) | n/a (starts from the ε = 0.2 settled state) | – | 0.002026 | – | – | – | 2.531 | – | 0.07406 | 0.125 |
| ε = 0.2, r_min = 0.01 | n/a (starts from the ε = 0.2 settled state) | – | 0.002026 | – | – | – | 2.531 | – | 0.07406 | 1.013 |
| ε = 1.0, r_min = 0.01 (stress) | n/a (starts from the ε = 0.2 settled state) | – | 0.002026 | – | – | – | 2.531 | – | 0.07406 | 0.125 |


**Refined exposure window Δ (hours)**: max of burst + price-out, base-fee lockout (model) and, for EIP-8483, dynamic-fee lockout (model). 'formula (step 3)' is the upper-bound hold, the very-elastic limit.

| C_H (ETH) | W (ETH) | policy | formula (step 3) | ε = 0.1 (calibrated) | ε = 0.2 (main) | ε = 0.3 (calibrated) | ε = 0.5 (stress) | ε = 1.0 (stress) | ε = 0.2, r_min = 0.01 | ε = 1.0, r_min = 0.01 (stress) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | 1,000 | gas only | 2.35 | 4.37 | 3.68 | 3.28 | 2.56 | 2.42 | 3.68 | 2.37 |
| 0.002 | 1,000 | constant 0.0005 ETH | 3.28 | 6.25 | 5.3 | 4.73 | 3.62 | 3.39 | 5.3 | 3.32 |
| 0.002 | 1,000 | EIP-8483 | 3.9 | 4.91 | 4.14 | 3.69 | 3.19 | 3.23 | 4.14 | 3.23 |
| 0.002 | 5,000 | gas only | 12 | 22 | 18.4 | 16.4 | 12.9 | 12.3 | 18.4 | 12 |
| 0.002 | 5,000 | constant 0.0005 ETH | 16.6 | 31.4 | 26.5 | 23.6 | 18.2 | 17.2 | 26.5 | 16.8 |
| 0.002 | 5,000 | EIP-8483 | 19.5 | 24.7 | 20.7 | 18.4 | 16 | 16.2 | 20.7 | 16.2 |
| 0.02 | 1,000 | gas only | 0.184 | 0.391 | 0.275 | 0.243 | 0.212 | 0.212 | 0.275 | 0.212 |
| 0.02 | 1,000 | constant 0.0005 ETH | 0.201 | 0.386 | 0.297 | 0.266 | 0.216 | 0.216 | 0.297 | 0.216 |
| 0.02 | 1,000 | EIP-8483 | 0.321 | 0.378 | 0.314 | 0.315 | 0.308 | 0.308 | 0.314 | 0.308 |
| 0.02 | 5,000 | gas only | 1.14 | 1.85 | 1.52 | 1.36 | 1.19 | 1.18 | 1.52 | 1.15 |
| 0.02 | 5,000 | constant 0.0005 ETH | 1.23 | 1.98 | 1.63 | 1.46 | 1.27 | 1.27 | 1.63 | 1.24 |
| 0.02 | 5,000 | EIP-8483 | 1.61 | 2.07 | 1.7 | 1.59 | 1.54 | 1.54 | 1.7 | 1.54 |


**Attack that sets the refined window** (L = base-fee lockout, D = dynamic-fee lockout, b = burst)

| C_H (ETH) | W (ETH) | policy | ε = 0.1 (calibrated) | ε = 0.2 (main) | ε = 0.3 (calibrated) | ε = 0.5 (stress) | ε = 1.0 (stress) | ε = 0.2, r_min = 0.01 | ε = 1.0, r_min = 0.01 (stress) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | 1,000 | gas only | L | L | L | L | L | L | L |
| 0.002 | 1,000 | constant 0.0005 ETH | L | L | L | L | L | L | L |
| 0.002 | 1,000 | EIP-8483 | L | L | L | D | D | L | D |
| 0.002 | 5,000 | gas only | L | L | L | L | L | L | L |
| 0.002 | 5,000 | constant 0.0005 ETH | L | L | L | L | L | L | L |
| 0.002 | 5,000 | EIP-8483 | L | L | L | D | D | L | D |
| 0.02 | 1,000 | gas only | b | L | L | b | b | L | b |
| 0.02 | 1,000 | constant 0.0005 ETH | b | L | L | b | b | L | b |
| 0.02 | 1,000 | EIP-8483 | L | L | D | D | D | L | D |
| 0.02 | 5,000 | gas only | L | L | L | L | L | L | L |
| 0.02 | 5,000 | constant 0.0005 ETH | L | L | L | L | L | L | L |
| 0.02 | 5,000 | EIP-8483 | L | L | D | D | D | L | D |


**Base-fee lockout: model window / formula window**

| C_H (ETH) | W (ETH) | policy | ε = 0.1 (calibrated) | ε = 0.2 (main) | ε = 0.3 (calibrated) | ε = 0.5 (stress) | ε = 1.0 (stress) | ε = 0.2, r_min = 0.01 | ε = 1.0, r_min = 0.01 (stress) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | 1,000 | gas only | 1.86 | 1.57 | 1.4 | 1.09 | 1.03 | 1.57 | 1.01 |
| 0.002 | 1,000 | constant 0.0005 ETH | 1.9 | 1.61 | 1.44 | 1.1 | 1.03 | 1.61 | 1.01 |
| 0.002 | 1,000 | EIP-8483 | 1.88 | 1.58 | 1.41 | 1.09 | 1.03 | 1.58 | 1.01 |
| 0.002 | 5,000 | gas only | 1.84 | 1.54 | 1.37 | 1.08 | 1.03 | 1.54 | 1.01 |
| 0.002 | 5,000 | constant 0.0005 ETH | 1.89 | 1.59 | 1.42 | 1.09 | 1.03 | 1.59 | 1.01 |
| 0.002 | 5,000 | EIP-8483 | 1.85 | 1.56 | 1.39 | 1.08 | 1.03 | 1.56 | 1.01 |
| 0.02 | 1,000 | gas only | 1.8 | 1.5 | 1.3 | 1.08 | 1.04 | 1.5 | 1.01 |
| 0.02 | 1,000 | constant 0.0005 ETH | 1.8 | 1.47 | 1.32 | 1.06 | 1.04 | 1.47 | 1.01 |
| 0.02 | 1,000 | EIP-8483 | 1.77 | 1.49 | 1.32 | 1.08 | 1.04 | 1.49 | 1.01 |
| 0.02 | 5,000 | gas only | 1.61 | 1.33 | 1.19 | 1.04 | 1.03 | 1.33 | 1.01 |
| 0.02 | 5,000 | constant 0.0005 ETH | 1.62 | 1.33 | 1.19 | 1.04 | 1.03 | 1.33 | 1.01 |
| 0.02 | 5,000 | EIP-8483 | 1.61 | 1.33 | 1.19 | 1.04 | 1.03 | 1.33 | 1.01 |


**Question 3 focus cases: feasible constant fees (grid of 26 fees, 0–0.1 ETH) by variant**

| variant | C_H (ETH) | target | W_p (ETH) | feasible constant fees (ETH) | 0.0005 ETH meets | differs from ε = 0.2 | verdict differs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ε = 0.1 (calibrated) | 0.002 | 1 hour | 500 | none | False | False | False |
| ε = 0.1 (calibrated) | 0.002 | 1 hour | 1,000 | none | False | False | False |
| ε = 0.1 (calibrated) | 0.002 | 1 hour | 3,000 | none | False | False | False |
| ε = 0.1 (calibrated) | 0.002 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.1 (calibrated) | 0.002 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.1 (calibrated) | 0.002 | 1 day | 5,000 | 0–7e-05 | False | True | False |
| ε = 0.1 (calibrated) | 0.02 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.1 (calibrated) | 0.02 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.2 (main) | 0.002 | 1 hour | 500 | none | False | False | False |
| ε = 0.2 (main) | 0.002 | 1 hour | 1,000 | none | False | False | False |
| ε = 0.2 (main) | 0.002 | 1 hour | 3,000 | none | False | False | False |
| ε = 0.2 (main) | 0.002 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.2 (main) | 0.002 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.2 (main) | 0.002 | 1 day | 5,000 | 0–0.0003 | False | False | False |
| ε = 0.2 (main) | 0.02 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.2 (main) | 0.02 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.3 (calibrated) | 0.002 | 1 hour | 500 | none | False | False | False |
| ε = 0.3 (calibrated) | 0.002 | 1 hour | 1,000 | none | False | False | False |
| ε = 0.3 (calibrated) | 0.002 | 1 hour | 3,000 | none | False | False | False |
| ε = 0.3 (calibrated) | 0.002 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.3 (calibrated) | 0.002 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.3 (calibrated) | 0.002 | 1 day | 5,000 | 0–0.0005 | True | True | True |
| ε = 0.3 (calibrated) | 0.02 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.3 (calibrated) | 0.02 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.5 (stress) | 0.002 | 1 hour | 500 | none | False | False | False |
| ε = 0.5 (stress) | 0.002 | 1 hour | 1,000 | none | False | False | False |
| ε = 0.5 (stress) | 0.002 | 1 hour | 3,000 | none | False | False | False |
| ε = 0.5 (stress) | 0.002 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.5 (stress) | 0.002 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.5 (stress) | 0.002 | 1 day | 5,000 | 0–0.0007 | True | True | True |
| ε = 0.5 (stress) | 0.02 | 1 hour | 4,000 | 0–0.0003 | False | True | True |
| ε = 0.5 (stress) | 0.02 | 1 hour | 5,000 | none | False | False | False |
| ε = 1.0 (stress) | 0.002 | 1 hour | 500 | none | False | False | False |
| ε = 1.0 (stress) | 0.002 | 1 hour | 1,000 | none | False | False | False |
| ε = 1.0 (stress) | 0.002 | 1 hour | 3,000 | none | False | False | False |
| ε = 1.0 (stress) | 0.002 | 1 hour | 4,000 | none | False | False | False |
| ε = 1.0 (stress) | 0.002 | 1 hour | 5,000 | none | False | False | False |
| ε = 1.0 (stress) | 0.002 | 1 day | 5,000 | 0–0.0007 | True | True | True |
| ε = 1.0 (stress) | 0.02 | 1 hour | 4,000 | 0–0.0003 | False | True | True |
| ε = 1.0 (stress) | 0.02 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.2, r_min = 0.01 | 0.002 | 1 hour | 500 | none | False | False | False |
| ε = 0.2, r_min = 0.01 | 0.002 | 1 hour | 1,000 | none | False | False | False |
| ε = 0.2, r_min = 0.01 | 0.002 | 1 hour | 3,000 | none | False | False | False |
| ε = 0.2, r_min = 0.01 | 0.002 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.2, r_min = 0.01 | 0.002 | 1 hour | 5,000 | none | False | False | False |
| ε = 0.2, r_min = 0.01 | 0.002 | 1 day | 5,000 | 0–0.0003 | False | False | False |
| ε = 0.2, r_min = 0.01 | 0.02 | 1 hour | 4,000 | none | False | False | False |
| ε = 0.2, r_min = 0.01 | 0.02 | 1 hour | 5,000 | none | False | False | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 hour | 500 | none | False | False | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 hour | 1,000 | none | False | False | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 hour | 3,000 | none | False | False | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 hour | 4,000 | none | False | False | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 hour | 5,000 | none | False | False | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 day | 5,000 | 0–0.0007 | True | True | True |
| ε = 1.0, r_min = 0.01 (stress) | 0.02 | 1 hour | 4,000 | 0–0.0007 | True | True | True |
| ε = 1.0, r_min = 0.01 (stress) | 0.02 | 1 hour | 5,000 | none | False | False | False |


**Every question 3 result that differs from ε = 0.2** (feasible-fee set or verdict; 'verdict differs' = 'none' changes, or the 0.0005 ETH reference changes from meeting to missing or back)

| variant | C_H (ETH) | target | W_p (ETH) | feasible constant fees (ETH) | 0.0005 ETH meets | differs from ε = 0.2 | verdict differs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ε = 0.1 (calibrated) | 0.002 | 1 day | 4,000 | 0–0.0003 | False | True | True |
| ε = 0.1 (calibrated) | 0.002 | 1 day | 5,000 | 0–7e-05 | False | True | False |
| ε = 0.1 (calibrated) | 0.02 | 1 hour | 3,000 | none | False | True | True |
| ε = 0.3 (calibrated) | 0.002 | 1 day | 3,000 | 0–0.001 | True | True | False |
| ε = 0.3 (calibrated) | 0.002 | 1 day | 4,000 | 0–0.0007 | True | True | False |
| ε = 0.3 (calibrated) | 0.002 | 1 day | 5,000 | 0–0.0005 | True | True | True |
| ε = 0.3 (calibrated) | 0.02 | 1 hour | 3,000 | 0–0.002 | True | True | False |
| ε = 0.5 (stress) | 0.002 | 1 day | 3,000 | 0–0.001 | True | True | False |
| ε = 0.5 (stress) | 0.002 | 1 day | 4,000 | 0–0.001 | True | True | False |
| ε = 0.5 (stress) | 0.002 | 1 day | 5,000 | 0–0.0007 | True | True | True |
| ε = 0.5 (stress) | 0.02 | 1 hour | 3,000 | 0–0.005 | True | True | False |
| ε = 0.5 (stress) | 0.02 | 1 hour | 4,000 | 0–0.0003 | False | True | True |
| ε = 1.0 (stress) | 0.002 | 1 day | 3,000 | 0–0.001 | True | True | False |
| ε = 1.0 (stress) | 0.002 | 1 day | 4,000 | 0–0.001 | True | True | False |
| ε = 1.0 (stress) | 0.002 | 1 day | 5,000 | 0–0.0007 | True | True | True |
| ε = 1.0 (stress) | 0.02 | 1 hour | 1,000 | 0–0.015 | True | True | False |
| ε = 1.0 (stress) | 0.02 | 1 hour | 3,000 | 0–0.005 | True | True | False |
| ε = 1.0 (stress) | 0.02 | 1 hour | 4,000 | 0–0.0003 | False | True | True |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 day | 3,000 | 0–0.001 | True | True | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 day | 4,000 | 0–0.001 | True | True | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.002 | 1 day | 5,000 | 0–0.0007 | True | True | True |
| ε = 1.0, r_min = 0.01 (stress) | 0.02 | 1 hour | 1,000 | 0–0.015 | True | True | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.02 | 1 hour | 3,000 | 0–0.005 | True | True | False |
| ε = 1.0, r_min = 0.01 (stress) | 0.02 | 1 hour | 4,000 | 0–0.0007 | True | True | True |


Full lists: results/s4_elasticity.csv, results/s4_elasticity_q3.csv, results/s4_elasticity_q3_intervals.csv. Script: scripts/s4_elasticity.py.
