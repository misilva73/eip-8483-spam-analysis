**Extra deadline misses ΔN_miss = N_H × share registering in the last Δ blocks (N_H = 1,000,000 unless stated; demand central, timeline 30/90)**

| C_H (ETH) | policy | W (ETH) | Δ (blocks) | Δ (h) | set by | misses, uniform | misses, late_rush | misses, uniform, N_H = 500,000 | misses, late_rush, N_H = 500,000 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | gas-only | 1,000 | 1.1e+03 | 3.68 | base-fee lockout | 852 | 1.53e+04 | 426 | 7.67e+03 |
| 0.002 | constant 0.0005 ETH | 1,000 | 1.59e+03 | 5.3 | base-fee lockout | 1.23e+03 | 2.21e+04 | 614 | 1.1e+04 |
| 0.002 | EIP-8483 | 1,000 | 1.24e+03 | 4.14 | base-fee lockout | 959 | 1.73e+04 | 480 | 8.64e+03 |
| 0.002 | gas-only | 5,000 | 5.52e+03 | 18.4 | base-fee lockout | 4.26e+03 | 7.67e+04 | 2.13e+03 | 3.84e+04 |
| 0.002 | constant 0.0005 ETH | 5,000 | 7.95e+03 | 26.5 | base-fee lockout | 6.14e+03 | 1.03e+05 | 3.07e+03 | 5.17e+04 |
| 0.002 | EIP-8483 | 5,000 | 6.22e+03 | 20.7 | base-fee lockout | 4.8e+03 | 8.64e+04 | 2.4e+03 | 4.32e+04 |
| 0.02 | gas-only | 1,000 | 82.6 | 0.275 | base-fee lockout | 63.8 | 1.15e+03 | 31.9 | 574 |
| 0.02 | constant 0.0005 ETH | 1,000 | 89.1 | 0.297 | base-fee lockout | 68.8 | 1.24e+03 | 34.4 | 619 |
| 0.02 | EIP-8483 | 1,000 | 94.3 | 0.314 | base-fee lockout | 72.8 | 1.31e+03 | 36.4 | 655 |
| 0.02 | gas-only | 5,000 | 455 | 1.52 | base-fee lockout | 351 | 6.32e+03 | 175 | 3.16e+03 |
| 0.02 | constant 0.0005 ETH | 5,000 | 488 | 1.63 | base-fee lockout | 377 | 6.78e+03 | 188 | 3.39e+03 |
| 0.02 | EIP-8483 | 5,000 | 511 | 1.7 | base-fee lockout | 394 | 7.09e+03 | 197 | 3.55e+03 |
| 0.2 | gas-only | 1,000 | 52.7 | 0.176 | deadline burst | 40.7 | 732 | 20.3 | 366 |
| 0.2 | constant 0.0005 ETH | 1,000 | 52.7 | 0.176 | deadline burst | 40.7 | 732 | 20.3 | 366 |
| 0.2 | EIP-8483 | 1,000 | 9.29 | 0.031 | dynamic-fee lockout | 7.17 | 129 | 3.59 | 64.5 |
| 0.2 | gas-only | 5,000 | 64.6 | 0.215 | deadline burst | 49.9 | 898 | 24.9 | 449 |
| 0.2 | constant 0.0005 ETH | 5,000 | 65.6 | 0.219 | deadline burst | 50.7 | 912 | 25.3 | 456 |
| 0.2 | EIP-8483 | 5,000 | 46.6 | 0.155 | dynamic-fee lockout | 36 | 648 | 18 | 324 |

Misses scale linearly with N_H. Uniform: half register before activation, half evenly after. Late rush: 10% in the last day, 30% in the last week. Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
