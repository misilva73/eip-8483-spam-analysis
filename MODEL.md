# EIP-8483 spam analysis — model description

## 1. What the model is for

EIP-8483 lets each validator register a post-quantum (PQ) key through a contract on the execution layer. The contract places each request in a first-in, first-out (FIFO) queue. Once the EIP activates, the consensus layer processes at most 1,024 requests per block. However, the contract cannot check whether a request belongs to a real validator. The consensus layer eventually discards invalid requests, but only after they have occupied a place in the queue. An attacker can therefore use invalid requests to delay honest registrations. If the delay is long enough, honest validators miss the migration deadline.

The model answers three questions:

1. **Gas-only.** If registrations pay only gas, how close to the deadline can an attacker with a given budget make registration unsafe, and what attack would they use?
2. **Constant versus dynamic fee.** How much does a registration fee change this risk? Would replacing EIP-8483's dynamic post-activation fee with a constant fee make validators safer or less safe, and how would it affect their costs?
3. **Fee selection.** What is the lowest constant fee that meets a stated security target, and what does it cost honest validators?

It compares three fee policies:

| Policy | Before activation | After activation |
| --- | --- | --- |
| Gas-only | no registration fee | no registration fee |
| Constant fee | $F_{\mathrm{const}}$ | $F_{\mathrm{const}}$ |
| EIP-8483 | $F_{\mathrm{pre}} = 0.0005$ ETH | dynamic fee (Section 3.2) |

Builder registrations are out of scope.

## 2. The central idea: the exposure window

Time is measured in 12-second blocks, indexed by $t$. The contract is deployed at block $t_D$, the EIP activates at $t_A$, and the migration deadline is $t_M$. Before activation, requests accumulate because nothing leaves the queue. From $t_A$ onward, up to $M_R = 1{,}024$ requests leave at the end of each block. Junk requests count against this limit just like valid ones.

Regardless of the attack, the effect on an honest validator is a **delay**: either the validator's request waits behind junk entries in the queue, or the validator cannot afford to submit a request. A validator that registers early has time to absorb this delay; one that registers late does not. The model therefore measures each attack by its **exposure window** $\Delta(W)$: the longest delay that an attacker with budget $W$ can impose on a validator registering near the deadline.

This has three useful consequences:

- **Safety becomes a lead-time requirement.** A validator is safe if it registers more than $\Delta(W)+w_0$ blocks before the deadline, where $w_0$ is the normal queue wait without an attack.
- **Deadline misses follow directly.** The validators who miss the deadline are those who register within the final $\Delta(W)$ blocks. Their number depends on the arrival profile—that is, when validators register. The model therefore applies arrival profiles after calculating the delay rather than simulating them.
- **The security target becomes a promised lead time.** $\Delta^*$ represents the promise that anyone who registers at least $\Delta^*$ before the deadline is safe against an attacker with budget $W_p$. A policy keeps this promise if the attacker's best delay is no longer than the promised lead time: $\Delta(W_p)\le\Delta^*$. For example, if $\Delta^*=1$ day and $W_p=5{,}000$ ETH, the policy is secure if 5,000 ETH cannot buy more than one day of delay. The stricter target—"no validator ever misses"—cannot be met because even a one-block delay causes a validator registering in the final block to miss the deadline.

Three attacks can create an exposure window (Section 4). Each has a simple cost formula, so basic arithmetic can answer most questions. A deterministic block model (Section 5) refines the result only when a formula produces an answer close to a threshold.

## 3. Costs of registering

### 3.1 Gas per registration

Under EIP-8037, the Glamsterdam fork gives each block two gas budgets: execution gas for computation and calldata, and state gas for new storage. Each budget is capped at the block gas limit, $G = 200$M. A registration carries 2,014 bytes of calldata and writes 5 storage words. Executing the pinned contract bytecode once yields the following measurements:

| Symbol | Meaning |
| --- | --- |
| $g_R$ | total gas the sender pays per registration |
| $s_R$ | state gas, the part of $g_R$ that pays for new storage |
| $f_R$ | calldata floor, the minimum gas a transaction with this much calldata must use |
| $e_R=\max(g_R-s_R,\,f_R)$ | execution gas counted against the block's execution budget |

The fork uses the EIP-7976 calldata floor: 64 gas per byte, so $f_R = 149{,}896$ gas, or 143,896 when no value is sent. A new storage slot costs 97,920 state gas. Running the pinned bytecode on the execution-specs EVM gives the following (see `inputs/registration_gas.json`):

| Case | $g_R$ | $s_R$ | $e_R$ |
| --- | ---: | ---: | ---: |
| Honest, new slots (before activation) | 649,421 | 489,600 | 159,821 |
| Honest, reused slots (after the first queue reset) | 160,126 | 0 | 160,126 |
| First registration of a block, extra (count slot reset by the system call) | +97,920 | +97,920 | 0 |
| Attacker junk, new slots, batched 10 per transaction | 291,212 | 195,840 | 130,396 |
| Attacker junk, reused slots, batched 10 per transaction | 130,396 | 0 | 130,396 |

So $e_R$ is about 150–160k, not the 100k first assumed. This has an important consequence: 1,024 registrations use 133M–164M execution gas, well above the 100M EIP-1559 target. After activation, the queue can therefore grow only when blocks run above the target, which pushes up the base fee. This needs $e_R \ge 97.7$k gas, which holds with 34–64% headroom (Section 4.2).

**The attacker pays less than honest validators.** The contract never checks the BLS key, the leanXMSS parameter can be zero, and the last 36 bytes of PQ data are never read. Junk therefore needs only 2 of the 5 storage words to be non-zero, so it pays 2 new slots of state gas instead of 5. Batching registrations through a relay contract lowers the floor per registration to $128{,}896 + 15{,}000/N$, which saves 13–19%, so the attacker batches.

**State gas is not always paid.** EIP-8037 charges state gas only when a transaction writes to an empty storage slot. EIP-8483 writes each new request at the tail of the queue. When a request is dequeued, the head moves forward, but the data in the old slot is not cleared.

When the queue becomes completely empty, its head and tail both reset to 0. New requests then overwrite the old data in those slots. Because overwriting an occupied slot creates no new state, it incurs no state gas. A registration starts paying state gas again only when the tail moves beyond the *high-water mark*: the furthest queue position previously written.

For example, suppose 600,000 requests accumulate before activation. They occupy positions 0 through 599,999, making 600,000 the high-water mark. After the queue drains and resets, new requests can reuse all 600,000 positions without paying state gas. State gas applies again only if the queue grows beyond position 600,000.

The model therefore uses two versions of the registration cost: the measured $s_R$ and $g_R$ for empty slots, and $s_R=0$ with a correspondingly lower $g_R$ for reused slots.

This applies to the attacks as follows:

- **Before activation,** the queue only grows, so every registration writes new slots and pays state gas.
- **Right after activation,** the pre-activation backlog starts draining, but new registrations are still written past it, into new slots. They keep paying state gas until the queue empties completely for the first time. With arrivals below the drain rate, that happens after the backlog has cleared.
- **After the first reset,** the high-water mark is at least as large as the pre-activation peak. New registrations reuse old slots and pay no state gas, as long as the queue never grows past that mark. The dynamic-fee lockout stays below the drain rate, at 512 registrations per block, and a deadline burst's backlog is usually far smaller than the pre-activation peak. Both therefore usually pay no state gas, which makes them cheaper and lets them fit more registrations per block.

Draining alone does not make slots reusable. For example, if the queue holds 4,000 requests at positions 0–3,999 and has never been longer, draining 1,024 frees positions 0–1,023, but 512 new requests are written at positions 4,000–4,511, which are new slots, and pay state gas. The freed positions are reused only after the queue empties and resets.

Honest validators are assumed to submit direct registrations. That is also the conservative choice for the lockout, because a higher honest $g_R$ means a lower base-fee threshold $B^*$. The attacker submits batched junk, its cheapest accepted request.

After activation, the system call resets the request count every block. So the first registration of each block writes the count slot from zero and pays one extra slot of state gas. If the queue was empty, the tail was reset too, and the extra is two slots. A constant-fee contract has no count slot, so there the extra applies only when the queue was empty.

### 3.2 Registration fee

A registration pays a fee in addition to gas. The contract locks this fee, and it is not refunded:

- **Gas-only:** $F = 0$.
- **Constant fee:** $F = F_{\mathrm{const}}$ at all times.
- **EIP-8483:** $F = F_{\mathrm{pre}}$ before activation. After activation, the contract tracks an *excess* $X_t$, the cumulative number of registrations above a target of $T_R = 512$ per block. The $(k+1)$-th registration in block $t$ pays

$$
F_{t,k}=\operatorname{fake\_exponential}\!\left(F_{\min},\;X_t+\max(0,k-T_R),\;D_R\right)\approx F_{\min}\,e^{(X_t+\max(0,k-T_R))/D_R}.
$$

After the block, $X_{t+1}=\max(0,\,X_t+n_t-T_R)$, where $n_t$ is the number of successful registrations in block $t$. With $F_{\min}=1$ wei and $D_R=17$, the fee remains close to zero for up to 512 registrations per block. Beyond that point, each additional registration multiplies the fee by $e^{1/17}\approx1.06$, and the excess carries over to later blocks. The model uses the contract's exact integer function. The first system call resets the excess to zero after the activation block's transactions.

### 3.3 What each side pays

Every registration costs gas plus the registration fee:

$$
\text{cost of one registration}=g_R\,(B+\tau)+F,
$$

where:

- $g_R$ is the gas used by one registration (Section 3.1);
- $B$ is the base fee of the block it lands in, in ETH per unit of gas;
- $\tau$ is the tip per unit of gas: $\tau_A$ for the attacker and $\tau_H$ for honest validators; and
- $F$ is the registration fee under the policy in force (Section 3.2).

Honest validators register only if this cost is at most $C_H$, their **willingness to pay**: the most a validator will pay for one registration. $C_H$ is a key input. It sets the cost of the lockout attack (Section 4.3), and it depends on what missing the deadline costs a validator.

## 4. The three attacks

Each attack is described the same way: what the attacker does, who it hurts, what limits it, and what it costs. These symbols from earlier sections appear throughout:

| Symbol | Meaning |
| --- | --- |
| $t_D$, $t_A$, $t_M$ | the deployment, activation and deadline blocks |
| $M_R$ | requests drained from the queue per block (1,024) |
| $G$, $T_G$ | block gas limit (200M) and EIP-1559 gas target (100M) |
| $T_R$ | dynamic-fee target (512 registrations per block) |
| $g_R$, $e_R$, $s_R$ | total, execution and state gas per registration (about 130k–650k, Section 3.1) |
| $B_0$ | base fee when the attack starts |
| $\tau_A$, $\tau_H$ | attacker and honest tips per unit of gas |
| $F$ | registration fee |
| $C_H$ | honest willingness to pay per registration |
| $W$ | attacker budget, in ETH |

### 4.1 Pre-activation backlog

**What the attacker does.** Between deployment and activation, it submits as many registrations as it can. Nothing drains yet, so they all sit ahead of every honest request submitted later.

**Who it hurts.** After activation, the queue drains $M_R$ requests per block, so a backlog of $N_A$ attacker entries takes $N_A/M_R$ blocks to clear, and honest requests behind it wait that long. They miss the deadline only if the backlog is still there when the deadline arrives, which requires

$$
N_A>M_R\,(t_M-t_A),
$$

**What limits it: block space.** The attacker's gas pushes the base fee up. Over several days, ordinary users have time to cut back, so the base fee settles at the level where their remaining activity plus the attacker's fills the 100M target. If the attacker's gas alone exceeds the target, ordinary users cannot make enough room, and the base fee rises without limit. The attacker can therefore add at most $T_G/\max(e_R,s_R)$ registrations per block, using whichever of the two gas budgets a registration fills faster. For 2-word junk, state gas binds: $100\text{M}/195{,}840 = 510$ per block, about half the drain rate $M_R$.

Filling the drain capacity takes $M_R\,(t_M-t_A)$ entries, at most 510 per block, so the attack is possible only if

$$
t_A-t_D\;\gtrsim\;2\,(t_M-t_A):
$$

the period before activation must be at least twice as long as the period from activation to the deadline. This is a limit of block space, not money, so it applies under every fee policy, including gas-only. It fails for both tested timelines: the shortfall is 6.0 times for 30 / 90 days and 2.0 times for 30 / 30 days.

**What it costs.** This is needed only if a timeline were close to feasible; none tested is. The attacker spreads its entries evenly over the pre-activation period. Each entry costs $g_R(B_{\mathrm{eq}}+\tau_A)+F$, where $B_{\mathrm{eq}}$ is the base fee at which ordinary activity plus the attacker's traffic exactly fills the gas target. $B_{\mathrm{eq}}$ comes from the ordinary demand curve in Section 5.1. In the low-demand regime, where blocks have spare room, $B_{\mathrm{eq}}$ stays at the floor and entries cost little more than the tip.

### 4.2 Deadline burst

**What the attacker does.** Shortly before the deadline, the attacker fills $n$ consecutive blocks entirely with registrations, so no other transactions get in. A real attacker would not get this. Builders would still include some high-value ordinary transactions, so the attacker would get less space or have to pay higher tips to win it. We assume the attacker gets whole blocks at its minimum tip $\tau_A$. That is the cheapest version of this attack, so the delay it buys is a **ceiling** on what any burst can achieve with the same budget.

A full block holds

$$
a=\left\lfloor\frac{G}{\max(e_R,s_R)}\right\rfloor
$$

registrations: 1,533 for batched junk in reused slots ($e_R = 130{,}396$, $s_R=0$, Section 3.1). The queue drains $M_R=1{,}024$ per block, so each burst block adds $a-M_R = 509$ entries. After $n$ burst blocks, the backlog of $n(a-M_R)$ entries takes

$$
\Delta_{\mathrm{burst}}=\frac{n\,(a-M_R)}{M_R}\ \text{blocks}
$$

to clear, which is about 0.5 blocks of delay per burst block.

**Who it hurts.** In a FIFO queue, a request waits only for the entries ahead of it, not for those added later. A request submitted *during* the burst waits only for the attacker entries placed before it, and those drain in time. For example, a request submitted in the first burst block waits behind about $a$ entries, roughly 1.5 blocks. A request submitted *after* the burst joins behind the whole backlog and is processed only when the backlog clears, $\Delta_{\mathrm{burst}}$ blocks after the burst ends. The attacker therefore ends the burst slightly more than $\Delta_{\mathrm{burst}}$ blocks before the deadline, and everyone who registers in those final $\Delta_{\mathrm{burst}}$ blocks misses.

**Why whole blocks are cheapest.** In every burst block, the first 1,024 registrations only replace what the queue drains. Only the registrations beyond 1,024 grow the backlog, but the attacker pays for all of them. A slower burst adds less per block, so it needs many more blocks and pays for those first 1,024 in each one. For example, to build a backlog of 9,000 entries, about 9 blocks of delay:

| Pace | Registrations per block | Added to backlog per block | Blocks needed | Registrations paid for |
| --- | --- | --- | --- | --- |
| Whole blocks | 1,533 | 509 | 18 | about 27,600 |
| Slow | 1,100 | 76 | about 118 | about 130,000 |

A slower burst also raises the base fee no less in total. It rises more gently per block but for many more blocks, and the 1,024 keep-up registrations alone already use slightly more than the target.

**What limits it: the base fee.** A full block uses twice the target, so the base fee rises by the maximum 12.5% after every burst block. In burst block $k$ it is about $B_0\cdot1.125^k$. Each burst block adds about 0.5 blocks of delay, so each extra block of delay costs about 27% more than the one before. The delay therefore grows only with the logarithm of the budget: ten times the budget buys about 19 more burst blocks, or about 9–10 blocks of delay, roughly 2 minutes.

**What it costs.** Summing over the burst, under gas-only or the constant fee:

$$
C_{\mathrm{burst}}\approx a\left[g_R B_0\,\frac{1.125^{\,n}-1}{0.125}+n\,(g_R\tau_A+F)\right].
$$

The first term is the base fee, which grows every block. The second covers tips and the registration fee. A constant fee adds only to the second term, so it barely shortens the burst. Under EIP-8483, the dynamic fee grows much faster than the base fee. A burst above 1,024 registrations per block puts at least 512 registrations over the target in every block, which multiplies the fee by about $e^{30}$ per block. A dynamic-fee burst therefore lasts at most one block, which buys at most $(a-M_R)/M_R = 0.5$ blocks of delay.

**A cheaper variant, ruled out.** The ceiling assumes the queue can only grow when blocks exceed the gas target. That holds if a registration's execution gas $e_R$ is at least $T_G/M_R\approx97.7$k gas, so that 1,024 registrations alone exceed the 100M target. If $e_R$ were smaller, an attacker in the low-demand regime could grow the queue slowly without raising the base fee, and the burst would be much stronger. The measured $e_R$ is 130,396 for batched junk and 160,126 for honest registrations, so the condition holds with 34–64% headroom.

### 4.3 Lockout

**What the attacker does.** It keeps the cost of registering above honest willingness to pay $C_H$, so honest validators wait instead of submitting. The queue does not need to grow.

**Who it hurts.** If the lockout runs until the deadline, every validator who has not registered when it starts misses. The exposure window is the lockout's length.

**Through the base fee (all policies).** An honest registration costs more than $C_H$ once the base fee exceeds

$$
B^*=\frac{C_H-F}{g_R}-\tau_H,
$$

the base fee at which an honest registration costs exactly $C_H$ (Section 3.3). To get there, the attacker fills blocks completely for about $\ln(B^*/B_0)/\ln1.125$ blocks, which costs roughly $8\,G\,B^*$ in total. To hold the base fee at that level, every block must reach the gas target. Ordinary users still use some gas at that price, and the attacker fills the rest of the target with any transactions. The holding cost per block is therefore

$$
(\text{gas the attacker adds})\times(B^*+\tau_A)\;\le\;T_G\,(B^*+\tau_A).
$$

The upper bound applies once ordinary users have cut back completely, which takes a few hours. The block model tracks how quickly that happens. A constant fee makes this lockout cheaper, because it uses up part of what honest validators will pay: the higher $F$, the lower $B^*$.

**Through the dynamic fee (EIP-8483 only).** The attacker submits registrations above the 512-per-block target until the fee reaches $C_H$. That takes about $17\ln(C_H/1\ \text{wei})$ extra registrations, about 637 at $C_H=0.02$ ETH. They all fit in one block, and together they cost about $17.5\,C_H$. The attacker then submits exactly 512 registrations per block, which keeps the fee constant. Each one pays about $C_H$, so holding costs about

$$
512\,\bigl(C_H+g_R(B+\tau_A)\bigr)\ \text{per block}.
$$

The queue does not grow, because 512 is below the drain rate, but honest validators cannot afford to join it.

**What it costs.** In both versions, the lockout lasts

$$
\Delta_{\mathrm{lock}}\approx\frac{W-\text{cost of raising the price}}{\text{holding cost per block}},
$$

so the window grows in direct proportion to the budget. Since $B^*\approx C_H/g_R$, holding the base fee costs about $(T_G/g_R)\,C_H$ per block: the number of honest registrations that fit within the gas target, 624 with the measured $g_R$, times $C_H$. Holding the dynamic fee costs about $512\,C_H$, so per block of hold the two are close: a ratio of 1.2 at the upper bound, and within 5% once ordinary users' remaining demand is counted.

**The dynamic fee does not create the lockout attack, and it barely changes the cost of holding it. What it makes much cheaper is the ramp:** about $17.5\,C_H$ (0.31 ETH at $C_H = 0.02$ ETH) against about $8\,G B^*$ (about 210 ETH) for the base fee. That matters at small budgets, where the base-fee ramp is unaffordable. The base-fee version also prices every user out of the network, which makes it far more visible.

While the dynamic-fee lockout holds, the attacker's own 512 registrations per block add about 67M execution gas, which raises the base fee. That makes honest registrations dearer, which helps the lockout, and makes the attacker's own gas dearer. The two effects nearly cancel.

### 4.4 Sizes from the step 3 bounds

These use measured gas, the central Glamsterdam demand case ($B_0 = 0.0021$ gwei), $C_H = 0.02$ ETH and $W = 5{,}000$ ETH (see `report/intermediate_report.md`):

| Attack | Policy | Exposure window |
| --- | --- | --- |
| Pre-activation backlog | any | none: at most 510 entries fit per block, against 3,072 needed (30 / 90) or 1,024 (30 / 30) |
| Deadline burst | gas-only or constant fee | 120 full blocks, 60 blocks of delay (12 minutes) |
| Deadline burst | EIP-8483 | under half a block |
| Base-fee lockout | gas-only / constant 0.0005 ETH | 1.14 h / 1.23 h (a floor: hold cost at its upper bound) |
| Dynamic-fee lockout | EIP-8483 | 1.61 h |

The lockout is the main attack at large budgets, and $C_H$ determines its size: at $C_H = 0.002$ ETH the lockout windows are 12–20 h. At small budgets, or at $C_H = 0.2$ ETH, the burst sets the window under gas-only and the constant fee.

### 4.5 The exposure window

For each policy and budget, the exposure window $\Delta(W)$ is the longest of the three:

$$
\Delta(W)=\max\bigl(\Delta_{\mathrm{pre}},\,\Delta_{\mathrm{burst}},\,\Delta_{\mathrm{lock}}\bigr),
$$

where $\Delta_{\mathrm{pre}}$ is zero when the pre-activation backlog clears before the deadline. Splitting the budget across attacks gains little, because the lockout grows in proportion to the budget while the burst grows only with its logarithm. The block model checks one combined case, a lockout that ends in a burst.

## 5. The block model

The block model refines the formulas in cases where ordinary demand matters: how much gas ordinary users keep using while a base-fee lockout holds the price high, and the base fee while a dynamic-fee lockout holds. The pre-activation backlog is ruled out by block space alone (Section 4.1). The deadline burst does not need it, because it assumes the attacker takes whole blocks (Section 4.2). The model steps through blocks deterministically using aggregate quantities; it does not simulate individual transactions or a mempool. Each run covers only the attack itself, typically a few hundred to a few thousand blocks.

### 5.1 Ordinary demand

The demand inputs come from the published [Glamsterdam fee-market analysis](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957), the most relevant evidence for a 200M-gas chain. The analysis re-measured transactions under the Glamsterdam gas schedule (run `20260907T122124Z`, source blocks 25,168,786–25,319,985). Averaged across its $N_B$ source blocks, a typical block contains $E_0$ execution gas and $S_0$ state gas at the gas-weighted average price $P_0$ (base fee plus tip).

Users transact less when gas is expensive. New ordinary demand in block $t$ is $m_tE_0$ execution gas and $m_tS_0$ state gas, with

$$
m_t=L\cdot\operatorname{clamp}\!\left[\left(\frac{\bar P_t}{P_0}\right)^{-\epsilon},\,r_{\min},\,r_{\max}\right],
$$

where $L$ is the demand level relative to the historical trace, $\epsilon$ is price elasticity, and the clamp limits extrapolation. Users respond to a smoothed price:

$$
\bar P_{t+1}=\alpha\,(B_t+\pi_t)+(1-\alpha)\,\bar P_t,\qquad \alpha=\frac{2}{H+1},
$$

where $\pi_t$ is the average tip paid by ordinary users and $H=200$ blocks. Demand therefore takes about 40 minutes to respond. It changes very little during a short burst but does respond during a long lockout. Attacker tips are excluded from $\pi_t$ because users respond to the prices they themselves pay.

Ordinary work that does not fit in one block carries over to the next as two backlog totals: one for execution gas and one for state gas. This backlog keeps pressure on the base fee after a run of full blocks.

Glamsterdam identified two regimes at 200M. In the first, blocks remain near the 100M target and the base fee is positive. In the second, low-demand regime, blocks remain below the target and the base fee stays at its floor. Spare capacity in the second regime is almost free for the attacker. For each demand case, the formulas in Section 4 take the starting base fee $B_0$ and the regime directly from Glamsterdam's published settled results. High precision is unnecessary because the burst length and lockout ramp depend only on $\ln B_0$: even a tenfold error in $B_0$ changes a burst's delay by only about 18 blocks.

Each block-model run begins with a short warm-up period without the attacker. Without this period, the attack would begin while the model was still adjusting from its initial values, and that adjustment would be counted as part of the attack. The warm-up is checked once against Glamsterdam's settled base fee and utilisation.

### 5.2 Packing a block

Builders include transactions in descending order of tip. Using Glamsterdam's gas-weighted tip distribution, the model divides ordinary work into tip bands. Ordinary work with tips above $\tau_A$ is included first, followed by the attacker's registrations and then the remaining ordinary work. Each group is included to the extent that both gas budgets allow, while ordinary work retains its execution-to-state ratio. The attacker can fit

$$
a^{\max}_t=\left\lfloor\min\!\left(\frac{R^E_t}{e_R},\frac{R^S_t}{s_R}\right)\right\rfloor
$$

registrations, where $R^E_t$ and $R^S_t$ are the remaining execution and state capacity when the attacker's turn arrives. When registrations reuse old slots ($s_R=0$, Section 3.1), the state term drops out and only execution capacity limits them. Raising $\tau_A$ moves the attacker ahead of more ordinary work but increases the attack cost.

The model does not pack honest registrations. Their gas consumption is small relative to a block, and their outcomes follow from the exposure window.

### 5.3 Base fee

The base fee responds to whichever gas budget is used more, $U_t=\max(E_t,S_t)$, using the EIP-1559 rule in integer arithmetic with target $T_G=G/2$ and denominator $D_B=8$:

$$
B_{t+1}=
\begin{cases}
B_t+\max\!\left(1,\left\lfloor\dfrac{B_t(U_t-T_G)}{T_G D_B}\right\rfloor\right), & U_t>T_G,\\[2ex]
B_t-\left\lfloor\dfrac{B_t(T_G-U_t)}{T_G D_B}\right\rfloor, & U_t\le T_G.
\end{cases}
$$

The target is not a cap. Blocks can be filled up to $G$, but doing so causes the base fee to rise by as much as 12.5% per block.

## 6. From exposure windows to answers

**Questions 1 and 2.** For each policy and tested budget, the model reports $\Delta(W)$, the attack that determines it, and the attack's cost split among base-fee burn, tips, and registration fees. Under each arrival profile, the additional validators who miss the deadline are those who register in the final $\Delta(W)$ blocks:

$$
\Delta N_{\mathrm{miss}}(W)\approx N_H\cdot\Pr\bigl[\text{registration in the last }\Delta(W)\text{ blocks}\bigr],
$$

where $N_H$ is the number of validators that must register.

**Question 3.** For a protected budget $W_p$ and lead-time target $\Delta^*$, the recommended fee $F^*$ is the smallest constant fee that satisfies $\Delta(W_p;F)\le\Delta^*$. A higher fee makes a pre-activation backlog more expensive and has little effect on a burst. However, it makes a base-fee lockout cheaper because it consumes part of the amount honest validators are willing to pay. If the base-fee lockout alone exceeds $\Delta^*$, no constant fee can meet the target, and the model reports this result. Honest validators pay $N_HF^*$ in fees, plus gas. The choice of $W_p$ and $\Delta^*$ is a policy decision.

## 7. Parameter values

### 7.1 Protocol constants

The model treats provisional EIP values as scenario inputs.

| Symbol | Meaning | Value |
| --- | --- | --- |
| $G$ | block gas limit, per gas budget | 200,000,000 |
| $T_G$ | EIP-1559 gas target | 100,000,000 |
| $D_B$ | base-fee adjustment denominator | 8 |
| $M_R$ | requests drained per block | 1,024 |
| $T_R$ | dynamic-fee target, registrations per block | 512 |
| $F_{\min}$ | minimum dynamic fee | 1 wei |
| $D_R$ | dynamic-fee update fraction | 17 |
| $F_{\mathrm{pre}}$ | EIP-8483 pre-activation fee | 0.0005 ETH |
| — | block time | 12 s (7,200 blocks per day) |

### 7.2 Measured or derived inputs

| Symbol | Meaning | Source |
| --- | --- | --- |
| $g_R, e_R, s_R, f_R$ | gas per registration | pinned bytecode and fork rules |
| $E_0, S_0, P_0$ | ordinary demand anchors | Glamsterdam run `20260907T122124Z` |
| — | ordinary tip distribution | same data |
| $H$, $r_{\min}$, $r_{\max}$ | price-signal span and demand caps | 200 blocks, 0.05 and 20, as in Glamsterdam |
| $B_0$ | starting base fee | Glamsterdam's settled median base fee for each demand case |
| $N_H$ | validators that need to register | dated beacon-state snapshot plus projected growth |
| $\tau_A$ | attacker tip | smallest tip included when blocks have spare room |
| $\tau_H$ | honest tip | median ordinary tip |

### 7.3 Scenarios

| Input | Central | Other values |
| --- | --- | --- |
| Attacker budget $W$ | curve over 100–5,000 ETH | — |
| Honest willingness to pay $C_H$ | 0.02 ETH (lost rewards of an ejected validator) | 0.002 and 0.2 ETH |
| Validators that must register $N_H$ | 1,000,000 (snapshot of 677,699, rounded up) | 500,000 |
| Lead-time target $\Delta^*$ | 1 day | 1 hour and 1 week |
| Deployment-to-activation / activation-to-deadline | 30 / 90 days | 30 / 30 days |
| Demand $(L,\epsilon)$ | $(1.5, 0.2)$, $B_0 = 0.0021$ gwei, near target | $(1, 0.2)$ floor regime, 20 wei; $(2.5, 0.2)$, 0.37 gwei |
| Honest arrival profile | uniform, 50% before activation | late rush |
| Constant fee $F_{\mathrm{const}}$ | 0.0005 ETH | the selected $F^*$ |

## 8. Validation and limitations

The formulas are checked against the block model in several cases. The dynamic fee is checked against the contract's `fake_exponential` function; the queue and budget are checked for conservation; and the block model's warm-up is checked against Glamsterdam's settled values. As an additional cross-check, the model reproduces the existing analysis's attacker operating at 80% of the gas target.

The main limitations are:

- Honest willingness to pay is an assumption that drives the lockout result. The model uses one value for all validators, although real validators differ.
- Demand levels and elasticities are assumptions. The model applies one elasticity to both gas budgets.
- Tip bands approximate builder ordering.
- Honest registrations are excluded from block packing. A large, late rush would add gas and slightly raise prices for everyone.
- The analysis covers the three attacks identified so far. It therefore finds a low-cost attack, not a provably cheapest attack.

The results are conditional estimates of what an attack would cost under the stated assumptions; they are not forecasts.
