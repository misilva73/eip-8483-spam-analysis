**Conservation checks in the block model**

| run | ordinary_exec_residual | ordinary_state_residual | rel_exec | rel_state | queue_conserved | spend_conserved |
| --- | --- | --- | --- | --- | --- | --- |
| base-fee lockout (central, C_H 0.02, gas only) | 0.0941 | 0.0636 | 1.91e-12 | 1.91e-12 | True | True |
| dynamic-fee lockout (central, C_H 0.02) | 6.52e-06 | 7.09e-07 | 6.06e-17 | 9.75e-18 | True | True |
| burst with demand (central, 1000 ETH, τ_A) | 0.0911 | 0.0616 | 1.27e-11 | 1.27e-11 | True | True |
| burst with demand (central, 1000 ETH, 99th-percentile tip (5.01 gwei)) | -9.54e-07 | -1.91e-06 | 1.3e-16 | 3.84e-16 | True | True |
| burst with demand (central, 5000 ETH, τ_A) | 0.0946 | 0.064 | 1.27e-11 | 1.27e-11 | True | True |
| burst with demand (central, 5000 ETH, 99th-percentile tip (5.01 gwei)) | -9.54e-07 | -1.91e-06 | 1.24e-16 | 3.68e-16 | True | True |
| burst with demand (low, 1000 ETH, τ_A) | 0.0896 | 0.0606 | 7.69e-12 | 7.69e-12 | True | True |
| burst with demand (low, 1000 ETH, 99th-percentile tip (5.01 gwei)) | -3.81e-06 | 9.54e-07 | 3.21e-16 | 1.19e-16 | True | True |
| burst with demand (low, 5000 ETH, τ_A) | 0.105 | 0.0709 | 8.85e-12 | 8.86e-12 | True | True |
| burst with demand (low, 5000 ETH, 99th-percentile tip (5.01 gwei)) | -3.81e-06 | 9.54e-07 | 3.15e-16 | 1.16e-16 | True | True |
| 80% attacker (low, 5 new slots (their request)) | 0 | -3.05e-05 | 0 | 2.24e-16 | True | True |
| 80% attacker (low, batched junk, 2 new slots) | -3.05e-05 | 0 | 1.52e-16 | 0 | True | True |
| 80% attacker (low, batched junk, reused slots) | 0 | 0 | 0 | 0 | True | True |
| 80% attacker (central, 5 new slots (their request)) | 0 | 0 | 0 | 0 | True | True |
| 80% attacker (central, batched junk, 2 new slots) | -3.05e-05 | 0 | 1.62e-16 | 0 | True | True |
| 80% attacker (central, batched junk, reused slots) | 0 | -1.53e-05 | 0 | 1.84e-16 | True | True |
| 80% attacker (high, 5 new slots (their request)) | 0 | 0 | 0 | 0 | True | True |
| 80% attacker (high, batched junk, 2 new slots) | -3.05e-05 | 0 | 1.64e-16 | 0 | True | True |
| 80% attacker (high, batched junk, reused slots) | 0 | -1.53e-05 | 0 | 1.87e-16 | True | True |

Ordinary gas: arrived − included − change in backlog (gas; relative to arrivals). Queue: entries in − entries out = queue. Spend: cumulative spend = sum of per-block burn, tips and fees (exact integers).
