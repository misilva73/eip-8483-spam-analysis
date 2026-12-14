**What an honest registrant pays during each attack (W = 5,000 ETH, demand central)**

| C_H (ETH) | policy | attack | sets Δ | price held or reached (ETH) | of which fee (ETH) | of which gas (ETH) | an honest registrant who gets in pays at most (ETH) | note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.002 | gas-only | deadline burst | no | 0.416 | 0 | 0.416 | 0.002 | base fee 2.89e+03 gwei after 120 burst blocks, falling at most 12.5% per block afterwards; above B* = 13.9 gwei for the last 45 burst blocks and 40 blocks after |
| 0.002 | gas-only | base-fee lockout | yes | 0.002 | 0 | 0.002 | 0.002 | base fee held at B* = 13.9 gwei; all other users priced out too |
| 0.002 | constant 0.0005 ETH | deadline burst | no | 0.434 | 0.0005 | 0.434 | 0.002 | base fee 2.89e+03 gwei after 120 burst blocks, falling at most 12.5% per block afterwards; above B* = 9.98 gwei for the last 48 burst blocks and 43 blocks after |
| 0.002 | constant 0.0005 ETH | base-fee lockout | yes | 0.002 | 0.0005 | 0.0015 | 0.002 | base fee held at B* = 9.98 gwei; all other users priced out too |
| 0.002 | EIP-8483 | deadline burst | no | 290 | 290 | 4.12e-06 | 0.002 | excess 801 after the burst block falls by 512 per block, so the price is back under C_H within 1 block(s) |
| 0.002 | EIP-8483 | base-fee lockout | yes | 0.002 | 1e-18 | 0.002 | 0.002 | base fee held at B* = 12.5 gwei; all other users priced out too |
| 0.002 | EIP-8483 | dynamic-fee lockout | no | 0.002 | 0.00017 | 0.00183 | 0.002 | excess held at X* = 558, base fee 11.4 gwei from the attacker's 512 per block |
| 0.02 | gas-only | deadline burst | no | 0.416 | 0 | 0.416 | 0.02 | base fee 2.89e+03 gwei after 120 burst blocks, falling at most 12.5% per block afterwards; above B* = 139 gwei for the last 25 burst blocks and 23 blocks after |
| 0.02 | gas-only | base-fee lockout | yes | 0.02 | 0 | 0.02 | 0.02 | base fee held at B* = 139 gwei; all other users priced out too |
| 0.02 | constant 0.0005 ETH | deadline burst | no | 0.434 | 0.0005 | 0.434 | 0.02 | base fee 2.89e+03 gwei after 120 burst blocks, falling at most 12.5% per block afterwards; above B* = 130 gwei for the last 26 burst blocks and 24 blocks after |
| 0.02 | constant 0.0005 ETH | base-fee lockout | yes | 0.02 | 0.0005 | 0.0195 | 0.02 | base fee held at B* = 130 gwei; all other users priced out too |
| 0.02 | EIP-8483 | deadline burst | no | 290 | 290 | 4.12e-06 | 0.02 | excess 801 after the burst block falls by 512 per block, so the price is back under C_H within 1 block(s) |
| 0.02 | EIP-8483 | base-fee lockout | yes | 0.02 | 1e-18 | 0.02 | 0.02 | base fee held at B* = 125 gwei; all other users priced out too |
| 0.02 | EIP-8483 | dynamic-fee lockout | no | 0.02 | 0.0177 | 0.00183 | 0.02 | excess held at X* = 637, base fee 11.4 gwei from the attacker's 512 per block |
| 0.2 | gas-only | deadline burst | yes | 0.416 | 0 | 0.416 | 0.2 | base fee 2.89e+03 gwei after 120 burst blocks, falling at most 12.5% per block afterwards; above B* = 1.39e+03 gwei for the last 6 burst blocks and 6 blocks after |
| 0.2 | gas-only | base-fee lockout | no | 0.2 | 0 | 0.2 | 0.2 | base fee held at B* = 1.39e+03 gwei; all other users priced out too |
| 0.2 | constant 0.0005 ETH | deadline burst | yes | 0.434 | 0.0005 | 0.434 | 0.2 | base fee 2.89e+03 gwei after 120 burst blocks, falling at most 12.5% per block afterwards; above B* = 1.33e+03 gwei for the last 6 burst blocks and 6 blocks after |
| 0.2 | constant 0.0005 ETH | base-fee lockout | no | 0.2 | 0.0005 | 0.2 | 0.2 | base fee held at B* = 1.33e+03 gwei; all other users priced out too |
| 0.2 | EIP-8483 | deadline burst | no | 290 | 290 | 4.12e-06 | 0.2 | excess 801 after the burst block falls by 512 per block, so the price is back under C_H within 1 block(s) |
| 0.2 | EIP-8483 | base-fee lockout | no | 0.2 | 1e-18 | 0.2 | 0.2 | base fee held at B* = 1.25e+03 gwei; all other users priced out too |
| 0.2 | EIP-8483 | dynamic-fee lockout | yes | 0.2 | 0.197 | 0.00183 | 0.2 | excess held at X* = 678, base fee 11.4 gwei from the attacker's 512 per block |

Lockouts hold the price just above C_H, so the validators who still register pay about C_H and the rest wait. Under the base-fee lockout the price is almost all burned gas; under the dynamic-fee lockout it is mostly the registration fee. Source: s4 windows (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out).
