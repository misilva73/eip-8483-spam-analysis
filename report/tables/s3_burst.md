**Deadline burst under gas-only and the constant fee: whole blocks bought (n), closed form vs integer iteration**

| demand | policy | W_eth | n (iteration) | n (closed form, 1.125) | n (closed form, r_eff) | Δ burst (blocks) | burn_eth | tips_eth | fees_eth | Δ burst (min) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| low | gas_only | 100 | 188 | 185 | 185 | 93.4 | 97.9 | 0.00852 | 0 | 18.7 |
| low | gas_only | 1e+03 | 207 | 205 | 205 | 103 | 916 | 0.00938 | 0 | 20.6 |
| low | gas_only | 5e+03 | 221 | 218 | 219 | 110 | 4.76e+03 | 0.01 | 0 | 22 |
| low | constant | 100 | 130 | 130 | 130 | 64.6 | 0.106 | 0.00589 | 99.6 | 12.9 |
| low | constant | 1e+03 | 206 | 203 | 203 | 102 | 814 | 0.00933 | 158 | 20.5 |
| low | constant | 5e+03 | 221 | 218 | 218 | 110 | 4.76e+03 | 0.01 | 169 | 22 |
| central | gas_only | 100 | 87 | 87 | 87 | 43.2 | 95.3 | 0.00394 | 0 | 8.65 |
| central | gas_only | 1e+03 | 106 | 106 | 106 | 52.7 | 892 | 0.0048 | 0 | 10.5 |
| central | gas_only | 5e+03 | 120 | 120 | 120 | 59.6 | 4.63e+03 | 0.00544 | 0 | 11.9 |
| central | constant | 100 | 79 | 79 | 79 | 39.3 | 37.2 | 0.00358 | 60.6 | 7.85 |
| central | constant | 1e+03 | 106 | 106 | 106 | 52.7 | 892 | 0.0048 | 81.2 | 10.5 |
| central | constant | 5e+03 | 120 | 120 | 120 | 59.6 | 4.63e+03 | 0.00544 | 92 | 11.9 |
| high | gas_only | 100 | 43 | 43 | 43 | 21.4 | 93.3 | 0.00195 | 0 | 4.27 |
| high | gas_only | 1e+03 | 63 | 63 | 63 | 31.3 | 987 | 0.00285 | 0 | 6.26 |
| high | gas_only | 5e+03 | 76 | 76 | 76 | 37.8 | 4.56e+03 | 0.00344 | 0 | 7.56 |
| high | constant | 100 | 40 | 40 | 40 | 19.9 | 65.4 | 0.00181 | 30.7 | 3.98 |
| high | constant | 1e+03 | 62 | 62 | 62 | 30.8 | 878 | 0.00281 | 47.5 | 6.16 |
| high | constant | 5e+03 | 76 | 76 | 76 | 37.8 | 4.56e+03 | 0.00344 | 58.3 | 7.56 |

Attacker reused slots, a = 1,533 registrations per block, r_eff = 1.124871. 
