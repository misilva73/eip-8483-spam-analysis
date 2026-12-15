# Cutting in line: how much does EIP-8483's registration fee buy?

Before Ethereum moves to post-quantum signatures, every validator has to commit to a post-quantum key through a channel that does not rely on BLS. [EIP-8483](https://eips.ethereum.org/EIPS/eip-8483) provides one. The execution address in a validator's withdrawal credentials sends a registration to a predeployed contract, which puts it in a first-in, first-out queue. Once the EIP activates, the consensus layer takes up to **1,024 requests per block** off the front of the queue.

However, the contract cannot tell whether a request belongs to a real validator. Junk is only discarded after it has waited its turn, so an attacker can join the queue just to make everyone behind them wait. If the migration fork ejects validators that miss its deadline (the rule is still open), that wait costs real money.

The EIP defends the queue with a **constant 0.0005 ETH fee** per registration, before and after activation. An earlier revision used a dynamic fee after activation instead, and the obvious alternative is to charge **only gas**. The [EIP's adversarial analysis](https://eips.ethereum.org/assets/eip-8483/adversarial-analysis) prices an attacker who fills the queue. In this post, we look for the cheapest ways to delay honest validators, add a model of how the fee market responds, and compare the three policies.

### TL;DR

- **The constant fee shortens the lead time validators need.** Against a 1,000 ETH attacker, a validator willing to pay 0.02 ETH needs about **1 hour** of lead time with the constant fee, and **28 hours** if registrations paid only gas.
- **The main threat is a slow rebuild of the queue.** Queue slots are reused, rewriting the attacker's own identical records is almost free, and one request can be replayed hundreds of times per transaction. Junk then costs **42k gas**, so the queue can grow while blocks stay *at* the gas target. Charging a fee on every record makes this attack expensive.
- **The constant and dynamic fees give similar results.** The dynamic fee blocks the rebuild entirely, but its honest registrations use more gas, which makes the base-fee lockout cheaper. At 0.02 ETH both reach about **4.2 hours** against 5,000 ETH.
- **The current fee of 0.0005 ETH meets a one-day target.** Any fee from 0.00001 to 0.015 ETH meets a one-day target against 5,000 ETH (central case). The shortest window comes at 0.0015–0.002 ETH (3.0 against 4.2 hours).
- **Validator willingness to pay remains the largest uncertainty.** If validators will only pay 0.002 ETH, no fee keeps a 5,000 ETH attacker under a day.

## How much lead time does a validator need?

Think of the queue as the line outside a venue that closes at a fixed time. Arrive early and you get in no matter what. Arrive at the last minute and a crowd of fake guests can keep you out.

Every attack we consider has the same effect on an honest validator: a **delay**. So we measure each attack by its **exposure window** $\Delta(W)$, the longest delay an attacker with budget $W$ can cause. Security then becomes a lead-time requirement: **anyone who registers more than $\Delta(W)$ before the deadline is safe.** A policy meets a target $\Delta^*$ if $\Delta(W) \le \Delta^*$, and we test one hour, one day and one week.

## A single attack pattern

All the attacks we consider follow the same pattern. The attacker first fills blocks to push the base fee up (the **ramp**). It then keeps the base fee at a level $B_h$ by topping each block up with its own gas (the **hold**). The filler can be junk registrations. Depending on when the attacker stops and which level it holds, this gives three attacks:

- **The burst.** Stop during the ramp. Full blocks of junk outpace the drain, but the base fee climbs 12.5% per block, so the delay grows only with the logarithm of the budget.
- **The lockout.** Hold the base fee above $B_{\mathrm{need}}$, the level at which registering costs more than $C_H$, the most an honest validator will pay. Validators then have to wait until the attack ends. At $C_H = 0.02$ ETH, $B_{\mathrm{need}} \approx (C_H - F)/g_h \approx 75$ gwei under the constant fee.
- **The rebuild.** Hold a modest base fee and use junk as the filler, so the queue grows block after block for hours or days.

The delay at block $t$ is the queue length $q_t/M_R$, plus the time locked out (and the blocks the base fee needs to fall back) if the attacker holds it above $B_{\mathrm{need}}$. The window is the best place to stop that the budget allows, searched over hold levels and over where the junk is written.

### Why the rebuild works

The rebuild is possible because junk registrations are very cheap. We executed the EIP's bytecode on the execution-specs EVM under Glamsterdam rules ([EIP-8037](https://eips.ethereum.org/EIPS/eip-8037) state gas, the [EIP-7976](https://eips.ethereum.org/EIPS/eip-7976) calldata floor). The success of the attack lies in three details of the registration contract:

1. **Queue slots are reused.** Dequeued records are not cleared, and when the queue empties its pointers reset to zero. Every later request, honest or junk, therefore overwrites an old record instead of creating new storage, so it pays no state gas.
2. **Junk over the attacker's own records is cheaper still.** Because the attacker wrote those records itself, the new junk is identical to what is stored, so every storage write is a no-op. Honest requests never get this saving, because they always differ from the record they overwrite.
3. **Replay batching.** A relay contract stores one 2,064-byte request and calls the predeploy with it, up to 396 times per transaction. The calldata floor is paid once per transaction instead of once per request.

| Junk written over | Execution gas | Per block at the 100M target |
| --- | ---: | ---: |
| empty slots | 62k + 196k state | 510 |
| honest records | 92k | 1,084 |
| the attacker's own records | **42k** | **2,371** |

Since the queue drains 1,024 per block, the attacker can grow the queue while blocks stay at the gas target, without raising the base fee. The attacker writes its records right after deployment (pre-spam) and reuses each one once during the attack. Near the deadline, honest validators register less than once per block, so the queue empties almost every block and new requests start again at position 0. The attacker's junk then lands on the low positions it filled right after deployment. It does not need exact positions, because every one of those records is identical, and honest requests take only about 1% of them. Under gas-only, the attacker pays only gas. Under the constant fee, each record pays 0.0005 ETH when it is first written and again when it is reused, about 1 ETH for every block of queue growth. Under the dynamic fee, more than 512 requests in a block multiply the fee by $e^{1/17}$ each, so the rebuild cannot run.

Block space rules out a different attack, in which a backlog built before activation survives to the deadline. That backlog would need 3,072 junk entries per block for 30 days, but only about 184 fit under the state target next to ordinary demand.

## How we model it

**The fee market.** How long an attacker can hold a base fee depends on how ordinary users react to it, so we run a deterministic block model with demand from our [Glamsterdam fee-market simulation](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957) at a 200M gas limit. Demand reacts to a smoothed price with elasticity 0.2, builders order by tip, and the base fee follows EIP-1559 on the busier gas dimension. We run the model once per demand case and hold level, then apply each policy's fees and gas afterwards.

**Scenarios.** We assume the EIP activates 30 days after the contract is deployed and that the migration deadline falls 90 days after activation. We also assume **1,000,000** validators must register (a December 2026 snapshot gives 677,699). Attacker budgets range from 100 to 5,000 ETH, and network demand has low, central and high cases. The key input is willingness to pay, $C_H$. An ejected validator keeps its stake but loses roughly **0.013–0.06 ETH** of rewards while it exits and re-enters, so we use three values:

| $C_H$ | Who it represents |
| --- | --- |
| 0.002 ETH | Inattentive owners, or tools with fee caps near normal prices |
| **0.02 ETH** (central) | An informed solo staker, unsure how long an attack will last |
| 0.2 ETH | An attentive operator, or a large `0x02` validator |

## Results

### Lead times

The table below shows the exposure windows in hours under central demand.

| $C_H$ | Policy | 100 ETH | 1,000 ETH | 5,000 ETH |
| --- | --- | ---: | ---: | ---: |
| 0.002 ETH | Constant fee (EIP) | 1.0 | 9.8 | 49 |
| | Gas only | 4.0 | 28 | 50 |
| | Dynamic fee | 1.1 | 11 | 53 |
| **0.02 ETH** | **Constant fee (EIP)** | **0.19** | **1.0** | **4.2** |
| | Gas only | 4.0 | 28 | 50 |
| | Dynamic fee | 0.04 | 0.82 | 4.2 |
| 0.2 ETH | Constant fee (EIP) | 0.19 | 0.91 | 3.8 |
| | Gas only | 4.0 | 28 | 50 |
| | Dynamic fee | 0.01 | 0.03 | 0.31 |

![Exposure window against attacker budget for each policy, one panel per validator spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/delta_vs_budget.png)

*Lines are central demand; bands span low to high demand. Dashed lines mark one hour, one day and one week.*

The main patterns are:

- **Gas-only does not depend on $C_H$.** Its best attack is the rebuild, which never prices anyone out. When the base fee sits at its floor (low demand), a 100 ETH attacker already causes **51 hours** of delay.
- **Under the constant fee, small budgets favour the burst and large budgets favour the lockout.** Above about 500 ETH the attacker holds the base fee near 75 gwei and fills the held blocks with junk, so a queue builds behind the lockout.
- **The dynamic fee does best when the lockout is the only available attack.** At $C_H = 0.2$ ETH, the lockout needs about 540 gwei and nothing else works, so a 5,000 ETH attacker causes only 19 minutes of delay. At 0.002 ETH it does slightly worse than the constant fee, because its honest registrations use more gas (369k against 259k after activation, for an extra counter slot).

![Base fee and junk queue for the best attack with 1,000 ETH under each policy](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/attack_paths.png)

*The fee policies ramp to 54–75 gwei and lock validators out for under an hour. Gas-only holds 0.6 gwei for about five days while its junk queue grows to 28 hours.*

An attacker that times the attack to end at the deadline makes every validator that starts registering within the window miss it. The number of misses therefore depends on how many validators register near the deadline. If half the validators register evenly over the 90 days after activation, a 1,000 ETH attacker makes about **240 in a million** miss under the constant fee. If 10% of validators leave it to the last day, that rises to about **4,400**. Under gas-only, the figures are about 6,600 and 106,000.

### Which constant fee?

Raising the fee has two opposite effects. Every junk record pays the fee, so a higher fee makes junk-based attacks more expensive. But honest validators pay the fee too, which leaves less of $C_H$ for gas, so a smaller rise in the base fee is enough to price them out. At low fees the first effect dominates and the window shrinks as the fee rises; at high fees the lockout gets cheaper and the window grows again.

![Exposure window against the constant fee for two budgets, one panel per spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/delta_vs_fee.png)

At $C_H = 0.02$ ETH, every fee from 0.00001 to 0.015 ETH meets a one-day target against 5,000 ETH. The shortest window comes at 0.0015–0.002 ETH, at 3.0 hours against 4.2 hours for 0.0005 ETH, but it would triple or quadruple what validators pay in fees. No fee meets a one-hour target against 5,000 ETH. A million registrations cost honest validators about **510 ETH** under the constant fee, **260 ETH** under the dynamic fee (it drops to 1 wei after activation) and **13 ETH** with gas only.

![Exposure window against the total paid by honest validators, one point per constant fee](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/fee_tradeoff.png)

*Central demand. Each point is one constant fee; the leftmost point is a zero fee and the circles mark the EIP's 0.0005 ETH. Moving right, validators pay more.*

### What moves the results?

- **Willingness to pay.** At $C_H = 0.002$ ETH, every policy fails a one-day target against 5,000 ETH, and no constant fee fixes it.
- **Network demand.** A base fee at its floor makes block space nearly free. This greatly lengthens the gas-only window but barely changes the constant-fee window (6.0 hours at 5,000 ETH).
- **Price elasticity.** Varying it from 0.1 to 1.0 moves the constant-fee window at 5,000 ETH between 4.2 and 6.7 hours.

## Assumptions and limitations

- **We use one willingness to pay for all validators and hold it fixed.** In reality it varies across validators and should rise as the deadline nears.
- **We search one family of attacks** (ramp and hold, with one filler choice per run). An attacker that mixes strategies could do somewhat better, so the windows show what a capable attacker can do, not a worst case.
- **We cap pre-spam at the room left under the state target after ordinary users' state gas**, about 184 records per block. An attacker willing to raise the base fee early could pre-spam more, which mostly matters for gas-only.
- **We assume no one intervenes.** A multi-hour lockout at 75 gwei would be hard to miss, but builders and the community do nothing in the model.
- **Other reasons to charge a fee are out of scope**, such as state growth and consensus-layer load.

## Reproducing the analysis

Code, inputs, the [model description](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/MODEL.md) and the [full report](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/report/final_report.md) are in [misilva73/eip-8483-spam-analysis](https://github.com/misilva73/eip-8483-spam-analysis). Running `bash run_all.sh` regenerates every result from the committed inputs.
