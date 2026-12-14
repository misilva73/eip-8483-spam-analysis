**Sensitivity at W = 5,000 ETH: Δ by demand case (timeline 30/90) and misses by timeline (demand central, N_H = 1,000,000)**

| C_H (ETH) | policy | Δ (h), demand low | Δ (h), demand central | Δ (h), demand high | misses uniform, 30/90 | misses late_rush, 30/90 | misses uniform, 30/30 | misses late_rush, 30/30 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | gas-only | 15.6 (L) | 18.4 (L) | 28.6 (L) | 4.26e+03 | 7.67e+04 | 1.28e+04 | 7.67e+04 |
| 0.02 | gas-only | 1.37 (L) | 1.52 (L) | 1.9 (L) | 351 | 6.32e+03 | 1.05e+03 | 6.32e+03 |
| 0.2 | gas-only | 0.406 (b) | 0.215 (b) | 0.146 (b) | 49.9 | 898 | 150 | 898 |
| 0.002 | constant 0.0005 ETH | 22.1 (L) | 26.5 (L) | 43.6 (L) | 6.14e+03 | 1.03e+05 | 1.84e+04 | 1.03e+05 |
| 0.02 | constant 0.0005 ETH | 1.47 (L) | 1.63 (L) | 2.05 (L) | 377 | 6.78e+03 | 1.13e+03 | 6.78e+03 |
| 0.2 | constant 0.0005 ETH | 0.406 (b) | 0.219 (b) | 0.146 (b) | 50.7 | 912 | 152 | 912 |
| 0.002 | EIP-8483 | 17.5 (L) | 20.7 (L) | 32.8 (L) | 4.8e+03 | 8.64e+04 | 1.44e+04 | 8.64e+04 |
| 0.02 | EIP-8483 | 1.55 (D) | 1.7 (L) | 2.15 (L) | 394 | 7.09e+03 | 1.18e+03 | 7.09e+03 |
| 0.2 | EIP-8483 | 0.155 (D) | 0.155 (D) | 0.155 (D) | 36 | 648 | 108 | 648 |

The timeline does not change Δ, only how many register inside it. Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
