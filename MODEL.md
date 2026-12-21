# EIP-8483 spam analysis — model description

## 1. What the model is for

EIP-8483 lets each validator register a post-quantum (PQ) key through a predeployed contract. The contract appends each request to a first-in, first-out (FIFO) queue, which also takes consolidations: requests that name another validator to consolidate into and carry no PQ key. After activation the consensus layer dequeues at most $M_R = 1{,}024$ requests per block. The contract cannot tell a real validator's request from junk: the consensus layer discards invalid requests only after they have held a place in the queue. An attacker can therefore delay honest registrations with junk, or price honest validators out by raising the cost of registering. If the delay is long enough, validators miss the migration deadline.

The model answers three questions:

1. **Constant fee.** Under the contract planned for `hegota-devnet-1` (ethereum/sys-asm#62 at `bc5fa024`, implementing ethereum/EIPs#12927), how close to the deadline can an attacker with budget $W$ make registration unsafe, and with which attack?
2. **Alternatives.** How do two other policies compare: charging only gas, and the dynamic post-activation fee of the earlier revision (`c589aaa`)?
3. **Fee choice.** Which constant fee keeps the delay under a target, and what does it cost honest validators?

| Policy | Before activation | After activation |
| --- | --- | --- |
| Constant fee (the EIP) | $F = 0.0005$ ETH | $F = 0.0005$ ETH |
| Gas only | none | none |
| Dynamic fee (comparison) | 0.0005 ETH | $\mathrm{fake\_exponential}(1, X, 17)$ wei on an excess $X$ with target $T_R = 512$ per block |

Builder registrations are out of scope.

## 2. The exposure window

Time is counted in 12-second blocks. The contract is deployed at $t_D$, activates at $t_A$, and the deadline is $t_M$. Whatever the attack, its effect on an honest validator is a **delay**: the request waits behind junk, or the validator cannot afford to submit it. The model measures an attack by its **exposure window** $\Delta(W)$: the longest delay an attacker with budget $W$ can impose on a validator registering near the deadline.

- **Safety is a lead time.** A validator that starts registering more than $\Delta(W)$ before the deadline is safe.
- **A security target is a promised lead time.** A policy meets the target $(\Delta^*, W_p)$ if $\Delta(W_p) \le \Delta^*$.

## 3. Costs of registering

### 3.1 Gas per registration

Gas is measured by running the pinned bytecode in the execution-specs EVM (Glamsterdam rules: EIP-8037 execution and state budgets of $G = 200$M each with target $T_G = 100$M, 97,920 state gas per new slot, the EIP-7976 calldata floor of 64 gas per byte, EIP-7778 block accounting before refunds, and the EIP-7825 execution cap of 16,777,216 gas per transaction). A registration is 2,394 bytes, and its proof of possession is checked by a `STATICCALL` to a standalone leanXMSS verifier (about 20,000 gas). A consolidation is 128 bytes and has no proof of possession. Both are stored as 5 words.

Three facts about the contract shape every attack:

- **Slots are reused.** Dequeued records are not cleared. When the queue empties, head and tail reset to 0, so the next requests overwrite old records and create no new state. Only past the **high-water mark** (the most records ever stored) does a request write new slots.
- **Junk needs no signature and is cheap to store.** The contract checks neither public key of a consolidation, only that `pq_data[0:32]` is zero, so the cheapest junk is a consolidation of 128 zero bytes. Only the word holding the sender is non-zero. In empty slots it costs 1 new slot; over an old record it costs only execution gas, and over the attacker's own identical record each write is a no-op.
- **Replay batching.** A relay contract can hold one request and call the predeploy with it many times (767 per transaction under the execution cap). The transaction base and calldata floor are then paid once per transaction, not per request.

The gas a junk request uses against the block's execution budget, $e$, at the constant fee:

| Junk written over | $e$ (gas) | Per 100M (target) | Per 200M (full block) |
| --- | ---: | ---: | ---: |
| empty slots (past the high-water mark) | 31,823 + 97,920 state | 1,021 | 2,042 |
| honest registration records | 71,823 | 1,392 | 2,784 |
| the attacker's own records | 21,823 | 4,582 | 9,164 |

Since $M_R \cdot 21{,}823 \approx 22$M is well below the 100M target, **the queue can grow while blocks stay at the gas target**: the attacker does not need to raise the base fee at all. Past the high-water mark, junk fits at most 1,021 per block at the state target, below the 1,024 dequeued, so the queue cannot grow there without raising the base fee. A full block fits 2,042, but only during a burst.

Gas-only uses the same bytecode with the fee removed; requests then send no value, which saves the CALL value cost (about 9,000 gas per replay). A registration sent alone pays the EIP-7976 calldata floor of its 2,394 bytes (174,216 gas), which is above its execution gas. The dynamic-fee bytecode adds the fee computation (+12,546 gas honest, which stays under that floor, +546 per replay) and a per-block request-count slot. Honest gas after activation includes re-creating the tail slot (and the count slot under the dynamic fee), since a typical honest registration is alone in its block with the queue empty. All cases are in [inputs/registration_gas.json](inputs/registration_gas.json) and [report/tables/gas.md](report/tables/gas.md).

### 3.2 What honest validators will pay

An honest validator registers if $g_h(B + \tau_H) + F \le C_H$, where $g_h$ is its gas, $B$ the base fee, $\tau_H$ its tip and $C_H$ its willingness to pay. The base fee at which it gives up is

$$B_{\mathrm{need}} = \min\{B : g_h(B+\tau_H) + F > C_H\}.$$

A higher fee lowers $B_{\mathrm{need}}$: the fee uses up part of what validators will pay.

$C_H$ is the most an honest validator pays for one registration before it waits instead. A validator facing a lockout it believes will last to the deadline should pay up to what missing the deadline costs it. Missing the deadline means ejection at the migration fork (EIP-8483 leaves this to the migration fork). Ejection does not lose the stake, which goes to the withdrawal address, but the validator earns no rewards while it exits, withdraws and re-enters. The downtime is the withdrawal delay (256 epochs, 1.1 days), the mean wait for the withdrawal sweep (half of 677,699 validators at 16 per payload, 2.9 days) and about 1 day to process the re-deposit: 5.1 days with empty queues. Today's pending-deposit queue (7.9 days) makes it 12.9 days, and 20,000 ejected 32 ETH validators re-depositing at once through the churn of 256 ETH per epoch add 11.1 days more, 24 days. At an assumed 2.8% APR (2.5% consensus issuance plus 0.3% tips and MEV), each $C_H$ is one of these lost rewards:

| $C_H$ | Miss cost it represents | Downtime | Lost rewards |
| --- | --- | ---: | ---: |
| low, 0.03 ETH | a 32 ETH validator, today's queues | 12.9 days | 0.0317 ETH |
| central, 0.06 ETH | a 32 ETH validator, 20,000 ejected validators re-entering | 24 days | 0.059 ETH |
| high, 0.8 ETH | the mean 0x02 validator (790 ETH), today's queues | 12.9 days | 0.783 ETH |

All three are far above a normal registration, about 0.0008 ETH (257,185 gas at 1.1 gwei plus the 0.0005 ETH fee). The lost rewards leave out operational cost, re-deposit gas and any inactivity penalty while waiting to exit. Caveats:

- **One $C_H$ for every validator**, held fixed although it should rise as the deadline nears and the lockout looks permanent.
- **Validators may pay less.** Inattentive owners, and staking tooling whose fee cap sits near normal prices, would give up at a lower price, so lockouts would be longer.
- **The ejection rule is undecided.** If unregistered validators were instead left with BLS keys exposed to a quantum attacker, the stake would be at risk and $C_H$ would be far higher.

The miss costs are computed in `miss_cost()` in [scripts/s2_scenarios.py](scripts/s2_scenarios.py) and stored under `C_H_evidence.miss_cost` in [inputs/scenarios.json](inputs/scenarios.json), with the reasoning in `C_H_JUSTIFICATION` (written to `C_H_justification`).

## 4. The attacks

### 4.1 One family: ramp and hold

Every block-space attack is a path of the base fee. The attacker fills blocks to raise the base fee to a level $B_h$ (the **ramp**), then **holds** it there by topping each block up with its own gas, as much as the ordinary demand left at that price does not use. That filler can be junk registrations. Three named attacks are points in this family:

- **Burst**: the attacker stops during the ramp. Full blocks of junk outpace the drain while the base fee climbs 12.5% per block.
- **Lockout**: $B_h \ge B_{\mathrm{need}}$. Honest validators cannot afford to register while it lasts.
- **Rebuild**: $B_h < B_{\mathrm{need}}$ with junk as the filler. The queue grows slowly, block after block, at a modest base fee.

A lockout can also use junk as its filler, so the queue keeps growing during the lockout (**lockout + junk**).

The block model (Section 5) is run once per demand case and hold level $B_h$ (61 log-spaced levels from $10^{-8}$ to $10^4$ gwei, plus the exact $B_{\mathrm{need}}$ of every policy and $C_H$). Each run gives the base fee $B_t$ and attacker gas $\gamma_t$ per block. It runs until the gas per block is stationary and is then extended with its stationary values up to the horizon $\Delta_{\max}$, the longest activation-to-deadline period over the timelines (90 days, `Inputs.horizon_blocks`). No attack is longer than $\Delta_{\max}$, since an attack starts after activation. Each attack run starts from the settled state without an attacker. Policies, fees and $C_H$ are applied afterwards, because the attacker's gas does not depend on what it buys.

The same model, from the same settled state, also gives the **pre-spam runs** before activation: the attacker holds the base fee at a level $B_{\mathrm{pre}}$ with new-slot junk as the filler. $B_{\mathrm{pre}}$ is the settled base fee $B_0$ or every second hold level above it up to 1,000 gwei (`windows.hold_runs`, `PRE_STEP`, `PRE_MAX_GWEI`; 16 levels at central demand).

### 4.2 From a run to a window

For junk with execution gas $e$ and paid gas $g$ (refunds make $g < e$ over honest records), the registrations, queue and cost are

$$r_t = \gamma_t / e, \qquad q_t = \max(0,\, q_{t-1} + r_t - M_R),$$

$$C_t = \sum_{s \le t} \bigl[(\gamma_s - r_s e + r_s g)(B_s + \tau_A) + r_s \phi\bigr],$$

where $\tau_A$ is the attacker's tip and $\phi$ the fee per junk record. The delay at block $t$ is

$$\Delta_t = \begin{cases} q_t / M_R & B_t < B_{\mathrm{need}},\\ (t - t_{\mathrm{lock}}) + \max(k_t,\, q_t/M_R) & B_t \ge B_{\mathrm{need}},\end{cases} \qquad k_t = \left\lceil \frac{\ln(B_t/B_{\mathrm{need}})}{\ln(8/7)} \right\rceil,$$

where $t_{\mathrm{lock}}$ is when the lockout began and $k_t$ is how long the base fee takes to fall back below $B_{\mathrm{need}}$ after the attacker stops (at most 12.5% per block). The window is the best stopping point the budget allows, maximised over hold levels, variants and, for the own variant, pre-spam levels, and capped at the horizon:

$$\Delta(W) = \min\Bigl(\Delta_{\max},\ \max_{B_h,\,\text{variant},\,B_{\mathrm{pre}}}\ \max\{\Delta_t : C_t \le W,\ t \text{ allowed}\}\Bigr),$$

where every block is allowed except, for the own variant, those that fail the drain constraint below (`windows.hold_windows`).

A window at the cap is an attack that lasts the whole activation-to-deadline period. An infinite window is kept only for honest validators priced out without an attack, where a registration at the settled base fee $B_0$ already costs more than $C_H$ ($B_{\mathrm{need}} \le B_0$; in the fee grid, constant fees close to or above $C_H$). In the results no window reaches the cap; the longest finite one is 68.0 days (a lockout at 1,000,000 ETH and high demand against a constant fee just below $C_H$: 0.02 ETH at $C_H = 0.03$, 0.05 ETH at $C_H = 0.06$).

**Where the junk is written** decides its gas. The tail pointer advances with every write since the queue last emptied, not with the queue length, so a slow rebuild runs through many slots. Three variants:

| Variant | Filler | $e$ | Fee per junk record $\phi$ | Most writes |
| --- | --- | --- | --- | --- |
| base | gas only, no registrations | — | — | — |
| own | junk over the attacker's own records | 21,823 | $F + \bar c(B_{\mathrm{pre}}) + F_{\mathrm{pre}}$ | records pre-spammed at $B_{\mathrm{pre}}$ over $t_A - t_D$ |
| honest | junk over honest records | 71,823 | $F$ | honest records written before activation |

The **honest** variant needs no pre-spam, but its writes stop at the honest pre-activation records, $N_H \times$ `pre_activation_share` $= 1{,}000{,}000 \times 0.5 = 500{,}000$ (`windows.honest_records`). After that, junk would write new slots, which cannot grow the queue.

**Pre-spam.** The **own** variant needs the attacker's records in the queue first. It writes them before activation, as new-slot junk in the first queue positions, while it holds the base fee at a level $B_{\mathrm{pre}}$ of its choice (the pre-spam runs of Section 4.1; `windows.PreRuns`). Each pre-spam record is then reused once during the attack. The own variant's cap at $B_{\mathrm{pre}}$ is the records written over the deployment-to-activation period, the run extended with its stationary rate (`PreRuns.totals`, `windows.pre_spam`). Each record costs its mean pre-activation gas $\bar c(B_{\mathrm{pre}})$ (the paid gas $g_{\mathrm{new}}$ times $B_t + \tau_A$, averaged over the records written), the pre-activation fee $F_{\mathrm{pre}}$, and the fee $F$ again when it is reused. The attacker pays for the records it reuses; the cap bounds how many it can have. Records are counted by state gas, so the count is the same for every policy (Section 8).

**How much fits before activation.** At central and high demand the settled blocks are at the target on *execution* gas ($\kappa \cdot$ ordinary execution $\approx 100.0$M) while ordinary state gas is about 63.9M. Each junk record adds 31,823 execution gas, so at the settled base fee there is essentially no room: about 0.008 records per block at central demand and 0.00003 at high demand before the base fee would rise. The earlier cap $\lfloor (T_G - S_{\mathrm{ord}})/97{,}920 \rfloor \approx 368$ per block counted the state room only and assumed it was free. To write more, the attacker raises the base fee, which cuts ordinary demand and makes room. Per block at central demand (results/s3_pre_spam.csv, report/tables/pre_spam.md, 30 days before activation):

| $B_{\mathrm{pre}}$ (gwei) | Records per block | Records over 30 days | Gas per record (ETH) | Drain at $M_R$ (days) |
| ---: | ---: | ---: | ---: | ---: |
| 0.0020 ($B_0$) | 0.008 | 1,819 | 0.0000003 | 0.0002 |
| 0.0158 | 368 | 79.5M | 0.0000021 | 10.8 |
| 0.1 | 565 | 122.1M | 0.000013 | 16.6 |
| 10 | 780 | 168.5M | 0.0013 | 22.9 |
| 1,000 | 924 | 199.6M | 0.13 | 27.1 |

The attacker reaches the earlier 368 per block at about 0.016 gwei, where gas is negligible next to the fee, and more at higher levels. The ceiling is $T_G/97{,}920 \approx 1{,}021$ per block: with the base fee held constant, average usage cannot exceed the target. At low demand the base fee is at the floor and blocks are below the target ($\kappa \cdot$ execution $\approx 76.5$M, state $\approx 48.9$M), so state binds and the settled level already gives about 522 per block ($(100 - 48.9)\text{M}/97{,}920$); 1,000 gwei gives 956. At high demand the first level above $B_0$ (2.51 gwei) gives 509 and 631 gwei gives 843.

**What pre-spam costs.** Under the constant fee the fee dominates up to about 4 gwei. At 0.0158 gwei the 79.5M records cost about 166 ETH in gas and 39,747 ETH in pre-activation fees, so a reused record costs about $0.0005 + 0.0005 = 0.001$ ETH in fees plus gas, about 1 ETH per thousand requests. At 10 gwei the 168.5M records cost about 218,000 ETH in gas and 84,000 ETH in fees, and a reused record costs about 0.0023 ETH. Under gas-only only the gas remains, and the attacks choose higher levels (0.25 to 10 gwei at central demand and $C_H$, against 0.0063 to 10 under the constant fee; report/tables/attacks.md).

**Pruning.** The search keeps, per policy, only the pre-spam levels that are not dominated: a level is dropped if a level with cheaper records gives at least as many (`windows.region_caps`). Own options are then tried in order of cost per record; once one's cap does not bind up to the first block where the attack can no longer stop, it equals the uncapped path and every dearer option is no better, so the rest are skipped (`windows.hold_windows`). Both prunings are exact.

**Drain before reuse.** Slots are reused only once the queue has emptied, so before the attack the pre-activation backlog must drain at $M_R$: the $R_{\mathrm{stop}}$ pre-spam records the attack reuses and the 500,000 honest pre-activation records. Drain and attack must fit in the activation-to-deadline period (`windows.drained`):

$$\frac{R_{\mathrm{stop}} + 500{,}000}{M_R} + t_{\mathrm{stop}} + 1 \le t_M - t_A.$$

It does not bind in any current result: counting the whole cap as drained, the chosen own attacks need at most 34 days of drain and attack together (67 days in the pre-registration sweep), against 90.

**Honest validators before activation.** A high $B_{\mathrm{pre}}$ also raises what honest validators pay to register before activation, $g_{h,\mathrm{new}}(B_{\mathrm{pre}} + \tau_H) + F_{\mathrm{pre}}$ ($B_0$ when the attacker does not pre-spam). Each window row carries it as `honest_pre_cost_eth` (report/tables/attacks.md). At the chosen attacks it is 0.00018 to 0.0070 ETH at central demand and $C_H$, against 0.00052 without pre-spam under the constant fee; over all reference rows it reaches 0.026 ETH (gas-only, high demand, $C_H = 0.03$, $B_{\mathrm{pre}} = 39.8$ gwei), and 0.10 ETH in the pre-registration sweep (gas-only, $C_H = 0.8$, 7 days, 158.5 gwei). It stays below $C_H$ in every row where the attacker pre-spams, at most 85% of it, so pre-spam never prices honest validators out before activation. The cost is reported, not fed back: the share registering before activation stays 0.5 whatever $B_{\mathrm{pre}}$.

### 4.3 The dynamic fee

Under the dynamic fee, junk cannot be the hold filler: more than $T_R = 512$ requests in a block raise every later fee by $e^{1/17}$ each, so a rebuild above the drain would make each block's fees explode. The dynamic policy therefore has the **base** variant (a base-fee lockout) and one closed-form fee attack, the **dynamic-fee burst**: one block of as much junk as the budget buys over honest records. The window is the larger of the queue left and the blocks until the excess decays below the level that prices out honest validators. It is under a handful of blocks at every budget and capped at the horizon $\Delta_{\max}$ like the block-model windows.

A fee lockout (raising the excess until the fee prices honest validators out, then holding it with $T_R$ junk requests per block, each paying about $C_H$) is left out: at central demand and 1,000,000 ETH it lasts 0.3 to 9 days, and it never set a dynamic-fee window in any case: the base-fee lockout is longer at every $C_H$, because each held request pays the full spending limit.

### 4.4 Pre-activation backlog

A backlog built before activation must still be in the queue at the deadline: $M_R(t_M - t_A)$ entries, written as new slots over $t_A - t_D$. That needs 3,072 per block on the 30/90-day timeline and 1,024 on 30/30. The highest stationary pre-spam rate over the levels is 956 per block at low demand, 924 at central and 843 at high (results/s3_pre_spam.csv; `windows.pre_activation`, results/s3_pre_activation.csv at central demand), below $T_G/97{,}920 \approx 1{,}021$, so the backlog is infeasible for every policy and budget. Pre-activation junk only matters as pre-spam for the own variant.

The pre-activation backlog is the pre-spam written and the 500,000 honest pre-activation records, and it drains at $M_R$ from activation. Without pre-spam it takes $500{,}000/1{,}024 \approx 490$ blocks (under 2 hours). With pre-spam its length is the attacker's choice: over 30 days, 10.8 more days at 0.0158 gwei (central demand), 22.9 at 10 gwei and at most 28.0 days (low demand at 1,000 gwei; 27.1 at central). A validator that registers before activation is therefore processed within about 4 weeks of activation in the worst case. The caps at the pre-spam levels chosen in the window results drain in at most 26 days.

### 4.5 Time from deployment to activation

The own variant's cap at each pre-spam level is the stationary rate times $t_A - t_D$ (plus the ramp), so it grows in proportion to the time the contract is live before activation: at central demand about 2.65M records (8.6 hours of drain at $M_R$) per day at 0.0158 gwei, 5.6M (18 hours) at 10 gwei. Nothing else in the window search depends on that period: the block-model runs do not, the horizon $\Delta_{\max}$ and the drain period are the activation-to-deadline period, and the honest pre-activation records are $N_H \times 0.5$ whatever $t_A - t_D$. The sweep (`windows.with_pre_registration`, results in `results/s3_pre_registration.csv`, report/tables/pre_registration*.md) reruns the window search on the same runs for the three reference policies, every demand case and $C_H$, at $W = 1{,}000{,}000$ ETH, with $t_A - t_D$ from 7 to 60 days and the 90 days from activation to the deadline unchanged. The constant-fee grid (fee 0 included) is also run at $t_A - t_D = 14$ days, on the same runs, for every demand case, $C_H$ and budget, without the elasticity sensitivity (`fee_sweep_pre_registration_days`, results/s3_fee_pre_registration.csv; Section 6).

The window grows with the period wherever the own variant sets it. At the central $C_H$ and central demand:

| $t_A - t_D$ (days) | 7 | 14 | 21 | 30 | 45 | 60 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| constant fee | 7.5 | 11.2 | 16.0 | 20.7 | 23.9 | 30.9 |
| gas-only | 7.3 | 11.6 | 16.8 | 22.8 | 32.3 | 40.5 |
| dynamic fee | 10.8 | 10.8 | 10.8 | 10.8 | 10.8 | 10.8 |

At 7 days the lockout with junk over honest records, which needs no pre-spam, sets the constant-fee and gas-only windows; from 14 days a lockout or rebuild over the attacker's own records does, with pre-spam between 1.6 and 63 gwei. With a longer period the attacker needs a lower $B_{\mathrm{pre}}$ for the same records, so it pre-spams more cheaply (gas-only: 63.1 gwei at 14 days, 1.6 gwei at 60). At $C_H = 0.8$ ETH the constant fee goes from 4.3 to 30.9 days over the range. The dynamic fee does not use pre-spam as filler and is unchanged. The pre-activation backlog stays infeasible over the range: at 60 days it needs $1{,}024 \times 90/60 = 1{,}536$ junk entries per block against at most 956.

## 5. The block model

The block model supplies $B_t$ and $\gamma_t$ for each hold level $B_h$ and pre-spam level $B_{\mathrm{pre}}$, with ordinary users adjusting to the price. It steps deterministically through blocks using aggregate quantities, not individual transactions.

**Ordinary demand.** Demand inputs come from the [Glamsterdam fee-market analysis](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957) (run `20260907T122124Z`). New ordinary demand in block $t$ is $m_t E_0$ execution gas and $m_t S_0$ state gas, with

$$m_t = L \cdot \mathrm{clamp}\bigl[(\bar P_t/P_0)^{-\epsilon},\, r_{\min},\, r_{\max}\bigr], \qquad \bar P_{t+1} = \alpha (B_t + \pi_t) + (1-\alpha)\bar P_t,\ \alpha = 2/(H+1),$$

where $L$ is the demand level, $\epsilon$ the elasticity, $\pi_t$ the mean ordinary tip and $H = 200$ blocks. Work that does not fit carries over; each arrival is scaled to the base fee it arrives at and stays eligible while the base fee is below its fee-cap headroom.

**Attacker gas.** The attacker's gas is $\gamma_t$ execution gas plus $\rho\gamma_t$ state gas, where $\rho$ is the filler's state gas per unit of execution gas (`r` in `block_model.BlockModel`). After activation the filler overwrites non-zero slots and $\rho = 0$. The pre-spam filler is new-slot junk, $\rho = s/e = 97{,}920/31{,}823 \approx 3.08$.

**Packing.** Ordinary work tipping above $\tau_A$ goes first, then the attacker's gas, then the rest, each to the extent that both gas budgets allow. The attacker's gas is capped by both: $\gamma_t \le \min(R_E, R_S/\rho)$ for the execution and state room $R_E, R_S$ left after the higher-tipping work (`BlockModel._block`).

**Base fee.** EIP-1559 in integer arithmetic on $U_t = \max(\kappa E^{\mathrm{ord}}_t + \gamma_t,\ S^{\mathrm{ord}}_t + \rho\gamma_t)$, with target $T_G$ and denominator 8. The calibration factor $\kappa \approx 1.06$ adds the simulator's per-block exec/state mix to the usage the base fee sees.

**Warm-up.** Each demand case runs 7,200 blocks without an attacker from the simulator's start; the settled base fee and utilisation match the simulator's settled values (low demand settles at the floor, a few tens of wei).

**Hold strategy** (`BlockModel.hold_gas`). With $\rho = 0$, at each block the attacker adds the least gas that brings the next base fee to at least $B_h$. If that is out of reach, it fills the block. Once at $B_h$, it keeps blocks at least at the target. With $\rho > 0$ (pre-spam) it instead adds the most gas that does not push the next base fee above $B_{\mathrm{pre}}$, or above where ordinary work alone would take it (`gas_within_usage`); if $B_{\mathrm{pre}}$ is out of reach in one block, it fills the block. Since $U = \max(E, S)$, state gas up to the execution usage does not move the base fee, so wherever state binds the filler fills the state budget to the target; where execution binds (central and high demand at $B_0$) each record's execution gas raises the base fee and almost nothing fits (Section 4.2).

Each run continues until the attacker's gas per block is stationary (`block_model.hold_run`). Calibration files: [inputs/references/](inputs/references/).

## 6. From windows to answers

- **Honest cost.** Gas at the settled base fee plus $\tau_H$, plus fees, before and after activation, weighted by `pre_activation_share` $= 0.5$ ([inputs/scenarios.json](inputs/scenarios.json); `answers.honest_cost`). This is the cost without an attack; the pre-activation cost under pre-spam is in Section 4.2.
- **Fee choice.** For each demand case, $C_H$, budget and target, the constant fees below $C_H$ with $\Delta(W; F) \le \Delta^*$, and the fee that minimises $\Delta$. A higher fee makes junk dearer but lowers $B_{\mathrm{need}}$, so the window is U-shaped in $F$. Fee 0 is the constant policy with gas-only gas. The fee choice is made with the contract deployed 30 days before activation (the central timeline) and 14 days before (the 14-day fee grid of Section 4.5): report/tables/fee_choice.md, fee_best.md and results/s4_fee_choice.csv carry the period as their first column, and report/figures/delta_vs_fee.png has one row per period, one column each for the smallest and largest budget and one line per $C_H$.
- **Fee elbow** (`answers.fee_elbow`). At central demand, for each period, $C_H$ and budget, the window is set against the total paid by the $N_H$ honest registrations (gas and fee, `answers.honest_cost`), with the points sorted by fee. The branch runs from fee 0 to the shortest finite window (the lowest fee on ties). The elbow is the last point on the branch whose marginal return (days saved per ETH since the previous point) is at least the branch's average return (days saved per ETH from its first to its last point); a branch of fewer than 3 points returns its endpoint. The max-distance-to-chord (Kneedle) rule is not used: on curves that are flat and then drop it picks the small first step. Outputs: report/tables/fee_elbow.md (results/s4_fee_elbow.csv), report/tables/fee_marginal.md (the window at each fee along the branch at the central $C_H$ and 100,000 and 1,000,000 ETH, the elbow in bold).

## 7. Parameter values

| Parameter | Value | Source |
| --- | --- | --- |
| $M_R$, $F$ | 1,024 per block, 0.0005 ETH | `hegota-devnet-1` contract (sys-asm#62 at `bc5fa024`) |
| $T_R$, update fraction | 512, 17 | dynamic-fee revision `c589aaa` |
| $G$, $T_G$ | 200M, 100M per budget | Glamsterdam |
| Demand cases ($L$, $\epsilon$, $B_0$) | low (1, 0.2, floor), central (1.5, 0.2, 0.0021 gwei), high (2.5, 0.2, 0.37 gwei) | [inputs/demand_cases.csv](inputs/demand_cases.csv) |
| Elasticity sensitivity | 0.1, 0.5, 1.0 (central demand) | assumption |
| $\tau_A$, $\tau_H$ | 0.00023 gwei, 0.023 gwei | Glamsterdam tip distribution |
| $C_H$ | 0.03 / **0.06** / 0.8 ETH | miss costs (Section 3.2), [inputs/scenarios.json](inputs/scenarios.json) (`C_H_evidence`, justification there) |
| Budgets $W$ | 10,000 to 1,000,000 ETH (13 values, 1-1.5-2-3-5-7 per decade) | scenarios |
| Targets $\Delta^*$ | 1 hour, **1 day**, 1 week | scenarios |
| Timelines | **30/90**, 30/30 days (deployment→activation→deadline) | scenarios |
| Deployment to activation, sweep | 7, 14, 21, **30**, 45, 60 days (30/90 otherwise, 1,000,000 ETH, reference policies); 14 days for the constant-fee grid (every budget) | scenarios |
| Share of $N_H$ registering before activation | 0.5 (500,000 honest pre-activation records) | assumption (`pre_activation_share`) |
| Pre-spam levels $B_{\mathrm{pre}}$ | $B_0$ and every second hold level up to 1,000 gwei | `windows.PRE_STEP`, `PRE_MAX_GWEI` |
| $N_H$ | 1,000,000 | 677,699 eligible validators, rounded up |

Central values in bold.

## 8. Validation and limitations

Checks: junk acceptance, the rejection of a bad signature, a short fee, a registration with the consolidation prefix and a registration without the verifier, and the gas-only bytecode are exercised on the EVM. The gas figures in the EIP text still describe the earlier 2,064-byte contract, so there is no external cross-check of the gas cases. The dynamic fee is checked against the contract's getter and system call. The queue recursion, the lockout formula and the window search are unit-tested. The pruned window search is checked against an unpruned brute-force search over every variant and pre-spam level, including a case where a capped cheap level beats a dearer one (`test_pruned_search_equals_brute_force`), and the drain constraint against a case where it binds (`test_long_drain_shortens_the_own_window`). At 0.0005 ETH and 1,000,000 ETH the 14-day fee grid matches the pre-registration sweep, and the sweep's 30-day rows match the window runs (`test_fee_sweep_matches_the_other_window_runs`); the elbow rule is unit-tested (`test_fee_elbow`). The block model's warm-up is checked against the simulator's settled values, and hold runs are checked to reach and hold their level. The state-heavy filler is checked to fill the state budget to the target where state binds (low demand at $B_0$, central demand at 1 gwei), never to exceed $T_G/97{,}920$ records per block, to fit under one record per block at central demand and $B_0$, and to write more at higher levels (`tests/test_block_model.py`).

Limitations:

- **The attacker searched is one family.** Ramp-and-hold with a fixed filler choice per run. Mixing variants (pre-spam part of the run, honest records for the rest) or changing the level mid-attack could do somewhat better, so the windows are lower bounds on what a determined attacker achieves.
- **New-slot junk is not a filler after activation.** Past the high-water mark a full block holds 2,042 junk records, more than the drain. The model leaves this out because the own and honest variants are cheaper wherever their caps do not bind.
- **Honest consolidations are counted in $N_H$** and treated like registrations; they only differ in gas, which matters for honest cost alone.
- **Positions are idealised.** The own variant assumes the attacker's records occupy the first queue positions. In practice, honest pre-activation registrations interleave with them and cost more to overwrite: 500,000 honest records against 38M to 192M pre-spam records at the levels the reference attacks choose, 0.3% to 1.3% of positions.
- **Pre-spam is simplified.** The pre-spam runs use the constant fee's new-slot junk (31,823 execution gas) for every policy; gas-only junk uses 22,823, so near $B_0$, where execution binds, slightly more would fit. $B_{\mathrm{pre}}$ is searched on every second hold level only, and is held constant over the whole deployment-to-activation period. The attack after activation starts from the settled state, not from the state the pre-spam leaves.
- **$C_H$ is one value for all validators** and stays fixed as the deadline nears; it drives every lockout (caveats in Section 3.2).
- **One elasticity for both gas budgets**, and tip bands only approximate builder ordering.
- **Honest registrations are not packed**; they are small next to a block.

The results are conditional estimates under the stated assumptions, not forecasts.
