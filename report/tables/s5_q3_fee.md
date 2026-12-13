**Fee selection: smallest constant fee F* with Δ(W_p; F) ≤ Δ*, and the full feasible set (demand central, timeline 30/90, N_H = 1,000,000)**

| C_H (ETH) | Δ* | W_p (ETH) | F* (ETH) | feasible fees (ETH) | upper end set by | blocked by | Δ at F = 0 (h) | Δ at F* (h) | 0.0005 feasible | total honest cost at F* (ETH) | total honest fees at the upper end (ETH) | vs 0.0005 reference |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | 1 hour | 500 | – | none |  | base-fee lockout | 1.92 | – | no | – | – | – |
| 0.002 | 1 hour | 1,000 | – | none |  | base-fee lockout | 3.85 | – | no | – | – | – |
| 0.002 | 1 hour | 5,000 | – | none |  | base-fee lockout | 19.3 | – | no | – | – | – |
| 0.002 | 1 day | 500 | 0 | 0–0.0015 | pricing out |  | 1.92 | 1.92 | yes | 10.1 | 1.5e+03 | 0.0197 |
| 0.002 | 1 day | 1,000 | 0 | 0–0.0015 | pricing out |  | 3.85 | 3.85 | yes | 10.1 | 1.5e+03 | 0.0197 |
| 0.002 | 1 day | 5,000 | 0 | 0–0.0003 | target |  | 19.3 | 19.3 | no | 10.1 | 300 | 0.0197 |
| 0.002 | 1 week | 500 | 0 | 0–0.0015 | pricing out |  | 1.92 | 1.92 | yes | 10.1 | 1.5e+03 | 0.0197 |
| 0.002 | 1 week | 1,000 | 0 | 0–0.0015 | pricing out |  | 3.85 | 3.85 | yes | 10.1 | 1.5e+03 | 0.0197 |
| 0.002 | 1 week | 5,000 | 0 | 0–0.0015 | pricing out |  | 19.3 | 19.3 | yes | 10.1 | 1.5e+03 | 0.0197 |
| 0.02 | 1 hour | 500 | 0 | 0–0.015 | pricing out |  | 0.187 | 0.187 | yes | 10.1 | 1.5e+04 | 0.0197 |
| 0.02 | 1 hour | 1,000 | 0 | 0–0.01 | target |  | 0.289 | 0.289 | yes | 10.1 | 1e+04 | 0.0197 |
| 0.02 | 1 hour | 5,000 | – | none |  | base-fee lockout | 1.58 | – | no | – | – | – |
| 0.02 | 1 day | 500 | 0 | 0–0.015 | pricing out |  | 0.187 | 0.187 | yes | 10.1 | 1.5e+04 | 0.0197 |
| 0.02 | 1 day | 1,000 | 0 | 0–0.015 | pricing out |  | 0.289 | 0.289 | yes | 10.1 | 1.5e+04 | 0.0197 |
| 0.02 | 1 day | 5,000 | 0 | 0–0.015 | pricing out |  | 1.58 | 1.58 | yes | 10.1 | 1.5e+04 | 0.0197 |
| 0.02 | 1 week | 500 | 0 | 0–0.015 | pricing out |  | 0.187 | 0.187 | yes | 10.1 | 1.5e+04 | 0.0197 |
| 0.02 | 1 week | 1,000 | 0 | 0–0.015 | pricing out |  | 0.289 | 0.289 | yes | 10.1 | 1.5e+04 | 0.0197 |
| 0.02 | 1 week | 5,000 | 0 | 0–0.015 | pricing out |  | 1.58 | 1.58 | yes | 10.1 | 1.5e+04 | 0.0197 |
| 0.2 | 1 hour | 500 | 0 | 0–0.1 | grid end |  | 0.167 | 0.167 | yes | 10.1 | 1e+05 | 0.0197 |
| 0.2 | 1 hour | 1,000 | 0 | 0–0.1 | grid end |  | 0.176 | 0.176 | yes | 10.1 | 1e+05 | 0.0197 |
| 0.2 | 1 hour | 5,000 | 0 | 0–0.1 | grid end |  | 0.219 | 0.219 | yes | 10.1 | 1e+05 | 0.0197 |
| 0.2 | 1 day | 500 | 0 | 0–0.1 | grid end |  | 0.167 | 0.167 | yes | 10.1 | 1e+05 | 0.0197 |
| 0.2 | 1 day | 1,000 | 0 | 0–0.1 | grid end |  | 0.176 | 0.176 | yes | 10.1 | 1e+05 | 0.0197 |
| 0.2 | 1 day | 5,000 | 0 | 0–0.1 | grid end |  | 0.219 | 0.219 | yes | 10.1 | 1e+05 | 0.0197 |
| 0.2 | 1 week | 500 | 0 | 0–0.1 | grid end |  | 0.167 | 0.167 | yes | 10.1 | 1e+05 | 0.0197 |
| 0.2 | 1 week | 1,000 | 0 | 0–0.1 | grid end |  | 0.176 | 0.176 | yes | 10.1 | 1e+05 | 0.0197 |
| 0.2 | 1 week | 5,000 | 0 | 0–0.1 | grid end |  | 0.219 | 0.219 | yes | 10.1 | 1e+05 | 0.0197 |

Fees at or above C_H, or high enough that F plus gas exceeds C_H, price out the C_H population without an attack and are infeasible. Grid: 0 and 25 values from 1e-05 to 0.1 ETH. Total honest cost = N_H (F* + gas), gas 1e-05 ETH per registration (uniform profile); reference = N_H (0.0005 + gas) = 510 ETH. A feasible set that is not one interval is listed as several. Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
