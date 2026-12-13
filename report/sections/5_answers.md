## Answers to the three questions (step 5)

This section turns the exposure windows into answers. **Source: step 4 refined windows (`results/s4_*.csv`).** Step 4 makes three refinements:

- Base-fee lockouts come from the block model, with ordinary demand reacting to the price, so they are no longer floors.
- Dynamic-fee lockouts include the base fee while the lock holds.
- The deadline burst includes the time its own base fee prices honest validators out.

The script falls back to the step 3 formulas (`results/s3_*.csv`) if s4 is missing, and records the source in every CSV, table and figure title.

Unless stated, numbers are for the central case: Glamsterdam central demand, the 30 / 90 day timeline, and $N_H = 1{,}000{,}000$ validators. Extra misses are $\Delta N_{\mathrm{miss}} = N_H \cdot \Pr[\text{registration in the last } \Delta \text{ blocks}]$ (MODEL.md §6). They scale linearly with $N_H$, so at 500,000 validators every miss count halves. Under the uniform profile, 0.023% of validators register in the last hour. Under the late rush, 0.42% do.

**What changed from the intermediate report (steps 1–3).**

- **Base-fee lockouts are longer once ordinary demand reacts:** 1.2–1.9 times in the low-demand case, 1.3–3.0 times in the central case, and 1.7–4.8 times in the high-demand case. The largest ratios are at small budgets, where little budget is left for the hold after the ramp. At $C_H = 0.02$ ETH and 5,000 ETH, gas only goes from 1.14 h to 1.52 h.
- **Under EIP-8483, the base-fee lockout now sets the window** at $C_H$ = 0.002 and 0.02 ETH from about 1,000 ETH, not the dynamic-fee lockout. At $C_H = 0.02$ ETH and 5,000 ETH, the base-fee lockout gives 1.70 h against 1.62 h for the dynamic-fee lockout.
- **This contradicts intermediate finding 7.** EIP-8483's window at large budgets is now 12% above gas only (1.70 h against 1.52 h), not about 40%. The excess comes from EIP-8483's higher honest gas, 160k against 144k per registration, which lowers the base fee needed to lock honest validators out. It does not come from the dynamic fee's cheap ramp.
- **The window now depends on the demand case:** higher demand gives longer base-fee lockouts.

### Question 1: gas only

**How close to the deadline the attacker can make registering unsafe.** The tables below give the exposure window $\Delta(W)$, the attack that sets it, and the extra misses.

| $C_H$ (ETH) | $W$ = 100 | 500 | 1,000 | 5,000 ETH |
| --- | --- | --- | --- | --- |
| 0.002 | 0.35 h (L) | 1.84 h (L) | 3.68 h (L) | 18.4 h (L) |
| 0.02 | 0.14 h (b) | 0.19 h (b) | 0.28 h (L) | 1.52 h (L) |
| 0.2 | 0.14 h (b) | 0.17 h (b) | 0.18 h (b) | 0.22 h (b) |

b = deadline burst, L = base-fee lockout.

| $C_H$ (ETH) | $W$ (ETH) | $\Delta$ (blocks) | misses, uniform | misses, late rush |
| --- | --- | ---: | ---: | ---: |
| 0.002 | 1,000 | 1,104 | 852 | 15,339 |
| 0.002 | 5,000 | 5,525 | 4,263 | 76,730 |
| 0.02 | 1,000 | 83 | 64 | 1,148 |
| 0.02 | 5,000 | 455 | 351 | 6,318 |
| 0.2 | 1,000 | 53 | 41 | 732 |
| 0.2 | 5,000 | 65 | 50 | 898 |

**How the attacker does it.**

- At small budgets and at $C_H = 0.2$ ETH, the attacker uses the deadline burst. It fills whole blocks for 87–120 blocks and leaves 43–65 blocks of delay (9–13 minutes), including the honest validators that the burst's own base fee prices out.
- Wherever the base-fee ramp is affordable and $C_H$ is not high, the attacker uses the base-fee lockout. This applies from about 1,000 ETH at $C_H = 0.02$ ETH, and from 100 ETH at $C_H = 0.002$ ETH. The window then grows in proportion to $W / C_H$.
- Both attacks are almost pure base-fee burn. At 5,000 ETH and $C_H = 0.02$ ETH, tips total 0.01 ETH ([s5_q1q2_cost_split.md](../tables/s5_q1q2_cost_split.md)).

**The pre-activation backlog never reaches the deadline** in either timeline. The reason is block space, not money: the attacker falls short by a factor of 6.0 at 30 / 90 and 2.0 at 30 / 30.

**Sensitivity** ([s5_q1q2_sensitivity.md](../tables/s5_q1q2_sensitivity.md)).

- **Demand case.** At 5,000 ETH and $C_H = 0.02$ ETH, the window is 1.37 / 1.52 / 1.90 h for low / central / high demand. At $C_H = 0.002$ ETH it is 15.6 / 18.4 / 28.6 h.
- **Timeline.** The timeline does not change $\Delta$. It changes how many validators register inside the window: under the uniform profile, the 30 / 30 timeline triples the misses, to 1,053 at 5,000 ETH and $C_H = 0.02$ ETH. The late rush gives the same misses in both timelines.

![Exposure window against budget](../figures/s5_delta_vs_budget.png)

![Extra misses against budget](../figures/s5_misses_vs_budget.png)

### Question 2: constant fee against dynamic fee

**Exposure window and extra misses, central demand, 30 / 90.**

| $C_H$ (ETH) | policy | $\Delta$ at 1,000 ETH | misses (uniform / late rush) | $\Delta$ at 5,000 ETH | misses (uniform / late rush) |
| --- | --- | --- | --- | --- | --- |
| 0.002 | gas only | 3.68 h (L) | 852 / 15,339 | 18.4 h (L) | 4,263 / 76,730 |
| 0.002 | constant 0.0005 ETH | 5.30 h (L) | 1,227 / 22,086 | 26.5 h (L) | 6,135 / 103,479 |
| 0.002 | EIP-8483 | 4.14 h (L) | 959 / 17,270 | 20.7 h (L) | 4,798 / 86,356 |
| 0.02 | gas only | 0.28 h (L) | 64 / 1,148 | 1.52 h (L) | 351 / 6,318 |
| 0.02 | constant 0.0005 ETH | 0.30 h (L) | 69 / 1,238 | 1.63 h (L) | 377 / 6,777 |
| 0.02 | EIP-8483 | 0.31 h (L) | 73 / 1,310 | 1.70 h (L) | 394 / 7,091 |
| 0.2 | gas only | 0.18 h (b) | 41 / 732 | 0.22 h (b) | 50 / 898 |
| 0.2 | constant 0.0005 ETH | 0.18 h (b) | 41 / 732 | 0.22 h (b) | 51 / 912 |
| 0.2 | EIP-8483 | 0.03 h (D) | 7 / 129 | 0.16 h (D) | 36 / 648 |

D = dynamic-fee lockout. The full grid is in [s5_q1q2_window.md](../tables/s5_q1q2_window.md) and [s5_q1q2_misses.md](../tables/s5_q1q2_misses.md).

**Does a constant fee instead of the dynamic fee make validators safer?** The answer depends on the budget and on $C_H$:

- **At small budgets, or when validators pay up, EIP-8483 is clearly safer.** It kills the burst, and its dynamic-fee lockout costs about $512\,C_H$ per block to hold.
  - At $C_H = 0.2$ ETH it gives 0.03–0.16 h against 0.18–0.22 h.
  - At $C_H = 0.02$ ETH it gives 0.03 h against 0.13 h at 100 ETH. The two policies cross between 500 and 700 ETH.
- **At large budgets, the three policies differ by little at $C_H = 0.02$ ETH:** 1.52 / 1.63 / 1.70 h at 5,000 ETH for gas only, the constant fee and EIP-8483. All three are set by the same base-fee lockout. The constant fee lengthens it because the fee uses up part of $C_H$. EIP-8483 lengthens it because its honest registration needs more gas.
- **At $C_H = 0.002$ ETH, the 0.0005 ETH constant fee is clearly the least safe:** 26.5 h against 20.7 h for EIP-8483 and 18.4 h for gas only at 5,000 ETH. Here the fee uses up a quarter of $C_H$.
- **So, against these attacks, replacing the dynamic fee with a 0.0005 ETH constant fee makes validators safer only by 0.07 h, at $C_H = 0.02$ ETH and large budgets.** It makes them less safe at small budgets, at $C_H = 0.2$ ETH, and at $C_H = 0.002$ ETH.

**How each fee changes the cost of each attack** (5,000 ETH, $C_H = 0.02$ ETH; [s5_attack_fee_effect.md](../tables/s5_attack_fee_effect.md)):

- **Pre-activation backlog.** A fee adds $F$ for each of the 663.6 million entries needed, which raises the cost floor from 456 ETH to about 332,000 ETH. This is moot, because block space already rules the attack out.
- **Deadline burst.** The constant fee adds $a F$ = 0.77 ETH to each burst block. This is about 2% of the budget, and the burst still buys 120 blocks and 85 blocks of delay, because the base fee grows 12.5% per block. EIP-8483's dynamic fee caps the burst at one block, which gives 0.28 blocks of delay.
- **Base-fee lockout.** The constant fee lowers the base fee needed to lock honest validators out from 139 to 130 gwei. That cuts the ramp from 235 to 214 ETH and the upper-bound hold from 13.9 to 13.0 ETH per block, so the refined window grows from 455 to 488 blocks.
  - Under EIP-8483 the honest fee is 1 wei, but honest gas is higher. That lowers the lockout base fee to 125 gwei, cuts the ramp to 210 ETH, and lengthens the window to 511 blocks.
- **Dynamic-fee lockout** (EIP-8483 only). The fee itself is the lock. A one-block ramp of 0.31 ETH is followed by 512 registrations per block, each paying about $C_H$, for 10.4 ETH per block. That buys 485 blocks.

**The two lockouts at the same $C_H$** (both under the EIP-8483 contract, [s5_lockout_compare.md](../tables/s5_lockout_compare.md)).

- **The ramps differ by a factor of 590–6,200:** 210 ETH against 0.31 ETH at $C_H = 0.02$ ETH.
- **Once ordinary demand reacts, the base-fee hold is no more expensive per block than the dynamic-fee hold.** At its upper bound, the base-fee hold costs 1.46 / 1.20 / 1.16 times the dynamic-fee hold at $C_H$ = 0.002 / 0.02 / 0.2 ETH. With ordinary demand reacting, the base-fee lockout buys as long a window or longer at large budgets: 20.7 h against 20.6 h at $C_H = 0.002$ ETH, and 1.70 h against 1.62 h at $C_H = 0.02$ ETH, at 5,000 ETH.
- **The cheap ramp therefore matters only at small budgets.** There the 210 ETH base-fee ramp eats much of the budget, or is unaffordable, as at $C_H = 0.2$ ETH, where the dynamic-fee lockout is the only lockout that works.

**Where the attacker's money goes also differs.**

- The base-fee lockout is all burn, and it prices every network user out, not just registrants.
- In the dynamic-fee lockout at $C_H = 0.02$ ETH, the attacker would pay 4,632 ETH of its 5,000 ETH in registration fees, which the contract locks, and burn 368 ETH.

**What honest validators pay without an attack** (central demand; [s5_honest_cost.md](../tables/s5_honest_cost.md)). Gas is priced at $B_0$ + $\tau_H$ = 0.0256 gwei.

| policy | per registration, before / after activation (ETH) | total fees $N_H F$, uniform / late rush (ETH) | total incl. gas, uniform / late rush (ETH) |
| --- | --- | --- | --- |
| gas only | 0.000016 / 0.0000037 | 0 / 0 | 9.9 / 6.2 |
| constant 0.0005 ETH | 0.000516 / 0.000504 | 500 / 500 | 510 / 506 |
| EIP-8483 | 0.000517 / 0.0000041 | 250 / 100 | 260 / 107 |

EIP-8483 charges 0.0005 ETH only to the share that registers before activation: 50% under the uniform profile and 20% under the late rush. After activation, with an empty queue, its dynamic fee is 1 wei. Replacing the dynamic fee with a 0.0005 ETH constant fee therefore doubles what honest validators pay in total, from 250 to 500 ETH, or quintuples it under the late rush. Gas is under 2% of every total. A registration that is the first in its block with an empty queue pays one or two extra state-gas slots, which adds under 0.00001 ETH at these prices.

**What honest validators pay during an attack** ([s5_honest_cost_attack.md](../tables/s5_honest_cost_attack.md)).

- **Lockouts.** A lockout holds the price just above $C_H$, so a validator who still registers pays about $C_H$ and the rest wait. At $C_H = 0.02$ ETH that is about 40 times the normal 0.0005 ETH.
  - Under the base-fee lockout, 0.0195–0.02 ETH of that price is burned gas.
  - Under the dynamic-fee lockout, 0.0177 ETH is the registration fee and 0.0018 ETH is gas.
- **Burst.** After a 120-block burst the base fee is 2,890 gwei, so an honest registration under gas only or the constant fee costs 0.42 ETH. Honest validators wait about 23 blocks for the base fee to fall back below the lockout level.
- **EIP-8483 burst.** The one-block burst leaves an excess of about 800, so the fee is about 290 ETH for one block, and it is back under $C_H$ within a block.

### Question 3: choosing a constant fee

**For every protected budget and target, the lowest constant fee that meets it is zero, if any fee meets it at all.** The binding constraint is an upper limit on the fee. The reason is that a higher fee lengthens the base-fee lockout (intermediate report, finding 8). The fee helps only where the burst sets the window, and the burst is under 0.55 h in every case, inside every target. The scan covers 648 combinations of protected budget, target, $C_H$, demand case and timeline. In none of them is $F^*$ above 0, and every feasible set is a single interval.

Fees at or above $C_H$, and fees that already make the fee plus gas exceed $C_H$, are infeasible, because they price out the $C_H$ population without any attack.

**Feasible constant fees, central demand, 30 / 90** ([s5_q3_fee.md](../tables/s5_q3_fee.md); all budgets in [s5_q3_all_budgets.md](../tables/s5_q3_all_budgets.md)):

| $C_H$ (ETH) | $\Delta^*$ | $W_p$ = 500 ETH | 1,000 ETH | 5,000 ETH |
| --- | --- | --- | --- | --- |
| 0.002 | 1 hour | none (L, 1.9 h) | none (L, 3.9 h) | none (L, 19.3 h) |
| 0.002 | 1 day | 0–0.0015 | 0–0.0015 | 0–0.0003 (target) |
| 0.002 | 1 week | 0–0.0015 | 0–0.0015 | 0–0.0015 |
| 0.02 | 1 hour | 0–0.015 | 0–0.01 (target) | none (L, 1.6 h) |
| 0.02 | 1 day | 0–0.015 | 0–0.015 | 0–0.015 |
| 0.02 | 1 week | 0–0.015 | 0–0.015 | 0–0.015 |
| 0.2 | any | 0–0.1 | 0–0.1 | 0–0.1 |

"none (L, x h)": the base-fee lockout alone gives x h even at $F = 0$. A fee only makes it longer, so no constant fee meets the target. "(target)": the upper end is set by the target. Elsewhere the upper end is the largest grid fee that does not price out the $C_H$ population, or the end of the grid at $C_H = 0.2$ ETH.

**How the upper limit tightens with the protected budget** (central case):

- **$C_H = 0.02$ ETH, 1 hour:** $F \le 0.015$ up to 700 ETH; $\le 0.01$ at 1,000–1,500 ETH; $\le 0.007$ at 2,000; $\le 0.001$ at 3,000; none from 4,000 ETH, where the window at $F = 0$ is 1.26 h.
- **$C_H = 0.002$ ETH, 1 day:** $F \le 0.0015$ up to 1,000 ETH; $\le 0.001$ at 1,500–2,000; $\le 0.0007$ at 3,000; $\le 0.0005$ at 4,000; $\le 0.0003$ at 5,000.
- **$C_H = 0.002$ ETH, 1 hour:** feasible only up to 200 ETH ($F \le 0.0003$); none from 300 ETH.

**Is the 0.0005 ETH reference fee secure?** It is not, in some cases where a lower fee is:

- In the central case, at $C_H = 0.002$ ETH it fails the 1-day target against 5,000 ETH, where the limit is 0.0003, and the 1-hour target against 200 ETH.
- In the high-demand case it fails 1 day against 3,000 ETH. In the low- and high-demand cases it also fails a few small-budget 1-hour cases at $C_H = 0.002$ ETH.

These are the only failures in the 648 combinations, and all are at $C_H = 0.002$ ETH.

**Honest cost at $F^*$.** With $F^* = 0$, honest validators pay only gas: $N_H (F^* + \text{gas})$ = 10.1 ETH in total, against 510 ETH at the 0.0005 ETH reference, which is 2% of it. At the upper end of each interval, total fees would be 300–1,500 ETH at $C_H = 0.002$ ETH, 10,000–15,000 ETH at $C_H = 0.02$ ETH, or 100,000 ETH at $C_H = 0.2$ ETH. These buy no security against the three attacks; they only make the base-fee lockout cheaper.

**Robustness** ([s5_q3_sensitivity.md](../tables/s5_q3_sensitivity.md)). The timeline never changes an interval. The demand case changes 17 of the 108 combinations of $C_H$, $\Delta^*$ and budget, always in the same direction: high demand gives longer base-fee lockouts, and so lower limits. In the high-demand case, 1 day against 5,000 ETH at $C_H = 0.002$ ETH has no feasible fee, and neither does 1 hour against 3,000 ETH at $C_H = 0.02$ ETH.

**Reasoning, in one line:** against these three attacks, a constant fee is a cost to honest validators with no security benefit, and above a few times 0.0001 ETH it starts to cost security when $C_H$ is low. The case for a fee has to rest on something outside this model, such as state growth or attacks not analysed here.

![Fee selection: delay against fee with the feasible band per target](../figures/s5_fee_band.png)

### Caveats

- **The burst's own price-out** (honest validators priced out by the burst's base fee, then queued behind the backlog) was found in step 5 on the step 3 numbers. Step 4 folds it into the refined burst and $\Delta(W)$, and this section uses those values as they are; the step 5 estimate is only a cross-check and is never added on top ([s5_burst_price_wait.md](../tables/s5_burst_price_wait.md)). At $C_H = 0.02$ ETH the two agree to within one block: 11–12 blocks at 1,000 ETH and 25–26 at 5,000 ETH. At $C_H = 0.002$ ETH step 4 gives more, 40–69 blocks against 31–48 at 1,000–5,000 ETH, but there the lockout sets the window anyway. It changes no answer to question 3.
- **The pre-activation cost floor is not a meaningful number on its own.** It assumes block space the attacker does not have.
- **Cost splits.** The split of the setting attack comes from step 4. The burn / fee split quoted for the dynamic-fee lockout is the step 3 formula. Step 4's dynamic-fee window agrees with the formula within 4% in the central case at 1,000–5,000 ETH: 485 against 482 blocks at 5,000 ETH, 93 against 96 at 1,000 ETH.
- **Results in this section are bounds under the stated assumptions, not forecasts.** The largest uncertainty is still $C_H$.

### How to reproduce

`MPLCONFIGDIR=$TMPDIR/mpl .venv/bin/python scripts/s5_answers.py` reads `results/s4_*.csv` if present, otherwise `results/s3_*.csv` with a warning (regenerate them with `scripts/s3_bounds.py`, then step 4). It writes `results/s5_*.csv`, `report/tables/s5_*.md` and `report/figures/s5_*.png`. `.venv/bin/python -m pytest -q tests/test_answers.py` checks the miss arithmetic, the fee selection, the fallback loader and the cost totals.
