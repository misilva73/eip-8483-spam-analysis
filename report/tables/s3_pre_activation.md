**Pre-activation backlog with the attacker gas case in the inputs: block space and a cost floor**

| timeline | policy | demand | possible per block | required per block | shortfall | entries needed | cost floor if space allowed (ETH) | Δ pre (blocks) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 30/90 | gas_only | low | 510 | 3,072 | 6.024 | 663,552,000 | 43.8 | 0 |
| 30/30 | gas_only | low | 510 | 1,024 | 2.008 | 221,184,000 | 14.6 | 0 |
| 30/90 | gas_only | central | 510 | 3,072 | 6.024 | 663,552,000 | 455.9 | 0 |
| 30/30 | gas_only | central | 510 | 1,024 | 2.008 | 221,184,000 | 152 | 0 |
| 30/90 | gas_only | high | 510 | 3,072 | 6.024 | 663,552,000 | 7.198e+04 | 0 |
| 30/30 | gas_only | high | 510 | 1,024 | 2.008 | 221,184,000 | 2.399e+04 | 0 |
| 30/90 | constant | low | 510 | 3,072 | 6.024 | 663,552,000 | 3.318e+05 | 0 |
| 30/30 | constant | low | 510 | 1,024 | 2.008 | 221,184,000 | 1.106e+05 | 0 |
| 30/90 | constant | central | 510 | 3,072 | 6.024 | 663,552,000 | 3.322e+05 | 0 |
| 30/30 | constant | central | 510 | 1,024 | 2.008 | 221,184,000 | 1.107e+05 | 0 |
| 30/90 | constant | high | 510 | 3,072 | 6.024 | 663,552,000 | 4.038e+05 | 0 |
| 30/30 | constant | high | 510 | 1,024 | 2.008 | 221,184,000 | 1.346e+05 | 0 |
| 30/90 | eip8483 | low | 510 | 3,072 | 6.024 | 663,552,000 | 3.318e+05 | 0 |
| 30/30 | eip8483 | low | 510 | 1,024 | 2.008 | 221,184,000 | 1.106e+05 | 0 |
| 30/90 | eip8483 | central | 510 | 3,072 | 6.024 | 663,552,000 | 3.322e+05 | 0 |
| 30/30 | eip8483 | central | 510 | 1,024 | 2.008 | 221,184,000 | 1.107e+05 | 0 |
| 30/90 | eip8483 | high | 510 | 3,072 | 6.024 | 663,552,000 | 4.038e+05 | 0 |
| 30/30 | eip8483 | high | 510 | 1,024 | 2.008 | 221,184,000 | 1.346e+05 | 0 |

Cost floor = entries needed × (g_R (B0 + τ_A) + F) + per-block extra; the true cost is higher because B_eq > B0. 
