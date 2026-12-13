**Base-fee vs dynamic-fee lockout at the same C_H under the EIP-8483 bytecode (honest g_R = 160,126; demand central, B0 = 0.00213 gwei)**

| C_H (ETH) | lockout | B or X held | ramp (blocks) | ramp (ETH) | hold (ETH/block) | Δ at 5000 ETH (h) | hold (ETH/day) | base upper bound / this hold |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | base fee, upper-bound hold | B* = 12.47 gwei | 74 | 20.38 | 1.247 | 13.31 | 8,976 | – |
| 0.002 | base fee, static demand (indicative) | B* = 12.47 gwei | 74 | 20.38 | 0.8398 | 19.77 | 6,046 | 1.485 |
| 0.002 | dynamic fee | X* = 558, B = 11.4 gwei | 1 | 0.003299 | 0.8542 | 19.51 | 6,151 | 1.459 |
| 0.02 | base fee, upper-bound hold | B* = 124.9 gwei | 94 | 209.6 | 12.49 | 1.279 | 8.991e+04 | – |
| 0.02 | base fee, static demand (indicative) | B* = 124.9 gwei | 94 | 209.6 | 9.914 | 1.611 | 7.138e+04 | 1.26 |
| 0.02 | dynamic fee | X* = 637, B = 11.4 gwei | 1 | 0.31 | 10.37 | 1.607 | 7.465e+04 | 1.204 |
| 0.2 | base fee, upper-bound hold | B* = 1249 gwei | 113 | 2,028 | 124.9 | 0.07932 | 8.993e+05 | – |
| 0.2 | base fee, static demand (indicative) | B* = 1249 gwei | 113 | 2,028 | 108.7 | 0.09118 | 7.823e+05 | 1.149 |
| 0.2 | dynamic fee | X* = 678, B = 11.4 gwei | 1 | 3.454 | 107.9 | 0.1544 | 7.769e+05 | 1.158 |

Dynamic-fee hold priced at the static base fee B that the attacker's 512 registrations force (ordinary demand settled); ramp at B0. Static demand: ordinary users keep m(P) E0 execution gas at P = B + mean ordinary tip, m = L clamp((P/P0)^-ε). C_H = 0.002: ramp fees = 16.6 C_H; C_H = 0.02: ramp fees = 17.4 C_H; C_H = 0.2: ramp fees = 17.3 C_H. 
