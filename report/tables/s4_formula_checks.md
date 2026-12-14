**Formula against block model on selected cases**

| check | demand | W (ETH) | formula (blocks) | model (blocks) | model / formula | note |
| --- | --- | --- | --- | --- | --- | --- |
| burst with demand, τ_A, behind higher-tipping ordinary work | central | 1,000 | 52.69 | 7.513 | 0.1426 | 105 blocks; regs in first block 874 |
| burst with demand, 99th-percentile tip (5.01 gwei), ahead of 99% of ordinary work | central | 1,000 | 52.69 | 47.77 | 0.9067 | 106 blocks; regs in first block 1526 |
| burst with demand, τ_A, behind higher-tipping ordinary work | central | 5,000 | 59.65 | 11.85 | 0.1987 | 118 blocks; regs in first block 874 |
| burst with demand, 99th-percentile tip (5.01 gwei), ahead of 99% of ordinary work | central | 5,000 | 59.65 | 54.47 | 0.9132 | 120 blocks; regs in first block 1526 |
| burst with demand, τ_A, behind higher-tipping ordinary work | low | 1,000 | 102.9 | 24.22 | 0.2354 | 197 blocks; regs in first block 1489 |
| burst with demand, 99th-percentile tip (5.01 gwei), ahead of 99% of ordinary work | low | 1,000 | 102.9 | 90.79 | 0.8824 | 199 blocks; regs in first block 1528 |
| burst with demand, τ_A, behind higher-tipping ordinary work | low | 5,000 | 109.9 | 29.23 | 0.2661 | 210 blocks; regs in first block 1489 |
| burst with demand, 99th-percentile tip (5.01 gwei), ahead of 99% of ordinary work | low | 5,000 | 109.9 | 98.06 | 0.8926 | 214 blocks; regs in first block 1528 |
| burst, no ordinary demand (L = 0) | central | 1,000 | 52.69 | 52.69 | 1 | burst blocks: model 106, formula 106 |
| base-fee lockout, no ordinary demand (L = 0) | central | 5,000 | 342.9 | 342.9 | 1 | ramp 95 vs 95 blocks, hold 13.897 vs 13.897 ETH/block |
| base-fee lockout with demand (gas-only) | central | 5,000 | 342.9 | 454.9 | 1.327 | static-demand indicative 430 blocks |
| base-fee lockout with demand (EIP-8483) | central | 5,000 | 383.6 | 510.5 | 1.331 | static-demand indicative 483 blocks |
| dynamic-fee lockout with demand | central | 5,000 | 482.2 | 485.2 | 1.006 |  |

Burst with demand: the attacker fills each block after ordinary work that tips more than it (τ_A: all but the lowest-tipping ~5–9%; 99th-percentile tip: all but 1%). No-demand rows set L = 0 and must reproduce the formula iteration. Burst rows give the queue delay only.
