# Cutting in line: how much does EIP-8483's registration fee buy?

Before Ethereum moves to post-quantum signatures, every validator has to commit to a post-quantum key through a channel that does not rely on BLS. [EIP-8483](https://eips.ethereum.org/EIPS/eip-8483) provides one. The execution address in a validator's withdrawal credentials sends a registration to a predeployed contract, which puts it in a first-in, first-out queue. Once the EIP activates, the consensus layer takes requests from the front of the queue and processes up to **1,024 per block**.

However, the contract cannot tell whether a request belongs to a real validator. The consensus layer discards a spam request only when that request reaches the front, so an attacker can join the queue just to make everyone behind them wait. If the migration fork ejects validators that miss its deadline, that wait costs real money.

The EIP defends the queue with a **constant 0.0005 ETH fee** per registration. This post asks whether that fee is the right defence: how long can an attacker with a given budget delay an honest validator, and how much does the fee shorten that delay? We compare it with two alternatives, the dynamic fee from an earlier version of the EIP and charging **only gas**. The [EIP's adversarial analysis](https://eips.ethereum.org/assets/eip-8483/adversarial-analysis) estimates what it costs to fill the queue. We instead search for the cheapest ways to delay validators, and we model how ordinary users react to the higher base fees an attack causes, since that reaction sets how long the attacker can keep them high.

### TL;DR

- **The constant fee cuts the lead time validators need from days to hours.** Against an attacker with 1,000 ETH, a validator willing to pay 0.02 ETH needs about **1 hour** of lead time with the constant fee, against **28 hours** with gas only. No policy needs more than a week in any scenario we tested.
- **A fee changes how the attacker delays validators, which makes willingness to pay the key input.** Spam can cost as little as **42k gas** per request, so without a fee the attacker spams the queue. A fee makes spam expensive, so the attacker prices validators out instead. The window then depends on how much validators will pay: if they pay at most 0.002 ETH, every policy lets a 5,000 ETH attacker cause about **two days** of delay.
- **The dynamic fee only beats the constant fee when validators are willing to pay a lot.** At 0.02 ETH, both need about **4.2 hours** of lead time against 5,000 ETH. At 0.2 ETH, the dynamic fee cuts the window to 19 minutes, against 3.8 hours.
- **A small fee does most of the work.** Against 5,000 ETH, a fee of 0.0001 ETH already cuts the window from 50 hours to 10.5, for about 110 ETH across a million registrations. The EIP's 0.0005 ETH reaches 4.2 hours for about 510 ETH. Above about 0.0015 ETH, validators pay more and the window grows again.
- **Gas-only is a reasonable alternative if validators can register a few days early.** Against an attacker with 5,000 ETH, it reaches about **2 days** in the central case and 4 days when demand is low. Also, if validators are only willing to pay at most 0.002 ETH, the constant fee does no better (49 against 50 hours). In exchange, the design needs no fee to set, and a million registrations cost honest validators about **13 ETH** instead of 510 ETH.

## How we measure an attack

Registration runs between three points in time:

- **Deployment.** The contract goes live. From then on, validators can send registrations, which wait in the queue.
- **Activation.** The consensus layer starts processing the queue, up to 1,024 requests per block. In our scenarios, this comes 30 days after deployment.
- **Deadline.** The migration fork sets it. A validator whose registration has not been processed by then may be ejected. In our scenarios, this comes 90 days after activation.

An attacker can hold up an honest validator in two ways. It can put spam registrations ahead of the validator in the queue, so the validator's request takes longer to be processed. Or it can push the base fee so high that registering costs more than the validator will pay, so the validator has to wait for the attack to end before it can submit.

We therefore measure every attack by the **delay** it causes: how much later an honest registration is processed than it would be without the attack. Spam ahead of the validator adds the time the queue takes to drain. Being priced out adds the time until the attack ends, plus the blocks the base fee needs to fall back. The **exposure window** $\Delta(W)$ is the longest delay an attacker with budget $W$ can cause with any of the attacks we test.

The exposure window tells validators how early they must register. In our model, **a registration submitted more than $\Delta(W)$ before the deadline is processed in time**, whatever the attacker does. One submitted later can miss it. A policy meets a target $\Delta^*$ if $\Delta(W) \le \Delta^*$, and we test one hour, one day and one week.

The diagram below shows the timeline, with the exposure window shaded just before the deadline. It is not to scale: the window lasts hours, while the timeline spans months. Validator A registers before the window and is processed in time. Validator B registers inside it, and an attack can delay it past the deadline.

![Registration timeline from deployment to deadline, with the exposure window shaded before the deadline](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/exposure_window.png)

## The attacks we test

We test four attacks. The first targets the period before activation, and the other three run in the hours or days before the deadline. Three of them put spam ahead of validators in the queue, and one prices validators out:

- **The pre-activation backlog.** Fill the queue before activation, so that it is still full at the deadline. Block space rules this out. The backlog would need 3,072 spam entries per block for 30 days, but only about 184 fit under the state target next to ordinary demand. In our model, a validator that registers before activation is therefore processed within about a week of activation, whatever the attacker does.
- **The burst.** Shortly before the deadline, fill whole blocks with spam. Each block adds more spam than the 1,024 requests the queue drains, so the queue jumps. But every full block raises the base fee by 12.5%, so each extra block costs more than the last, and the delay grows only with the logarithm of the budget.
- **The rebuild.** Add spam slowly and steadily, a little faster than the queue drains, while keeping blocks at the gas target so the base fee does not rise. The queue then grows block after block for hours or days. This works only because spam can be made very cheap, as we explain below.
- **The lockout.** Fill blocks with the attacker's own transactions until registering costs more than validators will pay, and keep the base fee there. Validators then have to wait until the attack ends. The registration fee counts towards that cost, so the higher the fee, the lower the base fee the attacker needs: about 75 gwei under the constant fee for a validator willing to pay 0.02 ETH. If the attacker fills those blocks with spam registrations, a queue also builds behind the lockout.

For each policy and budget, we search over how high the attacker pushes the base fee, when it stops and where it writes its spam, and take the attack that causes the longest delay.

### How the attacker writes its spam

The burst, the rebuild and the lockout with spam all put spam in the queue, and what that spam costs depends on where it lands. A spam request that creates new storage uses about 258k gas, so only about 510 fit in a block at the gas target, half the 1,024 the queue drains. The attacker can do much better by exploiting how the registration contract stores the queue. We found three details that matter by running the EIP's bytecode on the execution-specs EVM under Glamsterdam rules ([EIP-8037](https://eips.ethereum.org/EIPS/eip-8037) state gas and the [EIP-7976](https://eips.ethereum.org/EIPS/eip-7976) calldata floor):

- **Queue slots are reused.** The contract keeps adding new slots while the queue is growing. Whenever the queue is fully processed, the contract resets the queue and starts again from position 0. A later request overwrites an old record instead of creating new storage, so it pays no state gas.
- **Rewriting an identical record is almost free.** If a request matches the record already stored in its slot, the storage writes change nothing and cost almost no gas.
- **One request can be replayed.** A relay contract stores one request and sends it to the registration contract repeatedly, up to 396 times per transaction. The attacker pays for the 2,064 bytes of calldata once per transaction, not once per request.

The attacker exploits these features in three steps:

1. **Prepare, right after deployment.** The attacker sends millions of copies of one spam request, which fill the low queue positions with identical records. It stays within the room left under the state target, about 184 records per block, so the base fee does not rise.
2. **Wait.** After activation, the network drains these records and discards them as invalid, but they stay in storage. Near the deadline, honest validators register less than once per block, so the queue empties almost every block and new requests start again at position 0.
3. **Attack, near the deadline.** The attacker's spam now lands on its own prepared records. It does not need exact positions, because every prepared record is the same, and honest requests take only about 1% of them.

The table shows how much gas a spam request uses under the constant fee, depending on what it overwrites, and how many fit in a block at the gas target.

| Spam written over | Gas per request | Spam per block at the 100M target |
| --- | ---: | ---: |
| an empty slot | 62k + 196k state | 510 |
| an honest validator's old record | 92k | 1,084 |
| the attacker's own identical record | **42k** | **2,371** |

Over its own records, the attacker fits more than twice the drain into a block at the gas target. This is what lets the rebuild grow the queue without raising the base fee, and it makes every other spam attack cheaper too. Honest validators never get this saving, because their requests always differ from the record they overwrite.

What spam costs on top of gas depends on the policy:

- **Gas-only.** Spam pays nothing but gas, and uses even less of it: 33k per request instead of 42k.
- **Constant fee.** Each record pays the 0.0005 ETH fee twice, once when the attacker prepares it and once when it reuses it. That adds about 1 ETH for every thousand spam requests.
- **Dynamic fee.** Every request beyond 512 in a block multiplies the fee by $e^{1/17}$. This limits the burst to a single block and makes the rebuild impossible.

## How we model it

**The fee market.** How long an attacker can hold a base fee depends on how ordinary users react to it, so we run a deterministic block model with demand from our [Glamsterdam fee-market simulation](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957) at a 200M gas limit. Demand reacts to a smoothed price with elasticity 0.2, builders order by tip, and the base fee follows EIP-1559 on the busier gas dimension. We run the model once per demand case and hold level, then apply each policy's fees and gas afterwards.

**Scenarios.** Our scenarios use these inputs:

- **Timeline.** Activation comes 30 days after deployment, and the deadline 90 days after activation.
- **Validators.** **1,000,000** validators must register (a December 2026 snapshot gives 677,699).
- **Attacker budget.** From 100 to 5,000 ETH.
- **Network demand.** Low, central and high cases (from the original Glamsterdam simulation).
- **Willingness to pay, $C_H$.** This is the key input. A validator that misses the deadline keeps its stake but forgoes roughly **0.013–0.06 ETH** in rewards while it exits and re-enters. We model three spending limits, shown in the table below.

| $C_H$ | Who it represents |
| --- | --- |
| 0.002 ETH | Inattentive owners, or tools with fee caps near normal prices |
| **0.02 ETH** (central) | An informed solo staker, unsure how long an attack will last |
| 0.2 ETH | An attentive operator, or a large `0x02` validator |

## Results

### Lead times

For each attacker budget, the table shows how much lead time a validator needs under central demand.

| $C_H$ | Policy | 100 ETH | 1,000 ETH | 5,000 ETH |
| --- | --- | ---: | ---: | ---: |
| 0.002 ETH | Constant fee (EIP) | 59min | 9h 47min | 49h |
| | Gas only | 4h | 28h | 50h |
| | Dynamic fee | 1h 4min | 11h | 53h |
| **0.02 ETH** | **Constant fee (EIP)** | **11min** | **1h 3min** | **4h 10min** |
| | Gas only | 4h | 28h | 50h |
| | Dynamic fee | 2min | 49min | 4h 11min |
| 0.2 ETH | Constant fee (EIP) | 11min | 55min | 3h 47min |
| | Gas only | 4h | 28h | 50h |
| | Dynamic fee | 23s | 2min | 19min |

The figure below shows the same windows across the full range of budgets, with one panel per spending limit. The lines show the central demand case, and the shaded bands span the low and high demand cases. The dashed lines mark the one-hour, one-day and one-week targets.

![Exposure window against attacker budget for each policy, one panel per validator spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/delta_vs_budget.png)

Three things stand out:

- **Every policy keeps the lead time under a week.** Across all the scenarios we tested, with budgets up to 5,000 ETH, the longest window is about four days (100 hours, under the dynamic fee at high demand and $C_H = 0.002$ ETH). No policy requires validators to register more than a week before the deadline.
- **Gas-only is usually the worst policy, and the most sensitive to network demand.** Its window comes from the rebuild, which the attacker pays for mostly in gas, so it depends on the base fee. Against 5,000 ETH at $C_H = 0.02$ ETH, the gas-only window ranges from 6 hours at high demand to 93 hours when the base fee sits at its floor. Under the constant fee, the same range is 4.1 to 6.0 hours.
- **When validators will pay little, the three policies converge.** At $C_H = 0.002$ ETH and central demand, a 5,000 ETH attacker causes 49 hours of delay under the constant fee, 53 under the dynamic fee and 50 under gas-only. With such a small spending limit, the lockout becomes cheap. Validators are priced out once the base fee passes about 6 gwei, barely above the 0.6–3.8 gwei at which gas-only's rebuild runs. The registration fee does not help against the lockout, because the attacker fills blocks with ordinary transactions and pays no fee. It even hurts, because the 0.0005 ETH fee takes a quarter of a validator's 0.002 ETH, so a lower base fee is enough to price it out.

### Which attack sets the window?

The worst attack depends on the policy, on how much validators will pay and on network demand. The figure below shows which attack sets the window in every scenario we tested, with one panel per policy. Each row is a spending limit and demand case, and each column an attacker budget. The colour and letter in each cell give the attack: B for the burst, R for the rebuild, L for the lockout and LS for the lockout with spam.

![Which attack sets the exposure window, for each policy, spending limit, demand case and attacker budget](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/attack_map.png)

The map has one main message: **a registration fee changes how the attacker delays validators.**

- **Without a fee, the attacker spams.** Under gas-only, spam is the cheapest way to cause delay, and the rebuild sets the window in most cases. It never prices anyone out, so the window depends on the cost of block space rather than on what validators will pay. When demand is low, a 100 ETH attacker already causes 51 hours of delay. Only when demand is high does block space get expensive enough for the attacker to switch to the burst or the lockout.
- **With a fee, the attacker prices validators out instead.** Every spam record pays the fee, so the attacker turns to the lockout, which pays none. The window then depends mainly on how much validators will pay. Under the dynamic fee, the lockout is the only attack left: a 5,000 ETH attacker causes 19 minutes of delay if validators will pay 0.2 ETH, and 53 hours if they will pay 0.002 ETH.
- **The constant fee closes the spam route only partly.** Spam still sets its window when block space is cheap (low demand), or when validators will pay enough to make the lockout expensive (0.2 ETH). This is why the dynamic fee does much better at 0.2 ETH: 19 minutes against 3.8 hours at 5,000 ETH. At central demand and 0.02 ETH, the attacker combines the two routes. It holds the base fee near 75 gwei and fills the held blocks with spam.

### Which constant fee?

Raising the fee has two opposite effects on the window:

- **It makes spam more expensive.** The attacker pays the fee on every spam record. This shortens the window.
- **It makes the lockout cheaper.** Honest validators pay the fee too, which leaves less of their budget for gas. A smaller rise in the base fee is then enough to price them out. This lengthens the window.

At low fees, the first effect wins and the window shrinks as the fee rises. At high fees, the second effect wins and the window grows again.

The figure below shows the window against the constant fee, with one panel per spending limit and one line each for attackers with 1,000 and 5,000 ETH. The lines show the central demand case, and the shaded bands span the low and high demand cases. The vertical line marks the EIP's fee of 0.0005 ETH.

![Exposure window against the constant fee for two budgets, one panel per spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/delta_vs_fee.png)

The fee also has a direct cost. A million honest registrations cost about 13 ETH in gas, and every 0.0001 ETH of fee adds about 100 ETH to that total. The cost therefore grows steadily with the fee, while the window shrinks fastest at the lowest fees.

The figure below shows the exposure window against the total paid by honest validators. Each point is one registration fee. The leftmost point is a zero fee, the squares mark a fee of 0.0001 ETH and the circles the EIP's 0.0005 ETH.

![Exposure window against the total paid by honest validators, one point per constant fee](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/fee_tradeoff.png)

So a small fee does most of the work. A fee of 0.0001 ETH cuts the window from 50 hours to about 10, for about 100 ETH more than gas alone. Going from there to the EIP's 0.0005 ETH saves another 6 hours for about 400 ETH. Raising the fee further to 0.0015 ETH saves only about an hour more, for another 1,000 ETH. Beyond that, validators pay more and the window grows again. Every fee from 0.00001 to 0.015 ETH meets a one-day target, but no fee meets a one-hour target against 5,000 ETH.

## Assumptions and limitations

- **We give every validator the same fixed spending limit.** In practice, validators differ in how much they will pay, and we expect them to pay more as the deadline nears.
- **We search one family of attacks** (raise the base fee to one level and keep it there, with one choice of filler per run). An attacker that mixes strategies could do somewhat better, so the windows show what a capable attacker can do, not a worst case.
- **We cap pre-spam at the room left under the state target after ordinary users' state gas**, about 184 records per block. An attacker willing to raise the base fee early could pre-spam more, which mostly matters for gas-only.
- **We assume no one intervenes.** Anyone watching would notice a multi-hour lockout at 75 gwei, but in the model builders and the community do nothing.

## Reproducing the analysis

Code, inputs, the [model description](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/MODEL.md) and the [full report](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/report/final_report.md) are in [misilva73/eip-8483-spam-analysis](https://github.com/misilva73/eip-8483-spam-analysis). Running `bash run_all.sh` regenerates every result from the committed inputs.
