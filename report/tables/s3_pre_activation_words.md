**Pre-activation backlog: registrations per block at the 100M target vs non-zero storage words written by a junk request**

| basis | e_R | nonzero_words | s_R | binding | per_block_at_target | shortfall 30/30 | shortfall 30/90 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| batched | 130,396 | 0 | 0 | exec | 766 | 1.34 | 4.01 |
| batched | 130,396 | 1 | 97,920 | exec | 766 | 1.34 | 4.01 |
| batched | 130,396 | 2 | 195,840 | state | 510 | 2.01 | 6.02 |
| batched | 130,396 | 3 | 293,760 | state | 340 | 3.01 | 9.04 |
| batched | 130,396 | 4 | 391,680 | state | 255 | 4.02 | 12.05 |
| batched | 130,396 | 5 | 489,600 | state | 204 | 5.02 | 15.06 |
| direct | 149,896 | 0 | 0 | exec | 667 | 1.54 | 4.61 |
| direct | 149,896 | 1 | 97,920 | exec | 667 | 1.54 | 4.61 |
| direct | 149,896 | 2 | 195,840 | state | 510 | 2.01 | 6.02 |
| direct | 149,896 | 3 | 293,760 | state | 340 | 3.01 | 9.04 |
| direct | 149,896 | 4 | 391,680 | state | 255 | 4.02 | 12.05 |
| direct | 149,896 | 5 | 489,600 | state | 204 | 5.02 | 15.06 |

Shortfall = required per block / possible per block; above 1 the backlog cannot reach the deadline. Attacker case in inputs: 2 non-zero words. 
