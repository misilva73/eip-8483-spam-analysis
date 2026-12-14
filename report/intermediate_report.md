# EIP-8483 registration spam: intermediate report (steps 1–3)

*Status: 12 December 2026. Covers PLAN.md steps 1–3: pinned inputs, scenarios and closed-form bounds for each attack. The block-model refinement (step 4) and the final answers (step 5) are still to do, so every number here is preliminary.*

## Summary

EIP-8483 queues post-quantum key registrations in a contract and drains at most $M_R = 1{,}024$ per block. The contract cannot tell junk from real requests, so an attacker can delay honest registrations. We measure each attack by its **exposure window** $\Delta(W)$: the longest delay an attacker with budget $W$ can impose. Anyone who registers more than $\Delta(W)$ before the deadline is safe.

**Main findings so far** (central case: Glamsterdam central demand, honest willingness to pay $C_H = 0.02$ ETH, 30 days from deployment to activation and 90 from activation to deadline):

1. **Registrations cost 50–60% more gas than MODEL.md assumed.** The EVM measurement gives about 160k gas for an honest registration after activation. The calldata floor is EIP-7976's (64 gas per byte), not EIP-7623's, and the fork adds 97,920 state gas per new storage slot. A full block holds about 1,250 honest registrations, not about 1,970.
2. **The attacker pays less than honest validators.** A junk request is accepted with only 2 of its 5 storage words non-zero, and batching 10 per transaction lowers its execution gas to 130k. A full block then holds 1,533 junk registrations, 509 more than the queue drains.
3. **A pre-activation backlog cannot reach the deadline** in any tested timeline. This holds under every fee policy and does not depend on money. State gas caps the attacker at 510 junk requests per block at the gas target. The 30/90 timeline would need 3,072 per block and the 30/30 timeline 1,024, so the attacker is short by factors of 6.0 and 2.0.
4. **A deadline burst is small.** Under gas-only, 100–5,000 ETH buys 43–60 blocks of delay (9–12 minutes), or up to 22 minutes when demand is low. Under EIP-8483 the dynamic fee caps the burst below half a block.
5. **Lockouts set the window at large budgets, and $C_H$ decides their size.** A lockout keeps the price of registering above $C_H$. The window grows in proportion to $W/C_H$. At 5,000 ETH and $C_H = 0.02$ ETH it is 1.1–1.6 h; at $C_H = 0.002$ ETH it is 12–20 h.
6. **The dynamic fee does not make holding a lockout twice as cheap**, contrary to MODEL.md. Per block, holding the dynamic fee costs about the same as holding the base fee: between 16% and 46% less against the base fee's upper-bound cost, and within 5% once ordinary demand is counted. Its real advantage to the attacker is the ramp, which is about 680 times cheaper (0.31 ETH against 210 ETH).
7. **The policies trade off by budget.** EIP-8483 gives the shortest window at small budgets, because it kills the burst while the base-fee ramp is unaffordable. It gives the longest window at large budgets, about 40% above gas-only.
8. **A constant fee mainly helps against attacks that are already harmless.** A higher constant fee shortens the burst, but it lengthens the base-fee lockout, because the fee uses up part of what honest validators will pay. For question 3, this means targets set an *upper* limit on the fee more often than a lower one. No constant fee meets a 1-hour target at $C_H = 0.002$ ETH, or at $C_H = 0.02$ ETH with a 5,000 ETH attacker.

**Exposure window $\Delta(W)$ in hours** at budgets $W$ = 100 / 1,000 / 5,000 ETH, central demand, 30/90 timeline. The letter says which attack sets the window: b = deadline burst, L = base-fee lockout, D = dynamic-fee lockout.

| $C_H$ (ETH) | gas-only | constant 0.0005 ETH | EIP-8483 |
| --- | --- | --- | --- |
| 0.002 | 0.19 / 2.3 / 12.0 (L) | 0.28 / 3.3 / 16.6 (L) | 0.39 / 3.9 / 19.5 (D) |
| 0.02 (central) | 0.14 (b) / 0.18 / 1.14 (L) | 0.13 (b) / 0.20 / 1.23 (L) | 0.03 / 0.32 / 1.61 (D) |
| 0.2 | 0.14 / 0.18 / 0.20 (b) | 0.13 / 0.18 / 0.20 (b) | 0.003 / 0.03 / 0.15 (D) |

![Exposure window against budget](figures/s3_delta_vs_budget.png)

**How firm these numbers are.**

- Where a base-fee lockout sets the window, it is a *floor* on the delay. We assume ordinary users stop transacting entirely, so the attacker pays for the whole gas target. Counting their remaining demand lengthens these windows by 1.15–1.5 times. Step 4 refines this.
- Where the dynamic-fee lockout sets it, the window is close to exact.
- Where the burst sets it, the window is a *ceiling*.
- The largest uncertainty is $C_H$ (Section 2.3). It is a judgement grounded in what missing the deadline costs a validator, not a measurement.

## 1. Approach

The approach follows MODEL.md, and only the essentials are repeated here.

**Exposure window.** Every attack hurts honest validators by delaying them. Either their request waits behind junk in the FIFO queue, or the price of registering exceeds what they will pay. A validator that registers more than $\Delta(W)$ blocks before the deadline absorbs any delay the attacker can buy. The number who miss is then $N_H$ times the share registering in the final $\Delta(W)$ blocks, which follows from the arrival profile without simulation. A security target is a promised lead time $\Delta^*$: the policy is secure against budget $W_p$ if $\Delta(W_p) \le \Delta^*$.

**Three attacks.**

1. **Pre-activation backlog:** fill the queue before it starts draining.
2. **Deadline burst:** fill whole blocks with junk just before the deadline, so the queue outgrows the drain.
3. **Lockout:** hold the price of registering above $C_H$. This works through the base fee under every policy, and through the dynamic fee under EIP-8483.

$\Delta(W)$ is the largest of the three.

**Three policies.**

| Policy | Before activation | After activation |
| --- | --- | --- |
| Gas-only | 0 | 0 |
| Constant fee | $F$ (reference 0.0005 ETH) | $F$ |
| EIP-8483 | 0.0005 ETH | dynamic: $F \approx 1\text{ wei}\cdot e^{X/17}$, where $X$ is the cumulative excess over 512 registrations per block |

**What step 3 does.** Each attack gets a closed-form bound. All base-fee paths use the exact integer EIP-1559 rule, and EIP-8483 fees use the contract's integer `fake_exponential`. No ordinary-demand dynamics are simulated; that is step 4.

## 2. Inputs (steps 1 and 2)

The pinned inputs are small files in `inputs/`. Each is produced by one script and carries a provenance block. Appendices A–C give the full derivations.

### 2.1 Protocol and gas per registration

**Pins.**

- EIP text: EIP-8483 at ethereum/EIPs `03b1c72` (10 Dec 2026).
- Validator contract: runtime keccak `0x9c834d0c…2c22`, byte-identical to execution-specs.
- Constant-fee variant: PR #12906, head `bf9a57c`.
- Fork rules: execution-specs `a8fb5d4`, branch `eips/bogota/eip-8483`. This is the fork after Glamsterdam: Amsterdam rules plus EIP-8483.
- Rechecked on 13 Dec 2026. Since the pin, EIP-8483 master gained `c589aaa` (merged PR #12910), and PR #12906 gained head `6906f95`. Both changes are prose only: block access list notes and an explanation of gas before and after activation. Both runtime bytecodes are byte-identical to the measured ones, so no gas number changes.
- **Slot layout.** The constant-fee contract has no request-count slot: slot 0 holds only the inhibitor flag and slot 1 is unused. A full dequeue therefore touches 3 fixed slots instead of 4. This changes the block access list size (5,124 against 5,125 items), not gas per registration. It does mean that, under the constant fee, the first registration of a block pays extra state gas only when the queue was empty and the tail slot is recreated. Under EIP-8483 it pays every block, because the count slot resets. The measurement already used the constant-fee bytecode, so this is reflected.

**Fork rules that set the cost.**

- **State gas.** A storage slot written from zero, meaning its value at the start of the transaction, costs 97,920 state gas (EIP-8037). Overwriting old non-zero data costs only 10,000 execution gas.
- **Calldata floor.** EIP-7976 charges 64 gas per byte, so the 2,014-byte request has a floor of $f_R = 12{,}000 + 3{,}000 + 6{,}000 + 2{,}014 \times 64 = 149{,}896$ gas. Without value, under gas-only, the floor is 143,896.
- **Block budgets.** A transaction is charged $e = \max(\text{exec}, f_R)$ against the block's execution budget and its state gas against the state budget. The base fee responds to the larger of the two block totals.

**Measured gas** comes from running the pinned bytecode through the fork's `process_transaction` with valid leanXMSS proofs:

| Case | $g_R$ (paid) | $s_R$ (state) | $e_R$ (exec budget) | per full block | per 100M target |
| --- | ---: | ---: | ---: | ---: | ---: |
| Honest, new slots (before activation) | 649,421 | 489,600 | 159,821 | 408 | 204 |
| Honest, reused slots (after the first queue reset) | 160,126 | 0 | 160,126 | 1,249 | 624 |
| First registration of a block, extra | +97,920 | +97,920 | 0 | – | – |
| Junk, new slots, batched ×10 | 291,212 | 195,840 | 130,396 | 1,021 | 510 |
| Junk, reused slots, batched ×10 | 130,396 | 0 | 130,396 | 1,533 | 766 |

![Execution and state gas per registration](figures/s1a_gas_budgets.png)

**Why junk needs only 2 storage words.** A request stores five 32-byte words. The contract never checks the BLS key. The leanXMSS parameter is free and can be zero. The Merkle siblings are free, because only leaf 0 is ever checked. The 36 bytes of PQ data after the key are never read.

| Word | Content | Can junk make it zero? |
| --- | --- | --- |
| w0 | sender address | No |
| w1 | BLS key, bytes 0–31 | Yes |
| w2 | BLS key, bytes 32–47, then root, bytes 0–15 | No: 16 bytes of a Keccak output |
| w3 | root, bytes 16–17, then parameter and unused bytes | Yes: grind the root's last 2 bytes to zero (about $2^{16}$ hashes) |
| w4 | unused PQ data | Yes |

A zero written to an empty slot creates no state. Junk therefore pays 195,840 state gas instead of 489,600, which the EVM run confirms.

**Other checks.**

- **Batching** through a relay lowers the per-registration floor to $128{,}896 + 15{,}000/N$. That is 130,396 at $N = 10$, about 13–19% less, so the attacker batches.
- **Grinding signatures saves nothing.** Proof-of-possession gas varies by only 517 gas across signatures.
- **The dynamic-fee code matches the contract exactly.** `eip8483/dynamic_fee.py` agrees with the contract's fee getter at every excess that matters economically.
- **The existing adversarial analysis is reproduced** to within 49 gas.

**Margin condition.** MODEL.md §4.2 needs $e_R \ge T_G/M_R = 97{,}656$. Then 1,024 registrations alone exceed the gas target, so the queue can grow only while the base fee rises. With measured gas it holds with 34–64% headroom, not 4%, so the cheap slow-growth variant of the burst is ruled out.

**Sensitivity: open PR #12911, measured at head `a1ab451`.** The PR adds two unchecked fields, growing calldata to 2,064 bytes and a record to 6 words. Junk zeroes both new fields and still writes only 2 non-zero words, so the PR raises honest costs far more than attacker costs:

| Case | merged → PR #12911 |
| --- | --- |
| Honest, reused slots, $g_R$ | 160,126 → 173,444 |
| Honest, new slots, $g_R$ | 649,421 → 760,659 (one more new slot) |
| Junk, batched, per full block | 1,533 → 1,497 |
| Junk, new slots, per block at target | 510 → 510 |

For the attacker, the burst capacity falls by about 2% and the pre-activation bound is unchanged. For honest validators, the higher $g_R$ lowers the base-fee threshold $B^*$ by about 8%, which makes the base-fee lockout slightly cheaper.

### 2.2 Ordinary demand

All demand inputs come from the published Glamsterdam fee-market run `20260907T122124Z`, using its settled window at the 200M gas limit; nothing was re-simulated. The run has no named central case. We hold elasticity at $\epsilon = 0.2$ and vary the demand level $L$:

| Case | $L$ | Regime | Starting base fee $B_0$ | Utilisation, $\max(E,S)/G$ |
| --- | ---: | --- | ---: | ---: |
| low | 1 | floor: below target, base fee stuck at its floor | 20 wei | 0.39 |
| central | 1.5 | near target | 0.00213 gwei | 0.50 |
| high | 2.5 | near target | 0.372 gwei | 0.50 |

![Settled base fee by grid cell](figures/s1c_b0_by_case.png)

**Tips.** Tips are historical and gas-weighted. The honest tip $\tau_H = 0.0234$ gwei is the median. The attacker tip $\tau_A = 0.000227$ gwei is the 1st percentile of positive tips in blocks with spare room.

**How much the precision of $B_0$ matters.** Very little. Burst length depends on $\ln B_0$, so a 10× error in $B_0$ moves a burst by about 20 blocks and its delay by about 10 blocks; the regime matters far more than precision within it. Central uses $L = 1.5$, the lower-fee of the two middle grid values. That makes attacks cheaper, so it is the conservative choice.

**Data limit.** Tip quantiles come from the 13 hours of source blocks that are cached locally. Measuring tips on the full trace needs ClickHouse access.

### 2.3 Scenarios

**Validators that must register.** $N_H = 1{,}000{,}000$, rounded up from a snapshot of 677,699 active and pending validators at slot 15,852,928 (12 Dec 2026), taken from a public Lodestar node. Rounding up is conservative, and it matches the EIP's adversarial analysis. $N_H$ scales misses and total honest fees but no exposure window. All credential types count. The registration workstream report plans to eject validators that have not registered at the migration fork, so 0x00 and 0x01 validators must convert to 0x02 and then register. The sensitivity range goes down to 500k.

**Honest willingness to pay, $C_H$ = 0.002 / 0.02 / 0.2 ETH** (low / central / high). This is the most consequential choice. An ejected validator keeps its stake but loses rewards while it exits and re-enters:

- A 32 ETH validator loses 0.013 ETH with empty queues, 0.032 ETH with today's 7.9-day deposit queue, and 0.059 ETH if 20,000 ejected validators re-enter together.
- A 790 ETH validator, the mean 0x02 balance, loses 25 times more.

A normal registration costs about 0.0007 ETH. The three values cover:

- **Low:** inattentive owners, and tools whose fee caps sit near normal prices.
- **Central:** an informed small staker who is not sure the attack will last.
- **High:** an attentive operator paying up to its cost of missing.

A single $C_H$ for everyone, held fixed rather than rising near the deadline, makes the lockout result pessimistic. The rule that ejects unregistered validators is still marked "TBD". If unregistered validators kept their stake but it were exposed to quantum attack instead, $C_H$ would be far higher.

**Other scenarios.**

| Input | Values (central in bold) |
| --- | --- |
| Attacker budget $W$ | 12 points from 100 to 5,000 ETH |
| Lead-time target $\Delta^*$ | 1 hour, **1 day**, 1 week |
| Timeline (deployment–activation / activation–deadline) | **30/90 days**, 30/30 days |
| Arrival profile | **uniform**: half before activation, half after. **Late rush** (stress): 10% in the last day, 30% in the last week |
| Constant-fee grid | 0, plus 25 log-spaced values from $10^{-5}$ to 0.1 ETH |

![Share of validators registering in the last Δ blocks](figures/s2_share_last_delta.png)

## 3. Bounding each attack (step 3)

**Notation.**

| Symbol | Meaning |
| --- | --- |
| $G$ | per-budget block gas limit, 200M |
| $T_G$ | gas target, 100M |
| $M_R$ | queue drain per block, 1,024 |
| $T_R$ | dynamic-fee target, 512 registrations per block |
| $g_R, e_R, s_R$ | gas per registration: paid, execution budget, state budget |
| $g_x$ | the first registration of a block's extra state gas |
| $B$ | base fee |
| $\tau_A, \tau_H$ | attacker and honest tips |

Superscript $H$ marks honest gas. The attacker always uses batched junk; honest validators register directly. Each policy uses its own bytecode, so honest $g_R^H$ is 160,126 under EIP-8483, 149,896 under the constant fee and 143,896 under gas-only.

### 3.1 Block capacity

A block can hold $a$ registrations if both budgets fit, with $L = G$ for a full block or $L = T_G$ for a block that does not raise the base fee:

$$a(L) = \min\left(\left\lfloor \frac{L - e_x}{e_R} \right\rfloor, \left\lfloor \frac{L - s_x}{s_R} \right\rfloor\right).$$

Here $e_x$ and $s_x$ are the first registration's extra gas: after activation, $s_x$ is 97,920 because the request count is reset every block. For batched junk in reused slots, $a(G) = 1{,}533$: each full block adds $a - M_R = 509$ entries to the queue. With new slots, even a full block holds only 1,021 junk requests, fewer than the drain. Any queue growth after activation therefore relies on reused slots.

Reused slots are the realistic case. The queue empties whenever fewer than 1,024 requests are pending, which resets its head and tail to zero, so later requests overwrite old data. The high-water mark is at least the pre-activation peak, about 500,000 entries under the uniform profile. That is far above any burst backlog considered here, which is at most 112,500 entries.

### 3.2 Pre-activation backlog

To still block honest requests at the deadline, the backlog must outlast the drain between activation and deadline: $N_A > M_R\,(t_M - t_A)$.

Over weeks, the attacker cannot keep blocks above the target, because the base fee would rise without limit. So it adds at most $a(T_G)$ new-slot requests per block, and only if ordinary users leave it the entire target. The attack is feasible only if

$$\text{shortfall} = \frac{M_R\,(t_M - t_A)}{(t_A - t_D)\;a(T_G)} < 1.$$

With 2-word junk, state gas binds: $a(T_G) = \lfloor 100\text{M}/195{,}840 \rfloor = 510$. The shortfall is 6.0 for 30/90 and 2.0 for 30/30, so $\Delta_{\mathrm{pre}} = 0$ everywhere, under every policy. Money is not the constraint: under gas-only, the 30/30 attack would cost only about 150 ETH if it fit. Giving the attacker the whole target is generous, so the conclusion is robust.

The result depends on how many storage words junk needs:

| Non-zero words in junk | 0–1 | **2 (measured)** | 3 | 4 | 5 (honest) |
| --- | --- | --- | --- | --- | --- |
| $a(T_G)$ | 766 (execution-bound) | 510 | 340 | 255 | 204 |
| shortfall, 30/30 | 1.34 | **2.01** | 3.01 | 4.02 | 5.02 |
| shortfall, 30/90 | 4.01 | **6.02** | 9.04 | 12.05 | 15.06 |

### 3.3 Deadline burst

**Gas-only and constant fee.** The attacker fills $n$ consecutive blocks with $a = 1{,}533$ junk registrations at tip $\tau_A$.

Each block uses about $2T_G$ gas, so the base fee grows by $r = 1 + (U - T_G)/(8T_G) \approx 1.125$ per block, and $B_k \approx B_0 r^k$. Block $k$ costs $a\,g_R(B_k + \tau_A) + aF$. Summing the geometric series,

$$C_{\mathrm{burst}}(n) \approx a\left[g_R B_0\,\frac{r^n - 1}{r - 1} + n\,(g_R\tau_A + F)\right], \qquad n \approx \log_r\!\left(1 + \frac{(r-1)\,W}{a\,g_R B_0}\right).$$

The approximation for $n$ holds when the base-fee term dominates. In a FIFO queue, a request waits only for entries ahead of it. A request submitted after the burst therefore waits for the whole backlog:

$$\Delta_{\mathrm{burst}} = \frac{n\,(a - M_R)}{M_R} = 0.497\,n\ \text{blocks}.$$

At the central $B_0$, 100 / 1,000 / 5,000 ETH buy $n$ = 87 / 106 / 120 blocks, so $\Delta_{\mathrm{burst}}$ = 43 / 53 / 60 blocks, or 9–12 minutes. Each 10× increase in budget adds only about 19 burst blocks, or about 9 blocks of delay. In the low-demand floor regime the burst gives 93–110 blocks of delay (19–22 minutes). The closed form matches block-by-block integer iteration exactly near the target, and is within 3 blocks in the floor regime.

**Assumptions that make the burst a ceiling.** The attacker gets whole blocks at the minimum tip, faces no competing ordinary transactions, writes into reused slots and batches.

**EIP-8483.** The $(k+1)$-th registration in a block pays $\mathrm{fake\_exp}(1, X + \max(0, k - 512), 17)$. Any block that grows the queue holds more than 1,024 registrations, so it adds more than 512 to the excess. That multiplies every later fee by more than $e^{512/17} \approx e^{30}$. A second burst block therefore costs about $10^{13}$ times more than the first.

An exact search over all one-block counts and all two-block pairs confirms that the best burst is always a single block. That block gives 0.22–0.28 blocks of delay, and $(a - M_R)/M_R = 0.50$ blocks is a hard cap.

### 3.4 Lockout

**Base-fee lockout (all policies).** An honest registration costs $g_R^H(B + \tau_H) + F$, so honest validators wait once

$$B > B^* = \frac{C_H - F}{g_R^H} - \tau_H.$$

**Ramp.** The attacker fills blocks from $B_0$ until the base fee reaches $B^*$. That takes $\lceil \ln(B^*/B_0)/\ln 1.125 \rceil$ blocks and costs about $\sum_k G B_k \approx 8\,G B^*$.

**Hold.** To keep the price there, every block must reach the target. If ordinary users have cut back completely, the attacker supplies all of it:

$$h_{\mathrm{base}} \le T_G\,(B^* + \tau_A) \approx \frac{T_G}{g_R^H}\,(C_H - F)\ \text{per block}, \qquad \Delta_{\mathrm{lock}} = \frac{W - \text{ramp}}{h_{\mathrm{base}}}.$$

Under gas-only at $C_H = 0.02$ ETH: $B^* = 139$ gwei, the ramp takes 95 blocks and costs 235 ETH, and the hold costs at most 13.9 ETH per block (about 100,000 ETH per day). The window is then 343 blocks (1.14 h) at 5,000 ETH. Below about 1,000 ETH the burst is longer than this lockout, and below about 240 ETH even the ramp is unaffordable.

This hold cost is an upper bound, so $\Delta_{\mathrm{lock}}$ here is a floor on the delay. Ordinary users still buy some gas at $B^*$. Settled demand at that price ($\epsilon = 0.2$) keeps about 20M of the 100M target, which lengthens the window by 1.15–1.5 times.

**Dynamic-fee lockout (EIP-8483).**

- **Locked out.** An honest registration that follows the attacker's 512 in a block still pays $F(X)$, because a count of 512 is not above the target. Honest validators are locked out once $F(X) + g_R^H(B + \tau_H) > C_H$, at an excess of $X^* \approx 17\ln(C_H/1\,\text{wei})$, which is 637 for $C_H = 0.02$ ETH.
- **Ramp.** One block of $512 + X^*$ registrations, costing $\sum_{y \le X^*} F(y) \approx 17.5\,C_H$, or 0.31 ETH.
- **Hold.** Exactly 512 registrations per block, which keeps $X$ constant:

$$h_{\mathrm{dyn}} = 512\,F(X^*) + (512\,g_R + g_x)(B_{\mathrm{hold}} + \tau_A).$$

**The base fee while holding.** The attacker's 512 registrations add 66.8M execution gas to every block, so the base fee rises until ordinary users make room. On the settled demand curve this gives $B_{\mathrm{hold}}$ = 11.4 gwei in the central case. The higher base fee makes honest gas dearer, so a lower $X^*$ suffices. It also makes the attacker's own gas dearer. The two effects nearly cancel. At $C_H = 0.02$ ETH the hold costs 10.4 ETH per block, so 5,000 ETH buys 482 blocks (1.61 h).

**How the two lockouts compare.** The base-fee hold, at its upper bound, costs 1.46 / 1.20 / 1.16 times the dynamic-fee hold at $C_H$ = 0.002 / 0.02 / 0.2 ETH. In the limit where gas dominates, the ratio is $(T_G/g_R^H)/512 = 624/512 = 1.22$. Against the base-fee hold with settled demand, the two hold costs are within 5%. MODEL.md's "about twice as cheap" came from assuming $g_R \approx 100$k, which fits 1,000 registrations in the target instead of 624.

The dynamic fee's real advantage to the attacker is the ramp: 0.31 ETH against 210 ETH at $C_H = 0.02$ ETH. That is why EIP-8483 has the longest window at large budgets and, through the dead burst, the shortest at small ones.

![Lockout cost at the same C_H](figures/s3_lockout_cost.png)

**A constant fee makes the base-fee lockout cheaper.** The hold cost is proportional to $C_H - F$, so the window diverges as $F$ approaches $C_H$. At $C_H = 0.02$ ETH, a 0.0005 ETH fee changes little: 1.23 h against 1.14 h at 5,000 ETH. At $C_H = 0.002$ ETH it lengthens the window from 12.0 h to 16.6 h.

### 3.5 Exposure window

The headline table is in the Summary.

- **Gas-only and constant fee:** the burst sets the window at small budgets and at $C_H = 0.2$ ETH, and the base-fee lockout sets it everywhere else.
- **EIP-8483:** the dynamic-fee lockout sets it almost everywhere.
- **Pre-activation backlog:** never sets it.

Where a lockout sets the window, the demand case changes it by less than 6%. The one exception is EIP-8483 at $C_H = 0.002$ ETH, at 13–20 h. Where the burst sets it, demand moves the window by −37% to +84%.

**Cost split of the setting attack** at 5,000 ETH and $C_H = 0.02$ ETH:

- **Gas-only and constant fee:** almost entirely base-fee burn.
- **EIP-8483:** 4,632 ETH in registration fees and 368 ETH in burn. Tips are negligible.

![Sensitivity to C_H and demand case](figures/s3_sensitivity.png)

### 3.6 Constant-fee sweep (input to question 3)

A higher constant fee shortens the burst, by adding $aF$ per burst block, but lengthens the base-fee lockout. Where the lockout sets the window, $\Delta$ therefore *rises* with $F$. The fee only helps where the burst sets the window: small budgets or $C_H = 0.2$ ETH.

In the central demand case, the base-fee lockout alone already exceeds the target at every fee in these cases, so no constant fee can meet it:

- 1-hour target at $C_H = 0.002$ ETH, for every protected budget (500, 1,000 and 5,000 ETH).
- 1-hour target at $C_H = 0.02$ ETH against 5,000 ETH, where the window is 1.20 h even at $F = 0$.

Every 1-day and 1-week target is met by fees up to some limit, for example $F \le 0.0007$ ETH for 1 day at $C_H = 0.002$ ETH against 5,000 ETH. For reference, the 0.0005 ETH fee costs honest validators $N_H F = 500$ ETH in total, plus gas. The fee selection itself is step 5.

![Exposure window against constant fee](figures/s3_delta_vs_fee.png)

## 4. What changes relative to MODEL.md

| MODEL.md assumption | Measured or derived | Consequence |
| --- | --- | --- |
| $e_R \approx 101.6$k (EIP-7623 floor) | 150–160k direct, 130k batched (EIP-7976 floor) | 1,533 registrations per full block, not about 1,970; burst delay of 0.5 blocks per burst block, not 0.9 |
| Margin condition holds by about 4% | holds by 34–64% | the slow-growth burst variant is ruled out |
| Batching negligible | saves 13–19% | the attacker batches; used for all attacker costs |
| Spam writes 5 new slots | junk needs 2 | pre-activation capacity is 510 per block, not 204 |
| 30/30 pre-activation borderline | short by 2.0 times | not feasible; one close call for step 4 |
| Dynamic fee makes the lockout about 2 times cheaper | hold costs about equal; ramp 680 times cheaper | the dynamic fee matters through its ramp, not its hold |
| Rough sizes in §4.4 ($B_0$ = 0.01 gwei, $C_H$ = 0.001 ETH) | $B_0$ = 0.0021 gwei, $C_H$ = 0.02 ETH central | lockout windows about 20 times shorter than §4.4 |

These changes have been folded into MODEL.md (§3.1, §4.1–4.4, §5, §7.3), and PLAN.md step 4 has been narrowed to match.

## 5. Open questions and next steps

**Decisions taken (13 Dec 2026).**

- $C_H$ stays at 0.002 / 0.02 / 0.2 ETH.
- The central demand case stays at $L = 1.5$.
- Unregistered validators are assumed to be ejected, with stake-at-risk as a stated caveat.
- $N_H$ is rounded up to 1,000,000.

**Close calls for step 4** (results within about 2 times of a threshold; full list in [s3_close_calls.md](tables/s3_close_calls.md)):

- **Base-fee lockouts against 1 hour:**
  - $C_H$ = 0.02 ETH at 3,000–5,000 ETH, all policies (ratio 0.66–1.28).
  - $C_H$ = 0.002 ETH at 200–700 ETH.
- **Base-fee lockouts against 1 day:** $C_H$ = 0.002 ETH at 4,000–5,000 ETH, under the constant fee and EIP-8483 (ratio 0.55–0.69). These are the most likely to cross once demand response is modelled.
- **Dynamic-fee lockouts:**
  - Against 1 hour at $C_H$ = 0.02 ETH (1,500–5,000 ETH) and at $C_H$ = 0.002 ETH (150–500 ETH).
  - Against 1 day at $C_H$ = 0.002 ETH (4,000–5,000 ETH).
  - Step 4 should check the base fee while holding.
- **Pre-activation backlog, 30/30:** shortfall 2.0.
- **Not close calls:** the burst (at most 0.37 h), the 30/90 backlog, and anything against 1 week.

**Known limits.**

- Tip quantiles come from a 13-hour slice of source blocks.
- The validator count has no independent cross-check.
- The predeploy address is still TBD, which does not affect gas.
- The "settled demand" figures are static equilibria, which step 4's lagged model should confirm.

## 6. How to reproduce

Every number, table and figure here comes from the scripts in `scripts/`, which write to `inputs/`, `results/` (gitignored), `report/tables/` and `report/figures/`.

```bash
bash run_all.sh          # step 2 + step 3 + tests, from the committed inputs/
bash run_all.sh --all    # also regenerate inputs/ from their sources (step 1)
```

| Step | Script | Reads | Writes |
| --- | --- | --- | --- |
| 1a | `s1a_pin_protocol.py` | local EIPs clone at `03b1c72`, PR #12906 | `inputs/eip8483_pin.json`, `inputs/contracts/` |
| 1b | `s1b_measure_gas.py` (in `.venv-evm`, built by `scripts/evm/setup_evm_venv.sh` from execution-specs `a8fb5d4`) | pinned bytecode | `inputs/registration_gas.json` |
| 1c | `s1c_glamsterdam_inputs.py` | glamsterdam-gas-limit-sim at `5f520ed`, run `20260907T122124Z` | `inputs/demand_*.csv/json`, `inputs/tip_distribution.csv` |
| 1d | `s1d_validator_count.py --slot 15852928` | public beacon API | `inputs/validators.json` |
| 2 | `s2_scenarios.py` | the inputs above | `inputs/scenarios.json` |
| 3 | `s3_bounds.py` | `inputs/` | `results/s3_*.csv`, `report/tables/`, `report/figures/s3_*` |

The external repositories are read only; the scripts check their commits. The tests cover the dynamic fee against the contract, the measured gas cases, the demand inputs, the arrival profiles, and the attack formulas against block-by-block iteration, including conservation and monotonicity. They give 62 passed and 39 skipped in `.venv`, where the skipped tests need the EVM; in `.venv-evm`, all 55 EVM tests pass.

## Appendices: full derivations of the inputs

- [A. Protocol pin and gas per registration](sections/1a_protocol.md)
- [B. Ordinary demand: starting base fee, regime and tips](sections/1b_demand.md)
- [C. Validator count and scenarios](sections/2_scenarios.md)
- [D. Bounding each attack (detailed version of Section 3)](sections/3_bounds.md)
