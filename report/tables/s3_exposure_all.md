**Δ(W = 5000 ETH) in hours, all C_H and demand cases (timeline 30/90)**

| policy | C_H | demand | delta_hours | setting_attack | lock_base_status |
| --- | --- | --- | --- | --- | --- |
| gas_only | low | low | 11.96 | base-fee lockout | ok |
| gas_only | low | central | 11.96 | base-fee lockout | ok |
| gas_only | low | high | 11.96 | base-fee lockout | ok |
| gas_only | central | low | 1.146 | base-fee lockout | ok |
| gas_only | central | central | 1.143 | base-fee lockout | ok |
| gas_only | central | high | 1.144 | base-fee lockout | ok |
| gas_only | high | low | 0.3662 | deadline burst | ok |
| gas_only | high | central | 0.1988 | deadline burst | ok |
| gas_only | high | high | 0.1259 | deadline burst | ok |
| constant | low | low | 16.64 | base-fee lockout | ok |
| constant | low | central | 16.64 | base-fee lockout | ok |
| constant | low | high | 16.64 | base-fee lockout | ok |
| constant | central | low | 1.226 | base-fee lockout | ok |
| constant | central | central | 1.227 | base-fee lockout | ok |
| constant | central | high | 1.227 | base-fee lockout | ok |
| constant | high | low | 0.3662 | deadline burst | ok |
| constant | high | central | 0.1988 | deadline burst | ok |
| constant | high | high | 0.1259 | deadline burst | ok |
| eip8483 | low | low | 16.47 | dynamic-fee lockout | ok |
| eip8483 | low | central | 19.51 | dynamic-fee lockout | ok |
| eip8483 | low | high | 13.32 | base-fee lockout | ok |
| eip8483 | central | low | 1.62 | dynamic-fee lockout | ok |
| eip8483 | central | central | 1.607 | dynamic-fee lockout | ok |
| eip8483 | central | high | 1.697 | dynamic-fee lockout | ok |
| eip8483 | high | low | 0.1553 | dynamic-fee lockout | ok |
| eip8483 | high | central | 0.1544 | dynamic-fee lockout | ok |
| eip8483 | high | high | 0.1585 | dynamic-fee lockout | ok |

priced_out_without_attack: the fee plus gas already exceeds C_H, so honest validators do not register even without an attack. 
