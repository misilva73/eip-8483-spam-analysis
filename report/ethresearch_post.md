# Cutting in line: how much does EIP-8483's registration fee buy?

Before Ethereum moves to post-quantum signatures, every validator has to commit to a post-quantum key through a channel that does not rely on BLS. [EIP-8483](https://eips.ethereum.org/EIPS/eip-8483) provides one. The execution address in a validator's withdrawal credentials sends a registration to a predeployed contract, which puts it in a first-in, first-out queue. The same queue also takes consolidations: short requests that name another validator to consolidate into and carry no post-quantum key. Once the EIP activates, the consensus layer takes requests from the front of the queue and processes up to **1,024 per block**.

However, the contract cannot tell whether a request belongs to a real validator. The consensus layer discards a spam request only when that request reaches the front, so an attacker can join the queue just to make everyone behind them wait. If the migration fork ejects validators that miss its deadline, that wait costs real money.

The EIP defends the queue with a **constant 0.0005 ETH fee** per request. This post asks whether that fee is the right defence: how long can an attacker with a given budget delay an honest validator, and how much does the fee shorten that delay? We compare it with two alternatives, the dynamic fee from an earlier version of the EIP and charging **only gas**, and we test how much it matters how long the contract is open before activation. The [EIP's adversarial analysis](https://eips.ethereum.org/assets/eip-8483/adversarial-analysis) estimates what it costs to fill the queue. We instead search for the cheapest ways to delay validators, and we model how ordinary users react to the higher base fees an attack causes, since that reaction sets how long the attacker can keep them high.

### TL;DR

- **The constant fee cuts the lead time validators need only against smaller attackers.** Against an attacker with 10k ETH, a validator willing to pay 0.06 ETH needs **about 18 hours** of lead time with the constant fee, against **more than 8 days** with gas only. Against 100k ETH, it needs almost 7 days against almost 9, and from 500k ETH both need **almost 11 days**. At that point, what limits the attacker is how much spam it can prepare before activation, not the fee.
- **The dynamic fee does much better, unless validators will pay little.** At 0.06 ETH, it needs **about a day** of lead time against 100k ETH, against almost 7 days with the constant fee. At 0.8 ETH, it needs less than 18 hours even against 1M ETH, against almost 8 days. But at 0.03 ETH and 1M ETH it is worse: more than three weeks against almost 16 days. It saves days rather than hours, so whether it is worth the extra complexity it adds to the spec depends on how much validators will pay and how large an attacker we plan for.
- **Choosing the constant fee is a trade-off between lead time and what honest validators pay.** Lowering the fee to 0.0002 ETH cuts what a million registrations cost from **512 ETH** to **212 ETH**, but lengthens the window against 10k ETH from about 18 hours to almost 2 days and against 100k ETH from almost 7 to about 7 and a half days. 0.0005 ETH is the lowest fee we tested that keeps the window under a day against 10k ETH. From 500k ETH the two fees give the same window. Raising the fee helps only up to a point: a one-day target against 100k ETH needs 0.005 to 0.01 ETH, which costs honest validators 5k to 10k ETH, and against 1M ETH no constant fee meets even a one-week target unless validators will pay 0.8 ETH.
- **Gas-only needs validators to register about one to one and a half weeks early, and up to two weeks when demand is low.** For a validator willing to pay 0.06 ETH at central demand, it needs **8 to 11 days** of lead time across budgets from 10k to 1M ETH, and up to **15 days** when demand is low. These windows assume the contract is deployed 30 days before activation, the period in which the attacker prepares its spam. In exchange, the design needs no fee to set, and a million registrations cost honest validators about **11 ETH** instead of 512 ETH.
- **Against the largest attackers, how long registration is open before activation matters as much as the fee.** Against 1M ETH and a validator willing to pay 0.06 ETH, the constant fee and gas-only need about **7 and a half days** of lead time with up to 3 weeks of pre-registration, almost 11 days with 30, and about **21 and a half days** with two months. For validators willing to pay 0.8 ETH, a week of pre-registration cuts the constant fee's lead time from almost 8 days to **about 2**. The dynamic fee does not depend on the period, because its attacker does not spam.

## How we measure an attack

Registration runs between three points in time:

- **Deployment.** The contract goes live. From then on, validators can send registrations, which wait in the queue.
- **Activation.** The consensus layer starts processing the queue, up to 1,024 requests per block. In our scenarios, this comes 30 days after deployment.
- **Deadline.** The migration fork sets it. A validator whose registration has not been processed by then may be ejected. In our scenarios, this comes 90 days after activation.

An attacker can hold up an honest validator in two ways. It can put spam requests ahead of the validator in the queue, so the validator's request takes longer to be processed. Or it can push the base fee so high that registering costs more than the validator will pay, so the validator has to wait for the attack to end before it can submit.

We therefore measure every attack by the **delay** it causes: how much later an honest registration is processed than it would be without the attack. Spam ahead of the validator adds the time the queue takes to drain. Being priced out adds the time until the attack ends, plus the blocks the base fee needs to fall back. The **exposure window** $\Delta(W)$ is the longest delay an attacker with budget $W$ can cause with any of the attacks we test.

The exposure window tells validators how early they must register. In our model, **a registration submitted more than $\Delta(W)$ before the deadline is processed in time**, whatever the attacker does. One submitted later can miss it. A policy meets a target $\Delta^*$ if $\Delta(W) \le \Delta^*$, and we test one hour, one day and one week.

![Registration timeline from deployment to deadline, with the exposure window shaded before the deadline](figures/exposure_window.png)

## The attacks we test

We test four attacks. The first targets the period before activation, and the other three run in the hours or days before the deadline. Three of them put spam ahead of validators in the queue, and one prices validators out:

- **The pre-activation backlog.** Fill the queue before activation, so that it is still full at the deadline. Block space rules this out. The backlog would need 3,072 spam entries per block for 30 days, but only about 368 fit under the state target next to ordinary demand. In our model, a validator that registers before activation is therefore processed within about 11 days of activation, whatever the attacker does.
- **The burst.** Shortly before the deadline, fill whole blocks with spam. Each block adds more spam than the 1,024 requests the queue drains, so the queue jumps. But every full block raises the base fee by 12.5%, so each extra block costs more than the last, and the delay grows only with the logarithm of the budget.
- **The rebuild.** Add spam slowly and steadily, faster than the queue drains, while keeping blocks at the gas target so the base fee does not rise. The queue then grows block after block for hours or days. This works only because spam can be made very cheap, as we explain below.
- **The lockout.** Fill blocks with the attacker's own transactions until registering costs more than validators will pay, and keep the base fee there. Validators then have to wait until the attack ends. The registration fee counts towards that cost, so the higher the fee, the lower the base fee the attacker needs: about 231 gwei under the constant fee for a validator willing to pay 0.06 ETH. If the attacker fills those blocks with spam, a queue also builds behind the lockout.

For each policy and budget, we search over how high the attacker pushes the base fee, when it stops and where it writes its spam, and take the attack that causes the longest delay.

### How the attacker writes its spam

The burst, the rebuild and the lockout with spam all put spam in the queue, and what that spam costs depends on what the attacker sends and where it lands. We found four details that matter by running the contract's bytecode on the execution-specs EVM under Glamsterdam rules ([EIP-8037](https://eips.ethereum.org/EIPS/eip-8037) state gas and the [EIP-7976](https://eips.ethereum.org/EIPS/eip-7976) calldata floor):

- **Spam needs no signature.** A registration carries a leanXMSS proof of possession, which the contract checks, but a consolidation carries none. The contract checks neither of a consolidation's public keys, only that 32 of its bytes are zero. The cheapest spam is therefore a consolidation of 128 zero bytes. Of the five storage slots its record takes, only the one holding the sender's address is non-zero.
- **Queue slots are reused.** The contract keeps adding new slots while the queue is growing. Whenever the queue is fully processed, the contract resets the queue and starts again from position 0. A later request overwrites an old record instead of creating new storage, so it pays no state gas.
- **Rewriting an identical record is almost free.** If a request matches the record already stored in its slot, the storage writes change nothing and cost almost no gas.
- **One request can be replayed.** A relay contract stores one request and sends it to the registration contract repeatedly, up to 767 times per transaction. The attacker pays the transaction's base cost once per transaction, not once per request.

The attacker exploits these features in three steps:

1. **Prepare, right after deployment.** The attacker sends millions of copies of the zero consolidation, which fill the low queue positions with identical records. Each copy creates one new storage slot. The attacker stays within the room left under the state target, about 368 records per block, so the base fee does not rise. Over 30 days, that caps the prepared records at about 80 million, which take **almost 11 days** to drain at 1,024 per block. This pre-spam cap limits how long spam over the attacker's own records can keep the queue full.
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
- **Constant fee.** Each record pays the 0.0005 ETH fee twice, once when the attacker prepares it and once when it reuses it. That adds about 1 ETH for every thousand spam requests, and about 40k ETH to fill the whole pre-spam cap.
- **Dynamic fee.** Every request beyond 512 in a block multiplies the fee by $e^{1/17}$. This limits the burst to a single block and makes the rebuild impossible.

## How we model it

**The fee market.** How long an attacker can hold a base fee depends on how ordinary users react to it, so we run a deterministic block model with demand from our [Glamsterdam fee-market simulation](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957) at a 200M gas limit. Demand reacts to a smoothed price with elasticity 0.2, builders order by tip, and the base fee follows EIP-1559 on the busier gas dimension. We run the model once per demand case and hold level, then apply each policy's fees and gas afterwards.

**Scenarios.** Our scenarios use these inputs:

- **Timeline.** Activation comes 30 days after deployment, and the deadline 90 days after activation.
- **Validators.** **1,000,000** validators must register (a December 2026 snapshot gives 677,699).
- **Attacker budget.** From 10k to 1M ETH. the larger budget corresponds to roughly 1% of the total ETH circulating supply.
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
| 0.03 ETH | Constant fee (EIP) | 18h14min | 6d23h | 10d18h | 15d18h |
| | Gas only | 8d10h | 8d23h | 10d18h | 15d2h |
| | Dynamic fee | 5h24min | 2d6h | 11d7h | 22d14h |
| **0.06 ETH** | **Constant fee (EIP)** | **18h14min** | **6d23h** | **10d18h** | **10d18h** |
| | Gas only | 8d10h | 8d22h | 10d18h | 10d18h |
| | Dynamic fee | 2h34min | 1d2h | 5d10h | 10d20h |
| 0.8 ETH | Constant fee (EIP) | 18h14min | 6d23h | 7d19h | 7d20h |
| | Gas only | 8d10h | 8d22h | 9d2h | 9d2h |
| | Dynamic fee | 8min | 1h43min | 8h45min | 17h32min |

The figure below shows the same windows across the full range of budgets, with one panel per spending limit. The lines show the central demand case, and the shaded bands span the low and high demand cases. The dashed lines mark the one-hour, one-day and one-week targets.

![Exposure window against attacker budget for each policy, one panel per validator spending limit](figures/delta_vs_budget.png)

Three things stand out:

- **The constant fee helps only while the attacker's budget is the limit.** Every spam record pays the fee, so a small attacker can afford only a short rebuild. A large one can pay the fee on every record it prepared before activation, and the pre-spam cap, not the fee, then sets the window. Gas-only hits that cap at every budget, which is why its window barely moves. Therefore, what matters for big attackers is how much spam they can prepare.
- **Against attackers with 150k ETH or less, the constant fee does not depend on what validators will pay.** Its window comes from spam, not from pricing validators out, so it is the same at every spending limit. That is a strength, because willingness to pay is the least certain input of the model.
- **The dynamic fee swaps spam for lockouts, shifting the risk onto validators who pay little.** It stops the attacker from spamming, so the attacker has to price validators out instead. Validators willing to pay a lot are then safe within a day, while those who pay little face the longest windows of any policy against large attackers. Choosing it is a bet that validators will pay enough when it matters.

Against the largest attackers, almost no policy gets under a week, so the choice of policy matters mostly against small and medium attackers.

### Which attack sets the window?

The worst attack depends on the policy, on how much validators will pay and on network demand. The figure below shows which attack sets the window in every scenario we tested, with one panel per policy. Each row is a spending limit and demand case, and each column an attacker budget. The colour and letter in each cell give the attack: B for the burst, R for the rebuild, L for the lockout and LS for the lockout with spam.

![Which attack sets the exposure window, for each policy, spending limit, demand case and attacker budget](figures/attack_map.png)

The map has one main message: **consolidation spam is so cheap that only the dynamic fee stops the attacker from spamming.**

- **Even with the constant fee, the attacker spams.** A zero consolidation is so cheap in gas that, even with the fee, spam stays the cheapest way to delay validators. The rebuild sets the window for small and medium budgets, and the burst never does. For large budgets at $C_H = 0.03$ and $0.06$ ETH, the lockout with spam takes over, from 200k to 500k ETH depending on the case: at $C_H = 0.06$ ETH, the attacker holds the base fee near 231 gwei and fills the held blocks with spam. At $C_H = 0.8$ ETH, the lockout is too expensive and the rebuild sets the window at every budget.
- **Without a fee, the attacker also spams.** Under gas-only, the rebuild sets the window up to 70k ETH in every case. Because the attacker does not price anyone out, what validators will pay does not matter there, and the window is the same at every spending limit. Instead, it depends on the cost of block space and on how much spam the attacker can prepare before activation. With larger budgets at $C_H = 0.03$ and $0.06$ ETH, the attacker turns to the lockout with spam, as under the constant fee.
- **With the dynamic fee, the attacker prices validators out.** The fee multiplies with every spam request beyond 512 in a block, so the lockout is the only attack left and the window depends on what validators are willing to pay.

### Which constant fee?

Raising the fee has two opposite effects on the window:

- **It makes spam more expensive.** The attacker pays the fee on every spam record. This shortens the window.
- **It makes the lockout cheaper.** Honest validators pay the fee too, which leaves less of their budget for gas. A smaller rise in the base fee is then enough to price them out. This lengthens the window.

At low fees, the first effect wins and the window shrinks as the fee rises. At high fees, the second effect wins and the window grows again, except at $C_H = 0.8$ ETH, where the window keeps shrinking up to the highest fee we tested, 0.1 ETH. Against 100k ETH, fees below the EIP's barely matter: the window stays at about 7 and a half days from 0.00001 to 0.0002 ETH, against almost 7 days at 0.0005 ETH, because at these fees the attacker reuses every record it prepared before activation and the pre-spam cap sets the window.

The figure below shows the window against the constant fee, with one panel per spending limit and one line each for attackers with 100k and 1M ETH. The lines show the central demand case, and the shaded bands span the low and high demand cases. The vertical line marks the EIP's fee of 0.0005 ETH.

![Exposure window against the constant fee for two budgets, one panel per spending limit](figures/delta_vs_fee.png)

The fee also has a direct cost. A million honest registrations cost about 11 ETH in gas, and every 0.0001 ETH of fee adds about 100 ETH to that total. Choosing the fee therefore means trading lead time against cost, so we need to balance this tradeoff.

The figure below shows the exposure window against the total paid by honest validators. Each point is one registration fee. The leftmost point is a zero fee, the squares mark a fee of 0.0002 ETH and the circles the EIP's 0.0005 ETH.

![Exposure window against the total paid by honest validators, one point per constant fee](figures/fee_tradeoff.png)

What the fee buys depends on the attacker's budget. At $C_H = 0.06$ ETH and central demand:

- **Against 10k ETH, 0.0005 ETH is the lowest fee we tested that keeps the window under a day** (about 18 hours). Its worst case across demand cases is about 21 hours, at low demand. At 0.0002 ETH, the window is almost 2 days.
- **Against 100k ETH, the EIP's fee keeps the window just under a week** (almost 7 days), and 0.0002 ETH does not (about 7 and a half days). Getting under a day needs a fee between 0.005 and 0.01 ETH. The shortest window, about 20 hours, comes at 0.007 ETH, and a million registrations would then cost about 7k ETH.
- **Against 1M ETH, no constant fee meets a one-day or even a one-week target.** The shortest window is about 8 and a half days, at 0.007 ETH. Only validators willing to pay 0.8 ETH can be protected within a day, and that needs a fee of 0.05 to 0.1 ETH.

Lowering the fee from 0.0005 to 0.0002 ETH therefore saves honest validators 300 ETH (212 against 512 ETH for a million registrations) and costs about a day of lead time against 10k ETH and about 11 hours against 100k ETH. From 500k ETH, the two fees give the same window.

For validators who will pay only 0.03 ETH, a higher fee makes the lockout cheaper. Against 10k and 100k ETH, their window is shortest at 0.003 ETH (about 4 hours and almost 2 days). Against 1M ETH, any fee makes it longer: about 15 days with no fee, against almost 16 days at 0.0005 ETH.

### How long should registration be open before activation?

The attacker prepares its spam between deployment and activation, at most about 368 records per block under the state target. Every extra day of pre-registration therefore adds about 2.6 million records, which take about 8 and a half hours to drain. Against large attackers, this cap, not the fee, sets the window, so we varied the period from one week to two months against the largest attacker, 1M ETH, keeping 90 days from activation to the deadline.

The table shows the lead time a validator needs at central demand.

| $C_H$ | Policy | 7 days | 14 days | 21 days | 30 days | 45 days | 60 days |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.03 ETH | Constant fee (EIP) | 15d18h | 15d18h | 15d18h | 15d18h | 16d4h | 21d13h |
| | Gas only | 15d2h | 15d2h | 15d2h | 15d2h | 16d4h | 21d13h |
| | Dynamic fee | 22d14h | 22d14h | 22d14h | 22d14h | 22d14h | 22d14h |
| **0.06 ETH** | **Constant fee (EIP)** | 7d12h | 7d12h | 7d13h | **10d18h** | 16d4h | 21d13h |
| | Gas only | 7d6h | 7d6h | 7d13h | 10d18h | 16d4h | 21d13h |
| | Dynamic fee | 10d20h | 10d20h | 10d20h | 10d20h | 10d20h | 10d20h |
| 0.8 ETH | Constant fee (EIP) | 2d1h | 3d17h | 5d13h | 7d20h | 11d16h | 15d13h |
| | Gas only | 2d12h | 4d7h | 6d9h | 9d2h | 13d15h | 18d3h |
| | Dynamic fee | 17h32min | 17h32min | 17h32min | 17h32min | 17h32min | 17h32min |

![Exposure window against 1M ETH by time from deployment to activation, one panel per validator spending limit](figures/pre_registration.png)

- **Where prepared spam sets the window, the window grows in proportion to the period**, by about 2 and a half days per week of pre-registration. At $C_H = 0.8$ ETH that holds over the whole range: the constant fee goes from about 2 days with a week of pre-registration to almost 16 days with two months. At $C_H = 0.06$ ETH it holds from about 3 weeks: from about 7 and a half days at 21 days to about 21 and a half at 60.
- **Below that, the lockout sets the window, and a shorter period does not help.** With less than about 3 weeks at $C_H = 0.06$ ETH, or less than about 45 days at $C_H = 0.03$ ETH, the attacker does better by locking validators out and spamming over honest records, which needs no preparation. The window then stays at about 7 and a half days at 0.06 ETH and 15 to 16 days at 0.03 ETH.
- **The dynamic fee does not depend on the period.** At $C_H = 0.06$ ETH, it is worse than the constant fee with less than 30 days of pre-registration (almost 11 days against about 7 and a half) and better with more (against about 21 and a half days at two months).
- **At low demand, the period matters even more**, because there is more room under the state target for pre-spam: at $C_H = 0.06$ ETH, gas-only's window runs from almost 7 days with one week of pre-registration to about 30 and a half days with two months.

## Assumptions and limitations

- **We give every validator the same fixed spending limit**, set to what missing the deadline would cost it. In practice, validators differ in how much they will pay. Inattentive owners, and staking tools whose fee caps sit near normal prices, would pay less, which makes lockouts longer. We also expect validators to pay more as the deadline nears.
- **We search one family of attacks** (raise the base fee to one level and keep it there, with one choice of filler per run). An attacker that mixes strategies could do somewhat better, so the windows show what a capable attacker can do, not a worst case.
- **We cap pre-spam at the room left under the state target after ordinary users' state gas**, about 368 zero consolidations per block. This cap sets gas-only's windows and, from about 100k ETH, the constant fee's. An attacker willing to raise the base fee early could pre-spam more and make them longer still.
- **We assume the contract is deployed 30 days before activation**, except in the section that varies this period. The windows of gas-only, and of the constant fee against large attackers, depend on it.
- **We assume no one intervenes.** Anyone watching would notice blocks filled for days with millions of identical consolidations, or a lockout lasting days at over 100 gwei, but in the model builders and the community do nothing.

## Reproducing the analysis

Code, inputs, the [model description](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/MODEL.md) and the [full report](https://github.com/misilva73/eip-8483-spam-analysis/blob/main/report/final_report.md) are in [misilva73/eip-8483-spam-analysis](https://github.com/misilva73/eip-8483-spam-analysis). Running `bash run_all.sh` regenerates every result from the committed inputs.
