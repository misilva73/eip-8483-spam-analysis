## Ordinary demand: starting base fee, regime and tips

All demand inputs come from the published Glamsterdam fee-market run `20260907T122124Z` (simulator commit `5f520ed`, source blocks 25,168,786–25,319,985, 12 demand cells × 50 runs × 7,200 blocks). Nothing was re-simulated. Settled values use the report's steady window: simulated blocks 3,000–7,199 of all 50 runs (210,000 blocks per cell), when the gas limit has been 200M for about six hours and the fee path is flat (figure below).

### Demand cases

The published grid is demand level $L \in \{1, 1.5, 2, 2.5\}$ × elasticity $\epsilon \in \{0.1, 0.2, 0.3\}$. The report does not name a central case, so we hold $\epsilon = 0.2$, the grid value nearest the central empirical estimate 0.175, and vary only $L$:

- **low**, $L=1$: the trace's included-demand lower bound. It settles in the floor regime.
- **central**, $L=1.5$: the middle of the simulator's default level grid (1, 1.5, 2), and the smallest level that reaches the target at $\epsilon=0.2$. Of the two possible middle levels it has the lower base fee, so it makes attacks cheaper, which is the conservative choice.
- **high**, $L=2.5$: the highest level swept, with the highest settled base fee.

| case | $L$ | $\epsilon$ | regime | $B_0$ (gwei) | $B_0$ p10–p90 (gwei) | util. exec | util. state | util. max |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| low | 1 | 0.2 | floor | $2.0\times10^{-8}$ (20 wei) | 19–22 wei | 0.376 | 0.229 | 0.387 |
| central | 1.5 | 0.2 | near target | 0.00213 | 0.00135–0.00302 | 0.485 | 0.302 | 0.497 |
| high | 2.5 | 0.2 | near target | 0.372 | 0.235–0.501 | 0.484 | 0.301 | 0.497 |

$B_0$ is the median base fee over the steady-window blocks; utilisations are medians of execution gas, state gas and their maximum, each divided by $G = 200$M. The values match the report's table, which used a 20,000-block sample, to within 1%. All 12 cells, with the three above marked, are in `inputs/demand_grid.csv`. Nine cells are near target and three are in the floor regime: $(L, \epsilon) = (1, 0.1), (1, 0.2), (1.5, 0.1)$.

**Regime rule.** A cell is `near_target` if its median $\max(E,S)/G$ lies in $[0.45, 0.55]$, and `floor` if it is below 0.45 and $B_0 < 10^{-6}$ gwei (1,000 wei). The script stops with an error on any cell that fits neither. The split is not close: near-target cells have median utilisation 0.497 and $B_0 \ge 2.4\times10^{-4}$ gwei; floor cells have 0.28–0.41 and $B_0$ of 13–25 wei.

**Why the floor is tens of wei, not 1 wei.** The simulator's base-fee guard is 1 wei, but the integer EIP-1559 decrement $\lfloor B (T_G - U) / (8 T_G) \rfloor$ is zero once $B < 8T_G/(T_G-U)$. At $U \approx 0.39G$ that is about 36 wei, and the occasional above-target block pushes $B$ up again, so the base fee sticks at about 20 wei. Use $B_0$ from the table as the starting base fee, not the 1-wei guard.

![Settled base fee by grid cell](../figures/s1c_b0_by_case.png)

![Base-fee paths of the three cases](../figures/s1c_base_fee_paths.png)

### How much the precision of $B_0$ matters

A full block raises the base fee by 12.5%, so reaching $kB_0$ takes $\ln k/\ln 1.125$ full blocks. A tenfold error in $B_0$ therefore shifts a burst of fixed budget by $\ln 10/\ln 1.125 = 19.5$ full blocks. That is about 18 blocks (3.6 minutes) of delay, because each burst block adds $(a-M_R)/M_R \approx 0.93$ blocks of delay. With integer arithmetic, starting at 20 wei it takes 21 full blocks instead, because rounding down loses up to 1 wei per step. In context:

- Spread within a case (p10–p90 of $B_0$, a factor of about 2.2): about ±3 burst blocks.
- Choosing central at $L=2$ instead of $L=1.5$ ($B_0 = 0.061$ gwei): 28 burst blocks.
- Low versus central: 98 burst blocks, so the regime matters far more than precision within a regime.

In the floor regime the base fee is not the main cost at the start of a burst. With $B_0 = 20$ wei, the base fee needs $\ln(\tau_A/B_0)/\ln 1.125 \approx 79$ full blocks just to reach the attacker tip $\tau_A$. Until then the tip term $n\,g_R\tau_A$ dominates the burst cost, so $\tau_A$ matters about as much as $B_0$.

### Demand anchors

| symbol | value | definition |
| --- | ---: | --- |
| $E_0$ | 35.99M gas | trace total execution gas $\max(\text{total}-\text{state},\ \text{calldata floor})$, all replay rows, $/N_B$ |
| $S_0$ | 25.34M gas | trace total state gas $/N_B$ |
| $N_B$ | 151,144 | non-empty source blocks: $(\sum E + \sum S)$ divided by the run's reference gas 61.33M; 56 block numbers in the range contribute no rows |
| $P_0$ | 1.0130 gwei | the run's demand anchor: base fee 0.285 + tip 0.728, gas-weighted by sender gas used |
| $H$, $r_{\min}$, $r_{\max}$ | 200, 0.05, 20 | run manifest |
| base-fee floor | 1 wei | simulator guard (`MIN_BASE_FEE`); effective floor-regime level is 13–25 wei |
| $\tau_H$ | 0.0234 gwei | gas-weighted median historical effective tip |
| $\tau_A$ | 0.000227 gwei | gas-weighted 1st percentile of positive historical tips in source blocks with spare room ($\text{gas used} < $ target) |

$E_0+S_0$ equals the simulator's demand reference quantity exactly. Near-target cells settle at a demand multiplier of 2.54, meaning $2.54(E_0+S_0) = 156$M gas of execution plus state fills the 100M target.

**Tips.** The effective tip of a historical transaction is $\min(\text{max priority fee},\ \text{max fee} - B_{\text{hist}})$, or $\text{gas price} - B_{\text{hist}}$ for legacy and access-list transactions. This is the simulator's rule, floored at zero and weighted by sender gas used, the same weight as $P_0$. The literal smallest tip included in blocks with spare room is zero: 3.6% of gas pays no tip, and the per-block minimum is zero in most such blocks. Those transactions are presumably paid out of band, through bundles or builder payments, which an attacker cannot rely on, so $\tau_A$ uses the low end of the positive tips. Other values for comparison: the most common tip is 0.001 gwei (12% of gas), and the 5th percentile of all tips is 0.000267 gwei. The full quantile table is in `inputs/tip_distribution.csv`.

**Data limits on tips.** Only 3,999 of the 151,144 source blocks are cached locally: blocks 25,300,000–25,303,999, about 13 hours on 2026-06-12, with the same replay configuration hash. The tip quantiles come from this slice. Its mean tip is 0.606 gwei, against 0.728 gwei for the whole trace, so the slice's tips are about 17% lower. $E_0$, $S_0$ and $P_0$ use the whole trace.

**Simulator tips are lower than historical tips at low base fees.** The simulator rescales a dynamic-fee transaction's fee cap by $B/B_{\text{hist}}$ but keeps its priority fee. At a low simulated base fee the cap then binds, and the tip falls to about $B\,(\text{max fee}/B_{\text{hist}} - 1)$. Recomputing the slice's tips this way at each case's $B_0$ reproduces the simulator's realised mean tip within 20% (low 0.045 vs 0.037 gwei; central 0.085 vs 0.073; high 0.54 vs 0.59). The median tip inside the simulation is therefore 31 wei in the low case, 0.0014 gwei in the central case and 0.027 gwei in the high case. These columns are `tip_gwei_sim_*` in `tip_distribution.csv` and `tau_H_sim_gwei` in `demand_cases.csv`. Real wallets set the cap from the current base fee and keep the absolute tip, so the anchors use historical tips. Inside the simulator's floor regime, however, the attacker's $\tau_A$ would sit above about 92% of ordinary gas.

### What the block model (step 4) will need that is not here

- **Which tip distribution to use for packing.** With historical tips, the attacker at $\tau_A$ goes behind about 95% of ordinary gas (91% in the central case with simulator tips). With simulator tips in the floor regime, it goes ahead of about 92%. Spare room makes this irrelevant to whether the attacker is included, but it matters once blocks fill.
- **Starting price signal.** To start without a long warm-up, use the steady-window median price signal $\bar P$ (`price_signal_gwei`: 0.036, 0.073 and 0.944 gwei). It is consistent with MODEL.md's demand rule: $1.5\,(0.0732/1.013)^{-0.2} = 2.54$.
- **Execution/state mix.** At the target the median simulated block holds 96.9M execution and 60.3M state gas, a ratio of 1.61, against $E_0/S_0 = 1.42$ for the trace. State binds in about 19% of near-target blocks (20% in the low case), which an aggregate model with a fixed ratio will never reproduce. This matters for registrations that pay state gas.
- **Variability.** Only medians and p10–p90 of $B_0$ are recorded. The block model is deterministic, so it will not reproduce the factor-2 noise in base fee from block to block.
- **The whole trace's tip distribution**, which needs ClickHouse access, and anything beyond one simulated day.

### How to reproduce

Run `.venv/bin/python scripts/s1c_glamsterdam_inputs.py [--repo PATH]`, then `.venv/bin/python -m pytest tests/test_demand_inputs.py`. The script reads the Glamsterdam checkout without modifying it. It refuses to run unless the checkout is at commit `5f520edc39d9fa8f51135bb632a6ffc54bccde84`, and it records SHA-256 hashes of every input file, none of which are tracked by git, in the `provenance` block of `inputs/demand_anchors.json`. It reads the run's `manifest.json`, `replay_outcome_summary.csv` and `per_step/`, the published `steady_3000_7200.parquet` for the cross-check, and the cached replay and header slice for tips. It writes `inputs/demand_cases.csv`, `inputs/demand_grid.csv`, `inputs/demand_anchors.json`, `inputs/tip_distribution.csv` and `report/figures/s1c_*.png`.
