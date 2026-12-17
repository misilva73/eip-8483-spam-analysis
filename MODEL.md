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
- **Misses follow from the arrival profile.** Extra misses are the validators who register in the final $\Delta(W)$ blocks: $\Delta N_{\mathrm{miss}} \approx N_H \Pr[\text{registration in the last } \Delta(W) \text{ blocks}]$.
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

The block model (Section 5) is run once per demand case and hold level $B_h$ (61 log-spaced levels from $10^{-8}$ to $10^4$ gwei, plus the exact $B_{\mathrm{need}}$ of every policy and $C_H$). Each run gives the base fee $B_t$ and attacker gas $\gamma_t$ per block. It runs until the gas per block is stationary and is then extended with its stationary values up to the horizon $\Delta_{\max}$, the longest activation-to-deadline period over the timelines (90 days, `Inputs.horizon_blocks`). No attack is longer than $\Delta_{\max}$, since an attack starts after activation. Policies, fees and $C_H$ are applied afterwards, because the attacker's gas does not depend on what it buys.

### 4.2 From a run to a window

For junk with execution gas $e$ and paid gas $g$ (refunds make $g < e$ over honest records), the registrations, queue and cost are

$$r_t = \gamma_t / e, \qquad q_t = \max(0,\, q_{t-1} + r_t - M_R),$$

$$C_t = \sum_{s \le t} \bigl[(\gamma_s - r_s e + r_s g)(B_s + \tau_A) + r_s \phi\bigr],$$

where $\tau_A$ is the attacker's tip and $\phi$ the fee per junk record. The delay at block $t$ is

$$\Delta_t = \begin{cases} q_t / M_R & B_t < B_{\mathrm{need}},\\ (t - t_{\mathrm{lock}}) + \max(k_t,\, q_t/M_R) & B_t \ge B_{\mathrm{need}},\end{cases} \qquad k_t = \left\lceil \frac{\ln(B_t/B_{\mathrm{need}})}{\ln(8/7)} \right\rceil,$$

where $t_{\mathrm{lock}}$ is when the lockout began and $k_t$ is how long the base fee takes to fall back below $B_{\mathrm{need}}$ after the attacker stops (at most 12.5% per block). The window is the best stopping point the budget allows, maximised over hold levels and variants and capped at the horizon:

$$\Delta(W) = \min\Bigl(\Delta_{\max},\ \max_{B_h,\,\text{variant}}\ \max\{\Delta_t : C_t \le W\}\Bigr).$$

A window at the cap is an attack that lasts the whole activation-to-deadline period. An infinite window is kept only for honest validators priced out without an attack, where a registration at the settled base fee $B_0$ already costs more than $C_H$ ($B_{\mathrm{need}} \le B_0$; in the fee grid, constant fees close to or above $C_H$). In the results no window reaches the cap; the longest finite one is 68 days (1,000,000 ETH against a constant fee just below $C_H$).

**Where the junk is written** decides its gas. The tail pointer advances with every write since the queue last emptied, not with the queue length, so a slow rebuild runs through many slots. Three variants:

| Variant | Filler | $e$ | Fee per junk record $\phi$ | Most writes |
| --- | --- | --- | --- | --- |
| base | gas only, no registrations | — | — | — |
| own | junk over the attacker's own records | 21,823 | $F$ + pre-spam $g_{\mathrm{new}}(B_0 + \tau_A) + F$ | pre-spam capacity |
| honest | junk over honest records | 71,823 | $F$ | honest records written before activation |

The **own** variant needs the attacker's records in the queue first. It writes them before activation (**pre-spam**), as new-slot junk that pays the pre-activation fee, in the first queue positions. Each pre-spam record is then reused once during the attack. Pre-spam is capped by what fits under the state target before activation next to ordinary state gas: $\lfloor (T_G - S_{\mathrm{ord}})/97{,}920 \rfloor \times (t_A - t_D)$, about 368 per block over 30 days, or 80M records. Pushing more would raise the base fee before activation. The **honest** variant needs no pre-spam, but its writes stop at the honest pre-activation records ($N_H \times 50\% = 500{,}000$ in the central profile). After that, junk would write new slots, which cannot grow the queue.

Filling the pre-spam cap under the constant fee costs about 40,000 ETH in fees alone: $368 \times 7{,}200 \times 30 = 79{,}488{,}000$ records at $F = 0.0005$ ETH is 39,744 ETH. Each reused record pays the fee twice, once when it is prepared and once when it is reused (the $\phi$ of the own variant), so spam over the attacker's own records costs about $2 \times 0.0005 \times 1{,}000 = 1$ ETH in fees per thousand requests, plus gas.

### 4.3 The dynamic fee

Under the dynamic fee, junk cannot be the hold filler: more than $T_R = 512$ requests in a block raise every later fee by $e^{1/17}$ each, so a rebuild above the drain would make each block's fees explode. The dynamic policy therefore has the **base** variant (a base-fee lockout) and two closed-form fee attacks:

- **Dynamic-fee burst**: one block of as much junk as the budget buys over honest records. The window is the larger of the queue left and the blocks until the excess decays below the level that prices out honest validators. It is under a handful of blocks at every budget.
- **Dynamic-fee lockout**: raise the excess until the fee prices out honest validators, then hold it with exactly $T_R$ junk requests per block over the attacker's own records (each paying the held fee, about $C_H$).

Both are capped at the horizon $\Delta_{\max}$ like the block-model windows; the lockout is infinite only if the fee at zero excess already prices honest validators out.

### 4.4 Pre-activation backlog

A backlog built before activation must still be in the queue at the deadline: $M_R(t_M - t_A)$ entries, written as new slots. At 368 per block under the state target, that is infeasible for every policy: 30/90-day timelines need 3,072 per block and 30/30 need 1,024. Pre-activation junk only matters as pre-spam for the own variant.

The pre-activation backlog drains within about 11 days of activation. At most it holds the pre-spam cap and the honest pre-activation records (`windows.region_caps`): $(79{,}488{,}000 + 500{,}000) / 1{,}024$ per block $/ 7{,}200$ blocks per day $\approx 10.9$ days. A validator that registers before activation is therefore processed within about 11 days of activation, and within $500{,}000/1{,}024 \approx 490$ blocks (under 2 hours) if there is no pre-spam.

### 4.5 Time from deployment to activation

The pre-spam cap is $\lfloor (T_G - S_{\mathrm{ord}})/97{,}920 \rfloor \times (t_A - t_D)$, so it grows in proportion to the time the contract is live before activation: about 2.65M records, or 8.6 hours of drain at $M_R$, per day at central demand. Nothing else in the window search depends on that period: the block-model runs do not, the horizon $\Delta_{\max}$ is the activation-to-deadline period, and the honest pre-activation records are 50% of $N_H$ under the central (uniform) profile whatever $t_A - t_D$. The sweep (`windows.with_pre_registration`, results in `results/s3_pre_registration.csv`) reruns the window search on the same runs for the three reference policies, every demand case and $C_H$, at $W = 1{,}000{,}000$ ETH, with $t_A - t_D$ from 7 to 60 days and the 90 days from activation to the deadline unchanged.

The window follows the cap wherever the own variant sets it: at the central $C_H$ and central demand the constant fee and gas-only give about 7.5 days from 7 to 21 days (the lockout with junk over honest records, which needs no pre-spam, sets them), then 10.8, 16.2 and 21.5 days at 30, 45 and 60 days. At $C_H = 0.8$ ETH the constant fee goes from 2.0 to 15.6 days over the range. The dynamic fee does not use pre-spam as filler and is unchanged. The pre-activation backlog stays infeasible over the range: at 60 days it needs $1{,}024 \times 90/60 = 1{,}536$ junk entries per block against 368.

## 5. The block model

The block model supplies $B_t$ and $\gamma_t$ for each hold level, with ordinary users adjusting to the price. It steps deterministically through blocks using aggregate quantities, not individual transactions.

**Ordinary demand.** Demand inputs come from the [Glamsterdam fee-market analysis](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957) (run `20260907T122124Z`). New ordinary demand in block $t$ is $m_t E_0$ execution gas and $m_t S_0$ state gas, with

$$m_t = L \cdot \mathrm{clamp}\bigl[(\bar P_t/P_0)^{-\epsilon},\, r_{\min},\, r_{\max}\bigr], \qquad \bar P_{t+1} = \alpha (B_t + \pi_t) + (1-\alpha)\bar P_t,\ \alpha = 2/(H+1),$$

where $L$ is the demand level, $\epsilon$ the elasticity, $\pi_t$ the mean ordinary tip and $H = 200$ blocks. Work that does not fit carries over; each arrival is scaled to the base fee it arrives at and stays eligible while the base fee is below its fee-cap headroom.

**Packing.** Ordinary work tipping above $\tau_A$ goes first, then the attacker's gas, then the rest, each to the extent that both gas budgets allow.

**Base fee.** EIP-1559 in integer arithmetic on $U_t = \max(E_t, S_t)$, with target $T_G$ and denominator 8. A calibration factor $\kappa \approx 1.06$ adds the simulator's per-block exec/state mix to the usage the base fee sees.

**Warm-up.** Each demand case runs 7,200 blocks without an attacker from the simulator's start; the settled base fee and utilisation match the simulator's settled values (low demand settles at the floor, a few tens of wei).

**Hold strategy.** At each block the attacker adds the least gas that brings the next base fee to at least $B_h$. If that is out of reach, it fills the block. Once at $B_h$, it keeps blocks at least at the target. Calibration files: [inputs/references/](inputs/references/).

## 6. From windows to answers

- **Misses.** $N_H$ times the share of the arrival profile in the final $\Delta(W)$ blocks. A finite window reaches back at most to activation, since the attack runs after it ($\Delta(W)$ is clipped at the timeline's $t_M - t_A$); an infinite window counts every validator registering after deployment. Near the deadline honest validators register less than once per block: the central (uniform) profile spreads the 50% of $N_H$ registering after activation evenly over the 90 days to the deadline, $500{,}000 / (90 \times 7{,}200) \approx 0.77$ per block (`arrival_shares_in_last` in [inputs/scenarios.json](inputs/scenarios.json) rounds this to $10^{-6}$ of $N_H$ in the last block). The late-rush profile puts 10% in the last day, $100{,}000/7{,}200 \approx 14$ per block.
- **Honest cost.** Gas at the settled base fee plus $\tau_H$, plus fees, weighted by the share registering before activation.
- **Fee choice.** For each demand case, $C_H$, budget and target, the constant fees below $C_H$ with $\Delta(W; F) \le \Delta^*$, and the fee that minimises $\Delta$. A higher fee makes junk dearer but lowers $B_{\mathrm{need}}$, so the window is U-shaped in $F$.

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
| Deployment to activation, sweep | 7, 14, 21, **30**, 45, 60 days (30/90 otherwise, 1,000,000 ETH, reference policies) | scenarios |
| Arrival profiles | **uniform** (half before activation), late rush | scenarios |
| $N_H$ | 1,000,000 | 677,699 eligible validators, rounded up |

Central values in bold.

## 8. Validation and limitations

Checks: junk acceptance, the rejection of a bad signature, a short fee, a registration with the consolidation prefix and a registration without the verifier, and the gas-only bytecode are exercised on the EVM. The gas figures in the EIP text still describe the earlier 2,064-byte contract, so there is no external cross-check of the gas cases. The dynamic fee is checked against the contract's getter and system call. The queue recursion, the lockout formula and the window search are unit-tested. The block model's warm-up is checked against the simulator's settled values, and hold runs are checked to reach and hold their level.

Limitations:

- **The attacker searched is one family.** Ramp-and-hold with a fixed filler choice per run. Mixing variants (pre-spam part of the run, honest records for the rest) or changing the level mid-attack could do somewhat better, so the windows are lower bounds on what a determined attacker achieves.
- **Pre-spam is capped at the state target.** An attacker willing to raise the base fee before activation can pre-spam more. At large budgets the cap, not the budget, sets the window: from 500,000 ETH at the central $C_H$, the constant-fee and gas-only windows stop at 10.8 days at central and high demand, the time to drain the 79,488,000-record cap at 1,024 per block (Sections 4.2 and 4.4). Without the cap they would be longer.
- **New-slot junk is not a filler.** Past the high-water mark a full block holds 2,042 junk records, more than the drain. The model leaves this out because the own and honest variants are cheaper wherever their caps do not bind.
- **Honest consolidations are counted in $N_H$** and treated like registrations; they only differ in gas, which matters for honest cost alone.
- **Positions are idealised.** The own variant assumes the attacker's records occupy the first queue positions. In practice, honest pre-activation registrations interleave with them (under 1%: 500,000 honest pre-activation records against the 79,488,000-record pre-spam cap, about 0.6%) and cost more to overwrite.
- **$C_H$ is one value for all validators** and stays fixed as the deadline nears; it drives every lockout (caveats in Section 3.2).
- **One elasticity for both gas budgets**, and tip bands only approximate builder ordering.
- **Honest registrations are not packed**; they are small next to a block.
- **The dynamic-fee lockout uses static prices** (gas at $B_0$); its fee dominates the cost.

The results are conditional estimates under the stated assumptions, not forecasts.
