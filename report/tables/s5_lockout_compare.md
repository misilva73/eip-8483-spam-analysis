**Base-fee against dynamic-fee lockout at the same C_H, both under the EIP-8483 contract (demand central)**

| C_H (ETH) | base-fee ramp (ETH) | dynamic-fee ramp (ETH) | ramp ratio | base-fee hold (ETH/block, upper bound) | dynamic-fee hold (ETH/block) | hold ratio | Δ base-fee (h) at 5,000 | Δ dynamic-fee (h) at 5,000 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | 20.38 | 0.003299 | 6,177 | 1.247 | 0.8542 | 1.459 | 20.73 | 20.55 |
| 0.02 | 209.6 | 0.31 | 676.3 | 12.49 | 10.37 | 1.204 | 1.702 | 1.617 |
| 0.2 | 2,028 | 3.454 | 587.1 | 124.9 | 107.9 | 1.158 | 0.108 | 0.1554 |

Δ columns use the block-model values where step 4 provides them, otherwise the formula (base-fee: a floor). Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
