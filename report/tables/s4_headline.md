**Formula against block model, central demand, timeline 30/90: exposure window in hours**

| C_H (ETH) | policy | W (ETH) | base-fee lockout, formula (h) | base-fee lockout, model (h) | dynamic-fee lockout, formula (h) | dynamic-fee lockout, model (h) | burst, formula (h) | burst + price-out (h) | Δ formula (h) | Δ refined (h) | set by (refined) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | gas only | 1,000 | 2.35 | 3.68 | – | – | 0.176 | 0.31 | 2.35 | 3.68 | lockout_base_fee |
| 0.002 | gas only | 5,000 | 12 | 18.4 | – | – | 0.199 | 0.407 | 12 | 18.4 | lockout_base_fee |
| 0.002 | constant 0.0005 ETH | 1,000 | 3.28 | 5.3 | – | – | 0.176 | 0.337 | 3.28 | 5.3 | lockout_base_fee |
| 0.002 | constant 0.0005 ETH | 5,000 | 16.6 | 26.5 | – | – | 0.199 | 0.43 | 16.6 | 26.5 | lockout_base_fee |
| 0.002 | EIP-8483 | 1,000 | 2.62 | 4.14 | 3.9 | 4.02 | 0.000853 | 0.000853 | 3.9 | 4.14 | lockout_base_fee |
| 0.002 | EIP-8483 | 5,000 | 13.3 | 20.7 | 19.5 | 20.6 | 0.000941 | 0.000941 | 19.5 | 20.7 | lockout_base_fee |
| 0.02 | gas only | 1,000 | 0.184 | 0.275 | – | – | 0.176 | 0.212 | 0.184 | 0.275 | lockout_base_fee |
| 0.02 | gas only | 5,000 | 1.14 | 1.52 | – | – | 0.199 | 0.282 | 1.14 | 1.52 | lockout_base_fee |
| 0.02 | constant 0.0005 ETH | 1,000 | 0.201 | 0.297 | – | – | 0.176 | 0.216 | 0.201 | 0.297 | lockout_base_fee |
| 0.02 | constant 0.0005 ETH | 5,000 | 1.23 | 1.63 | – | – | 0.199 | 0.285 | 1.23 | 1.63 | lockout_base_fee |
| 0.02 | EIP-8483 | 1,000 | 0.211 | 0.314 | 0.321 | 0.31 | 0.000853 | 0.000853 | 0.321 | 0.314 | lockout_base_fee |
| 0.02 | EIP-8483 | 5,000 | 1.28 | 1.7 | 1.61 | 1.62 | 0.000941 | 0.000941 | 1.61 | 1.7 | lockout_base_fee |
| 0.2 | gas only | 1,000 | 0 | 0 | – | – | 0.176 | 0.176 | 0.176 | 0.176 | burst |
| 0.2 | gas only | 5,000 | 0.0655 | 0.0904 | – | – | 0.199 | 0.215 | 0.199 | 0.215 | burst |
| 0.2 | constant 0.0005 ETH | 1,000 | 0 | 0 | – | – | 0.176 | 0.176 | 0.176 | 0.176 | burst |
| 0.2 | constant 0.0005 ETH | 5,000 | 0.0696 | 0.0993 | – | – | 0.199 | 0.219 | 0.199 | 0.219 | burst |
| 0.2 | EIP-8483 | 1,000 | 0 | 0 | 0.0308 | 0.031 | 0.000853 | 0.000853 | 0.0308 | 0.031 | lockout_dynamic_fee |
| 0.2 | EIP-8483 | 5,000 | 0.0793 | 0.108 | 0.154 | 0.155 | 0.000941 | 0.000941 | 0.154 | 0.155 | lockout_dynamic_fee |

Base-fee lockout formula = hold cost at its upper bound T_G (B* + τ_A); model = ramp and hold with ordinary demand responding through the 200-block price signal. Dynamic-fee formula = static-equilibrium B_hold; model = fewest registrations per block that keep the next block locked. Burst + price-out adds the blocks in which the burst's own base fee is above B*. – = not applicable.
