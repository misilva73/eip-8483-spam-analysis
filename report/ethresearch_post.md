# Cutting in line: how much does EIP-8483's registration fee buy?

Before Ethereum moves to post-quantum signatures, every validator has to commit to a post-quantum key through a channel that does not rely on BLS. [EIP-8483](https://eips.ethereum.org/EIPS/eip-8483) provides one. The execution address in a validator's withdrawal credentials sends a registration to a predeployed contract, which puts it in a first-in, first-out queue. The same queue also takes consolidations: short requests that name another validator to consolidate into and carry no post-quantum key. Once the EIP activates, the consensus layer takes requests from the front of the queue and processes up to **1,024 per block**.

However, the contract cannot tell whether a request belongs to a real validator. The consensus layer discards a spam request only when that request reaches the front, so an attacker can join the queue just to make everyone behind them wait. If the migration fork ejects validators that miss its deadline, that wait costs real money.

The EIP defends the queue with a **constant 0.0005 ETH fee** per request. This post asks whether that fee is the right defence: how long can an attacker with a given budget delay an honest validator, and how much does the fee shorten that delay? We compare it with two alternatives: the dynamic fee from an earlier version of the EIP, and charging **only gas**. We also test how the time between the contract's deployment and its activation (i.e., the pre-registration window) affects the delay, and compute the constant fee that minimises it.

The [EIP's adversarial analysis](https://eips.ethereum.org/assets/eip-8483/adversarial-analysis) estimates what it costs to fill the queue. We instead search for the cheapest ways to delay validators, and we model how ordinary users react to the higher base fees an attack causes, since that reaction sets how long the attacker can keep them high.

### TL;DR

- **The dynamic fee usually gives the shortest lead times, but not for validators who will pay little, and not by enough to justify its added complexity.** Against a 1M ETH attacker, a validator willing to pay only 0.03 ETH still needs over three weeks of lead time with it, about the same as with the constant fee. And a constant fee of 0.003 ETH with 14 days of pre-registration needs about the same lead time as the dynamic fee against the largest attacker for validators willing to pay 0.06 ETH, and less at every budget for those who will pay 0.03 ETH.
- **The constant fee protects against budgets up to 100k ETH, keeping lead times to about a week or less.** For a validator willing to pay 0.06 ETH, it needs about 18 hours of lead time against 10k ETH and just over a week against 100k ETH. Gas-only needs about two weeks or more in these cases.
- **For attackers with more than 100k ETH, gas-only and the constant fee start to converge, but the constant fee is still better.** Against 500k ETH, the constant fee needs about 2 weeks against almost 3 weeks with gas only. Against the largest attacker (1M ETH) both policies need about 3 weeks.
- **Against the bigger budgets, the pre-registration window matters more than the fee.** With 14 days between deployment and activation instead of 30, the lead time against 1M ETH falls from almost 3 weeks to about 11 days under the constant fee. For gas-only, it falls from over 3 weeks to under two weeks.
- **With 14 days of pre-registration, the optimal fee for validators who will pay only 0.03 ETH is 0.003 ETH.** These validators are the most exposed to lockouts, and a higher fee would make locking them out cheaper. Compared with the EIP's current parameters (0.0005 ETH and 30 days of pre-registration), this combination cuts the lead time against 100k ETH from just over a week to under 2 days for every validator. For a validator willing to pay 0.06 ETH, the lead time against 1M ETH falls from almost 3 weeks to almost 11 days. However, honest validators would pay about 3,000 ETH for a million registrations instead of about 500.

Thus, if we are willing to accept lead times of up to a month, there is little reason to charge a fee, and gas-only is enough. If we want lead times closer to two weeks, a constant fee of 0.003 ETH gets most validators there even with 30 days of pre-registration, and keeps them under 2 days against up to 100k ETH. Planning for 14 days of pre-registration helps further, cutting the lead time against 1M ETH to about 11 days. Validators who will pay only 0.03 ETH still need about 17 days against 1M ETH with either window.

## How we measure an attack

Registration runs between three points in time:

- **Deployment.** The contract goes live. From then on, validators can send registrations, which wait in the queue.
- **Activation.** The consensus layer starts processing the queue, up to 1,024 requests per block. In our scenarios, this comes 30 days after deployment.
- **Deadline.** The migration fork sets it. A validator whose registration has not been processed by then may be ejected. In our scenarios, this comes 90 days after activation.

An attacker can hold up an honest validator in two ways. It can put spam requests ahead of the validator in the queue, so the validator's request takes longer to be processed. Or it can push the base fee so high that registering costs more than the validator will pay, so the validator has to wait for the attack to end before it can submit.

We measure each attack by the **delay** it causes: how much later an honest registration is processed than it would be without the attack. Spam ahead of the validator adds the time the queue takes to drain. Being priced out adds the time until the attack ends, plus the blocks the base fee needs to fall back. We defined the **exposure window** $\Delta(W)$ as the longest delay an attacker with budget $W$ can cause with any of the attacks we test.

The exposure window tells validators how early they must register. This means that **a registration submitted more than $\Delta(W)$ before the deadline is processed in time**, whatever the attacker does. One submitted later can miss it.

![Registration timeline from deployment to deadline, with the exposure window shaded before the deadline](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/exposure_window.png)

## The attacks we test

We test four attacks. The first targets the period before activation, and the other three run in the hours or days before the deadline. Three of them put spam ahead of validators in the queue, and one prices validators out:

- **The pre-activation backlog.** Fill the queue before activation, so that it is still full at the deadline. Block space rules this out. To last the 90 days to the deadline, the backlog would need about 3,000 spam requests in every block of the 30 days before activation, three times what a block can hold (about 1,000). Even a 1M ETH attacker's backlog drains within about 24 days of activation. We therefore leave this attack out of the rest of the analysis.
- **The burst.** Shortly before the deadline, fill whole blocks with spam. Each block adds more spam than the 1,024 requests the queue drains, so the queue jumps. But every full block raises the base fee by 12.5%, so each extra block costs more than the last, and the delay grows only with the logarithm of the budget.
- **The rebuild.** Add spam slowly and steadily, faster than the queue drains, while keeping blocks at the gas target so the base fee does not rise. The queue then grows block after block for hours or days. This works only because spam can be made very cheap, as we explain below.
- **The lockout.** Fill blocks with the attacker's own transactions until registering costs more than validators will pay, and keep the base fee there. Validators then have to wait until the attack ends. The registration fee counts towards that cost, so the higher the fee, the lower the base fee the attacker needs: about 231 gwei under the constant fee for a validator willing to pay 0.06 ETH. If the attacker fills those blocks with spam, a queue also builds behind the lockout.

For each policy and budget, we search over how high the attacker pushes the base fee, when it stops, where it writes its spam and what base fee it holds before activation, and take the attack that causes the longest delay.

### How the attacker writes its spam

The burst, the rebuild and the lockout with spam all put spam in the queue, and what that spam costs depends on what the attacker sends and where it lands. We found four details that matter by running the contract's bytecode on the execution-specs EVM under Glamsterdam rules ([EIP-8037](https://eips.ethereum.org/EIPS/eip-8037) state gas and the [EIP-7976](https://eips.ethereum.org/EIPS/eip-7976) calldata floor):

- **Spam needs no signature.** A registration carries a leanXMSS proof of possession, which the contract checks, but a consolidation carries none. The contract checks neither of a consolidation's public keys, only that 32 of its bytes are zero. The cheapest spam is therefore a consolidation of 128 zero bytes. Of the five storage slots its record takes, only the one holding the sender's address is non-zero.
- **Queue slots are reused.** The contract keeps adding new slots while the queue is growing. Whenever the queue is fully processed, the contract resets the queue and starts again from position 0. A later request overwrites an old record instead of creating new storage, so it pays no state gas.
- **Rewriting an identical record is almost free.** If a request matches the record already stored in its slot, the storage writes change nothing and cost almost no gas.
- **One request can be replayed.** A relay contract stores one request and sends it to the registration contract repeatedly, up to 767 times per transaction. The attacker pays the transaction's base cost once per transaction, not once per request.

The attacker exploits these features in three steps:

1. **Prepare, right after deployment.** The attacker sends millions of copies of the zero consolidation, filling the low queue positions with identical records. Each copy creates a new storage slot, which costs state gas. Blocks already sit at the gas target, so the attacker raises the base fee slightly to crowd out some ordinary users. Even at a negligible 0.016 gwei, it prepares about 80 million records over 30 days. These take **almost 11 days** to drain. A higher base fee fits more records, up to about 1,000 per block. The attacker picks the level that gives the longest delay. Honest validators that register before activation pay that base fee too.
2. **Wait.** After activation, the network drains these records and discards them as invalid. The records still stay in storage. They can only be overwritten once the queue has emptied, so the attacker waits until the backlog has drained, including the honest registrations sent before activation. After this first drain, honest validators register less than once per block. The queue therefore empties almost every block, and new requests start again at position 0.
3. **Attack, near the deadline.** The attacker's spam now lands on its own prepared records. It does not need exact positions, because every prepared record is the same. Honest requests take under 1% of them.

The table shows how much gas a zero consolidation uses under the constant fee, depending on what it overwrites, and how many fit in a block at the gas target.

| Spam written over | Gas per request | Spam per block at the 100M target |
| --- | ---: | ---: |
| an empty slot | 32k + 98k state | 1,021 |
| an honest validator's old record | 72k | 1,392 |
| the attacker's own identical record | **22k** | **4,582** |

Over its own records, the attacker fits more than four times the drain into a block at the gas target. This is what lets the rebuild grow the queue without raising the base fee, and it makes every other spam attack cheaper too. Honest validators never get this saving, because their requests always differ from the record they overwrite.

What spam costs on top of gas depends on the policy:

- **Gas-only.** Spam pays nothing but gas, and uses even less of it: 13k per request instead of 22k.
- **Constant fee.** Each record pays the 0.0005 ETH fee twice, once when the attacker prepares it and once when it reuses it. That adds about 1 ETH for every thousand spam requests, and about 40k ETH in fees to prepare 80 million records. Preparing more also costs gas at the higher base fee: about 0.0013 ETH per record at 10 gwei, more than twice the fee.
- **Dynamic fee.** Every request beyond 512 in a block multiplies the fee by $e^{1/17}$. This limits the burst to a single block and makes the rebuild impossible.

## How we model it

**The fee market.** How long an attacker can hold a base fee depends on how ordinary users react to it, so we run a deterministic block model with demand from our [Glamsterdam fee-market simulation](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957) at a 200M gas limit. Demand reacts to a smoothed price with elasticity 0.2, builders order by tip, and the base fee follows EIP-1559 on the busier gas dimension. We run the model once per demand case and hold level, then apply each policy's fees and gas afterwards.

**Scenarios.** Our scenarios use these inputs:

- **Timeline.** Activation comes 30 days after deployment, and the deadline 90 days after activation.
- **Validators.** **1,000,000** validators must register (a December 2026 snapshot gives 677,699), and we assume half of them pre-register.
- **Attacker budget.** From 10k to 1M ETH. The larger budget corresponds to roughly 1% of the total ETH circulating supply.
- **Network demand.** Low, central and high cases (from the original Glamsterdam simulation).
- **Willingness to pay, $C_H$.** 0.03, **0.06** (central) and 0.8 ETH. Each is what a validator would lose by missing the deadline: it keeps its stake but loses its rewards while it exits and re-enters (assuming a 2.8% APR).

| $C_H$ | Who it represents |
| --- | --- |
| 0.03 ETH | A 32 ETH validator, ejected with today's queues |
| **0.06 ETH** (central) | A 32 ETH validator, ejected when 20,000 ejected validators re-enter at once |
| 0.8 ETH | The mean `0x02` validator (790 ETH), ejected with today's queues |

## Results

### Lead times

For each attacker budget, the table shows how much lead time a validator needs under central demand.

| $C_H$ | Policy | 10,000 ETH | 100,000 ETH | 500,000 ETH | 1,000,000 ETH |
| --- | --- | ---: | ---: | ---: | ---: |
| 0.03 ETH | Constant fee (EIP) | 18h14min | 7d12h | 18d23h | 22d20h |
| | Gas only | 13d12h | 17d2h | 22d20h | 24d0h |
| | Dynamic fee | 5h24min | 2d6h | 11d7h | 22d14h |
| **0.06 ETH** | **Constant fee (EIP)** | **18h14min** | **7d12h** | **15d11h** | **20d17h** |
| | Gas only | 13d12h | 17d2h | 20d6h | 22d20h |
| | Dynamic fee | 2h34min | 1d2h | 5d10h | 10d20h |
| 0.8 ETH | Constant fee (EIP) | 18h14min | 7d12h | 15d11h | 16d18h |
| | Gas only | 13d12h | 17d2h | 18d23h | 20d1h |
| | Dynamic fee | 8min | 1h43min | 8h45min | 17h32min |

The figure below shows the same windows across the full range of budgets, with one panel per spending limit. The lines show the central demand case, and the shaded bands span the low and high demand cases.

![Exposure window against attacker budget for each policy, one panel per validator spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/delta_vs_budget.png)

Three mechanisms explain these lead times:

- **The dynamic fee is almost always the best policy, except for validators who can only pay a little.** It stops spam, so the attacker has to price validators out instead, and the window depends on what validators are willing to pay. Validators who pay a lot are safe within a day even against the largest attackers. Those who pay little are not: against the largest budgets, at 0.03 ETH, the dynamic fee needs about as much lead time as the constant fee. The constant fee's window, by contrast, is the same at every spending limit up to 200k ETH. That matters, because willingness to pay is the least certain input of the model.
- **Against small and medium attackers, the constant fee works by making spam expensive.** Every spam request pays the fee, so the attacker's budget limits how long it can keep the queue full. This is why the constant fee keeps lead times to about a week up to 100k ETH. Gas-only has no such limit: spam costs almost nothing, so at central demand even the smallest attacker we test keeps validators waiting about two weeks.
- **Against large attackers, prepared spam sets the window, not the fee.** An attacker with a large budget can pay the fee on every request, so it is limited only by how many records it prepared before activation. Under both the constant fee and gas-only, it then runs into the same limit, which is why the two policies converge above 100k ETH. That limit grows with the time the contract is open before activation, so a shorter pre-registration period helps against these attackers, as we show below.

### Which attack sets the window?

The worst attack depends on the policy, on how much validators will pay and on network demand. The figure below shows which attack sets the window in every scenario we tested, with one panel per policy. Each row is a spending limit and demand case, and each column an attacker budget. The colour and letter in each cell give the attack: B for the burst, R for the rebuild, L for the lockout and LS for the lockout with spam.

![Which attack sets the exposure window, for each policy, spending limit, demand case and attacker budget](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/attack_map.png)

The map has one main message: **consolidation spam is so cheap that only the dynamic fee stops the attacker from spamming.**

- **Under the dynamic fee, the attacker can only lock validators out.** The fee multiplies with every spam request beyond 512 in a block, so spam quickly becomes unaffordable. The attacker has to push the base fee above what validators will pay instead. This is why the dynamic fee protects validators who pay a lot and leaves those who pay little exposed.
- **Under the constant fee and gas-only, slow, steady spam wins.** Spam written over the attacker's own records costs so little gas that the attacker can grow the queue for days while keeping blocks at the gas target, so the base fee never rises (the rebuild). A burst of full blocks never wins, because the base fee rises 12.5% with every full block and the burst soon becomes too expensive.
- **Only large attackers facing validators who pay little add a lockout.** With a large enough budget, the attacker can also hold the base fee above what these validators will pay, and fill the held blocks with spam. This is why, against the largest budgets, the constant fee's window starts to depend on what validators will pay. Validators willing to pay 0.8 ETH are never locked out under these two policies, because holding the base fee that high costs too much.

### How long should registration be open before activation?

The attacker prepares its spam between deployment and activation, so every extra day of pre-registration gives it another day of records. How long those records take to drain depends on the base fee the attacker holds before activation:

- **At a negligible 0.016 gwei,** a day of preparation adds about 8 and a half hours of drain.
- **At 10 gwei,** it adds about 18 hours.
- **At any base fee,** it adds at most almost a full day, because a block holds at most about 1,000 new records and the queue drains 1,024 per block.

Against large attackers, these records, not the fee, set the window. We therefore varied the period from one week to two months against the largest attacker, 1M ETH, keeping 90 days from activation to the deadline.

The table shows the lead time a validator needs at central demand.

| $C_H$ | Policy | 7 days | 14 days | 21 days | 30 days | 45 days | 60 days |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.03 ETH | Constant fee (EIP) | 15d18h | 15d18h | 16d19h | 22d20h | 32d8h | 37d21h |
| | Gas only | 15d2h | 15d2h | 16d19h | 24d0h | 34d6h | 45d16h |
| | Dynamic fee | 22d14h | 22d14h | 22d14h | 22d14h | 22d14h | 22d14h |
| **0.06 ETH** | **Constant fee (EIP)** | 7d12h | 11d5h | 16d0h | **20d17h** | 23d23h | 30d22h |
| | Gas only | 7d6h | 11d16h | 16d19h | 22d20h | 32d8h | 40d13h |
| | Dynamic fee | 10d20h | 10d20h | 10d20h | 10d20h | 10d20h | 10d20h |
| 0.8 ETH | Constant fee (EIP) | 4d7h | 8d7h | 12d1h | 16d18h | 23d23h | 30d22h |
| | Gas only | 5d1h | 9d18h | 14d2h | 20d1h | 29d12h | 37d22h |
| | Dynamic fee | 17h32min | 17h32min | 17h32min | 17h32min | 17h32min | 17h32min |

![Exposure window against 1M ETH by time from deployment to activation, one panel per validator spending limit](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/pre_registration.png)

- **As expected, the period does not change the dynamic fee's lead time.** Under the dynamic fee the attacker does not spam, so it has nothing to prepare before activation. Its window depends only on what validators are willing to pay.
- **For the other two policies, the shorter the period, the shorter the window, almost linearly.** Against large attackers, the spam prepared before activation sets the window, and every extra day of preparation adds roughly the same amount of spam. The window therefore grows steadily with the period, in almost every case we tested.
- **Below a month, gas-only and a constant fee of 0.0005 ETH converge.** To prepare enough spam in fewer days, the attacker has to hold a higher base fee before activation. At that base fee, the gas for each record costs more than the fee, so the fee adds little to what spam costs, and the two policies behave almost the same.
- **Two weeks is already a large improvement, and one week helps further for most validators.** Going from one month to two weeks roughly halves the window against the largest attacker. A more aggressive one week still cuts the window noticeably for validators willing to pay 0.06 or 0.8 ETH. It does not help those who pay 0.03 ETH: below two weeks, the attacker does better by locking them out and spamming over honest records, which needs no preparation. A shorter period also has a cost: the higher base fee the attacker holds before activation is paid by honest validators that register early too.

Two weeks of pre-registration therefore gets most of the gain. With less prepared spam, the fee that best balances lead time against cost can change, so the next section computes the optimal fee for both 30 and 14 days of pre-registration.

### Which constant fee?

Raising the fee has two opposite effects on the window:

- **It makes spam more expensive.** The attacker pays the fee on every spam record. This shortens the window.
- **It makes the lockout cheaper.** Honest validators pay the fee too, which leaves less of their budget for gas. A smaller rise in the base fee is then enough to price them out. This lengthens the window.

At low fees, the first effect wins and the window shrinks as the fee rises. At high fees, the second effect wins and the window grows again. This is why, for any given attacker budget, there is an optimal fee that minimizes the window.

The figure below shows the window against the constant fee for the smallest and largest attackers we test, with 10k ETH (left) and 1M ETH (right), and with 30 days (top) and 14 days (bottom) of pre-registration. Each line is one spending limit. The lines show the central demand case, and the shaded bands span the low and high demand cases. The vertical line marks the EIP's fee of 0.0005 ETH.

![Exposure window against the constant fee, one line per spending limit, for the smallest and largest budgets and two pre-registration times](https://raw.githubusercontent.com/misilva73/eip-8483-spam-analysis/main/report/figures/delta_vs_fee.png)

**How the fee changes the lead time depends on the attacker's budget.**

- **Against small attackers, the fee is the main defence.** The attacker's budget limits how much spam it can afford, so every increase in the fee buys it less spam. Above about 0.0001 ETH, doubling the fee roughly halves the window. The pre-registration time matters only at the lowest fees, where even a small attacker can afford to prepare plenty of spam.
- **Against the largest attackers, low fees barely matter.** The attacker can pay the fee on all the spam it prepared before activation, so prepared spam, not the fee, sets the window. Only higher fees, from about 0.001 ETH with 30 days of pre-registration and about 0.003 ETH with 14, make spam expensive enough to shorten the window. At the highest fees, both pre-registration times give the same window.
- **The optimal fee mostly depends on what validators are willing to pay.** At the scenarios we tested, this fee is about a tenth of what validators are willing to pay, and hardly depends on the attacker's budget or the pre-registration time. The exception is the largest attackers against validators who will pay only 0.03 ETH with 14 days of pre-registration. There, the lockout sets the window even at a zero fee, so any fee only makes it longer.

**The validators who will pay least are the most sensitive to the fee.** A fee above their optimum makes locking them out cheaper, and they are already the ones most exposed to lockouts. With 14 days of pre-registration, their optimal fee is **0.003 ETH**, at every budget up to 500k ETH. The table shows the lead time validators would need at that fee, at central demand.

| $C_H$ | 10,000 ETH | 100,000 ETH | 500,000 ETH | 1,000,000 ETH |
| --- | ---: | ---: | ---: | ---: |
| **0.03 ETH** | **4h7min** | **1d17h** | **8d15h** | **17d7h** |
| 0.06 ETH | 3h34min | 1d10h | 6d13h | 10d16h |
| 0.8 ETH | 3h34min | 1d10h | 6d13h | 7d23h |

- **Every validator is protected within 2 days against up to 100k ETH**, against just over a week with the EIP's current policy (0.0005 ETH and 30 days). The fee is high enough that the attacker can afford little spam, and low enough that locking out validators who pay little stays expensive.
- **Against the largest attackers, the lockout still sets a long window, but a shorter one than today.** Against 1M ETH, validators willing to pay 0.06 ETH need almost 11 days, about half the time of the current policy. Those who will pay only 0.03 ETH gain the least: about 17 days, against almost 23 with the current policy.
- **The fee would cost honest validators about 3,000 ETH** for a million registrations, against about 500 ETH at the EIP's fee.

## Assumptions and limitations

- **We give every validator the same fixed spending limit**, set to what missing the deadline would cost it. In practice, validators differ in how much they will pay. Inattentive owners, and staking tools whose fee caps sit near normal prices, would pay less, which makes lockouts longer. We also expect validators to pay more as the deadline nears.
- **We search one family of attacks** (raise the base fee to one level and keep it there, with one choice of filler per run). An attacker that mixes strategies could do somewhat better, so the windows show what a capable attacker can do, not a worst case.
- **The attacker holds one base fee for the whole period before activation** and writes its pre-spam under the state target next to ordinary users. A higher base fee fits more records, up to about 1,021 per block, and the search picks the best level. This choice sets gas-only's windows and, from about 150k ETH, the constant fee's. Honest validators that register before activation pay the same base fee: against 1M ETH with 30 days of pre-registration, about 0.003 ETH per registration under the constant fee and about 0.006 ETH under gas-only, well below what they are willing to pay. With 14 days, it is about 0.017 ETH under the constant fee.
- **We assume the contract is deployed 30 days before activation**, except in the sections that vary this period and compute the optimal fee. The windows of gas-only, and of the constant fee against large attackers, grow with it.
- **We assume no one intervenes.** Anyone watching would notice blocks filled for days with millions of identical consolidations, or a lockout lasting days at over 100 gwei, but in the model builders and the community do nothing.

## Reproducing the analysis

Code, inputs, the [model description](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/MODEL.md) and the [full report](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/report/final_report.md) are in [misilva73/eip-8483-spam-analysis](https://github.com/misilva73/eip-8483-spam-analysis). Running [`bash run_all.sh`](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/run_all.sh) regenerates every result from the committed inputs.
