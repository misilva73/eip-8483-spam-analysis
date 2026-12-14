# EIP-8483 registration spam: final report

*Status: 13 December 2026, final. Covers PLAN.md steps 1–6: pinned inputs, scenarios, closed-form bounds, block-model refinement, answers and validation. Supersedes the [intermediate report](intermediate_report.md) (steps 1–3) wherever the two differ.*

## 1. Summary

### Why this matters

EIP-8483 lets validators register post-quantum keys in a contract before the migration fork. Validators that have not registered by the deadline are expected to be ejected. The contract queues registrations first in, first out, and drains at most 1,024 per block. It cannot tell junk from real requests, so an attacker could spam it to delay honest validators past the deadline.

EIP-8483 defends against this with a fee: fixed at 0.0005 ETH before activation, dynamic afterwards. A competing proposal ([PR #12906](https://github.com/ethereum/EIPs/pull/12906)) uses a constant fee instead, and the simplest option is no fee at all. 

This report asks how much any of these fees actually buys. We measure each policy by its exposure window $\Delta(W)$: the longest delay an attacker with budget $W$ can impose. Anyone who registers more than $\Delta(W)$ before the deadline is safe.

### Key takeaways

Central case: central Glamsterdam demand with elasticity $\epsilon = 0.2$, honest validators willing to pay up to $C_H = 0.02$ ETH per registration, 30 days from deployment to activation and 90 from activation to deadline. Ranges across $\epsilon$ = 0.1–1.0 are in Section 6.5.

1. **Gas-only policy.** A 5,000 ETH attacker can make registering unsafe in the last 1.5 h before the deadline (1.2–1.9 h across $\epsilon$), or the last 18 h if validators will pay only 0.002 ETH. It does this with a base-fee lockout: it holds the base fee above what honest validators will pay. A pre-activation backlog is impossible for lack of block space, and a deadline burst buys at most 13–25 minutes.
2. **Constant fee vs. dynamic fee.** At large budgets all policies are within 12–14% of each other: 1.52 / 1.63 / 1.70 h at 5,000 ETH for gas only / constant 0.0005 ETH / EIP-8483. EIP-8483's dynamic fee caps the burst at one block, so it is safer at small budgets or when validators will pay a lot. A 0.0005 ETH constant fee is the least safe policy when validators will pay little (26.5 h at $C_H$ = 0.002 ETH), and doubles what honest validators pay in total compared with EIP-8483 (510 against 260 ETH).
3. **Fee selection.** Raising a constant fee never makes validators safer where it matters. In the base-fee lockout, the attack that sets the longest windows, the fee takes part of what honest validators will pay. The attacker then needs a lower base fee to lock them out, so the lockout gets cheaper and longer. A fee does shorten the burst, but the burst is already under 0.55 h in every case.

### Headline table

Exposure window $\Delta(W)$ in hours, central demand, 30/90 timeline. The letter gives the attack that sets it: b = deadline burst, L = base-fee lockout, D = dynamic-fee lockout. Source: [s5_q1q2_window.md](tables/s5_q1q2_window.md).

| $C_H$ (ETH) | policy | $\Delta$ at 100 ETH | $\Delta$ at 1,000 ETH | $\Delta$ at 5,000 ETH |
| --- | --- | --- | --- | --- |
| 0.002 | gas only | 0.35 h (L) | 3.68 h (L) | 18.4 h (L) |
| 0.002 | constant 0.0005 ETH | 0.52 h (L) | 5.30 h (L) | 26.5 h (L) |
| 0.002 | EIP-8483 | 0.40 h (L) | 4.14 h (L) | 20.7 h (L) |
| 0.02 | gas only | 0.14 h (b) | 0.28 h (L) | 1.52 h (L) |
| 0.02 | constant 0.0005 ETH | 0.13 h (b) | 0.30 h (L) | 1.63 h (L) |
| 0.02 | EIP-8483 | 0.03 h (D) | 0.31 h (L) | 1.70 h (L) |
| 0.2 | gas only | 0.14 h (b) | 0.18 h (b) | 0.22 h (b) |
| 0.2 | constant 0.0005 ETH | 0.13 h (b) | 0.18 h (b) | 0.22 h (b) |
| 0.2 | EIP-8483 | 0.003 h (D) | 0.03 h (D) | 0.16 h (D) |

![Exposure window against budget, per C_H and policy](figures/s5_delta_vs_budget.png)

*Main figure. Each panel is one value of honest willingness to pay. Dotted lines mark 1 hour, 1 day and 1 week. Where the lines are steep, a lockout sets the window; where they are flat, the burst does.*

### What this means for the decision

Gas only is the preferred policy, if its windows are acceptable: about 1.5 h against a 5,000 ETH attacker when validators will pay 0.02 ETH, and about 18 h when they will pay 0.002 ETH.

- **It is never the policy that fails.** In every demand case, timeline, $C_H$, budget and elasticity we tested, there is no case where EIP-8483 or the constant fee keeps the window under 1 hour, 1 day or 1 week and gas only does not. Its lead grows with elasticity: 1.18 h against EIP-8483's 1.54 h at $\epsilon = 1.0$ (one near-tie at $\epsilon = 0.1$ and 1,000 ETH, 0.38–0.39 h for all three).
- **It is the simplest to implement.** The contract needs no fee logic: none of EIP-8483's excess and count slots, dynamic-fee arithmetic or pre-activation fee mode, and no fee constant to set.
- **It is the cheapest for honest validators.** About 10 ETH in total, against 260 ETH for EIP-8483 and 510 ETH for the constant fee (central demand), and less gas per registration (143,896 against 160,126; the gas-only figure is estimated, since no fee-less contract exists yet).
- **What it gives up is the dynamic fee's cap on the burst.** At small budgets its window is 0.14–0.22 h (up to 0.42 h in low demand) against 0.03–0.16 h for EIP-8483, far below 1 hour.
- **Its protection before activation does not need a fee.** It rests on block space and EIP-8037's state gas, and holds even if junk needed no new storage (Section 6.5).

The largest uncertainty is $C_H$: lockout windows scale roughly as $1/C_H$.

## 2. Setup in brief

EIP-8483 queues post-quantum key registrations in a contract. After activation the consensus layer drains at most $M_R = 1{,}024$ requests per block, first in, first out. The contract cannot tell junk from real requests, so an attacker can delay honest validators past the migration deadline. Full model: [MODEL.md](../MODEL.md). Derivations of the inputs and the step 3 formulas: [intermediate report](intermediate_report.md), Sections 1–3.

**Exposure window.** $\Delta(W)$ is the longest delay an attacker with budget $W$ (ETH) can impose on a validator that registers near the deadline. Anyone who registers more than $\Delta(W)$ before the deadline is safe. A security target is a promised lead time $\Delta^*$: a policy meets it against a protected budget $W_p$ if $\Delta(W_p) \le \Delta^*$. One block is 12 s, so 300 blocks = 1 hour and 7,200 blocks = 1 day.

**Three attacks.** $\Delta(W)$ is the largest of these.

1. **Pre-activation backlog:** fill the queue before it starts draining, so it is still full at the deadline.
2. **Deadline burst:** fill whole blocks with junk just before the deadline, so the queue grows faster than it drains.
3. **Lockout:** hold the price of registering above $C_H$, the most an honest validator will pay. Under every policy this works through the base fee $B$. Under EIP-8483 it can also work through the dynamic fee.

**Three policies.**

| Policy | Fee before activation | Fee after activation |
| --- | --- | --- |
| Gas only | 0 | 0 |
| Constant fee | $F$ (reference 0.0005 ETH) | $F$ |
| EIP-8483 | 0.0005 ETH | dynamic: $F(X) \approx 1\text{ wei}\cdot e^{X/17}$, where the excess $X$ accumulates registrations above 512 per block |

**Inputs and scenarios.** Inputs are pinned in `inputs/`. Details are in the intermediate report, Section 2, and appendices [A](sections/1a_protocol.md), [B](sections/1b_demand.md) and [C](sections/2_scenarios.md).

- Gas per registration is measured on the fork's EVM (Section 6.1).
- Ordinary demand comes from the published [Glamsterdam fee-market run](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957) at a 200M gas limit, with elasticity $\epsilon$ = 0.2 and three demand levels: low, central and high. Section 6.5 tests $\epsilon$ from 0.1 to 1.0.
- $N_H = 1{,}000{,}000$ validators must register, rounded up from a snapshot of 677,699. It scales honest totals, not $\Delta$.
- $C_H$ = 0.002 / **0.02** / 0.2 ETH (central in bold). It is grounded in what an ejected validator loses, 0.013–0.059 ETH for a 32 ETH validator, and it is a judgement, not a measurement.
- 12 attacker budgets from 100 to 5,000 ETH. Security targets of 1 hour, 1 day and 1 week.
- Timelines of **30/90** and 30/30 days (deployment to activation / activation to deadline).
- Arrival profiles, used for honest fee totals: **uniform** (half before activation, half evenly after) and **late rush** as a stress case (10% in the last day, 30% in the last week).

**Method.** Step 3 bounds each attack with a closed-form formula. Step 4 refines the lockouts and the burst with a deterministic aggregate block model, in which ordinary demand reacts to price with Glamsterdam's 200-block lag ([4_refinement.md](sections/4_refinement.md)). Every number in this report uses the refined step 4 windows unless marked as a formula.

## 3. Q1: Gas only

**How close to the deadline registering becomes unsafe.** Central demand, 30/90:

| $C_H$ (ETH) | $W$ = 100 ETH | 500 ETH | 1,000 ETH | 5,000 ETH |
| --- | --- | --- | --- | --- |
| 0.002 | 0.35 h (L) | 1.84 h (L) | 3.68 h (L) | 18.4 h (L) |
| 0.02 | 0.14 h (b) | 0.19 h (b) | 0.28 h (L) | 1.52 h (L) |
| 0.2 | 0.14 h (b) | 0.17 h (b) | 0.18 h (b) | 0.22 h (b) |

**How the attacker does it.**

- **Base-fee lockout, wherever its ramp is affordable and $C_H$ is not high.** That is from about 1,000 ETH at $C_H = 0.02$ ETH and from 100 ETH at $C_H = 0.002$ ETH. An honest registration costs $g_R^H(B + \tau_H) + F$, where $g_R^H$ is honest gas per registration and $\tau_H$ the honest tip. So honest validators wait once the base fee exceeds $B^* = (C_H - F)/g_R^H - \tau_H$, which is 139 gwei at $C_H = 0.02$ ETH under gas only. The attacker fills blocks until the base fee reaches $B^*$ (the ramp), then adds just enough gas each block to keep it there (the hold). The window is the number of hold blocks the rest of the budget pays for. The hold cost is proportional to $C_H$, so the window scales roughly as $W/C_H$.
- **Deadline burst, at small budgets and at $C_H = 0.2$ ETH.** The attacker fills 87–120 whole blocks with 1,533 junk registrations each. Each block adds 509 entries to the queue beyond the 1,024 drained, and raises the base fee by 12.5%. A request submitted after the burst waits about 0.5 blocks per burst block. Adding the time the burst's own base fee prices honest validators out, the burst leaves 43–65 blocks of delay (9–13 minutes). This is a ceiling (Section 6.3). In low demand the burst sets windows of up to 0.42 h.
- **Both attacks are almost pure base-fee burn.** At 5,000 ETH and $C_H = 0.02$ ETH, tips total 0.01 ETH in the block-model run and there are no registration fees ([s5_q1q2_cost_split.md](tables/s5_q1q2_cost_split.md)).

**The pre-activation backlog never reaches the deadline.** The reason is block space, not money. Before activation the attacker cannot keep blocks above the gas target for weeks, so it adds at most 510 junk requests per block (state gas binds at 195,840 per junk request). Outlasting the drain would need 3,072 per block for 30/90 and 1,024 for 30/30: short by a factor of 6.0 and 2.0. Derivation: intermediate report, Section 3.2.

## 4. Q2: Constant against dynamic fee

### Exposure window

The headline table in the Summary gives both policies alongside gas only. In short:

- **Small budgets, or high $C_H$: EIP-8483 is clearly safer.** At $C_H = 0.2$ ETH it gives 0.03–0.16 h against 0.18–0.22 h. At $C_H = 0.02$ ETH and 100 ETH it gives 0.03 h against 0.13–0.14 h. EIP-8483 and the other two policies cross between 500 and 700 ETH.
- **Large budgets at $C_H = 0.02$ ETH: the three policies differ by little.** 1.52 / 1.63 / 1.70 h at 5,000 ETH for gas only, the constant fee and EIP-8483, all set by the base-fee lockout at $\epsilon = 0.2$. From $\epsilon = 0.3$ up, the dynamic-fee lockout sets EIP-8483's window at 1,000 and 5,000 ETH instead (about 1.54 h at 5,000 ETH), while the base-fee lockout under the other two policies shrinks towards its formula, so EIP-8483 falls further behind gas only (Section 6.5).
- **$C_H = 0.002$ ETH: the 0.0005 ETH constant fee is clearly the least safe.** 26.5 h against 20.7 h (EIP-8483) and 18.4 h (gas only) at 5,000 ETH.
- **So replacing EIP-8483's dynamic fee with a 0.0005 ETH constant fee makes validators safer only by about 5 minutes (0.08 h), at $C_H = 0.02$ ETH and large budgets.** It makes them less safe at small budgets, at $C_H = 0.2$ ETH, and at $C_H = 0.002$ ETH.

### How each fee changes each attack's cost

$W$ = 5,000 ETH, $C_H$ = 0.02 ETH, central demand ([s5_attack_fee_effect.md](tables/s5_attack_fee_effect.md)). Costs split into base-fee burn, tips and registration fees.

| attack | policy | $\Delta$ alone (blocks) | setup cost (ETH) | hold per block (ETH) | burn / tips / fees (ETH) | what the fee does |
| --- | --- | ---: | ---: | ---: | --- | --- |
| pre-activation backlog | all | 0 | 456 (gas only) or 332,000 (fee) floor | – | – | adds $F$ per each of 663.6 M entries needed; block space rules it out anyway |
| deadline burst | gas only | 84.7 | 4,630 | – | 4,630 / 0.005 / 0 | – |
| deadline burst | constant | 85.7 | 4,722 | – | 4,630 / 0.005 / 92 | adds 0.77 ETH per burst block, 92 ETH in all (about 2% of the budget); the 12.5% base-fee growth dominates |
| deadline burst | EIP-8483 | 0.28 | – | – | 0.0004 / 0.00004 / 4,792 | caps it at one block: past 1,024 per block the fee multiplies by about $e^{30}$ |
| base-fee lockout | gas only | 455 | 235 ramp | 13.9 | 5,000 / 0.008 / 0 | – |
| base-fee lockout | constant | 488 | 214 ramp | 13.0 | 5,000 / 0.008 / 0 | lowers $B^*$ from 139 to 130 gwei, so ramp and hold get cheaper |
| base-fee lockout | EIP-8483 | 511 | 210 ramp | 12.5 | 5,000 / 0.009 / 0 | fee is 1 wei, but higher honest gas lowers $B^*$ to 125 gwei |
| dynamic-fee lockout | EIP-8483 | 485 | 0.31 ramp | 10.4 | 368 / 0.007 / 4,632 | the fee itself is the lock: one ramp block to excess 637, then 512 per block each paying about $C_H$ |

Hold costs and ramps in this table are step 3 formula values (base-fee hold at its upper bound, with ordinary users fully cut back). The windows are the refined step 4 values. The burn / tips / fees split is that table's own; for the gas-only lockout it gives tips of 0.008 ETH, against 0.010 ETH in the block-model setting-attack split quoted in Section 3. Either way tips are negligible.

### The two lockouts at the same $C_H$

Both are compared under the EIP-8483 contract, central demand ([s5_lockout_compare.md](tables/s5_lockout_compare.md)).

| $C_H$ (ETH) | base-fee ramp (ETH) | dynamic-fee ramp (ETH) | ramp ratio | hold ratio, base / dynamic (base at upper bound) | $\Delta$ at 5,000 ETH, base / dynamic (h) |
| --- | ---: | ---: | ---: | ---: | --- |
| 0.002 | 20.4 | 0.0033 | 6,177 | 1.46 | 20.7 / 20.6 |
| 0.02 | 210 | 0.31 | 676 | 1.20 | 1.70 / 1.62 |
| 0.2 | 2,028 | 3.45 | 587 | 1.16 | 0.11 / 0.16 |

- **The ramps differ by a factor of about 590–6,200, or about 680 at $C_H = 0.02$ ETH.** The dynamic-fee ramp is one block of $512 + X^*$ registrations, where $X^* \approx 17\ln(C_H/1\text{ wei})$ is the excess at which the fee alone exceeds $C_H$. It costs about 17 times the fee part of the locked price, $F(X^*)$, which is $C_H$ minus honest gas at the hold base fee. So it is 15.5 $C_H$ at $C_H = 0.02$ ETH and 17.3 $C_H$ at 0.2 ETH, but only 1.65 $C_H$ at 0.002 ETH, where honest gas (0.0018 ETH) takes most of $C_H$ and the fee part is only 0.00017 ETH ([s5_honest_cost_attack.md](tables/s5_honest_cost_attack.md)). In the step 4 block model the dynamic-fee ramp at $C_H = 0.02$ ETH costs 1.10 ETH, including a 0.75 ETH tip to get ahead of ordinary work, and the EIP-8483 base-fee ramp ($B^*$ = 125 gwei) costs 152 ETH, so the modelled ramp is about 140 times cheaper ([s4_dynamic_hold.md](tables/s4_dynamic_hold.md), `results/s4_lockout_base_runs.csv`). The base-fee ramp takes about 95 full blocks at $C_H = 0.02$ ETH and costs about $8\,G\,B^*$, with $G$ = 200M.
- **The holds cost about the same.** The dynamic hold is $512\,F(X^*)$ plus gas, about $512\,C_H$ per block. The base-fee hold at its upper bound is $T_G\,(C_H - F)/g_R^H$ with $T_G$ = 100M, about $624\,C_H$ per block under EIP-8483's honest gas. With ordinary demand reacting, ordinary users keep about 21M of the target, the base-fee hold falls, and the base-fee lockout buys as long a window or longer at large budgets.
- **So the cheap ramp matters only at small budgets.** There the 210 ETH base-fee ramp eats much of the budget, or, at $C_H = 0.2$ ETH, is unaffordable. That is where EIP-8483 wins.
- **The money goes to different places.** The base-fee lockout is all burn and prices every network user out, not just registrants. In the dynamic-fee lockout the attacker pays 4,632 of its 5,000 ETH in registration fees, which the contract locks, and burns 368 ETH.

![Lockout cost at the same C_H (step 3 formulas)](figures/s3_lockout_cost.png)

### What honest validators pay

**Without an attack** (central demand, gas at $B_0 + \tau_H$ = 0.0256 gwei; [s5_honest_cost.md](tables/s5_honest_cost.md)):

| policy | per registration, before / after activation (ETH) | total fees $N_H F$, uniform / late rush (ETH) | total including gas, uniform / late rush (ETH) |
| --- | --- | --- | --- |
| gas only | 0.000016 / 0.0000037 | 0 / 0 | 9.9 / 6.2 |
| constant 0.0005 ETH | 0.000516 / 0.000504 | 500 / 500 | 510 / 506 |
| EIP-8483 | 0.000517 / 0.0000041 | 250 / 100 | 260 / 107 |

EIP-8483 charges 0.0005 ETH only to those who register before activation, 50% under uniform arrivals and 20% under the late rush. After activation, with an empty queue, its dynamic fee is 1 wei. A 0.0005 ETH constant fee therefore doubles the honest total (quintuples it under the late rush). Gas is 2% of the constant-fee total and 4% (uniform) or 6% (late rush) of the EIP-8483 total. All totals are for central demand; in high demand gas costs about 15 times more (154 ETH in total under gas only).

**During an attack** ([s5_honest_cost_attack.md](tables/s5_honest_cost_attack.md)):

- **Lockouts** hold the price just above $C_H$. A validator who still registers pays about $C_H$, 40 times the normal 0.0005 ETH at $C_H = 0.02$ ETH, and the rest wait. Under the base-fee lockout 0.0195–0.02 ETH of that is burned gas. Under the dynamic-fee lockout about 0.0177 ETH is the fee and 0.0018 ETH is gas.
- **Burst (gas only, constant fee).** After a 120-block burst the base fee is about 2,890 gwei, so a registration costs about 0.42 ETH. Validators wait about 23 blocks for it to fall back below $B^*$.
- **Burst (EIP-8483).** The one-block burst leaves an excess of about 800, so the fee is about 290 ETH for one block, back under $C_H$ within a block.

## 5. Q3: Fixed-fee selection

**The lowest constant fee $F^*$ that meets any security target is 0, if any fee meets it at all.** A higher fee lowers $B^*$ and so makes the base-fee lockout cheaper. The fee helps only where the burst sets the window, and the burst is under 0.55 h in every case, inside every target. Of the 648 combinations scanned, $F^* = 0$ in 576 and no fee is feasible in the other 72; $F^*$ is never above 0, and every feasible set is a single interval starting at 0. Fees that make fee plus gas exceed $C_H$ are infeasible, because they price out the $C_H$ population without any attack.

**Feasible constant fees (ETH), central demand, 30/90** ([s5_q3_fee.md](tables/s5_q3_fee.md); every budget in [s5_q3_all_budgets.md](tables/s5_q3_all_budgets.md)):

| $C_H$ (ETH) | $\Delta^*$ | $W_p$ = 500 ETH | 1,000 ETH | 5,000 ETH |
| --- | --- | --- | --- | --- |
| 0.002 | 1 hour | none (L, 1.9 h) | none (L, 3.9 h) | none (L, 19.3 h) |
| 0.002 | 1 day | 0–0.0015 | 0–0.0015 | 0–0.0003 (target) |
| 0.002 | 1 week | 0–0.0015 | 0–0.0015 | 0–0.0015 |
| 0.02 | 1 hour | 0–0.015 | 0–0.01 (target) | none (L, 1.6 h) |
| 0.02 | 1 day | 0–0.015 | 0–0.015 | 0–0.015 |
| 0.02 | 1 week | 0–0.015 | 0–0.015 | 0–0.015 |
| 0.2 | any | 0–0.1 | 0–0.1 | 0–0.1 |

"none (L, x h)": the base-fee lockout alone gives x h even at $F = 0$, and a fee only lengthens it. "(target)": the target sets the upper end. Elsewhere the upper end is the largest grid fee that does not price honest validators out, or the end of the grid. The $F = 0$ windows here (1.9, 3.9, 19.3, 1.6 h) are slightly above gas only's because they use the constant-fee contract, whose honest registration needs 149,896 gas against 143,896.

**How the upper limit tightens with the protected budget** (central case):

- $C_H = 0.02$ ETH, 1 hour: $F \le 0.015$ up to 700 ETH, 0.01 at 1,000–1,500 ETH, 0.007 at 2,000, 0.001 at 3,000, none from 4,000 ETH.
- $C_H = 0.002$ ETH, 1 day: $F \le 0.0015$ up to 1,000 ETH, 0.001 at 1,500–2,000, 0.0007 at 3,000, 0.0005 at 4,000, 0.0003 at 5,000.
- $C_H = 0.002$ ETH, 1 hour: $F \le 0.001$ at 100 ETH, 0.0007 at 150, 0.0003 at 200, none from 300 ETH.

**Is the 0.0005 ETH reference secure?** Not always where a lower fee is. In the central case it fails 1 day against 5,000 ETH and 1 hour against 200 ETH, both at $C_H = 0.002$ ETH. In the high-demand case it also fails 1 day against 3,000 ETH, and in the low and high cases a few small-budget 1-hour cases at $C_H = 0.002$ ETH. Apart from the 72 combinations where no fee is feasible at all, these 10 (counting both timelines) are the only ones where 0.0005 ETH fails.

**Honest cost.** At $F^* = 0$ honest validators pay only gas: 10.1 ETH in total in central demand (with the constant-fee contract's gas; 9.9 ETH under gas only), 2% of the 510 ETH at the reference. In high demand the figures are 156 ETH against 656 ETH (24%), and in low demand 9.2 ETH against 509 ETH. Fees at the upper end of each interval would cost 300–1,500 ETH at $C_H = 0.002$ ETH, 10,000–15,000 ETH at $C_H = 0.02$ ETH, or 100,000 ETH at $C_H = 0.2$ ETH, and buy no security against these attacks.

**Robustness to elasticity** ([s4_elasticity.md](tables/s4_elasticity.md); $W_p$ = 500–5,000 ETH, $C_H$ = 0.002 and 0.02 ETH, central demand level, $\epsilon$ = 0.1–1.0 and demand floor 0.01). $F^* = 0$ wherever any fee works, at every $\epsilon$.

- *Holds at every $\epsilon$:* no fee meets 1 hour at $C_H = 0.002$ ETH at any $W_p$, or 1 hour at $C_H = 0.02$ ETH against 5,000 ETH. All 1-week verdicts, and all 1-day verdicts at $C_H = 0.02$ ETH, are unchanged.
- *Depends on $\epsilon$:* 1 hour at $C_H = 0.02$ ETH against 4,000 ETH has no feasible fee at $\epsilon \le 0.3$, but fees up to 0.0003 ETH work at $\epsilon \ge 0.5$. Against 3,000 ETH no fee works at $\epsilon = 0.1$, and the band widens from 0–0.001 ETH at 0.2 to 0–0.005 ETH at 0.5 and above. The 0.0005 ETH reference fails 1 day at $C_H = 0.002$ ETH against 5,000 ETH at $\epsilon \le 0.2$ and passes at $\epsilon \ge 0.3$; against 4,000 ETH it fails only at $\epsilon = 0.1$. Within Glamsterdam's calibrated range (0.1–0.3) these verdicts should be stated as depending on elasticity.

**Robustness to demand level and timeline** ([s5_q3_sensitivity.md](tables/s5_q3_sensitivity.md)). The timeline changes no interval. The demand case changes 17 of the 108 combinations of $C_H$, target and budget (30/90): high demand tightens the limit in 15 of them, and low demand loosens it in 7 (some change both ways). In high demand, 1 day against 4,000 or 5,000 ETH at $C_H = 0.002$ ETH has no feasible fee.

![Delay against constant fee with the feasible band per target](figures/s5_fee_band.png)

## 6. Supporting evidence

### 6.1 Measured gas and per-block capacity

Measured by running the pinned bytecode through the fork's `process_transaction` (fork after Glamsterdam: EIP-7976 calldata floor at 64 gas per byte, EIP-8037 state gas of 97,920 per new slot). Full derivation: [1a_protocol.md](sections/1a_protocol.md); table [s3_capacity.md](tables/s3_capacity.md).

| case | gas paid $g_R$ | state gas $s_R$ | per full block (200M) | per 100M target |
| --- | ---: | ---: | ---: | ---: |
| honest, new slots, before activation | 649,421 | 489,600 | 408 | 204 |
| honest, reused slots, EIP-8483 contract | 160,126 | 0 | 1,249 | 624 |
| honest, reused slots, constant-fee contract | 149,896 | 0 | 1,334 | 667 |
| honest, reused slots, gas only | 143,896 | 0 | 1,389 | 694 |
| junk, new slots, batched ×10 | 291,212 | 195,840 | 1,021 | 510 |
| junk, reused slots, batched ×10 | 130,396 | 0 | 1,533 | 766 |

Junk needs only 2 of the 5 storage words to be non-zero, because the contract never reads the others, and batching 10 per transaction lowers its execution-budget charge by 13%, from 149,896 to 130,396 gas (for honest requests batching would save 19%). So the attacker pays less gas per registration than honest validators. A full block of junk adds 509 entries to the queue beyond the 1,024 drained.

### 6.2 Starting base fee and regime per demand case

From the Glamsterdam run `20260907T122124Z`, settled window at 200M ([1b_demand.md](sections/1b_demand.md)). The block model's warm-up reproduces these (Section 6.4).

| case | demand level $L$ | regime | $B_0$ Glamsterdam (gwei) | $B_0$ block model (gwei) | binding usage / limit |
| --- | ---: | --- | ---: | ---: | ---: |
| low | 1 | floor: below target, base fee at its floor | 2.0e-8 (20 wei) | 3.3e-8 (33 wei) | 0.39 |
| central | 1.5 | near target | 0.00213 | 0.00203 | 0.50 |
| high | 2.5 | near target | 0.372 | 0.366 | 0.50 |

Burst length and lockout ramp depend on $\ln B_0$, so a 10× error in $B_0$ moves a burst by only about 10 blocks of delay.

### 6.3 Block-model refinement and paths

The step 3 base-fee lockout assumed ordinary users stop transacting at once, so the attacker pays for the whole target: an upper bound on hold cost, hence a floor on the window. The block model lets demand respond through a 200-block moving average of price ([4_refinement.md](sections/4_refinement.md)).

- **Base-fee lockout: 1.2–4.8 times the formula window** across the 432 exposure rows with a non-zero base-fee lockout (median 1.59), never shorter. By demand case: 1.2–1.9 (low), 1.3–3.0 (central), 1.7–4.8 (high). At $C_H = 0.02$ ETH, central, the ramp costs 171 ETH instead of 235, and the hold starts at 8.7 ETH per block and settles at 10.8 ETH (ordinary gas falls from 94M to 21M), against the formula's 13.9.
- **Dynamic-fee lockout: close to the formula** in the central case at $C_H = 0.02$ ETH: hold 10.23 against 10.37 ETH per block, window 485 against 482 blocks at 5,000 ETH. The base fee while holding settles at 17.6 gwei, not the static 11.4 gwei, but a lower excess (636 against 637) offsets it. At $C_H = 0.002$ ETH and in high demand the attacker's own gas locks honest validators out, so it lets the excess fall to 0 and the lockout becomes a base-fee lockout with 313–495 registrations per block as filler ([s4_dynamic_hold.md](tables/s4_dynamic_hold.md)).
- **Burst: a loose ceiling.** With Glamsterdam demand present and the attacker at the 1st-percentile tip, higher-tipping ordinary work takes about 91M of each block, and the burst gives only 14–27% of the formula's delay. Bidding the 99th-percentile tip (5 gwei) recovers 88–91%. The burst path below shows both cases at 1,000 ETH: 7.5 against 47.8 blocks of peak delay.
- **Combined lockout ending in a burst gains at most 1 block**: 177 against 176 at 2,000 ETH, 455 against 454 at 5,000 ETH ([s4_combined.md](tables/s4_combined.md)). Burst blocks start at $B^*$ and cost at least 28 ETH each, against about 11 ETH per hold block.
- **Close calls.** Of 72 step 3 close-call rows, 22 change verdict, all from "meets" to "misses" ([s4_close_calls.md](tables/s4_close_calls.md)).

![Base-fee lockout path: base fee, gas split and attacker spend](figures/s4_paths_base_lockout.png)

![Deadline burst path: base fee and queue, at the attacker tip and at the 99th-percentile tip](figures/s7_burst_path.png)

The dynamic-fee lockout path is in [s4_paths_dyn_lockout.png](figures/s4_paths_dyn_lockout.png), the formula-against-model comparison of close calls in [s4_close_calls_formula_vs_model.png](figures/s4_close_calls_formula_vs_model.png), and the combined attack in [s4_combined.png](figures/s4_combined.png).

### 6.4 Validation and cross-checks

Details: [6_validation.md](sections/6_validation.md).

- **Formulas against the model.** With ordinary demand switched off, the block model reproduces the step 3 iterations exactly: burst of 106 blocks and 52.7 blocks of delay at 1,000 ETH; base-fee lockout ramp of 95 blocks, hold of 13.897 ETH per block and 342.9 blocks at 5,000 ETH ([s4_formula_checks.md](tables/s4_formula_checks.md)).
- **Dynamic fee against the contract.** `eip8483/dynamic_fee.py` matches the contract's fee getter on the pinned bytecode, and the block model calls the same functions.
- **Conservation.** Ordinary gas balances to a relative residual of at most $1.3\times10^{-11}$; queue and attacker spend (burn + tips + fees, integer wei) balance exactly; the budget inversion never overspends ([s4_validation.md](tables/s4_validation.md)).
- **Warm-up.** Central and high base fees land within 5% and 2% of Glamsterdam's medians, with binding usage 0.500 against 0.497. The low case lands in the floor regime at 33 wei against 20, which moves a floor-regime burst by about 2 blocks ([s4_warmup.md](tables/s4_warmup.md), [s4_warmup.png](figures/s4_warmup.png)).
- **The existing adversarial analysis's 80%-of-target attacker.** Its arithmetic reproduces exactly: 0.000701 ETH per request, 215 ETH per hour and 5,168 ETH per day of delay, 163 requests per block, 6.3 days of spam per day of delay. Our honest-request gas differs from theirs by 49 gas. Two corrections pull in opposite directions: 2-word batched junk fits 408 per block instead of 163, so a day of delay costs 2,362 ETH at their 1.1 gwei; but holding 80% of the target for days drives the base fee to 2.5 / 23 / 309 gwei (low / central / high) for batched junk, so a day costs about 5,400 / 50,000 / 660,000 ETH. Their conclusions carry over; our pre-activation result rests on block space, not cost ([s4_cross_check_80pct.md](tables/s4_cross_check_80pct.md)).

### 6.5 Assumptions that change a headline answer

- **Honest willingness to pay $C_H$: the largest uncertainty.** Lockout windows scale roughly as $1/C_H$: 18.4 h at 0.002 ETH against 1.52 h at 0.02 ETH (gas only, 5,000 ETH). $C_H$ also decides which attack sets the window and whether a 0.0005 ETH fee is a small or a large share of it. A single, fixed $C_H$ for everyone is pessimistic; real validators would pay more as the deadline nears.
- **Ejection rule.** $C_H$ is grounded in the cost of being ejected and re-entering. The rule is still "TBD". If unregistered validators kept their stake but left it exposed to quantum attack instead, $C_H$ would be far higher, and every lockout window far shorter.
- **Demand level.** Since step 4, base-fee lockouts depend on demand: at 5,000 ETH and $C_H = 0.02$ ETH, gas only gives 1.37 / 1.52 / 1.90 h for low / central / high demand, and 15.6 / 18.4 / 28.6 h at $C_H = 0.002$ ETH ([s5_q1q2_sensitivity.md](tables/s5_q1q2_sensitivity.md)). High demand removes some feasible fees in Q3.
- **Demand elasticity $\epsilon$: the main modelling uncertainty after $C_H$.** The refinement rests on how much ordinary gas survives at $B^*$, 100–2,000 times the normal price, which extrapolates $\epsilon = 0.2$ far beyond Glamsterdam's calibrated range. We reran the refined windows at $\epsilon$ = 0.1 and 0.3 (both calibrated by Glamsterdam, each with its own warm-up) and at 0.5 and 1.0 (stress cases, with the demand curve bent through the $\epsilon = 0.2$ settled point so only the price response differs) ([4_refinement.md §4.7](sections/4_refinement.md), [s4_elasticity.md](tables/s4_elasticity.md)). The base-fee lockout's model/formula ratio falls from 1.6–1.9 at $\epsilon = 0.1$ to 1.03–1.04 at $\epsilon = 1.0$ and never goes below 1, so the step 3 formula is the very-elastic limit and a firm floor. Lowering the demand floor from 0.05 to 0.01 has no effect at $\epsilon = 0.2$; at $\epsilon = 1.0$ it takes the ratio to 1.01. The qualitative answers do not change: lockouts set the window at large budgets, a constant fee lengthens the base-fee lockout, and no fee meets 1 hour against a large attacker or at low $C_H$. From $\epsilon = 0.3$ up, the dynamic-fee lockout sets EIP-8483's window at large budgets; at $\epsilon = 0.1$ (floor regime) the burst sets the gas-only and constant-fee windows at 1,000 ETH and $C_H = 0.02$ ETH.

  Refined $\Delta$ in hours, central demand level, 30/90, $W$ = 5,000 ETH; formula = step 3:

  | $C_H$ (ETH) | policy | $\epsilon$ = 0.1 | 0.2 (main) | 0.3 | 0.5 | 1.0 | formula |
  | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
  | 0.02 | gas only | 1.85 | 1.52 | 1.36 | 1.19 | 1.18 | 1.14 |
  | 0.02 | constant 0.0005 ETH | 1.98 | 1.63 | 1.46 | 1.27 | 1.27 | 1.23 |
  | 0.02 | EIP-8483 | 2.07 | 1.70 | 1.59 (D) | 1.54 (D) | 1.54 (D) | 1.61 (D) |
  | 0.002 | gas only | 22.0 | 18.4 | 16.4 | 12.9 | 12.3 | 12.0 |
  | 0.002 | constant 0.0005 ETH | 31.4 | 26.5 | 23.6 | 18.2 | 17.2 | 16.6 |
  | 0.002 | EIP-8483 | 24.7 | 20.7 | 18.4 | 16.0 (D) | 16.2 (D) | 19.5 (D) |

  Every window is set by the base-fee lockout unless marked D (dynamic-fee lockout).

  ![Refined exposure window against elasticity](figures/s4_elasticity.png)
- **Demand response speed.** At $C_H = 0.02$ ETH and 5,000 ETH, the window is 444 blocks with instant response, 455 with Glamsterdam's 200-block response and 486 with a 1,000-block response, against 343 with no ordinary demand ([s4_sensitivity.md](tables/s4_sensitivity.md)). The refinement is about how much demand survives at $B^*$, not the lag.
- **Junk storage words.** The pre-activation shortfall would stay above 1 even if junk needed no new storage (1.34 at 30/30); it grows with each word.
- **Not headline-changing:** the timeline (does not change $\Delta$), $N_H$ (scales honest totals), the binding-usage adjustment $\kappa$ (2–3%) and PR #12911's extra fields (about 2% on burst capacity).

## 7. What changed since the intermediate report

Step 4 revised three of the intermediate report's findings and claims.

- **Finding 6 (dynamic-fee hold), partly revised.** The hold cost is still about the same as the base-fee hold, and the ramp is still the dynamic fee's real advantage. But the step 3 static base fee while holding (11.4 gwei) is not a bound in either direction; the model settles at 17.6 gwei. At $C_H = 0.002$ ETH and in high demand, the dynamic-fee lockout turns into a base-fee lockout with fewer than 512 registrations per block, and in high demand at $C_H = 0.002$ ETH its window is 19 times step 3's. Once demand reacts, the base-fee lockout buys as long a window or longer than the dynamic-fee lockout at large budgets.
- **Finding 7 (policy ordering), revised.** EIP-8483 is still shortest at small budgets. At large budgets it is still longest at $C_H = 0.02$ ETH, but by 12% over gas only (1.70 h against 1.52 h), not about 40%. The base-fee lockout, not the dynamic-fee lockout, now sets EIP-8483's window at $C_H = 0.002$ ETH from 100 ETH (central and high demand) or 150 ETH (low demand), and at $C_H = 0.02$ ETH from 1,000 ETH in central demand and from 300 ETH in high demand. In low demand at $C_H = 0.02$ ETH, and at $C_H = 0.2$ ETH, the dynamic-fee lockout still sets it at every budget, and so it does at large budgets from $\epsilon = 0.3$ up (Section 6.5). The excess comes from EIP-8483's higher honest gas, not its cheap ramp. At $C_H = 0.002$ ETH the constant fee, not EIP-8483, gives the longest window.
- **"The base-fee lockout depends little on demand", reversed.** The under-6% demand effect held only for the upper-bound formula. With demand response, high demand gives much longer base-fee lockouts: 1.37 / 1.52 / 1.90 h for low / central / high at $C_H = 0.02$ ETH and 5,000 ETH.

Other changes:

- **Base-fee lockout windows grew by 1.2–4.8 times** (median 1.59). At $C_H = 0.02$ ETH and 5,000 ETH, gas only goes from 1.14 h to 1.52 h. 22 of 72 close calls flip from "meets" to "misses" a target.
- **The burst now includes its own price-out** (1–123 blocks wherever it reaches $B^*$), and the model shows the burst formula is a loose ceiling.
- **Q3 limits tightened.** For 1 day against 5,000 ETH at $C_H = 0.002$ ETH, the limit fell from 0.0007 ETH to 0.0003 ETH, so the 0.0005 ETH reference now fails it.

## 8. Limitations

- **Bounds, not forecasts.** Each window is the attacker's best case under stated assumptions: a single, fixed $C_H$ for all validators, an attacker with perfect control of its own transactions, and no reaction from builders or the community.
- **$C_H$ is a judgement.** It rests on what ejection costs, under an ejection rule that is still undecided.
- **Demand extrapolation.** The refined lockouts extrapolate the demand curve to about 2,000 times the normal price, far beyond what Glamsterdam calibrated. This is the main modelling uncertainty after $C_H$. The elasticity sweep bounds it: the windows lie between the $\epsilon = 0.1$ values (about 1.6–1.9 times the formula) and the formula itself, which is the very-elastic limit.
- **Aggregate demand.** The block model has no mempool or individual transactions. Its demand curve, lag and tip curve come from one Glamsterdam simulator run, and its deterministic warm-up sits at 33 wei instead of 20 in the low case.
- **Tip quantiles** come from a 13-hour slice of source blocks.
- **Dynamic-fee costs in Q2's cost tables use the step 3 formula** (ramp 0.31 ETH, hold 10.4 ETH per block, fee/gas split); the model agrees within 4% on windows in the central case at 1,000–5,000 ETH.
- **Only three attacks.** Attacks outside this set, and other reasons to charge a fee (state growth, griefing the consensus layer), are not analysed.
- **The validator count** has no independent cross-check, and the predeploy address is TBD (it does not affect gas).

## 9. How to reproduce

```bash
bash run_all.sh          # steps 2–6 and tests, from the committed inputs/
bash run_all.sh --all    # also regenerate inputs/ from their sources (steps 1a–1d and the step 4 calibration)
```

`--all` needs local clones of ethereum/EIPs and execution-specs, the glamsterdam-gas-limit-sim at `5f520ed` with run `20260907T122124Z`, `uv`, and network access to a public beacon node. All other steps read only `inputs/`.

| Step | Script | Writes |
| --- | --- | --- |
| 1a | `s1a_pin_protocol.py` | `inputs/eip8483_pin.json`, `inputs/contracts/` |
| 1b | `s1b_measure_gas.py` (in `.venv-evm`) | `inputs/registration_gas.json` |
| 1c | `s1c_glamsterdam_inputs.py` | `inputs/demand_*`, `inputs/tip_distribution.csv` |
| 1d | `s1d_validator_count.py --slot 15852928` | `inputs/validators.json` |
| 2 | `s2_scenarios.py` | `inputs/scenarios.json` |
| 3 | `s3_bounds.py` | `results/s3_*.csv`, `report/tables/s3_*`, `report/figures/s3_*` |
| 4 (calibration) | `s4_calibration.py` | `inputs/references/` |
| 4 and 6 | `s4_refine.py` | `results/s4_*.csv`, `report/tables/s4_*`, `report/figures/s4_*` |
| 4 (elasticity sweep) | `s4_elasticity.py` | `results/s4_elasticity*.csv`, `report/tables/s4_elasticity.md`, `report/figures/s4_elasticity.png` |
| 5 | `s5_answers.py` | `results/s5_*.csv`, `report/tables/s5_*`, `report/figures/s5_*` |
| 7 | `s7_final_figures.py` (run separately, not in `run_all.sh`) | `report/figures/s7_burst_path.png` |

All results are deterministic: the block model has no random draws, so a rerun reproduces every number. The test suite gives 95 passed and 40 skipped in `.venv` (the skipped tests need the EVM environment); in `.venv-evm`, the 58 EVM tests pass.

## Appendix A: exposure window at every tested budget

Central demand, 30/90 timeline. Each cell gives $\Delta$ with the setting attack (b = burst, L = base-fee lockout, D = dynamic-fee lockout). Source: `results/s5_exposure_misses.csv`. $C_H = 0.2$ ETH is in [s5_q1q2_window.md](tables/s5_q1q2_window.md).

| $C_H$ (ETH) | $W$ (ETH) | gas only | constant 0.0005 ETH | EIP-8483 |
| --- | ---: | --- | --- | --- |
| 0.002 | 100 | 0.354 h (L) | 0.522 h (L) | 0.403 h (L) |
| 0.002 | 150 | 0.544 h (L) | 0.791 h (L) | 0.616 h (L) |
| 0.002 | 200 | 0.731 h (L) | 1.06 h (L) | 0.826 h (L) |
| 0.002 | 300 | 1.1 h (L) | 1.59 h (L) | 1.24 h (L) |
| 0.002 | 500 | 1.84 h (L) | 2.65 h (L) | 2.07 h (L) |
| 0.002 | 700 | 2.58 h (L) | 3.71 h (L) | 2.9 h (L) |
| 0.002 | 1,000 | 3.68 h (L) | 5.3 h (L) | 4.14 h (L) |
| 0.002 | 1,500 | 5.52 h (L) | 7.95 h (L) | 6.22 h (L) |
| 0.002 | 2,000 | 7.36 h (L) | 10.6 h (L) | 8.29 h (L) |
| 0.002 | 3,000 | 11.0 h (L) | 15.9 h (L) | 12.4 h (L) |
| 0.002 | 4,000 | 14.7 h (L) | 21.2 h (L) | 16.6 h (L) |
| 0.002 | 5,000 | 18.4 h (L) | 26.5 h (L) | 20.7 h (L) |
| 0.02 | 100 | 0.144 h (b) | 0.131 h (b) | 0.0305 h (D) |
| 0.02 | 150 | 0.149 h (b) | 0.141 h (b) | 0.0459 h (D) |
| 0.02 | 200 | 0.154 h (b) | 0.147 h (b) | 0.0614 h (D) |
| 0.02 | 300 | 0.162 h (b) | 0.156 h (b) | 0.0922 h (D) |
| 0.02 | 500 | 0.187 h (b) | 0.181 h (b) | 0.154 h (D) |
| 0.02 | 700 | 0.197 h (b) | 0.196 h (b) | 0.216 h (D) |
| 0.02 | 1,000 | 0.275 h (L) | 0.297 h (L) | 0.314 h (L) |
| 0.02 | 1,500 | 0.433 h (L) | 0.466 h (L) | 0.49 h (L) |
| 0.02 | 2,000 | 0.589 h (L) | 0.633 h (L) | 0.665 h (L) |
| 0.02 | 3,000 | 0.899 h (L) | 0.965 h (L) | 1.01 h (L) |
| 0.02 | 4,000 | 1.21 h (L) | 1.3 h (L) | 1.36 h (L) |
| 0.02 | 5,000 | 1.52 h (L) | 1.63 h (L) | 1.7 h (L) |

## Appendix B: section files

- [A. Protocol pin and gas per registration](sections/1a_protocol.md)
- [B. Ordinary demand: starting base fee, regime and tips](sections/1b_demand.md)
- [C. Validator count and scenarios](sections/2_scenarios.md)
- [D. Bounding each attack (step 3)](sections/3_bounds.md)
- [E. Refining the formulas with the block model (step 4)](sections/4_refinement.md)
- [F. Answers to the three questions (step 5)](sections/5_answers.md)
- [G. Validation (step 6)](sections/6_validation.md)
- [Intermediate report (steps 1–3)](intermediate_report.md), [MODEL.md](../MODEL.md), [PLAN.md](../PLAN.md)
