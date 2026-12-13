## 3. Bounding each attack with its formula

This step computes the delay that each of the three attacks of MODEL.md section 4 can buy, and the exposure window $\Delta(W) = \max(\Delta_{\mathrm{pre}}, \Delta_{\mathrm{burst}}, \Delta_{\mathrm{lock}})$. It covers each policy, budget $W$ (100 to 5,000 ETH), honest willingness to pay $C_H \in \{0.002, 0.02, 0.2\}$ ETH, demand case and timeline. Every price path uses the exact EIP-1559 integer rule with $U = \max(\text{exec}, \text{state})$, starting from the settled Glamsterdam base fee $B_0$ of each demand case: 20 wei (low, floor regime), 0.00213 gwei (central, near target) and 0.372 gwei (high, near target). Every EIP-8483 fee uses the contract's integer `fake_exponential`. Tips are the historical gas-weighted values, $\tau_A = 0.000227$ gwei and $\tau_H = 0.0234$ gwei. Unless stated otherwise, numbers are for the central demand case, $C_H = 0.02$ ETH and the 30 / 90-day timeline.

### 3.1 Gas per registration and block capacity

A block has two budgets of $G = 200$M gas (execution and state, EIP-8037). After activation, the first registration of a block can pay extra state gas $s_x$, and this differs by bytecode:

- **EIP-8483:** the system call resets the request-count slot every block, so the first registration re-creates it: $s_x = 97{,}920$, or 195,840 if the queue was empty and the tail resets too.
- **Constant fee (PR #12906) and gas only** (derived from the constant-fee bytecode): there is no count slot, so $s_x = 97{,}920$ only when the queue was empty at the start of the block (tail re-created), and 0 otherwise.

Before activation nothing resets, so there is no extra. In the attacks below, burst blocks start with a non-empty queue, while lockout blocks start empty. The extra changes no exposure window and moves the burst cost split by under 0.05%. A block of $a$ registrations fits if $a e_R + e_x \le L$ and $a s_R + s_x \le L$: A block of $a$ registrations fits if $a e_R + e_x \le L$ and $a s_R + s_x \le L$:

$$a(L) = \min\left(\left\lfloor \frac{L - e_x}{e_R} \right\rfloor, \left\lfloor \frac{L - s_x}{s_R} \right\rfloor\right),$$

with $L = G$ for a full block and $L = T_G = 100$M for a block that does not raise the base fee.

**Attacker gas.** The attacker uses the cheapest request the contract accepts. It writes only 2 non-zero storage words (a zero BLS key, a zero leanXMSS parameter, and a root ground to end in two zero bytes), so a new-slot junk request pays $s_R = 195{,}840$ instead of 489,600. Through a relay contract it batches $N$ registrations per transaction, which lowers the calldata floor that binds its execution gas to $128{,}896 + 15{,}000/N$ per registration. We use the measured $N = 10$, $e_R = 130{,}396$, as the attacker's case for every attack, and treat the large-$N$ limit (128,896) and unbatched requests (149,896) as sensitivities.

Reused slots near the deadline mostly hold honest data, and writing junk over it costs about 30,000 more raw execution gas. That raises the batched raw execution to about 125,700, which is still below the floor, so the floor sets $e_R$ whatever the old slot holds.

**Honest gas.** Honest validators register directly, and each policy uses its own bytecode:

- EIP-8483: $g_R^H = 160{,}126$. Execution binds, not the floor, because the dynamic fee writes the count slot.
- Constant fee: $g_R^H = 149{,}896$.
- Gas only: $g_R^H = 143{,}896$. With no value sent, the 6,000-gas value cost leaves both the intrinsic gas and the floor; this is derived from the constant-fee bytecode.

| Case | $e_R$ | $s_R$ | $a(G)$ | $a(T_G)$ | net growth per full block |
| --- | --- | --- | --- | --- | --- |
| honest, new slots, before activation | 159,821 | 489,600 | 408 | 204 | −616 |
| honest, reused, EIP-8483 bytecode | 160,126 | 0 | 1,249 | 624 | +225 |
| attacker, new slots, before activation, batched | 130,396 | 195,840 | 1,021 | 510 | −3 |
| **attacker, reused, batched $N = 10$** | 130,396 | 0 | **1,533** | 766 | **+509** |
| attacker, reused, batched, large $N$ | 128,896 | 0 | 1,551 | 775 | +527 |
| attacker, reused, direct | 149,896 | 0 | 1,334 | 667 | +310 |

The margin condition of MODEL 4.2 still holds with batching: $M_R e_R = 133.5$M $> T_G$. So the queue grows only in blocks above the gas target, which raise the base fee. With new slots, even a full block cannot outpace the drain (1,021 $< 1{,}024$), so any queue growth after activation needs reused slots. Full table: [s3_capacity.md](../tables/s3_capacity.md).

### 3.2 Pre-activation backlog

**Formula.** To still block honest requests at the deadline, the backlog must exceed what drains between activation and deadline: $N_A > M_R (t_M - t_A)$. Over weeks the attacker cannot keep blocks above the target, because the base fee would rise without limit. So it adds at most $a(T_G)$ new-slot registrations per block, and only if ordinary users leave it the whole target. The attack is possible only if

$$\text{shortfall} \equiv \frac{M_R (t_M - t_A)}{(t_A - t_D)\, a(T_G)} < 1.$$

**Result.** It fails in every case, under every policy, because of block space alone. With 2 non-zero words, state gas binds and $a(T_G) = 510$, against 3,072 needed per block for 30 / 90 days (shortfall 6.0) and 1,024 for 30 / 30 days (shortfall 2.01). So $\Delta_{\mathrm{pre}} = 0$ everywhere. The bound gives the attacker the whole target, so the conclusion is robust: real ordinary demand only widens the shortfall.

Money is not what limits this attack. Under gas only, the 221M entries needed at 30 / 30 would cost only about 150 ETH in gas at the central $B_0$; with a 0.0005 ETH fee they would cost about 110,000 ETH ([s3_pre_activation.md](../tables/s3_pre_activation.md)).

**Sensitivity to the junk request's non-zero words.** Each new non-zero word costs 97,920 state gas. Below 2 words the execution budget binds instead, which caps $a(T_G)$ at 766 when batched (667 when direct):

| non-zero words | 0–1 | 2 (measured minimum) | 3 (no root grinding) | 4 | 5 (honest) |
| --- | --- | --- | --- | --- | --- |
| $a(T_G)$, batched | 766 (exec-bound) | 510 | 340 | 255 | 204 |
| shortfall, 30 / 30 | 1.34 | 2.01 | 3.01 | 4.02 | 5.02 |
| shortfall, 30 / 90 | 4.01 | 6.02 | 9.04 | 12.05 | 15.06 |

The 30 / 90 timeline is safe at any word count. At 30 / 30 the measured minimum of 2 words leaves a factor of 2.0. That is the only close call for this attack, and PLAN step 4 should run it. Full table: [s3_pre_activation_words.md](../tables/s3_pre_activation_words.md).

### 3.3 Deadline burst

**Formula (gas only and constant fee).** The attacker fills $n$ consecutive blocks with $a = a(G) = 1{,}533$ reused-slot registrations at tip $\tau_A$. Each block uses $U = a e_R \approx 2T_G$, so the base fee grows by $r = 1 + (U - T_G)/(8T_G) = 1.12487$ per block, and $B_k \approx B_0 r^k$. Block $k$ costs $(a g_R + g_x)(B_k + \tau_A) + aF$. Summing the geometric series gives

$$C_{\mathrm{burst}}(n) \approx a\left[g_R B_0 \frac{r^n - 1}{r - 1} + n\,(g_R \tau_A + F)\right], \qquad n \approx \log_r\!\left(1 + \frac{(r-1)W}{a g_R B_0}\right),$$

where the approximation for $n$ applies when the base fee dominates. Each block leaves $a - M_R = 509$ entries that drain only after the burst, so a request submitted after the burst waits

$$\Delta_{\mathrm{burst}} = \frac{n\,(a - M_R)}{M_R} = 0.497\,n \text{ blocks}.$$

**Storage case.** The burst uses reused slots, and this is both realistic and the attacker's best case:

- **Realistic.** The queue empties at the end of every block in which fewer than $M_R$ requests are pending, which resets head and tail to 0, so new requests overwrite old data without paying state gas. The high-water mark is at least the pre-activation peak (about $N_H/2 = 500{,}000$ entries under the uniform profile with the central $N_H = 10^6$), while the largest burst backlog here is 112,500 entries.
- **Best case.** With new slots the burst cannot grow the queue at all.

**Result.** At the central $B_0$, 100 / 1,000 / 5,000 ETH buy 87 / 106 / 120 burst blocks, so $\Delta_{\mathrm{burst}} = 43$ / 53 / 60 blocks (9 to 12 minutes). The other demand cases give:

- **Floor regime** ($B_0 = 20$ wei): 188 to 221 blocks, and 93 to 110 blocks of delay (19 to 22 minutes).
- **High case** ($B_0 = 0.37$ gwei): 43 to 76 blocks, and 21 to 38 blocks of delay.

Ten times the budget adds about 19 burst blocks, which is about 9 blocks (2 minutes) of delay. The constant fee adds $aF = 0.77$ ETH per block, which matters only at small budgets.

The closed form matches the integer iteration exactly near the target. In the floor regime it undercounts by up to 3 blocks, because at a base fee of a few hundred wei the integer rule rounds each step down. Batching raises $\Delta_{\mathrm{burst}}$ by 64% compared with direct requests (60 against 36 blocks at 5,000 ETH), because it raises the net growth per block from 310 to 509 entries ([s3_burst.md](../tables/s3_burst.md), [s3_batching_sensitivity.md](../tables/s3_batching_sensitivity.md)).

**EIP-8483.** Within a block, the $(k+1)$-th registration pays $\operatorname{fake\_exp}(1, X + \max(0, k - 512), 17)$. A block of $c$ registrations at stored excess $X$ therefore costs about $513\,F(X) + 17\,F(X + c - 513)$, and leaves $X' = X + c - 512$.

A block that grows the queue has $c > 1{,}024$, so it raises the excess by more than 512, which multiplies every later fee by more than $e^{512/17} \approx e^{30}$. A second burst block therefore costs about $e^{30}$ times more than putting the same entries into the first block.

The code searches all one-block counts and all two-block pairs exactly. The best strategy is always a single block: 1,247 / 1,286 / 1,313 registrations at 100 / 1,000 / 5,000 ETH, which leave $\Delta_{\mathrm{burst}} = 0.22$ / 0.26 / 0.28 blocks. Here the fee limits the count, not block space. The delay can never exceed $(a - M_R)/M_R = 0.50$ blocks, whatever the budget ([s3_burst_eip8483.md](../tables/s3_burst_eip8483.md)).

The burst is a **ceiling**: the attacker gets whole blocks at the minimum tip with no competing ordinary transactions, writes into reused slots, and batches.

### 3.4 Lockout

**Base-fee lockout (all policies).** An honest registration costs $g_R^H (B + \tau_H) + F$. It costs more than $C_H$ once

$$B > B^* = \frac{C_H - F}{g_R^H} - \tau_H.$$

The attacker ramps from $B_0$ with full blocks (factor 1.125 per block). It makes the last ramp block only as full as needed to land just above $B^*$, rather than overshooting by up to 12.5%. The ramp takes $\lceil \ln(B^*/B_0)/\ln 1.125 \rceil$ blocks and costs $\sum_k G (B_k + \tau_A) \approx 8\,G B^*$.

To hold the price, every block must reach the target. If ordinary users have cut back completely, the attacker pays for all of it:

$$h_{\mathrm{base}} \le T_G\,(B^* + \tau_A) \approx \frac{T_G}{g_R^H}\,(C_H - F) \text{ per block},$$

and the window is $\Delta_{\mathrm{lock}} = (W - \text{ramp})/h_{\mathrm{base}}$.

Under gas only at $C_H = 0.02$ ETH: $B^* = 139$ gwei, the ramp takes 95 blocks and 235 ETH, and the hold costs at most 13.9 ETH per block (100,000 ETH per day). That gives $\Delta_{\mathrm{lock}} = 55$ blocks at 1,000 ETH and 343 blocks (1.14 h) at 5,000 ETH. Below about 240 ETH the ramp alone is unaffordable, and below about 1,000 ETH the burst is longer than the lockout. At $C_H = 0.2$ ETH the ramp costs 2,270 ETH.

This hold cost is an **upper bound**, so this $\Delta_{\mathrm{lock}}$ is a **floor** on the true base-fee lockout: whatever gas ordinary users still spend at $B^*$ is gas the attacker does not have to buy. As an indication, settled ordinary demand ($m = L\,\mathrm{clamp}((P/P_0)^{-\epsilon})$ with $\epsilon = 0.2$, at $P = B^*$ plus the mean ordinary tip) still uses about 20M of the 100M target at $B^* = 139$ gwei. Across the three $C_H$ values, that lowers the hold cost by 13 to 33% and lengthens the window by 1.15 to 1.5 times. Step 4 refines this with the lagged demand response.

**Dynamic-fee lockout (EIP-8483).** An honest registration still sees fee $F(X)$ when the attacker's 512 registrations precede it in the block, because a count of 512 is not above the target. It is locked out once $F(X) + g_R^H (B + \tau_H) > C_H$, at the smallest such excess $X^* \approx 17 \ln(C_H / 1\,\text{wei})$, which is 637 at $C_H = 0.02$ ETH.

- **Ramp.** One block of $512 + X^*$ registrations, which fits for any realistic $C_H$ (one block allows $X^*$ up to $1{,}533 - 512 = 1{,}021$, i.e. $C_H$ up to about $10^{8}$ ETH), and costs $\sum_{y \le X^*} F(y) \approx F(X^*)/(1 - e^{-1/17}) \approx 17.5\,C_H$. The exact value is 17.4 $C_H$, or 0.31 ETH.
- **Hold.** Exactly $T_R = 512$ attacker registrations per block, which keeps $X$ constant, plus their gas and the first-in-block extra (195,840 under EIP-8483, because the queue empties every block):

$$h_{\mathrm{dyn}} = 512\,F(X^*) + (512\,g_R + g_x)(B_{\mathrm{hold}} + \tau_A) \approx 512\,(C_H - g_R^H B_{\mathrm{hold}}) + 512\,g_R B_{\mathrm{hold}}.$$

**Base fee while holding.** The attacker's 512 registrations add 66.8M execution gas to every block. In a near-target regime the base fee must therefore rise until ordinary users cut back by that much. Using the same settled demand curve, the hold base fee is $B_{\mathrm{hold}} = 11.4$ gwei in the central case (1.47 gwei low, 147 gwei high), against $B_0 = 0.002$ gwei. This one effect works in two directions: it makes honest gas dearer, so a lower $X^*$ suffices, and it makes the attacker's own gas dearer. The two nearly cancel. At $C_H = 0.02$ ETH the hold costs 10.4 ETH per block, and the window is 4% longer than when gas is priced at $B_0$. At $C_H = 0.002$ ETH most of the hold cost is base-fee burn on the attacker's own registrations, so this "dynamic-fee" lockout is in fact mostly a base-fee lockout. At $C_H = 0.02$ ETH, $\Delta_{\mathrm{lock}} = 96$ blocks at 1,000 ETH and 482 blocks (1.61 h) at 5,000 ETH.

**How much cheaper the dynamic fee makes it.** Compared with the base-fee lockout at its upper-bound hold cost, the dynamic-fee hold is 1.46 / 1.20 / 1.16 times cheaper at $C_H = 0.002$ / 0.02 / 0.2 ETH. In the gas-dominated limit the ratio is $(T_G/g_R^H)/512 = 624/512 = 1.22$. Against the base-fee lockout with settled demand, the two hold costs are within 5% of each other. MODEL 4.3's "about twice as cheap" therefore does not hold with measured gas:

- The two lockouts cost about the same per block of hold.
- The dynamic fee's real advantage to the attacker is the ramp, which is about 680 times cheaper (0.31 ETH against 210 ETH at $C_H = 0.02$). That decides small budgets, where the base-fee ramp is unaffordable.

Table: [s3_lockout.md](../tables/s3_lockout.md).

![Lockout cost at the same C_H](../figures/s3_lockout_cost.png)

**A constant fee makes the base-fee lockout cheaper.** The fee uses up part of $C_H$, so $h_{\mathrm{base}} \propto C_H - F$, and $\Delta_{\mathrm{lock}} \to \infty$ as $F$ approaches $C_H - g_R^H \tau_H$. At $C_H = 0.02$ ETH a 0.0005 ETH fee changes little: $B^* = 130$ instead of 139 gwei (part of the difference is the bytecode's gas), and the window is 1.23 instead of 1.14 h. At $C_H = 0.002$ ETH it lengthens the window from 12.0 to 16.6 h at 5,000 ETH.

### 3.5 Exposure window

$\Delta(W)$ in hours, central demand, 30 / 90 days. The attack that sets it is marked (b burst, L base-fee lockout, D dynamic-fee lockout):

| $C_H$ (ETH) | $W$ (ETH) | gas only | constant 0.0005 ETH | EIP-8483 |
| --- | --- | --- | --- | --- |
| 0.002 | 100 / 1,000 / 5,000 | 0.19 / 2.3 / 12.0 (L) | 0.28 / 3.3 / 16.6 (L) | 0.39 / 3.9 / 19.5 (D) |
| 0.02 | 100 / 1,000 / 5,000 | 0.14 (b) / 0.18 / 1.14 (L) | 0.13 (b) / 0.20 / 1.23 (L) | 0.032 / 0.32 / 1.61 (D) |
| 0.2 | 100 / 1,000 / 5,000 | 0.14 / 0.18 / 0.20 (b) | 0.13 / 0.18 / 0.20 (b) | 0.003 / 0.031 / 0.15 (D) |

**Which attack sets the window.**

- **Gas only and constant fee.** The deadline burst sets it at small budgets and at $C_H = 0.2$ ETH (9 to 22 minutes), and the base-fee lockout everywhere else.
- **EIP-8483.** The burst is under one block, so the dynamic-fee lockout sets the window in almost every case. The exception is $C_H = 0.002$ ETH with high demand, where the base-fee lockout sets it.
- **Pre-activation backlog.** It never matters.

**The policies trade off by budget.** At large budgets with $C_H \le 0.02$ ETH, EIP-8483 gives the longest window, 40% above gas only at the central case. At small budgets or high $C_H$, it gives by far the shortest, because the dynamic fee kills the burst while the base-fee ramp stays out of reach. Where a lockout sets the window, the floor and high demand cases differ from the central case by less than 6%. The exception is EIP-8483 at $C_H = 0.002$ ETH, where the window ranges from 13 to 20 h, because the hold base fee drives that lockout. Where the burst sets the window, demand shifts it by −37% to +84%, because $B_0$ enters through $\ln B_0$.

**Cost split of the setting attack** (central, 5,000 ETH, $C_H = 0.02$):

- Gas only and constant fee: essentially all base-fee burn (about 5,000 ETH, 0.01 ETH tips, no registration fees).
- EIP-8483: 4,632 ETH registration fees, 368 ETH burn (the attacker's own gas at $B_{\mathrm{hold}}$) and 0.007 ETH tips.

Full tables: [s3_exposure.md](../tables/s3_exposure.md), [s3_exposure_all.md](../tables/s3_exposure_all.md).

![Exposure window against budget](../figures/s3_delta_vs_budget.png)

Lockout windows grow in proportion to $W$ and in inverse proportion to $C_H$, so $C_H$ is the input that decides the answer. The burst grows only with $\ln W$.

![Sensitivity to C_H and demand case](../figures/s3_sensitivity.png)

### 3.6 Constant fee grid (plumbing for question 3)

Over the 26-point constant-fee grid, a higher $F$ has two opposite effects: it shortens the burst (by adding $aF$ per block) and lengthens the base-fee lockout. Where the lockout sets the window, $\Delta$ rises with $F$ and diverges as $F$ approaches $C_H - g_R^H \tau_H$. Where the burst sets it (small budgets, $C_H = 0.2$ ETH), a large $F$ shortens it. $F = 0$ on the grid uses the constant-fee bytecode ($g_R^H = 149{,}896$), so it is close to, but not the same as, the gas-only policy.

In the central demand case, the base-fee lockout alone exceeds the target at every fee on the grid, so no constant fee can meet it, in these cases:

- **$\Delta^* = 1$ hour:** for $C_H = 0.002$ ETH at every protected budget (500, 1,000 and 5,000 ETH), and for $C_H = 0.02$ ETH at 5,000 ETH (1.20 h even at $F = 0$).
- **$\Delta^* = 1$ day and 1 week:** every case is met by some fee. The admissible set is always "$F$ up to a limit", for example $F \le 0.0007$ ETH for 1 day at $C_H = 0.002$ ETH and 5,000 ETH, and $F \le 0.015$ ETH at $C_H = 0.02$ ETH.

The fee selection itself is step 5. Tables: [s3_fee_grid.md](../tables/s3_fee_grid.md), [s3_fee_lockout_limit.md](../tables/s3_fee_lockout_limit.md).

![Exposure window against constant fee](../figures/s3_delta_vs_fee.png)

### 3.7 Close calls for step 4

A result counts as a close call when it is within a factor of about 2 of a threshold; for the pre-activation backlog we use 2.1. The full list is [s3_close_calls.md](../tables/s3_close_calls.md), with the fee grid in `results/s3_close_calls.csv`. The 1 week target has no close calls.

- **Base-fee lockouts against 1 hour** (these need the demand-response run):
  - $C_H = 0.02$ ETH at 3,000 to 5,000 ETH, under gas only (ratio 0.66 to 1.14), the constant fee (0.71 to 1.23) and EIP-8483 (0.75 to 1.28).
  - $C_H = 0.002$ ETH at 200 to 700 ETH.
- **Base-fee lockouts against 1 day:** $C_H = 0.002$ ETH at 4,000 to 5,000 ETH, under the constant fee (ratio 0.55 to 0.69) and EIP-8483 (0.56). The settled-demand estimate already moves these up by about 1.5 times, so they are the ones most likely to cross.
- **Dynamic-fee lockouts:** against 1 hour at $C_H = 0.02$ ETH (1,500 to 5,000 ETH) and $C_H = 0.002$ ETH (150 to 500 ETH); against 1 day at $C_H = 0.002$ ETH (4,000 to 5,000 ETH). The fee arithmetic is exact, but the hold base fee comes from the settled-demand estimate, so step 4 should check $B_{\mathrm{hold}}$.
- **Pre-activation backlog, 30 / 30 days:** shortfall 2.01 with the measured 2-word junk.
- **Not close calls:** the burst is at most 0.37 h against the 1 h target, and the 30 / 90 pre-activation backlog is short by a factor of at least 4.0.

### 3.8 Which bounds are ceilings and which are floors

- **Pre-activation feasibility** is a ceiling on the attacker's block space: the attacker gets the whole target, and ordinary demand is ignored. "Infeasible" is therefore robust.
- **Deadline burst** is a ceiling on delay: whole blocks at the minimum tip, no competing ordinary transactions, reused slots, and batched requests. Burst blocks are treated as starting with a non-empty queue: 97,920 extra state gas per block under EIP-8483, nothing under the constant fee and gas only. In fact the first block may start empty, which would add at most 97,920 gas once. That changes the cost by under $10^{-5}$.
- **Base-fee lockout** is a floor on delay. The attacker pays for the full target while holding and for the full ramp blocks, and honest gas uses the direct, unbatched cost, which gives a lower $B^*$ and hence a cheaper lockout. The settled-demand column is indicative only.
- **Dynamic-fee lockout** uses exact fees. Its gas is priced at the settled base fee its own load forces. If ordinary demand were slower to cut back, the base fee would be higher at first, which helps the lock and costs the attacker more gas.
- **Exposure window.** $\Delta(W)$ is therefore a floor where a base-fee lockout sets it, near-exact where the dynamic-fee lockout sets it, and a ceiling where the burst sets it. Splitting the budget across attacks is ignored; it gains little, because the lockout grows linearly in $W$ and the burst only logarithmically.

### How to reproduce

Run `.venv/bin/python scripts/s3_bounds.py` (with `--inputs-dir` to point elsewhere). It reads `inputs/`, stops with a clear message if a required file or key is missing, and writes tidy CSVs to `results/s3_*.csv`, the tables to `report/tables/s3_*.md` and the figures to `report/figures/s3_*.png`. The code is in three files:

- `eip8483/attacks.py`: the formulas and block-by-block iterations.
- `eip8483/window.py`: the scenario grid, exposure window and close calls.
- `eip8483/inputs.py`: the loader.

`.venv/bin/python -m pytest tests/test_attacks.py` runs on the provisional fixtures in `tests/fixtures/provisional/`. It checks the integer base-fee rule, the closed form against the iteration, queue and budget conservation, monotonicity in $W$ and $F$, the exact dynamic fees against the contract loop, the settled-demand hold base fee, and the edge cases.
