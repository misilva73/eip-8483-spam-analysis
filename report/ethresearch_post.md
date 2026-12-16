# Cutting in line: how much does EIP-8483's registration fee buy?

Before Ethereum moves to post-quantum signatures, every validator has to commit to a post-quantum key through a channel that does not rely on BLS. [EIP-8483](https://eips.ethereum.org/EIPS/eip-8483) provides one. The execution address in a validator's withdrawal credentials sends a registration to a predeployed contract, which puts it in a first-in, first-out queue. The same queue also takes consolidations: short requests that name another validator to consolidate into and carry no post-quantum key. Once the EIP activates, the consensus layer takes requests from the front of the queue and processes up to **1,024 per block**.

However, the contract cannot tell whether a request belongs to a real validator. The consensus layer discards a spam request only when that request reaches the front, so an attacker can join the queue just to make everyone behind them wait. If the migration fork ejects validators that miss its deadline, that wait costs real money.

The EIP defends the queue with a **constant 0.0005 ETH fee** per request. This post asks whether that fee is the right defence: how long can an attacker with a given budget delay an honest validator, and how much does the fee shorten that delay? We compare it with two alternatives, the dynamic fee from an earlier version of the EIP and charging **only gas**, and with two changes to how consolidations are handled. The [EIP's adversarial analysis](https://eips.ethereum.org/assets/eip-8483/adversarial-analysis) estimates what it costs to fill the queue. We instead search for the cheapest ways to delay validators, and we model how ordinary users react to the higher base fees an attack causes, since that reaction sets how long the attacker can keep them high.

### TL;DR

- **The constant fee cuts the lead time validators need from more than a week to hours.** Against an attacker with 1,000 ETH, a validator willing to pay 0.02 ETH needs about **2 hours** of lead time with the constant fee, against **7.5 days** with gas only. With the constant fee, no scenario needs more than 11 hours for validators willing to pay 0.02 ETH or more.
- **The dynamic fee beats the constant fee in almost all cases, but it is not worth it.** At 0.02 ETH, it needs **4.2 hours** of lead time against 5,000 ETH, against 9.2 hours with the constant fee. At 0.2 ETH, it needs 20 minutes against 9.2 hours. Only at 0.002 ETH is it slightly worse (53 against 49 hours). Still, the constant fee already keeps the lead time to hours, so the few hours the dynamic fee saves likely do not justify the extra complexity it adds to the spec.
- **We suggest lowering the fee to 0.0002 ETH: it keeps the lead time under a day at central demand and cuts what honest validators pay by about 60%.** For validators willing to pay 0.02 ETH or more, it is the lowest fee that keeps the window under a day against 5,000 ETH at central demand (21 hours), and its worst case across demand cases is 26 hours. A million registrations then cost about **212 ETH** instead of 512 ETH. Lower fees miss the one-day target, and higher ones buy a few hours for hundreds of ETH. It also shortens the window for validators who will pay only 0.002 ETH (38 against 49 hours), since for them a higher fee makes the lockout cheaper.
- **Gas-only stays on the table only if validators can register about two weeks early.** Against an attacker with 5,000 ETH, it needs about **8 days** of lead time in the central case and **12 days** when demand is low. These windows assume the contract is deployed 30 days before activation. The attacker prepares its spam in that period, so a longer pre-registration would increase the lead time. In exchange, the design needs no fee to set, and a million registrations cost honest validators about **11 ETH** instead of 512 ETH.
- **How consolidations are handled matters as much as the fee.** At the suggested 0.0002 ETH fee, accepting consolidations in the contract triples the constant fee's lead time (21 against 7.0 hours at 5,000 ETH) and quadruples gas-only's (8.3 days against 50 hours). As a middle ground, we can charge the fee only on consolidations, which keeps gas-only's 11 ETH cost for validators and needs about **2 days** of lead time.

## How we measure an attack

Registration runs between three points in time:

- **Deployment.** The contract goes live. From then on, validators can send registrations, which wait in the queue.
- **Activation.** The consensus layer starts processing the queue, up to 1,024 requests per block. In our scenarios, this comes 30 days after deployment.
- **Deadline.** The migration fork sets it. A validator whose registration has not been processed by then may be ejected. In our scenarios, this comes 90 days after activation.

An attacker can hold up an honest validator in two ways. It can put spam requests ahead of the validator in the queue, so the validator's request takes longer to be processed. Or it can push the base fee so high that registering costs more than the validator will pay, so the validator has to wait for the attack to end before it can submit.

We therefore measure every attack by the **delay** it causes: how much later an honest registration is processed than it would be without the attack. Spam ahead of the validator adds the time the queue takes to drain. Being priced out adds the time until the attack ends, plus the blocks the base fee needs to fall back. The **exposure window** $\Delta(W)$ is the longest delay an attacker with budget $W$ can cause with any of the attacks we test.

The exposure window tells validators how early they must register. In our model, **a registration submitted more than $\Delta(W)$ before the deadline is processed in time**, whatever the attacker does. One submitted later can miss it. A policy meets a target $\Delta^*$ if $\Delta(W) \le \Delta^*$, and we test one hour, one day and one week.

The diagram below shows the timeline, with the exposure window shaded just before the deadline. It is not to scale: the window lasts hours, while the timeline spans months. Validator A registers before the window and is processed in time. Validator B registers inside it, and an attack can delay it past the deadline.

![Registration timeline from deployment to deadline, with the exposure window shaded before the deadline](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/post-review/report/figures/exposure_window.png)

## The attacks we test

We test four attacks. The first targets the period before activation, and the other three run in the hours or days before the deadline. Three of them put spam ahead of validators in the queue, and one prices validators out:

- **The pre-activation backlog.** Fill the queue before activation, so that it is still full at the deadline. Block space rules this out. The backlog would need 3,072 spam entries per block for 30 days, but only about 368 fit under the state target next to ordinary demand. In our model, a validator that registers before activation is therefore processed within about 11 days of activation, whatever the attacker does.
- **The burst.** Shortly before the deadline, fill whole blocks with spam. Each block adds more spam than the 1,024 requests the queue drains, so the queue jumps. But every full block raises the base fee by 12.5%, so each extra block costs more than the last, and the delay grows only with the logarithm of the budget.
- **The rebuild.** Add spam slowly and steadily, faster than the queue drains, while keeping blocks at the gas target so the base fee does not rise. The queue then grows block after block for hours or days. This works only because spam can be made very cheap, as we explain below.
- **The lockout.** Fill blocks with the attacker's own transactions until registering costs more than validators will pay, and keep the base fee there. Validators then have to wait until the attack ends. The registration fee counts towards that cost, so the higher the fee, the lower the base fee the attacker needs: about 76 gwei under the constant fee for a validator willing to pay 0.02 ETH. If the attacker fills those blocks with spam, a queue also builds behind the lockout.

For each policy and budget, we search over how high the attacker pushes the base fee, when it stops and where it writes its spam, and take the attack that causes the longest delay.

### How the attacker writes its spam

The burst, the rebuild and the lockout with spam all put spam in the queue, and what that spam costs depends on what the attacker sends and where it lands. We found four details that matter by running the contract's bytecode on the execution-specs EVM under Glamsterdam rules ([EIP-8037](https://eips.ethereum.org/EIPS/eip-8037) state gas and the [EIP-7976](https://eips.ethereum.org/EIPS/eip-7976) calldata floor):

- **Spam needs no signature.** A registration carries a leanXMSS proof of possession, which the contract checks, but a consolidation carries none. The contract checks neither of a consolidation's public keys, only that 32 of its bytes are zero. The cheapest spam is therefore a consolidation of 128 zero bytes. Of the five storage slots its record takes, only the one holding the sender's address is non-zero.
- **Queue slots are reused.** The contract keeps adding new slots while the queue is growing. Whenever the queue is fully processed, the contract resets the queue and starts again from position 0. A later request overwrites an old record instead of creating new storage, so it pays no state gas.
- **Rewriting an identical record is almost free.** If a request matches the record already stored in its slot, the storage writes change nothing and cost almost no gas.
- **One request can be replayed.** A relay contract stores one request and sends it to the registration contract repeatedly, up to 767 times per transaction. The attacker pays the transaction's base cost once per transaction, not once per request.

The attacker exploits these features in three steps:

1. **Prepare, right after deployment.** The attacker sends millions of copies of the zero consolidation, which fill the low queue positions with identical records. Each copy creates one new storage slot. The attacker stays within the room left under the state target, about 368 records per block, so the base fee does not rise.
2. **Wait.** After activation, the network drains these records and discards them as invalid, but they stay in storage. Near the deadline, honest validators register less than once per block, so the queue empties almost every block and new requests start again at position 0.
3. **Attack, near the deadline.** The attacker's spam now lands on its own prepared records. It does not need exact positions, because every prepared record is the same, and honest requests take under 1% of them.

The table shows how much gas a zero consolidation uses under the constant fee, depending on what it overwrites, and how many fit in a block at the gas target.

| Spam written over | Gas per request | Spam per block at the 100M target |
| --- | ---: | ---: |
| an empty slot | 32k + 98k state | 1,021 |
| an honest validator's old record | 72k | 1,392 |
| the attacker's own identical record | **22k** | **4,582** |

Over its own records, the attacker fits more than four times the drain into a block at the gas target. This is what lets the rebuild grow the queue without raising the base fee, and it makes every other spam attack cheaper too. Honest validators never get this saving, because their requests always differ from the record they overwrite.

What spam costs on top of gas depends on the policy:

- **Gas-only.** Spam pays nothing but gas, and uses even less of it: 13k per request instead of 22k.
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
| 0.002 ETH | Constant fee (EIP) | 59min | 9h 43min | 49h |
| | Gas only | 5d 3h | 7d 13h | 8d 7h |
| | Dynamic fee | 1h 4min | 11h | 53h |
| **0.02 ETH** | **Constant fee (EIP)** | **15min** | **2h** | **9h 13min** |
| | Gas only | 5d 3h | 7d 13h | 8d 7h |
| | Dynamic fee | 2min | 49min | 4h 10min |
| 0.2 ETH | Constant fee (EIP) | 15min | 2h | 9h 13min |
| | Gas only | 5d 3h | 7d 13h | 8d 7h |
| | Dynamic fee | 23s | 2min | 20min |

The figure below shows the same windows across the full range of budgets, with one panel per spending limit. The lines show the central demand case, and the shaded bands span the low and high demand cases. The dashed lines mark the one-hour, one-day and one-week targets.

![Exposure window against attacker budget for each policy, one panel per validator spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/post-review/report/figures/delta_vs_budget.png)

Three things stand out:

- **Both fee policies keep the lead time under a week.** Across all the scenarios we tested, with budgets up to 5,000 ETH, the longest window is about four days. For validators willing to pay 0.02 ETH or more, it is 11 hours under the constant fee and 5.5 hours under the dynamic fee.
- **Gas-only is the worst policy in every scenario, and the most sensitive to network demand.** Against 5,000 ETH at $C_H = 0.02$ ETH, the gas-only window ranges from 3.7 days at high demand to 12 days when the base fee sits at its floor, which makes it the only policy that ever needs more than a week. What limits the attacker is how many records it can prepare under the state target between deployment and activation, about 80 million over our 30 days. A longer pre-registration period would let it prepare more and lengthen the window, and a shorter one would shorten it.
- **At lower validator budgets, the two fee policies converge, but gas-only stays far behind.** At $C_H = 0.002$ ETH and central demand, a 5,000 ETH attacker causes 49 hours of delay under the constant fee and 53 under the dynamic fee, against 8.3 days under gas-only. With such a small spending limit, the lockout becomes cheap: validators are priced out once the base fee passes about 6 gwei. The registration fee does not help against the lockout, because the attacker fills blocks with ordinary transactions and pays no fee. It even hurts, because the 0.0005 ETH fee takes a quarter of a validator's 0.002 ETH, so a lower base fee is enough to price it out.

### Which attack sets the window?

The worst attack depends on the policy, on how much validators will pay and on network demand. The figure below shows which attack sets the window in every scenario we tested, with one panel per policy. Each row is a spending limit and demand case, and each column an attacker budget. The colour and letter in each cell give the attack: B for the burst, R for the rebuild, L for the lockout and LS for the lockout with spam.

![Which attack sets the exposure window, for each policy, spending limit, demand case and attacker budget](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/post-review/report/figures/attack_map.png)

The map has one main message: **consolidation spam is so cheap that only the dynamic fee stops the attacker from spamming.**

- **Even with the constant fee, the attacker spams.** A zero consolidation is so cheap in gas that, even with the fee, spam stays the cheapest way to delay validators willing to pay 0.02 or 0.2 ETH: the burst for small budgets, the rebuild for large ones. The lockout sets the window only at 0.002 ETH, and joins spam at high demand and 0.02 ETH, where the attacker holds the base fee near 76 gwei and fills the held blocks with spam.
- **Without a fee, the attacker also spams.** Under gas-only, the rebuild sets the window in almost every case. The attacker never prices anyone out, so what validators will pay does not matter, and the window is the same at every spending limit. Instead, it depends on the cost of block space and on how much spam the attacker can prepare before activation.
- **With the dynamic fee, the attacker prices validators out.** The fee multiplies with every spam request beyond 512 in a block, so the lockout is the only attack left and the window depends on what validators are willing to pay.

### Which constant fee?

Raising the fee has two opposite effects on the window:

- **It makes spam more expensive.** The attacker pays the fee on every spam record. This shortens the window.
- **It makes the lockout cheaper.** Honest validators pay the fee too, which leaves less of their budget for gas. A smaller rise in the base fee is then enough to price them out. This lengthens the window.

At low fees, the first effect wins and the window shrinks as the fee rises. At high fees, the second effect wins and the window grows again.

The figure below shows the window against the constant fee, with one panel per spending limit and one line each for attackers with 1,000 and 5,000 ETH. The lines show the central demand case, and the shaded bands span the low and high demand cases. The vertical line marks the EIP's fee of 0.0005 ETH.

![Exposure window against the constant fee for two budgets, one panel per spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/post-review/report/figures/delta_vs_fee.png)

The fee also has a direct cost. A million honest registrations cost about 11 ETH in gas, and every 0.0001 ETH of fee adds about 100 ETH to that total. Choosing the fee therefore means trading lead time against cost, so we need to balance this tradeoff.

The figure below shows the exposure window against the total paid by honest validators. Each point is one registration fee. The leftmost point is a zero fee, the squares mark a fee of 0.0002 ETH and the circles the EIP's 0.0005 ETH.

![Exposure window against the total paid by honest validators, one point per constant fee](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/post-review/report/figures/fee_tradeoff.png)

Based on this, a fee of **0.0002 ETH** seems the most reasonable. For validators willing to pay 0.02 ETH or more, it is the lowest fee that keeps the window under a day against 5,000 ETH at central demand: 21 hours, and 4.3 hours against 1,000 ETH. Its worst case across demand cases is 26 hours, at low demand, which still asks validators to register only about a day early. A million registrations then cost about 212 ETH, which is 300 ETH less than at the EIP's 0.0005 ETH.

The lower fee also suits validators who will pay only 0.002 ETH. No fee keeps their window under a day against 5,000 ETH, but because a higher fee makes the lockout cheaper for them, their window is shortest at 0.00015 to 0.0002 ETH (38 hours). The EIP's 0.0005 ETH gives them 49 hours.

### Two alternatives: no consolidations, or a fee only on them

Consolidations are what make spam cheap. Without them, the attacker's cheapest spam is a registration. It needs a valid proof of possession, but the attacker can still make it cheaper than an honest registration:

- It creates one leanXMSS key of its own and signs one registration with it.
- It then replays that same request as often as it likes. The contract never checks whether a signature has been used before.
- It sets every other field it can to zero. The key's public root cannot be zero, so the record keeps one more non-zero storage slot than a zero consolidation.

Even so, a spam registration costs about twice the gas of a zero consolidation: 42k against 22k per request over the attacker's own records. Every replay calls the leanXMSS verifier, and each record creates two new storage slots instead of one, so the attacker can prepare only 184 records per block before activation instead of 368.

We compare the constant fee, at the suggested 0.0002 ETH, and gas-only with two alternative designs:

- **No consolidations.** The contract accepts only registrations, so all spam must be registrations. We test it under both the constant fee and gas-only.
- **Fee on consolidations only.** Registrations pay only gas, and consolidations pay 0.0002 ETH. The attacker spams with whichever delays validators longer: free spam registrations or zero consolidations that pay the fee.

The table and figure below summarise the key metrics.

| Design | 100 ETH | 1,000 ETH | 5,000 ETH | 5,000 ETH, low to high demand | All 1,000,000 registrations |
| --- | ---: | ---: | ---: | ---: | ---: |
| Constant fee | 38min | 4h 19min | 21h | 10–26h | 212 ETH |
| Constant fee, no consolidations | 25min | 1h 33min | 6h 58min | 4.5–13h | 212 ETH |
| Gas only | 5d 3h | 7d 13h | 8d 7h | 3.7–12.4 days | 11 ETH |
| Gas only, no consolidations | 3h 59min | 28h | 50h | 6.2–93h | 11 ETH |
| Fee on consolidations only | 3h 59min | 28h | 50h | 10–93h | 11 ETH |

![Exposure window against attacker budget with and without consolidations, one panel per validator spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/post-review/report/figures/consolidations.png)

- **Removing consolidations shortens the window under both policies, and most under gas-only.** Against 5,000 ETH at central demand, the gas-only window falls by three quarters, from 8.3 days to 50 hours. The constant fee's window falls by two thirds, from 21 to 7.0 hours. This makes gas-only a real alternative: validators would need to register two to four days early instead of more than a week, and a million registrations would cost 11 ETH instead of 212 ETH with the fee.
- **Charging the fee only on consolidations works like gas-only without consolidations.** The attacker simply spams with registrations, which pay no fee, so the window is the same: 50 hours against 5,000 ETH at central demand and up to 93 hours at low demand. Only at high demand, where gas is expensive, does the attacker turn to zero consolidations that pay the fee, and the window matches the constant fee. In exchange, honest registrations pay only gas, about 11 ETH for a million, and consolidations remain possible.

In both fee designs, an honest consolidation pays the 0.0002 ETH fee, which makes up almost all of its cost.

## Assumptions and limitations

- **We give every validator the same fixed spending limit.** In practice, validators differ in how much they will pay, and we expect them to pay more as the deadline nears.
- **We search one family of attacks** (raise the base fee to one level and keep it there, with one choice of filler per run). An attacker that mixes strategies could do somewhat better, so the windows show what a capable attacker can do, not a worst case.
- **We cap pre-spam at the room left under the state target after ordinary users' state gas**, about 368 zero consolidations per block. This cap sets gas-only's windows. An attacker willing to raise the base fee early could pre-spam more and make them longer still.
- **We assume the contract is deployed 30 days before activation.** Under gas-only, the attacker prepares its spam in that period, and the number of records it can prepare grows with the period. Where that cap sets the window, a longer period would give longer windows. The fee policies are not affected, because their attacker runs out of budget long before it runs out of prepared records.
- **We assume no one intervenes.** Anyone watching would notice blocks filled for hours with millions of identical consolidations, or a multi-hour lockout at 76 gwei, but in the model builders and the community do nothing.
- **We test the consolidation designs only at a fee of 0.0002 ETH.** Both would respond to the fee differently from the EIP's contract.

## Reproducing the analysis

Code, inputs, the [model description](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/MODEL.md) and the [full report](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/report/final_report.md) are in [misilva73/eip-8483-spam-analysis](https://github.com/misilva73/eip-8483-spam-analysis). Running `bash run_all.sh` regenerates every result from the committed inputs.
