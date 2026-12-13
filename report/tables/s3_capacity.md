**Gas per registration and registrations per block (* = attacker case used for every attack)**

| case | g_R | e_R | s_R | per block at 200M | per block at 100M target | net queue growth per full block |
| --- | --- | --- | --- | --- | --- | --- |
| honest new slots, before activation (direct) | 649,421 | 159,821 | 489,600 | 408 | 204 | -616 |
| honest reused slots, EIP-8483 bytecode (direct) | 160,126 | 160,126 | 0 | 1,249 | 624 | 225 |
| honest reused slots, constant-fee bytecode (direct) | 149,896 | 149,896 | 0 | 1,334 | 667 | 310 |
| honest reused slots, gas-only (no value, direct) | 143,896 | 143,896 | 0 | 1,389 | 694 | 365 |
| attacker new slots, before activation (direct) | 324,403 | 149,896 | 195,840 | 1,021 | 510 | -3 |
| attacker reused slots (direct) | 149,896 | 149,896 | 0 | 1,334 | 667 | 310 |
| attacker new slots, before activation (batched N=10) * | 291,212 | 130,396 | 195,840 | 1,021 | 510 | -3 |
| attacker reused slots (batched N=10) * | 130,396 | 130,396 | 0 | 1,533 | 766 | 509 |
| attacker reused slots (batched, large-N limit) | 128,896 | 128,896 | 0 | 1,551 | 775 | 527 |

First-in-block extra after activation: EIP-8483 bytecode adds g = s = 97,920 (count slot; 195,840 if the queue was empty, tail too); the constant-fee and gas-only bytecodes have no count slot and add 97,920 only if the queue was empty (tail). Post-activation capacities use the EIP-8483 extra for EIP-8483 and attacker rows (exec-bound either way); before activation there is no extra. Margin: M_R e_R = 133.5M > T_G = 100M. Batched junk over honest data: raw execution 125,677 (own junk 95,677 + 30,000 for STORAGE_WRITEs) stays under the floor (128,896 even at large N), so the batched e_R is the floor whatever the old slot holds. 
