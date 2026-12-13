**Constant fees on the grid at which the base-fee lockout alone stays within each target (demand central)**

| C_H (ETH) | W (ETH) | F where base-fee lock ≤ 1 hour | F where base-fee lock ≤ 1 day | F where base-fee lock ≤ 1 week |
| --- | --- | --- | --- | --- |
| 0.002 | 500 | none | ≤ 0.0015 | ≤ 0.0015 |
| 0.002 | 1,000 | none | ≤ 0.0015 | ≤ 0.0015 |
| 0.002 | 5,000 | none | ≤ 0.0007 | ≤ 0.0015 |
| 0.02 | 500 | ≤ 0.015 | ≤ 0.015 | ≤ 0.015 |
| 0.02 | 1,000 | ≤ 0.015 | ≤ 0.015 | ≤ 0.015 |
| 0.02 | 5,000 | none | ≤ 0.015 | ≤ 0.015 |
| 0.2 | 500 | ≤ 0.1 | ≤ 0.1 | ≤ 0.1 |
| 0.2 | 1,000 | ≤ 0.1 | ≤ 0.1 | ≤ 0.1 |
| 0.2 | 5,000 | ≤ 0.1 | ≤ 0.1 | ≤ 0.1 |

"none": the base-fee lockout alone exceeds the target at every fee on the grid, so no constant fee meets it. Base-fee lockout grows with F, so the admissible set is always F ≤ some limit. 
