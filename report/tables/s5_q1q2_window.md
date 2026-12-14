**Exposure window Δ(W) in hours and the attack that sets it (demand central, timeline 30/90)**

| C_H (ETH) | policy | W = 100 ETH | W = 500 ETH | W = 1,000 ETH | W = 5,000 ETH |
| --- | --- | --- | --- | --- | --- |
| 0.002 | gas-only | 0.354 (L) | 1.84 (L) | 3.68 (L) | 18.4 (L) |
| 0.002 | constant 0.0005 ETH | 0.522 (L) | 2.65 (L) | 5.3 (L) | 26.5 (L) |
| 0.002 | EIP-8483 | 0.403 (L) | 2.07 (L) | 4.14 (L) | 20.7 (L) |
| 0.02 | gas-only | 0.144 (b) | 0.187 (b) | 0.275 (L) | 1.52 (L) |
| 0.02 | constant 0.0005 ETH | 0.131 (b) | 0.181 (b) | 0.297 (L) | 1.63 (L) |
| 0.02 | EIP-8483 | 0.0305 (D) | 0.154 (D) | 0.314 (L) | 1.7 (L) |
| 0.2 | gas-only | 0.144 (b) | 0.167 (b) | 0.176 (b) | 0.215 (b) |
| 0.2 | constant 0.0005 ETH | 0.131 (b) | 0.164 (b) | 0.176 (b) | 0.219 (b) |
| 0.2 | EIP-8483 | 0.00298 (D) | 0.0154 (D) | 0.031 (D) | 0.155 (D) |

b = deadline burst, L = base-fee lockout, D = dynamic-fee lockout. The pre-activation backlog never sets the window (block space). Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
