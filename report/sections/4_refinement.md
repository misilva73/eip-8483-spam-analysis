# 4. Refining the formulas with the block model

Step 3 bounded each attack with a closed-form formula. Two of those formulas ignore how ordinary users react. The base-fee lockout assumed users stop transacting at once, so the attacker pays for the whole 100M target. The dynamic-fee lockout took the base fee from a static equilibrium. Step 4 replaces both with the deterministic block model of MODEL.md §5 and checks the burst formula against it. Since each lockout path depends only on the demand case and the price level held, one run per case gives a spend curve that covers every budget. So the refinement covers the full step 3 exposure table and the full constant-fee grid, not only the close calls.

## 4.1 The block model

Each 12-second block, the model does the following:

- **Demand.** Ordinary users submit $m_t E_0$ execution gas and $m_t S_0$ state gas, with $m_t = L\,\mathrm{clamp}((\bar P_t/P_0)^{-\epsilon}, 0.05, 20)$. The price signal $\bar P$ is a 200-block moving average of base fee plus the ordinary tip, so demand needs about 40 minutes to respond.
- **Packing.** Ordinary work that tips more than the attacker goes in first, then the attacker, then the rest. Both 200M budgets bind.
- **Backlog.** Work that does not fit carries over. As in the Glamsterdam simulator, a transaction's fee cap scales with the base fee it arrives at. So queued work becomes ineligible if the base fee later climbs past its headroom, and it stays queued rather than disappearing.
- **Base fee.** The integer EIP-1559 rule on $U = \max(E, S)$.

Where MODEL.md is silent, the model follows the simulator at its pinned commit `5f520ed`. The calibration is in `inputs/references/` and is produced by `scripts/s4_calibration.py`. Three choices differ from a literal reading of MODEL.md:

- **Gas per unit of demand.** The simulator's sampler delivers 37.3M execution and 25.2M state gas per unit of $m$, not the trace averages of 36.0M and 25.3M. The model uses the simulator's values.
- **Binding usage.** In the simulator each block's mix is random, so the binding budget $\max(E,S)$ averages $\kappa = 1.058$ times the execution gas. A fixed mix would settle at a much lower base fee. The model therefore adds $(\kappa-1)$ times the ordinary execution gas to the usage the base fee sees. Dropping this ($\kappa = 1$) changes lockout windows by 2–3% (`s4_sensitivity.md`).
- **Ordinary tip.** The mean tip $\pi(B)$ follows the simulator's fee-cap rule applied to the cached trace slice. It is rescaled to the simulator's realised mean tip at the three settled cases. It enters only the price signal, where it matters only near the floor.

## 4.2 Warm-up

Each run starts from the simulator's own initial conditions: base fee 0.0847 gwei, gas limit ramping from 60M, price signal at $P_0$. The model then runs 7,200 blocks without the attacker, and the attack starts from the settled state at the end.

| case | B0 Glamsterdam (gwei) | B0 model (gwei) | binding usage / G, Glamsterdam | binding usage / G, model | demand multiplier, Glamsterdam / model |
| --- | ---: | ---: | ---: | ---: | --- |
| low (floor) | 2.0e-8 | 3.3e-8 | 0.387 | 0.383 | 1.95 / 1.94 |
| central | 0.00213 | 0.00203 | 0.497 | 0.500 | 2.54 / 2.53 |
| high | 0.372 | 0.366 | 0.497 | 0.500 | 2.54 / 2.53 |

The near-target cases land within 5% of Glamsterdam's base fee. The low case lands in the floor regime as it should, at 33 wei instead of 20. The integer EIP-1559 decrement is zero below about 34 wei at this usage, so a deterministic run sticks where it first lands; the simulator's noise pushes it lower. Burst length and lockout ramp depend on $\ln B_0$, so this changes no result materially. Full table: `report/tables/s4_warmup.md`, figure `s4_warmup.png`.

## 4.3 Base-fee lockout with demand response

**Strategy.** The attacker fills each block behind higher-tipping ordinary work until one more block can lift the base fee to the lockout level $B^*$. In the last ramp block it adds just enough to land on $B^*$. After that, each block it adds just enough filler gas that the next base fee stays at or above $B^*$. The hold cost per block is the attacker's gas times $(B^* + \tau_A)$. We record the cumulative spend and invert it for every budget. The window is the number of hold blocks the budget pays for after the ramp, the same convention as step 3.

**What changes against the formula.**

- **The ramp is cheaper.** Ordinary users still fill about half of each ramp block, so the attacker pays for the rest only: 171 ETH instead of 235 ETH at $B^* = 139$ gwei in central demand.
- **The hold starts cheaper and gets dearer.** The price signal already moves during the 91-block ramp, so by the time the ramp ends ordinary execution gas has fallen from 94M to about 35M. The first hold block costs 8.7 ETH (figure `s4_paths_base_lockout.png`). Over the next 200–400 blocks ordinary gas falls to 21M, and the attacker's share climbs to 78M: a settled hold of 10.8 ETH per block against the formula's 13.9.
- **Demand level now matters.** In high demand ordinary users keep much more gas at $B^*$, so the hold is far cheaper. Step 3's statement that the demand case moves a lockout window by under 6% held only for the upper-bound formula. With demand response the base-fee lockout window is 1.2–1.9 times the formula's in the low case, 1.3–3.0 in central and 1.7–4.8 in high.

**Result.** Across all 648 exposure rows and 5,600 fee-grid rows, the model's base-fee lockout window is 1.20–4.8 times the formula window on the exposure table (median 1.59), and up to 148 times on the fee grid. It is never shorter, as expected, because the formula's hold cost is an upper bound. Ratios far above 2 occur where $B^*$ is close to the settled base fee, at fees approaching $C_H$; there ordinary users keep the target nearly full on their own.

**Headline: central demand, 30/90, exposure window in hours** (formula → model). The full table, including the burst and $C_H = 0.2$ ETH, is in `report/tables/s4_headline.md`.

| $C_H$ (ETH) | $W$ (ETH) | gas only | constant 0.0005 ETH | EIP-8483, base-fee lockout | EIP-8483, dynamic-fee lockout | Δ refined (gas only / constant / EIP-8483) |
| --- | ---: | --- | --- | --- | --- | --- |
| 0.002 | 1,000 | 2.35 → 3.68 | 3.28 → 5.30 | 2.62 → 4.14 | 3.90 → 4.03 | 3.68 / 5.30 / 4.14 |
| 0.002 | 5,000 | 12.0 → 18.4 | 16.6 → 26.5 | 13.3 → 20.7 | 19.5 → 20.6 | 18.4 / 26.5 / 20.7 |
| 0.02 | 1,000 | 0.18 → 0.28 | 0.20 → 0.30 | 0.21 → 0.31 | 0.32 → 0.31 | 0.28 / 0.30 / 0.31 |
| 0.02 | 5,000 | 1.14 → 1.52 | 1.23 → 1.63 | 1.28 → 1.70 | 1.61 → 1.62 | 1.52 / 1.63 / 1.70 |

Two consequences follow:

- **The policy ordering at large budgets narrows.** EIP-8483 is still the longest, but it now leads gas only by 12% at 5,000 ETH and $C_H = 0.02$ ETH (1.70 h against 1.52 h), down from 41%. Under EIP-8483 the base-fee lockout now edges out the dynamic-fee lockout.
- **The constant fee keeps the longest window at $C_H = 0.002$ ETH.** Its fee uses up a quarter of what honest validators will pay.

**Close calls.** Of the 72 step 3 close-call rows in the 30/90 timeline, 22 change their verdict against a target, and all 22 move from "meets" to "misses":

- **1-hour target.** The verdict changes for every policy at $C_H = 0.02$ ETH from 3,000–4,000 ETH, and at $C_H = 0.002$ ETH from 200–300 ETH.
- **1-day target.** The constant fee at $C_H = 0.002$ ETH misses at 5,000 ETH in central demand: 26.5 h against the formula's 16.6 h. It also misses at 4,000–5,000 ETH in high demand, and so does EIP-8483 at 5,000 ETH in high demand.

Table `report/tables/s4_close_calls.md`, figure `s4_close_calls_formula_vs_model.png`.

**How sensitive.** In the central case at $C_H = 0.02$ ETH and 5,000 ETH, the model window is 455 blocks with Glamsterdam's 200-block response. Other response speeds give:

- 444 blocks if users respond within one block. This equals the static-demand case.
- 486 blocks with a 1,000-block response.
- 343 blocks with no ordinary demand at all (the formula).

So the refinement is mostly about how much demand survives at $B^*$, not about the lag.

## 4.4 Dynamic-fee lockout (EIP-8483)

**Strategy.** Each block the attacker submits the fewest registrations such that an honest registration in the next block costs more than $C_H$. That cost is the fee at the next excess plus honest gas at the next base fee. Both rise with the attacker's count, so a bisection finds it.

The first block is the ramp: about 1,150 registrations at $C_H = 0.02$ ETH. That is more than fit behind higher-tipping ordinary work at $\tau_A$, so for that one block the attacker bids the 99th-percentile tip (5 gwei, about 0.75 ETH extra). Without that bid, the ramp spills over three blocks and costs 43 ETH instead of 4 at $C_H = 0.2$ ETH.

**The base fee while holding.** In central demand at $C_H = 0.02$ ETH:

- The base fee rises from 0.002 gwei, overshoots to about 25 gwei while ordinary users catch up, and settles at 17.6 gwei (figure `s4_paths_dyn_lockout.png`).
- Step 3's static equilibrium gave 11.4 gwei. Almost all of the difference is the calibration above: $\kappa$ and the simulator's gas per unit of demand.
- The hold cost barely moves: 10.23 against 10.37 ETH per block. Higher honest gas cost lets the excess sit one step lower (636 against 637), and that offsets the attacker's dearer gas, as MODEL.md §4.3 expected.
- The window at 5,000 ETH is 485 blocks against 482.

**Where the model departs from the formula** (`report/tables/s4_dynamic_hold.md`):

- **Cheaper hold.** At $C_H = 0.002$ ETH, and in high demand at $C_H = 0.02$ ETH, the attacker's own gas lifts the base fee enough to lock honest validators out by gas alone. The attacker then lets the excess fall to 0 and holds with 313–495 registrations per block. In effect the dynamic-fee lockout turns into a base-fee lockout that uses registrations as filler. In high demand at $C_H = 0.002$ ETH this makes the window 19 times step 3's (9,767 against 509 blocks at 5,000 ETH). Step 3 forced 512 registrations per block, which pushed the base fee to 147 gwei for no benefit.
- **Somewhat shorter windows.** In the low (floor) case the base fee needs about 300 blocks to climb from 33 wei. Until then honest gas is negligible, so the attacker must hold the excess one step higher, which costs 6% more per block. The model window is about 4% below the formula: 466 against 486 blocks at $C_H = 0.02$ ETH and 5,000 ETH.
- **Small budgets.** The 0.75 ETH ramp tip shortens windows by up to 18% at 100–150 ETH.

**This contradicts step 3 in two places.** First, the formula's static $B_{\mathrm{hold}}$ is not a bound in either direction. Second, under EIP-8483 the refined window $\Delta$ is lower than step 3's in 74 of 648 exposure rows, by at most 8%. These are rows where the dynamic-fee lockout set the window and the refined base-fee lockout does not overtake it. In 76 rows the refined base-fee lockout now sets the EIP-8483 window instead.

## 4.5 Burst: formula against model, and the price-out after a burst

**The formula is a ceiling.** With Glamsterdam demand present and the attacker at $\tau_A$, higher-tipping ordinary work takes about 91M of each block. That leaves the attacker 874 registrations, fewer than the 1,024 drained, so the queue barely grows:

- 7.5 blocks of delay at 1,000 ETH against the formula's 52.7, and 11.9 against 59.7 at 5,000 ETH (central demand).
- To get close to the formula, the attacker must bid the 99th-percentile tip and go ahead of 99% of ordinary work. That gives 47.8 and 54.5 blocks, 0.91 of the formula (`report/tables/s4_formula_checks.md`).
- With ordinary demand switched off, the model reproduces the formula exactly (106 burst blocks, 52.7 blocks of delay).

**Price-out after a burst** (raised by the answers agent). Each burst block raises the base fee by 12.5%. Under the ceiling assumption, the base fee reaches $B^*$ before the burst ends: 2,790 gwei at the end of a 120-block burst from central $B_0$, against $B^* = 139$ gwei at $C_H = 0.02$ ETH. Honest validators are then priced out from the first block with $B \ge B^*$ until the base fee falls back below it. A validator who arrives in that interval submits only once the price drops and then joins the queue. So the exposure is $\max(t_p,\; t_e + \Delta_{\mathrm{burst}}) - t_\star$, where:

- $t_\star$ is the first block with $B \ge B^*$;
- $t_e$ is the end of the burst;
- $t_p$ is the first block after the burst with $B < B^*$.

The model runs the ceiling burst (attacker packed ahead of all ordinary work) and then lets ordinary demand return. After the burst, ordinary users have already cut back (the price signal jumped), so blocks run at 30–60M and the base fee halves about every 7–8 blocks.

- The price-out adds 11 blocks at 1,000 ETH and 25 blocks at 5,000 ETH (central demand, $C_H = 0.02$ ETH, gas only). That matches the answers agent's estimate.
- In general it adds 1–123 blocks wherever the burst reaches $B^*$, and nothing at $C_H = 0.2$ ETH and 1,000 ETH, where the burst stays below $B^* = 1{,}390$ gwei.
- It is in the outputs as `delta_burst_priceout`, folded into `delta_burst_refined`, `delta_blocks_refined` and `setting_attack_refined`.
- It never makes the burst set a window that a lockout set before. At 1,000 ETH and $C_H = 0.02$ ETH, burst plus price-out is 0.21 h against the refined lockout's 0.28 h.

## 4.6 Combined: a lockout that ends in a burst

Central demand, $C_H = 0.02$ ETH, gas only. For each burst length $n$, the attacker spends the rest of its budget on ramp and $k$ hold blocks, then fills $n$ whole blocks with junk from the held price (`report/tables/s4_combined.md`, figure `s4_combined.png`):

- Exposure is $k + n$ plus the larger of the backlog clearing and the price-out after the burst.
- At 2,000 ETH the best split is a one-block burst: 177 blocks against 176 for the plain lockout.
- At 5,000 ETH it is 455 against 454.
- Longer bursts lose quickly, because burst blocks start at $B^*$. Each costs at least 28 ETH, against about 11 ETH per hold block, and buys at most 1.5 blocks of exposure.

This confirms MODEL.md §4.5: combining gains at most one block.

## 4.7 Sensitivity to elasticity and the demand floor

The lengthening in Sections 4.3–4.4 comes from ordinary gas that survives at $B^*$, a price 100–2,000 times the normal one. That rests on $\epsilon = 0.2$ extrapolated far beyond the range Glamsterdam calibrated. We therefore rerun the refined lockouts and the question 3 fee check over seven variants at the central demand level $L = 1.5$, 30/90 timeline (`scripts/s4_elasticity.py`, `report/tables/s4_elasticity.md`, figure `s4_elasticity.png`):

- **$\epsilon$ = 0.1 and 0.3.** Glamsterdam calibrated both. Each has its own warm-up from the simulator's start, and the model matches its settled values (Glamsterdam / model):
  - $\epsilon = 0.1$ is in the floor regime: base fee 25 / 38 wei, binding usage 0.414 / 0.412, demand multiplier 2.10 / 2.09.
  - $\epsilon = 0.3$ is near the target: base fee 0.0257 / 0.0260 gwei, binding usage 0.497 / 0.500, demand multiplier 2.54 / 2.53.
- **$\epsilon$ = 0.5 and 1.0 (stress).** There is no Glamsterdam calibration. These start from the $\epsilon = 0.2$ settled state, with the demand curve pivoted through it ($P_0' = \bar P_s (m_s/L)^{1/\epsilon}$). So only the response to a price change differs.
- **Demand floor $r_{\min}$ = 0.01** instead of 0.05, at $\epsilon$ = 0.2 and 1.0.

**Windows** (central demand, Δ refined in hours, $\epsilon$ = 0.1 / 0.2 / 0.3 / 0.5 / 1.0, formula in brackets):

| $C_H$, $W$ | gas only | constant 0.0005 ETH | EIP-8483 |
| --- | --- | --- | --- |
| 0.02 ETH, 1,000 ETH | 0.39 / 0.28 / 0.24 / 0.21 / 0.21 (0.18) | 0.39 / 0.30 / 0.27 / 0.22 / 0.22 (0.20) | 0.38 / 0.31 / 0.32 / 0.31 / 0.31 (0.32) |
| 0.02 ETH, 5,000 ETH | 1.85 / 1.52 / 1.36 / 1.19 / 1.18 (1.14) | 1.98 / 1.63 / 1.46 / 1.27 / 1.27 (1.23) | 2.07 / 1.70 / 1.59 / 1.54 / 1.54 (1.61) |
| 0.002 ETH, 1,000 ETH | 4.37 / 3.68 / 3.28 / 2.56 / 2.42 (2.35) | 6.25 / 5.30 / 4.73 / 3.62 / 3.39 (3.28) | 4.91 / 4.14 / 3.69 / 3.19 / 3.23 (3.90) |
| 0.002 ETH, 5,000 ETH | 22.0 / 18.4 / 16.4 / 12.9 / 12.3 (12.0) | 31.4 / 26.5 / 23.6 / 18.2 / 17.2 (16.6) | 24.7 / 20.7 / 18.4 / 16.0 / 16.2 (19.5) |

**How the base-fee lockout behaves.** Its model/formula ratio falls steadily as demand becomes more elastic, and never drops below 1:

| $\epsilon$ | 0.1 | 0.2 | 0.3 | 0.5 | 1.0 |
| --- | --- | --- | --- | --- | --- |
| model/formula | 1.6–1.9 | 1.33–1.61 | 1.19–1.44 | 1.04–1.10 | 1.03–1.04 |

At $\epsilon = 1$ the demand floor binds ($0.05 L$ of trace demand survives). Lowering the floor to 0.01 takes the ratio to 1.01, the formula. At $\epsilon = 0.2$ the floor does not bind and lowering it changes nothing.

**What else changes.** In the $\epsilon = 0.1$ floor regime the burst sets the window at 1,000 ETH and $C_H = 0.02$ ETH (0.39 h), because $B_0$ is lower. Under EIP-8483 the dynamic-fee lockout sets the window from $\epsilon = 0.3$ upward, at about 1.54 h, slightly below its formula's 1.61 h (Section 4.4).

**Question 3: fees in the grid that meet each target**, for $W_p$ = 500–5,000 ETH and $C_H$ = 0.002 and 0.02 ETH.

*Holds for every $\epsilon$ and floor tested:*

- No constant fee meets a 1-hour target at $C_H = 0.002$ ETH, for any $W_p$.
- No constant fee meets a 1-hour target at $C_H = 0.02$ ETH against 5,000 ETH.
- The 1-week verdicts do not change.
- At $C_H = 0.02$ ETH, every 1-day verdict is unchanged.
- At $C_H = 0.002$ ETH, every 1-day target has a feasible band starting at zero.

*Depends on $\epsilon$:*

- **1 hour, $C_H = 0.02$ ETH, $W_p = 4{,}000$ ETH.** No fee works at $\epsilon \le 0.3$. At $\epsilon = 0.5$ and 1.0, fees up to 0.0003 ETH meet it (up to 0.0007 ETH with the 0.01 floor), so the 0.0005 ETH reference passes only in the most elastic floor case.
- **1 hour, $C_H = 0.02$ ETH, $W_p = 3{,}000$ ETH.**
  - At $\epsilon = 0.1$ no fee works.
  - At $\epsilon = 0.2$ the feasible band is 0–0.001 ETH.
  - It widens to 0.002 ETH ($\epsilon = 0.3$), 0.005 ETH ($\epsilon \ge 0.5$) and, at $\epsilon = 1$, 0.015 ETH against 1,000 ETH.
- **The 0.0005 ETH reference against 1 day, $C_H = 0.002$ ETH, 5,000 ETH.** It fails at $\epsilon \le 0.2$; the band is 0–0.00007 ETH at 0.1 and 0–0.0003 ETH at 0.2. It passes at $\epsilon \ge 0.3$, with fees up to 0.0005 ETH at 0.3 and 0.0007 ETH at 0.5–1.0.
- **The 0.0005 ETH reference against 1 day, $C_H = 0.002$ ETH, 4,000 ETH.** It fails at $\epsilon = 0.1$ (band up to 0.0003 ETH) and passes from 0.2.
- **1 day, $C_H = 0.002$ ETH, 3,000–4,000 ETH.** The upper end of the band moves between 0.0003 and 0.001 ETH.

**Conclusion.** The qualitative answers do not depend on the elasticity:

- Lockouts set the window at large budgets.
- A constant fee lengthens the base-fee lockout. The constant fee gives the longest window at $C_H = 0.002$ ETH, and EIP-8483 the longest at $C_H = 0.02$ ETH.
- No constant fee meets 1 hour against a large attacker or at low $C_H$.
- Combining attacks gains nothing.

How much longer the refined windows are than the formula does depend on $\epsilon$: about 1.6 times at $\epsilon = 0.2$, 1.2–1.4 times at 0.3, and almost nothing at $\epsilon \ge 0.5$. The step 3 formula is the elastic limit, and the $\epsilon = 0.1$ calibration is about 1.8 times it.

A few fee verdicts near a threshold flip within Glamsterdam's calibrated range of 0.1–0.3:

- whether 0.0005 ETH meets 1 day against 5,000 ETH at $C_H = 0.002$ ETH;
- whether anything meets 1 hour against 3,000 ETH at $C_H = 0.02$ ETH.

Those answers should be stated as depending on demand elasticity. Outside that range, at stress values of 0.5 and above, one "none" verdict also flips: 1 hour against 4,000 ETH at $C_H = 0.02$ ETH.

## How to reproduce

`.venv/bin/python scripts/s4_refine.py` takes about a minute and reads `inputs/` and `inputs/references/`. It writes `results/s4_*.csv`, `report/tables/s4_*.md` and `report/figures/s4_*.png`. `.venv/bin/python scripts/s4_calibration.py` regenerates the calibration files from the simulator at `5f520ed`; it reads the simulator only. `.venv/bin/python scripts/s4_elasticity.py` (about 50 s) runs Section 4.7 and writes `results/s4_elasticity*.csv`, `report/tables/s4_elasticity.md` and `report/figures/s4_elasticity.png`.
