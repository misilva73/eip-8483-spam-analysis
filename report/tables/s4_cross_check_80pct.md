**Cross-check: the adversarial analysis's attacker at 80% of the gas target**

| case | gas per request | binding gas per request | price (gwei) | cost per request (ETH) | 1 h delay (ETH) | 24 h delay (ETH) | requests per block at 80% of 100M | days of spam per day of delay | published |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| their setup, before activation (5 new slots) | 637,229 | 489,600 | 1.1 | 0.000701 | 215.3 | 5,168 | 163 | 6.282 | 0.000701 ETH; 215 / 5,168 ETH; 163 per block; 6.3 days |
| their setup, after activation | 149,896 | 149,896 | 1.1 | 0.0001649 | 50.65 | 1,216 | 533 | 1.921 | 534 per block (they round 533.7) |
| our gas, honest constant-fee bytecode, 5 new slots | 637,180 | 489,600 | 1.1 | 0.0007009 | 215.3 | 5,168 | 163 | 6.282 | – |
| our gas, batched junk, 2 new slots | 291,212 | 195,840 | 1.1 | 0.0003203 | 98.41 | 2,362 | 408 | 2.51 | – |
| our gas, batched junk, reused slots (after activation) | 130,396 | 130,396 | 1.1 | 0.0001434 | 44.06 | 1,058 | 613 | 1.67 | – |
| block model, low demand, 5 new slots (their request) | 637,180 | 489,600 | 2.419 | 0.001541 | 473.5 | 1.136e+04 | 163 | 6.282 | settled base fee 2.42 gwei; ordinary demand multiplier 0.80 (from 1.94); queue 0 |
| block model, low demand, batched junk, 2 new slots | 291,212 | 195,840 | 2.495 | 0.0007266 | 223.2 | 5,357 | 408 | 2.51 | settled base fee 2.49 gwei; ordinary demand multiplier 0.80 (from 1.94); queue 0 |
| block model, low demand, batched junk, reused slots | 130,396 | 130,396 | 29.3 | 0.00382 | 1,174 | 2.816e+04 | 613 | 1.67 | settled base fee 29.3 gwei; ordinary demand multiplier 0.51 (from 1.94); queue 0 |
| block model, central demand, 5 new slots (their request) | 637,180 | 489,600 | 22.79 | 0.01452 | 4,462 | 1.071e+05 | 163 | 6.282 | settled base fee 22.8 gwei; ordinary demand multiplier 0.80 (from 2.53); queue 0 |
| block model, central demand, batched junk, 2 new slots | 291,212 | 195,840 | 23.37 | 0.006806 | 2,091 | 5.018e+04 | 408 | 2.51 | settled base fee 23.4 gwei; ordinary demand multiplier 0.80 (from 2.53); queue 0 |
| block model, central demand, batched junk, reused slots | 130,396 | 130,396 | 226.9 | 0.02959 | 9,089 | 2.181e+05 | 613 | 1.67 | settled base fee 227 gwei; ordinary demand multiplier 0.51 (from 2.53); queue 0 |
| block model, high demand, 5 new slots (their request) | 637,180 | 489,600 | 301.1 | 0.1919 | 5.894e+04 | 1.415e+06 | 163 | 6.282 | settled base fee 301 gwei; ordinary demand multiplier 0.80 (from 2.53); queue 0 |
| block model, high demand, batched junk, 2 new slots | 291,212 | 195,840 | 308.5 | 0.08985 | 2.76e+04 | 6.624e+05 | 408 | 2.51 | settled base fee 309 gwei; ordinary demand multiplier 0.80 (from 2.53); queue 0 |
| block model, high demand, batched junk, reused slots | 130,396 | 130,396 | 2,926 | 0.3815 | 1.172e+05 | 2.813e+06 | 613 | 1.67 | settled base fee 2.93e+03 gwei; ordinary demand multiplier 0.51 (from 2.53); queue 0 |

Rows 'their setup' reproduce the pinned analysis (inputs/references/adversarial-analysis_f7bab75.md) at its 1.1 gwei gas price; 'our gas' swaps in our measurements; 'block model' runs the attacker at 80% of the 100M target in its binding budget against Glamsterdam demand and reports the settled base fee it causes. 1 day of delay = 7,200 × 1,024 requests.
