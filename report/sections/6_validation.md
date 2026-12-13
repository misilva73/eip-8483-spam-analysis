# 6. Validation

PLAN.md step 6 asks for four checks:

- the formulas against the block model on a few cases;
- the dynamic-fee arithmetic against the contract;
- queue and budget conservation, plus a warm-up near Glamsterdam's settled values;
- a reproduction of the existing adversarial analysis's attacker at 80% of the gas target.

## 6.1 Formulas against the block model

With ordinary demand switched off ($L = 0$), the block model must reduce to the step 3 iterations. It does, exactly:

- The burst gives 106 blocks and 52.7 blocks of delay at 1,000 ETH, as in the formula.
- The base-fee lockout gives a 95-block ramp, a hold of 13.897 ETH per block and 342.9 blocks at 5,000 ETH, as in the formula.

With demand present, the results come out where the formulas' assumptions say they should (`report/tables/s4_formula_checks.md`):

- **Burst.** The burst formula is a ceiling. At $\tau_A$ the model burst gives 14–27% of the formula's delay. Even ahead of 99% of ordinary work at a 5 gwei tip it gives 88–91%.
- **Base-fee lockout.** The formula is a floor: 1.33 times longer in the model at 5,000 ETH in central demand.
- **Dynamic-fee lockout.** Within 1% of the formula in central demand at $C_H = 0.02$ ETH. It departs where the static equilibrium misreads the hold (Section 4.4).

## 6.2 Dynamic fee against the contract

Already covered in step 3. `tests/test_dynamic_fee.py` checks `eip8483/dynamic_fee.py` against the contract's fee getter on the pinned bytecode. The block model calls the same functions (`attacks.block_dynamic_fees`, `attacks.dyn_fee`), so it inherits that check.

## 6.3 Conservation

Every run tracks three balances (`report/tables/s4_validation.md`):

- **Ordinary gas.** Arrived minus included minus the change in backlog is under 0.11 gas over billions of gas, a relative residual of at most $1.3\times10^{-11}$ (floating-point rounding).
- **Registration queue.** Entries in minus entries out equals the queue, exactly.
- **Attacker spend.** Cumulative spend equals the sum of per-block burn, tips and fees, exactly in integer wei.

The budget inversion never overspends: the spend at the reported window is within $10^{-6}$ of the budget and never above it. `tests/test_block_model.py` repeats these checks. It also checks block capacity: attacker plus ordinary gas never exceeds 200M in either budget.

## 6.4 Warm-up against Glamsterdam

From the simulator's own start, the deterministic model settles as follows (Section 4.2, `report/tables/s4_warmup.md`):

- **Central and high cases.** Base fees within 5% and 2% of Glamsterdam's medians (0.00203 against 0.00213 gwei, and 0.366 against 0.372 gwei). Binding usage at the target (0.500 against 0.497). Demand multipliers within 0.3%.
- **Low case.** Lands in the floor regime at 33 wei against 20, with binding usage 0.383 against 0.387. The integer EIP-1559 rule cannot step down below about 34 wei at that usage, and only the simulator's noise takes it lower. The difference moves a floor-regime burst by about 2 blocks of delay.

Usage and base fee are partly calibrated: $\kappa$ and the gas per unit of demand come from the same simulator runs. The base-fee level, however, is an output. It depends on the demand curve, the tip curve and the integer rule.

## 6.5 Cross-check: the adversarial analysis's 80% attacker

The pinned analysis is saved as `inputs/references/adversarial-analysis_f7bab75.md` (nerolation/EIPs `f7bab75`, sha256 `ec5c6389…1bb1`). It assumes:

- a 1.1 gwei gas price (0.1 gwei base fee plus a 1 gwei tip);
- an attacker using 80% of the gas target;
- honest-format requests, 637,229 gas of which 489,600 is state gas.

Results (`report/tables/s4_cross_check_80pct.md`, figure `s4_cross_check_80pct.png`):

**1. Their arithmetic reproduces exactly.** 0.000701 ETH per request, 215 ETH per hour and 5,168 ETH per day of delay, 163 requests per block at a 100M target, and 6.3 days of spam per day of delay. After activation we get 533 requests per block at 80% of the target; they print 534, rounding 533.7 up instead of down.

**2. Our gas measurements barely differ from theirs.** Their honest request is 637,229 gas against our 637,180 on the same bytecode (49 gas). The difference is the attacker case:

- Junk needs only 2 new storage words and batches 10 per transaction, so it costs 291,212 gas with 195,840 state gas.
- That fits 408 junk requests per block at 80% of the target, not 163, and cuts the spam needed from 6.3 to 2.5 days per day of delay.
- At their 1.1 gwei, a day of delay costs 2,362 ETH instead of 5,168.
- This is why step 3's pre-activation bound uses 510 junk requests per block at 100% of the target.

**3. Their 1.1 gwei is far too low for an attacker that holds 80% of a budget.** At 80% of the target in state gas, Glamsterdam's ordinary users must cut their state gas to the remaining 20M. In the block model that takes:

- a settled base fee of 2.4 gwei in the low case, 23 gwei in central and 300 gwei in high;
- ordinary demand falling to 0.80 times the trace level, from 1.9–2.5.

At those prices a day of pre-activation delay with 2-word junk costs about 5,400 ETH (low), 50,000 ETH (central) or 660,000 ETH (high), instead of 2,362 ETH at 1.1 gwei. After activation, junk at 80% of the execution budget (613 per block) needs a 29–2,900 gwei base fee, and the queue never grows (613 is below 1,024), as their analysis says.

**What this means.** The analysis's conclusions carry over: no lasting backlog after activation, and pre-activation spam bounded by state gas. Its cost figures are optimistic for the attacker in two ways that pull in opposite directions:

- Junk costs 2.2 times less gas than the honest-format request it assumed, and 2.5 times as many fit per block.
- Holding 80% of a budget for days raises the base fee 2–300 times above 1.1 gwei, depending on demand.

Our pre-activation result in step 3 rests on block space, not cost, so neither changes it.

## How to reproduce

`.venv/bin/python scripts/s4_refine.py` writes all the step 6 tables, alongside step 4's. `.venv/bin/python -m pytest -q` runs `tests/test_block_model.py` with the rest of the suite: 93 passed and 40 skipped, where the skipped tests need the EVM environment.
