**Exposure window Δ(W), central case (demand central, C_H = 0.02 ETH, timeline 30/90); Δ columns in blocks**

| policy | W_eth | Δ burst | Δ base-fee lock | Δ base-fee lock, static demand (indicative) | Δ dyn-fee lock | Δ(W) | Δ(W) (h) | set by | burn (ETH) | tips (ETH) | reg. fees (ETH) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gas-only | 100 | 43.25 | 0 | 0 | – | 43.25 | 0.1442 | deadline burst | 95.32 | 0.003942 | 0 |
| gas-only | 500 | 50.2 | 19.1 | 23.92 | – | 50.2 | 0.1673 | deadline burst | 495 | 0.004576 | 0 |
| gas-only | 1,000 | 52.69 | 55.08 | 69 | – | 55.08 | 0.1836 | base-fee lockout | 1,000 | 0.005535 | 0 |
| gas-only | 5,000 | 59.65 | 342.9 | 429.6 | – | 342.9 | 1.143 | base-fee lockout | 5,000 | 0.01206 | 0 |
| constant fee 0.0005 ETH | 100 | 39.27 | 0 | 0 | – | 39.27 | 0.1309 | deadline burst | 37.18 | 0.003579 | 60.55 |
| constant fee 0.0005 ETH | 500 | 49.21 | 22.01 | 27.66 | – | 49.21 | 0.164 | deadline burst | 391.2 | 0.004486 | 75.88 |
| constant fee 0.0005 ETH | 1,000 | 52.69 | 60.45 | 75.98 | – | 60.45 | 0.2015 | base-fee lockout | 1,000 | 0.005621 | 0 |
| constant fee 0.0005 ETH | 5,000 | 59.65 | 368 | 462.5 | – | 368 | 1.227 | base-fee lockout | 5,000 | 0.01259 | 0 |
| EIP-8483 | 100 | 0.2178 | 0 | 0 | 9.615 | 9.615 | 0.03205 | dynamic-fee lockout | 7.328 | 0.0001799 | 92.67 |
| EIP-8483 | 500 | 0.2441 | 23.25 | 29.29 | 48.2 | 48.2 | 0.1607 | dynamic-fee lockout | 36.73 | 0.0007655 | 463.3 |
| EIP-8483 | 1,000 | 0.2559 | 63.29 | 79.72 | 96.42 | 96.42 | 0.3214 | dynamic-fee lockout | 73.49 | 0.001497 | 926.5 |
| EIP-8483 | 5,000 | 0.2822 | 383.6 | 483.2 | 482.2 | 482.2 | 1.607 | dynamic-fee lockout | 367.5 | 0.007353 | 4,632 |

Pre-activation backlog is 0 in every case (block space). 
