**Honest cost per registration and in total, no attack (demand central: B0 = 0.00213 gwei, τ_H = 0.0234 gwei; N_H = 1,000,000)**

| policy | gas before / after activation | fee before activation (ETH) | fee after activation (ETH) | cost before activation (ETH) | cost after activation (ETH) | total fees N_H·F, uniform (ETH) | total fees N_H·F, late_rush (ETH) | total cost incl. gas, uniform (ETH) | total cost incl. gas, late_rush (ETH) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gas-only | 633,496 / 143,896 | 0 | 0 | 1.619e-05 | 3.678e-06 | 0 | 0 | 9.934 | 6.18 |
| constant 0.0005 ETH | 637,180 / 149,896 | 0.0005 | 0.0005 | 0.0005163 | 0.0005038 | 500 | 500 | 510.1 | 506.3 |
| EIP-8483 | 649,421 / 160,126 | 0.0005 | 1e-18 | 0.0005166 | 4.092e-06 | 250 | 100 | 260.3 | 106.6 |

Share registering before activation: uniform 50%, late_rush 20%. EIP-8483 after activation charges the dynamic fee at an empty queue, 1 wei. Gas after activation is for reused slots; a registration that is first in its block with an empty queue pays one or two extra state-gas slots (gas-only 241,816, constant 0.0005 ETH 247,816, EIP-8483 355,966 gas), which adds under 0.00001 ETH at these prices. Totals scale linearly with N_H. Source: inputs only.
