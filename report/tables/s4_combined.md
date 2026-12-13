**Combined attack: base-fee lockout ending in a deadline burst (central demand, C_H = 0.02 ETH, gas only); windows in blocks**

| W (ETH) | burst blocks n | hold blocks k | burst backlog (entries) | after burst: backlog clears (blocks) | after burst: price-out (blocks) | exposure (blocks) | spend (ETH) | burst spend (ETH) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2,000 | 0 | 176 | 0 | 0 | 0 | 176 | 1,992 | 0 |
| 2,000 | 1 | 174 | 509 | 0.4971 | 2 | 177 | 1,998 | 27.78 |
| 2,000 | 2 | 171 | 1,018 | 0.9941 | 3 | 176 | 1,997 | 59.03 |
| 2,000 | 3 | 167 | 1,527 | 1.491 | 5 | 175 | 1,990 | 94.19 |
| 2,000 | 5 | 160 | 2,545 | 2.485 | 8 | 173 | 1,999 | 178.2 |
| 2,000 | 10 | 130 | 5,090 | 4.971 | 15 | 155 | 2,000 | 499.4 |
| 2,000 | 15 | 75 | 7,635 | 7.456 | 22 | 112 | 1,998 | 1,078 |
| 2,000 | 20 | 0 | – | – | – | – | – | – |
| 2,000 | 25 | 0 | – | – | – | – | – | – |
| 2,000 | best single (formula Δ_burst, model lockout) | – | – | – | – | 176.8 | 2,000 | – |
| 5,000 | 0 | 454 | 0 | 0 | 0 | 454 | 4,990 | 0 |
| 5,000 | 1 | 452 | 509 | 0.4971 | 2 | 455 | 4,997 | 27.78 |
| 5,000 | 2 | 449 | 1,018 | 0.9941 | 3 | 454 | 4,995 | 59.03 |
| 5,000 | 3 | 446 | 1,527 | 1.491 | 5 | 454 | 4,998 | 94.19 |
| 5,000 | 5 | 438 | 2,545 | 2.485 | 8 | 451 | 4,996 | 178.2 |
| 5,000 | 10 | 408 | 5,090 | 4.971 | 15 | 433 | 4,992 | 499.4 |
| 5,000 | 15 | 355 | 7,635 | 7.456 | 22 | 392 | 4,998 | 1,078 |
| 5,000 | 20 | 258 | 1.018e+04 | 9.941 | 28 | 306 | 4,995 | 2,121 |
| 5,000 | 25 | 82 | 1.272e+04 | 12.43 | 35 | 142 | 4,994 | 4,001 |
| 5,000 | best single (formula Δ_burst, model lockout) | – | – | – | – | 454.9 | 5,000 | – |

For each burst length n the attacker spends the rest of the budget on ramp and hold (k hold blocks), then fills n whole blocks with junk at τ_A from the held state. Exposure = k + n + max(backlog clearing, price-out after the burst): honest validators are priced out from the start of the hold to the end of the burst, and after it until the backlog clears or the base fee falls back below B*. n = 0 is the plain lockout.
