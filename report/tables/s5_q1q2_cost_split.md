**Attacker cost split of the attack that sets Δ(W) (demand central, timeline 30/90)**

| C_H (ETH) | policy | W (ETH) | set by | base-fee burn (ETH) | tips (ETH) | registration fees (ETH) |
| --- | --- | --- | --- | --- | --- | --- |
| 0.002 | gas only | 1,000 | base-fee lockout | 1,000 | 0.01802 | 0 |
| 0.002 | gas only | 5,000 | base-fee lockout | 5,000 | 0.08336 | 0 |
| 0.02 | gas only | 1,000 | base-fee lockout | 1,000 | 0.003949 | 0 |
| 0.02 | gas only | 5,000 | base-fee lockout | 5,000 | 0.01047 | 0 |
| 0.2 | gas only | 1,000 | deadline burst | 891.6 | 0.004803 | 0 |
| 0.2 | gas only | 5,000 | deadline burst | 4,630 | 0.005437 | 0 |
| 0.002 | constant 0.0005 ETH | 1,000 | base-fee lockout | 1,000 | 0.0243 | 0 |
| 0.002 | constant 0.0005 ETH | 5,000 | base-fee lockout | 5,000 | 0.1151 | 0 |
| 0.02 | constant 0.0005 ETH | 1,000 | base-fee lockout | 1,000 | 0.004041 | 0 |
| 0.02 | constant 0.0005 ETH | 5,000 | base-fee lockout | 5,000 | 0.01101 | 0 |
| 0.2 | constant 0.0005 ETH | 1,000 | deadline burst | 891.6 | 0.004803 | 81.25 |
| 0.2 | constant 0.0005 ETH | 5,000 | deadline burst | 4,630 | 0.005437 | 91.98 |
| 0.002 | EIP-8483 | 1,000 | base-fee lockout | 1,000 | 0.01983 | 0 |
| 0.002 | EIP-8483 | 5,000 | base-fee lockout | 5,000 | 0.09256 | 0 |
| 0.02 | EIP-8483 | 1,000 | base-fee lockout | 1,000 | 0.004101 | 0 |
| 0.02 | EIP-8483 | 5,000 | base-fee lockout | 5,000 | 0.01136 | 0 |
| 0.2 | EIP-8483 | 1,000 | dynamic-fee lockout | 0.002457 | 0.7786 | 999.2 |
| 0.2 | EIP-8483 | 5,000 | dynamic-fee lockout | 0.07575 | 0.7791 | 4,999 |

The burst under the constant fee spends at most its last block's worth of budget unspent, so its split sums to slightly less than W. Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
