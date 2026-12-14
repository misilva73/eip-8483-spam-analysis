**How each fee changes each attack (W = 5,000 ETH, C_H = 0.02 ETH, demand central, timeline 30/90)**

| attack | policy | Δ alone (blocks) | Δ alone (h) | setup cost (ETH) | cost per block held (ETH) | burn (ETH) | tips (ETH) | reg. fees (ETH) | what the fee does |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pre-activation backlog | gas-only | 0 | 0 | 455.9 | – | – | – | – | adds F_pre × 663,552,000 entries to the cost floor; block space rules it out anyway (shortfall 6.0) |
| deadline burst | gas-only | 84.65 | 0.2822 | 4,630 | 513.9 | 4,630 | 0.005437 | 0 | no fee |
| base-fee lockout | gas-only | 454.9 | 1.516 | 234.6 | 13.9 | 5,000 | 0.007773 | 0 | none |
| pre-activation backlog | constant 0.0005 ETH | 0 | 0 | 3.322e+05 | – | – | – | – | adds F_pre × 663,552,000 entries to the cost floor; block space rules it out anyway (shortfall 6.0) |
| deadline burst | constant 0.0005 ETH | 85.65 | 0.2855 | 4,722 | 514.7 | 4,630 | 0.005437 | 91.98 | adds a × F = 0.766 ETH per burst block; barely changes n because the base fee grows 12.5% per block |
| base-fee lockout | constant 0.0005 ETH | 488 | 1.627 | 213.8 | 13.01 | 5,000 | 0.008341 | 0 | lowers the base fee to lock out, B* = (C_H − F)/g_R − τ_H = 130 gwei, so ramp and hold get cheaper |
| pre-activation backlog | EIP-8483 | 0 | 0 | 3.322e+05 | – | – | – | – | adds F_pre × 663,552,000 entries to the cost floor; block space rules it out anyway (shortfall 6.0) |
| deadline burst | EIP-8483 | 0.2822 | 0.0009408 | 4,792 | 4,792 | 0.0003653 | 3.883e-05 | 4,792 | one block at most: past 1,024 per block the dynamic fee multiplies by e^30 per block |
| base-fee lockout | EIP-8483 | 510.5 | 1.702 | 209.6 | 12.49 | 5,000 | 0.008695 | 0 | lowers the base fee to lock out, B* = (C_H − F)/g_R − τ_H = 125 gwei, so ramp and hold get cheaper |
| dynamic-fee lockout | EIP-8483 | 485.2 | 1.617 | 0.31 | 10.37 | 367.5 | 0.007353 | 4,632 | the fee itself is the lock: ramp to X* = 637 in one block, then 512 per block each paying about C_H |

Setup cost: pre-activation = cost floor of a backlog reaching the deadline if block space allowed; burst = whole budget; lockouts = ramp. Cost per block held: burst = cost of the last burst block; lockouts = hold cost per block (base-fee lockout at its upper bound, ordinary users fully cut back). Burn, tips and fees: split of the whole budget spent on that attack. Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
