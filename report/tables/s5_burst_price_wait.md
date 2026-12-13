**Check: the deadline burst's own price-out, step 5 estimate against step 4 (demand central)**

| C_H (ETH) | policy | W (ETH) | Δ burst, formula (blocks) | blocks after the burst until affordable | price-out, step 5 check (blocks) | price-out, step 4 (blocks) | Δ burst used (s4) | Δ(W) used (blocks) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | gas only | 100 | 43.2 | 11 | 12 | 12 | 55.2 | 106 |
| 0.002 | constant 0.0005 ETH | 100 | 39.3 | 7 | 7 | 6 | 45.3 | 157 |
| 0.002 | gas only | 500 | 50.2 | 24 | 26 | 31.8 | 82 | 552 |
| 0.002 | constant 0.0005 ETH | 500 | 49.2 | 24 | 27 | 36.8 | 86 | 795 |
| 0.002 | gas only | 1,000 | 52.7 | 28 | 31 | 40.3 | 93 | 1.1e+03 |
| 0.002 | constant 0.0005 ETH | 1,000 | 52.7 | 31 | 34 | 48.3 | 101 | 1.59e+03 |
| 0.002 | gas only | 5,000 | 59.6 | 40 | 45 | 62.4 | 122 | 5.52e+03 |
| 0.002 | constant 0.0005 ETH | 5,000 | 59.6 | 43 | 48 | 69.4 | 129 | 7.95e+03 |
| 0.02 | gas only | 100 | 43.2 | 0 | 0 | 0 | 43.2 | 43.2 |
| 0.02 | constant 0.0005 ETH | 100 | 39.3 | 0 | 0 | 0 | 39.3 | 39.3 |
| 0.02 | gas only | 500 | 50.2 | 6 | 6 | 6 | 56.2 | 56.2 |
| 0.02 | constant 0.0005 ETH | 500 | 49.2 | 5 | 5 | 5 | 54.2 | 54.2 |
| 0.02 | gas only | 1,000 | 52.7 | 11 | 11 | 11 | 63.7 | 82.6 |
| 0.02 | constant 0.0005 ETH | 1,000 | 52.7 | 11 | 12 | 12 | 64.7 | 89.1 |
| 0.02 | gas only | 5,000 | 59.6 | 23 | 25 | 25 | 84.6 | 455 |
| 0.02 | constant 0.0005 ETH | 5,000 | 59.6 | 24 | 26 | 26 | 85.6 | 488 |
| 0.2 | gas only | 100 | 43.2 | 0 | 0 | 0 | 43.2 | 43.2 |
| 0.2 | constant 0.0005 ETH | 100 | 39.3 | 0 | 0 | 0 | 39.3 | 39.3 |
| 0.2 | gas only | 500 | 50.2 | 0 | 0 | 0 | 50.2 | 50.2 |
| 0.2 | constant 0.0005 ETH | 500 | 49.2 | 0 | 0 | 0 | 49.2 | 49.2 |
| 0.2 | gas only | 1,000 | 52.7 | 0 | 0 | 0 | 52.7 | 52.7 |
| 0.2 | constant 0.0005 ETH | 1,000 | 52.7 | 0 | 0 | 0 | 52.7 | 52.7 |
| 0.2 | gas only | 5,000 | 59.6 | 6 | 6 | 5 | 64.6 | 64.6 |
| 0.2 | constant 0.0005 ETH | 5,000 | 59.6 | 6 | 6 | 6 | 65.6 | 65.6 |

Honest validators arriving while the burst's base fee is above B* wait until it falls back (at most 12.5% per block once the burst stops), then queue behind what is left of the backlog. The wait overlaps the backlog drain, so the window grows by about the number of priced-out burst blocks. Step 4 folds its price-out into delta_burst_refined and delta_blocks_refined, which are used as is; the step 5 estimate is only a check and is never added. EIP-8483 is unaffected (its one-block burst clears within a block). Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
