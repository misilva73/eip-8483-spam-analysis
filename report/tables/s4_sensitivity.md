**Base-fee lockout window (blocks) under other demand-response settings, gas only, central demand**

| C_H (ETH) | W (ETH) | upper bound (formula) | static demand (step 3 indicative) | H = 200, κ fitted (main) | H = 1 (instant response) | H = 1,000 (slow response) | κ = 1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | 1,000 | 704.2 | 1,035 | 1,104 | 1,085 | 1,179 | 1,072 |
| 0.002 | 5,000 | 3,587 | 5,271 | 5,525 | 5,506 | 5,604 | 5,366 |
| 0.02 | 1,000 | 55.08 | 69 | 82.65 | 74.6 | 95.04 | 80.24 |
| 0.02 | 5,000 | 342.9 | 429.6 | 454.9 | 444.2 | 486.3 | 446.6 |

H = price-signal span in blocks (Glamsterdam 200). H = 1 means users respond within a block, which is the static-demand case; κ = 1 drops the stochastic-mix adjustment. Upper bound = step 3 formula (no ordinary gas at all).
