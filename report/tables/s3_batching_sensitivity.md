**Sensitivity to the attacker's batching (W = 5000 ETH, C_H = 0.02 ETH, demand central)**

| attacker basis | e_R reused | a (per full block) | policy | Δ burst (blocks) | Δ dyn-fee lock (blocks) | Δ(W) (h) |
| --- | --- | --- | --- | --- | --- | --- |
| direct (unbatched) | 149,896 | 1,334 | gas-only | 36.33 | – | 1.143 |
| direct (unbatched) | 149,896 | 1,334 | constant fee 0.0005 ETH | 36.33 | – | 1.227 |
| direct (unbatched) | 149,896 | 1,334 | EIP-8483 | 0.2822 | 500.3 | 1.668 |
| batched N=10 (used) | 130,396 | 1,533 | gas-only | 59.65 | – | 1.143 |
| batched N=10 (used) | 130,396 | 1,533 | constant fee 0.0005 ETH | 59.65 | – | 1.227 |
| batched N=10 (used) | 130,396 | 1,533 | EIP-8483 | 0.2822 | 482.2 | 1.607 |
| batched, large-N limit | 128,896 | 1,551 | gas-only | 61.76 | – | 1.143 |
| batched, large-N limit | 128,896 | 1,551 | constant fee 0.0005 ETH | 61.76 | – | 1.227 |
| batched, large-N limit | 128,896 | 1,551 | EIP-8483 | 0.2822 | 486.5 | 1.622 |
