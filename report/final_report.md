# How much can spam delay EIP-8483 registrations?

*Final report · 17 December 2026*

EIP-8483 lets Ethereum validators register post-quantum keys ahead of a migration fork. Registrations wait in a first-in, first-out queue. The contract cannot tell spam from a real registration, so an attacker can make honest validators wait behind spam, or raise the cost of registering until they give up.

The analysis tracks three points in time:

- **Deployment.** The registration contract goes live and starts accepting registrations. Nothing leaves the queue yet.
- **Activation.** The EIP activates, and the network starts taking up to 1,024 registrations per block off the front of the queue.
- **Deadline.** The migration fork. Validators that have not registered by then could be ejected, although the ejection rule is still undecided.

We assume activation comes 30 days after deployment and the deadline 90 days after activation, and also test a shorter 30-day gap between activation and the deadline. Against the largest attacker, we also vary the time from deployment to activation from one week to two months.

We analyse the contract planned for `hegota-devnet-1` ([sys-asm#62](https://github.com/ethereum/sys-asm/pull/62) at `bc5fa024`, which implements [EIPs#12927](https://github.com/ethereum/EIPs/pull/12927)). It takes two kinds of request into the same queue: a **registration** (2,394 bytes, with a leanXMSS proof of possession at any leaf, checked by a call to a standalone verifier) and a **consolidation** (128 bytes, with no proof of possession). Both pay a constant **0.0005 ETH**, before and after activation. We compare it with charging only gas and with the dynamic post-activation fee of an earlier revision.

We consider attackers with budgets from **10k to 1M ETH**, and three limits on what an honest validator will spend on one registration before it waits instead: **0.03, 0.06 and 0.8 ETH**. Each limit is the rewards a validator loses if it misses the deadline, is ejected and re-enters: a 32 ETH validator with today's queues (0.03 ETH), the same validator when 20,000 ejected validators re-enter at once (0.06 ETH, the central case), and the mean 0x02 validator, with 790 ETH, with today's queues (0.8 ETH).

**The constant fee shortens the lead time validators need against small and medium attackers, but the dynamic fee does better at every budget, and against the largest attackers every design needs more than a week.** In the central scenario, a validator willing to spend up to 0.06 ETH needs about **18 hours** of lead time against a 10k ETH attacker and about **7 and a half days** against 100k ETH. Under gas-only, the same validator would need about **13 and a half days** and about **17 days**. The difference comes from an attack that the contract makes cheap, in which the attacker rebuilds the queue slowly, block after block, by writing spam over old queue records. The cheapest spam is a consolidation of 128 zero bytes, which needs no signature. Charging a fee on every spam record makes this attack expensive, but it is still the constant fee's worst attack up to 700k ETH. Against the largest attackers, the window is set by how many records the attacker prepared before activation, and it can prepare far more by holding the base fee up before activation: at 1M ETH the constant fee gives about **21 days** and gas-only about **23 days**, against almost **11 days** under the dynamic fee. These windows grow with the time the contract is open before activation: at 1M ETH, the constant fee's runs from about 7 and a half days with one week of pre-registration to about 31 days with two months.

## How much lead time does a validator need?

The **exposure window** is the longest registration delay an attacker with a given budget can cause. If the window is two days and the deadline is noon on a Friday, a validator that starts registering before noon on Wednesday is safe.

The table below shows the exposure windows for a validator spending limit of 0.06 ETH. [All demand cases](tables/windows.md) · [Other spending limits](tables/windows_by_CH.md)

| Network demand | Policy | 10,000 ETH | 100,000 ETH | 500,000 ETH | 1,000,000 ETH |
| --- | --- | ---: | ---: | ---: | ---: |
| Central | Constant fee (EIP) | 18h14min | 7d12h | 15d11h | 20d17h |
| | Gas only | 13d12h | 17d2h | 20d6h | 22d20h |
| | Dynamic fee | 2h34min | 1d2h | 5d10h | 10d20h |
| Low (base fee at its floor) | Constant fee (EIP) | 21h27min | 8d17h | 17d23h | 22d6h |
| | Gas only | 17d16h | 19d21h | 21d23h | 25d5h |
| | Dynamic fee | 2h21min | 23h48min | 4d23h | 9d22h |
| High | Constant fee (EIP) | 10h48min | 4d11h | 10d18h | 17d2h |
| | Gas only | 4d2h | 11d5h | 17d2h | 19d3h |
| | Dynamic fee | 3h11min | 1d8h | 6d15h | 13d6h |

![Exposure window by attacker budget for each policy, one panel per validator spending limit](figures/delta_vs_budget.png)

*Lines are central demand; shaded bands span the low and high demand cases. Dashed lines mark one hour, one day and one week.*

Under the constant fee, a one-day target holds in every demand case only up to 10k ETH: about 18 hours in the central case, 21 hours at low demand and 11 hours at high demand. At central demand it already fails at 15k ETH (just over a day). Up to 300k ETH the rebuild sets these windows, so in the central case they are the same for all three spending limits. A one-week target holds up to 70k ETH at central demand (about 5 days) and at low demand (about 6 days), and up to 150k ETH at high demand (almost 6 days); against 100k ETH at central demand the window is just over a week. With a 0.8 ETH spending limit, the constant fee's window reaches almost 17 days at 1M ETH in the central case. At a 0.06 ETH spending limit, gas-only meets a one-week target only at high demand and only up to 30k ETH (almost 7 days).

An attacker gets the most out of an attack by timing it to end at the deadline. The window is therefore the lead time a validator needs: one that starts registering more than the exposure window before the deadline has time to wait the attack out and is processed in time.

## What sets the delay?

We consider four attacks. The first targets the period before activation, and the other three run in the hours or days before the deadline. Three of them put spam ahead of validators in the queue, and one prices validators out:

- **Pre-activation backlog.** The attacker fills the queue before activation, so that it is still full at the deadline. Block space rules this out under every policy. A backlog that survives to the deadline needs 3,072 spam entries per block for 30 days. New queue slots are limited by the state target: no block at the target holds more than about 1,021 of them (100M state gas over the 97,920 of a new slot), and next to ordinary demand the most we find is 924, with the base fee held at 1,000 gwei. A 1M ETH attacker can afford to hold about 25 gwei for the month, which fits about 820 per block, 177 million records, at a cost of about 665k ETH under the constant fee. Even that drains within about 24 days of activation, so a validator that registers before activation is processed by then. With the shorter 30-day gap between activation and the deadline, the backlog would need 1,024 entries per block, just above the ceiling. [Feasibility](tables/pre_activation.md)
- **Burst.** Shortly before the deadline, the attacker fills whole blocks with spam. Each block adds more spam than the 1,024 registrations drained per block, so the queue jumps. But the base fee climbs 12.5% per full block, so each extra block costs more than the last. It sets no window in the budget range we consider: every budget here buys a longer rebuild or lockout.
- **Rebuild.** The attacker adds spam faster than the queue drains, while keeping blocks at the gas target so the base fee stops rising. The queue grows for days. At central demand and a 0.06 ETH spending limit, this is the worst attack under the constant fee up to 700k ETH and under gas-only up to 300k ETH.
- **Lockout.** The attacker fills blocks with its own transactions until registering costs more than validators will pay, and keeps the base fee there. Validators have to wait until the attack ends. This is the dynamic fee's worst attack at every budget. Under the constant fee at 1M ETH, and under gas-only from 500k ETH, the attacker also writes spam during the lockout, so the queue keeps growing while validators are locked out. That spam reuses the records the attacker wrote before activation, so the attack is limited by how many it prepared. To prepare more, it holds the base fee up before activation: at 1M ETH, about 4 gwei under the constant fee and 10 gwei under gas-only, which fit about 740 and 780 records per block and give windows of about **21** and **23 days**. Honest validators that register before activation pay that base fee too: about 0.003 ETH per registration under the constant fee instead of 0.0005 ETH, and about 0.006 ETH under gas-only instead of 0.00002 ETH. [Attacks](tables/attacks.md)

We search over how high the attacker pushes the base fee, when it stops, where it writes its spam and what base fee it holds before activation, and report the attack that causes the longest delay.

![Base fee and spam queue for the best attack with 100k ETH under each policy](figures/attack_paths.png)

*Best attack with 100k ETH, central demand, 0.06 ETH spending limit. The constant fee's rebuild holds about 4 gwei for almost 5 days, until its budget runs out, and leaves a queue of about 7 and a half days. The dynamic fee locks validators out at 163 gwei for about a day. Gas-only holds 10 gwei for about 4 and a half days while its queue grows to about 17 days.*

**How the rebuild works.** The rebuild relies on four details of the registration contract ([gas measurements](tables/gas.md)):

1. **Spam needs no signature.** A consolidation carries no proof of possession, and the contract checks neither of its public keys, only that 32 of its bytes are zero. The cheapest request is therefore a consolidation of 128 zero bytes. Of the five storage slots its record takes, only the one holding the sender's address is non-zero.
2. **Queue slots are reused.** Records are not cleared after they are dequeued, and when the queue empties its pointers reset to zero. A later request overwrites an old record instead of creating new storage, so it pays no state gas.
3. **Rewriting an identical record is almost free.** If a request is identical to the record already stored in its slot, the storage writes change nothing and cost almost no gas.
4. **One request can be replayed.** A relay contract stores one request and calls the registration contract with it repeatedly, up to 767 times per transaction. The transaction base cost is then paid once per transaction instead of once per request.

The attacker combines them in three phases:

- **Prepare, before activation.** Right after deployment, the attacker sends millions of copies of the zero consolidation. They fill the low queue positions with identical records. This is the costly phase: each copy creates one new storage slot and, under the constant fee, pays the fee. To fit more copies than ordinary demand leaves room for, the attacker holds the base fee up for the whole period, which prices some ordinary users out (see [Pre-spam capacity](#which-assumptions-matter-most)).
- **Wait, after activation.** The network drains these records, over days or weeks, and discards them as invalid, but they stay in storage. Old records can only be overwritten once the queue has emptied, so this backlog, and the honest registrations sent before activation, must drain before the attack starts. The model enforces this, but it never binds in our results. Near the deadline, honest validators register less than once per block on average, so the queue empties almost every block and new requests start again at position 0.
- **Rebuild, near the deadline.** The attacker replays the same spam request many times per block. The requests fill the queue from position 0 upward, over the attacker's own identical records, so they cost almost nothing to store. The attacker does not need to hit exact positions, because every position in the prepared range holds the same record. Honest requests that land in that range are few (under 1%) and only make the attacker's writes slightly dearer.

Each spam request in the rebuild costs **22k gas** under the constant fee (13k under gas-only), compared with 72k over an honest validator's old record. Honest validators never get this saving, because their requests always differ from the record they overwrite. At the 100M gas target, a block holds about 4,580 of these spam requests, more than four times the 1,024 drained per block. The attacker can therefore grow the queue quickly while blocks stay at the target, without raising the base fee.

Under gas-only, preparing records costs only gas, so even a small attacker can afford to hold the base fee up before activation: with 10k ETH it holds about 0.25 gwei and prepares about 130 million records. Gas-only's windows therefore depend little on the budget (about 13 and a half days at 10k ETH and 17 at 100k ETH), but they do depend on how long the contract is live before activation (see [How long should registration be open before activation?](#how-long-should-registration-be-open-before-activation)). Under the constant fee, every reused record pays the fee twice, once when it is first written and once when it is reused. That is about 1 ETH for every thousand spam records, which makes the rebuild expensive but still the cheapest way to cause a long delay up to 700k ETH. Up to about 150k ETH the budget limits the constant fee's rebuild, so its window grows in proportion to it (about 18 hours at 10k ETH and 7 and a half days at 100k ETH). Beyond that it grows more slowly, to about 14 days at 300k ETH and 15 and a half at 500k ETH, because the attacker can prepare more records only by holding a higher base fee before activation, which adds gas to every record: at 10 gwei, about 0.0013 ETH per record, more than twice the fee. Under the dynamic fee, more than 512 requests in a block multiply the fee by $e^{1/17}$ each, so the rebuild cannot run at all.

## How long should registration be open before activation?

The attacker prepares its spam between deployment and activation, so the longer the contract is live before activation, the more records it can prepare. Each extra day adds a day of records at whatever rate the attacker's pre-activation base fee allows: at 368 records per block (about 0.016 gwei), about 2.6 million records, which take about 8 and a half hours to drain at 1,024 per block; at 780 per block (10 gwei), about 18 hours; and at the ceiling of about 1,021, almost a full day. We varied this period from one week to two months against the largest attacker we consider, 1M ETH, and kept the 90 days from activation to the deadline.

The table shows the exposure windows at central demand. [Other demand cases](tables/pre_registration_by_demand.md) · [Attacks](tables/pre_registration_attacks.md) · [All spending limits](tables/pre_registration.md)

| Spending limit | Policy | 7 days | 14 days | 21 days | 30 days | 45 days | 60 days |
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

![Exposure window against 1M ETH by time from deployment to activation, one panel per validator spending limit](figures/pre_registration.png)

*Attacker budget 1M ETH. Lines are central demand; shaded bands span the low and high demand cases. The vertical line marks the 30 days assumed everywhere else. At 0.06 ETH the constant fee and gas-only lines overlap up to two weeks.*

- **Wherever prepared spam sets the window, the window grows with the pre-registration period**, by about 3 to 4 and a half days per week. At a 0.8 ETH spending limit this holds over the whole range: the constant fee's window rises from about 4 days with one week of pre-registration to almost 17 days with 30 days and about 31 days with two months; gas-only's from about 5 to about 38 days. At 0.06 ETH it holds from two weeks: the constant fee goes from about 11 days at 14 days to about 21 at 30 and about 31 at 60, and gas-only from about 11 and a half to about 40 and a half.
- **Below that, the lockout over honest records sets the window.** With one week of pre-registration at 0.06 ETH, or up to two weeks at 0.03 ETH, the attacker gets a longer delay by locking validators out and spamming over honest records, which it does not need to prepare. The constant fee and gas-only then give about 7 and a half days at 0.06 ETH and 15 to 16 days at 0.03 ETH. Shortening pre-registration therefore helps down to about one week at 0.06 ETH and about two weeks at 0.03 ETH.
- **A short period makes the attacker hold a higher base fee before activation**, to fit more records into fewer days, and honest validators registering before activation pay it too. At 0.06 ETH with two weeks of pre-registration, gas-only's attacker holds about 63 gwei and an honest registration before activation costs about 0.04 ETH, and the constant fee's holds about 25 gwei, about 0.017 ETH per registration. With 30 days these fall to about 0.006 and 0.003 ETH.
- **The dynamic fee does not depend on the period at all**, because its attacker does not spam. At 0.06 ETH it is therefore worse than the constant fee only with one week of pre-registration (almost 11 days against about 7 and a half), about the same with two weeks, and better with more (almost 11 days against about 21 at 30 days and about 31 at two months).
- **Low demand leaves more room for pre-spam**, so the period matters more there. At 0.06 ETH and low demand, gas-only's window runs from almost 7 days with one week of pre-registration to almost 44 days with two months, and the constant fee's from almost 7 to almost 36. At high demand, the constant fee's window levels off at about 21 and a half days from 45 days.

The pre-activation backlog stays out of reach across the range: even with two months of pre-registration, a backlog still full at the deadline needs 1,536 spam entries per block, half as many again as the ceiling of about 1,021.

## Constant versus dynamic fee

The dynamic fee blocks the rebuild, its burst lasts a single block, and its attacker gains nothing from preparing spam before activation. However, it is more exposed to the lockout. Its honest registrations use more gas (368k against 257k after activation), because they also re-create a per-block counter slot. So a lower base fee prices validators out: 163 gwei rather than 231 gwei at a 0.06 ETH spending limit. Which effect wins depends on how much validators will pay and on the attacker's budget:

- At 0.06 ETH, the dynamic fee is shorter at every budget: about 2 and a half hours against about 18 hours at 10k ETH, about a day against about 7 and a half days at 100k ETH, about 5 and a half against about 15 and a half days at 500k ETH, and almost 11 against about 21 days at 1M ETH.
- At 0.8 ETH, the dynamic fee is far shorter (less than 18 hours against almost 17 days at 1M ETH). The lockout needs about 2,200 gwei, and the constant fee still allows the rebuild.
- At 0.03 ETH, both lock validators out cheaply against large budgets. At central demand the dynamic fee is still shorter up to 700k ETH (just over 2 days against about 7 and a half at 100k ETH, and about 11 against almost 19 days at 500k ETH), and at 1M ETH both give almost 23 days. At high demand it is worse from 700k ETH: about 29 days against about 20 at 1M ETH.

![Exposure window under the constant and dynamic fees for each validator spending limit, at 100k and 1M ETH](figures/constant_vs_dynamic.png)

*Central demand. The dashed line marks one day. At 100k ETH the dynamic fee gives shorter windows at every spending limit. At 1M ETH it is shorter at 0.06 and 0.8 ETH and about the same at 0.03 ETH.*

The dynamic fee also costs validators less: about 260 ETH for a million registrations, against 512 ETH, because the fee falls to 1 wei after activation. Gas-only would cost about 11 ETH. [Honest costs](tables/honest_cost.md)

## Is 0.0005 ETH the right constant fee?

Raising the fee has two opposite effects. Every spam record pays the fee, so a higher fee makes spam-based attacks (the burst and the rebuild) more expensive. But honest validators pay the fee too. The more of their spending limit goes to the fee, the less is left for gas, so a smaller rise in the base fee is enough to price them out. This makes the lockout cheaper. At low fees the first effect dominates and the window shrinks as the fee rises; at high fees the second effect takes over and the window grows again. [Fee scan](tables/fee_best.md) · [Fees meeting each target](tables/fee_choice.md)

![Exposure window against the constant fee for two budgets, one panel per spending limit](figures/delta_vs_fee.png)

- **At a 0.06 ETH spending limit, 0.0005 ETH meets a one-day target against 10k ETH but not against larger attackers, and it narrowly misses a one-week target against 100k ETH.** Against 10k ETH, any fee from 0.0005 to 0.05 ETH meets a one-day target (about 18 hours at 0.0005 ETH), and lower fees do not (just over a day at 0.0003 ETH). Against 100k ETH, a one-week target needs 0.0007 to 0.05 ETH (about 5 and a half days at 0.0007 ETH, against about 7 and a half at 0.0005 ETH), and a one-day target 0.005 to 0.01 ETH. The shortest window there comes at 0.007 ETH, about 20 hours. Against 1M ETH, no fee meets even a one-week target: the shortest window is about 8 and a half days, at 0.007 ETH, against about 21 days at 0.0005 ETH. No fee meets a one-hour target against 100k or 1M ETH.
- **A fee of 0.0002 ETH gives much longer windows than 0.0005 ETH against small and medium attackers, and slightly longer ones against the largest.** At central demand it gives almost 2 days against about 18 hours at 10k ETH, and about 12 against about 7 and a half days at 100k ETH. At 500k and 1M ETH it adds less than a day (about 16 against 15 and a half days, and about 21 and a half against 21). A million honest registrations would cost about 212 ETH at 0.0002 ETH, against 512 ETH at 0.0005 ETH.
- **If validators will pay only 0.03 ETH, no fee meets a one-day target against 100k ETH, and none meets a one-week target against 1M ETH.** The shortest window against 100k ETH is almost 2 days, at 0.003 ETH. Against 1M ETH the lockout with spam sets the window at low fees: about 24 days with no fee and almost 23 at 0.0005 ETH. The shortest is about 17 days, at 0.003 ETH; higher fees make the lockout cheaper and the window longer again.
- **If validators will pay 0.8 ETH, larger fees help.** At 0.1 ETH, the largest fee scanned, the window falls to about 80 minutes against 100k ETH and about 14 hours against 1M ETH, because the rebuild then costs far more and the lockout is still expensive. A one-day target against 1M ETH needs 0.05 to 0.1 ETH.

Honest validators pay for this protection. Without an attack, a million registrations cost about 11 ETH in gas alone. Each 0.0001 ETH of fee adds about 100 ETH, so a fee of 0.0002 ETH brings the total to about 212 ETH, the EIP's 0.0005 ETH to about 512 ETH, 0.0007 ETH, the lowest fee that meets a one-week target against 100k ETH, to about 712 ETH, and 0.007 ETH, the fee with the shortest window at a 0.06 ETH spending limit, to about 7k ETH. Fees below 0.0005 ETH cost days of lead time against 100k ETH: the window is about 13 and a half days from 0.00001 to 0.00005 ETH, about 12 at 0.0002 ETH and 11 at 0.0003 ETH, against about 7 and a half at 0.0005 ETH, while the total rises from about 22 to 512 ETH. The figure below plots each fee's window against this total cost. [Cost by fee](tables/fee_cost.md) · [Honest costs](tables/honest_cost.md)

![Exposure window against the total paid by honest validators, one point per constant fee](figures/fee_tradeoff.png)

*Central demand. Each point is one constant fee; the leftmost point is a zero fee, the circles mark the EIP's 0.0005 ETH and the squares 0.0002 ETH. Moving right, validators pay more. For a 0.06 ETH spending limit, the window stops shrinking at about 7k ETH of total cost; paying more makes it longer again. For 0.8 ETH it keeps shrinking up to the largest fee scanned.*

## Which assumptions matter most?

**Validator willingness to pay.** It determines how long every lockout lasts, and so every dynamic-fee window and the windows against the largest attackers. Each spending limit is a validator's lost rewards on ejection: 0.0317 ETH for a 32 ETH validator with today's queues, 0.059 ETH for the same validator when 20,000 ejected validators re-enter at once, and 0.783 ETH for the mean 0x02 validator (790 ETH) with today's queues. The dynamic fee's window at 1M ETH runs from more than three weeks at 0.03 ETH to less than 18 hours at 0.8 ETH. It does not change the constant fee's windows up to 200k ETH, or gas-only's up to 150k ETH, in any demand case, because the rebuild sets them. Validators who do not watch, or whose staking tooling caps fees near normal levels, would pay less, which would make lockouts longer. The model gives every validator the same limit and holds it fixed, although it should rise as the deadline nears. [Scenario inputs](../inputs/scenarios.json)

**Network demand.** At low demand the base fee sits at its floor and block space is nearly free. This makes gas-only worse (about 17 and a half days at 10k ETH, against 13 and a half) but changes the constant fee little against small budgets (about 21 against 18 hours at 10k ETH). Low demand also leaves room under the state target before activation without raising the base fee (about 520 records per block at the floor), so the attacker can prepare more records cheaply and the windows against the largest budgets are longer (about 22 against 21 days at 1M ETH under the constant fee, and about 25 against 23 under gas-only). Demand elasticity from 0.1 to 1.0 moves the central constant-fee window at 100k ETH between about 7 and 9 days, and gas-only's at 10k ETH between about 13 and 15 days. [Elasticity](tables/elasticity.md)

**Pre-spam capacity.** The attacker chooses the base fee it holds before activation, and with it how many records it can prepare next to ordinary demand. At central demand, blocks at the settled base fee already sit at the gas target on execution gas, so at that base fee there is no room at all: the spam's own execution gas would push the base fee up. Holding the base fee slightly higher crowds out enough ordinary demand to make room: about 0.016 gwei, at negligible cost, fits 368 records per block (80 million over 30 days, almost 11 days of drain), 10 gwei fits 780 (about 23 days) and 1,000 gwei 924 (about 27 days), against a hard ceiling of about 1,021, the 100M state target over the 97,920 state gas of a new slot. The attacker pays gas on every record at that base fee (about 0.0013 ETH per record at 10 gwei), and honest validators that register before activation pay it too. The search picks the best level for each attack: the constant fee's attacker holds about 0.006 gwei at 10k ETH, 0.04 gwei at 100k ETH and 4 to 10 gwei from 300k ETH, while gas-only's, which pays no fee, already holds 0.25 gwei at 10k ETH. This choice sets gas-only's windows at every budget, the constant fee's from about 150k ETH and both against the largest attackers. A cap of 368 records per block would limit every window that reuses prepared records to about 11 days, the time those records take to drain; letting the attacker choose roughly doubles the constant fee's and gas-only's windows at 1M ETH. [Pre-spam capacity](tables/pre_spam.md) · [Attacks](tables/attacks.md)

**Time between deployment and activation.** We assume 30 days. The records the attacker can prepare grow with this period, and where they set the window (gas-only at every budget, and the constant fee from about 150k ETH), the window grows with it. Against 1M ETH at a 0.06 ETH spending limit, the constant fee's window is about 7 and a half days with one week of pre-registration, about 11 with two weeks, about 21 with 30 days and about 31 with two months; gas-only's reaches about 40 and a half. With a week, the constant fee's window at 0.8 ETH falls from almost 17 days to about 4. The dynamic fee does not depend on the period. The constant fee's windows against small budgets would not be affected either, because its attacker runs out of budget before it runs out of prepared records. [Pre-registration](#how-long-should-registration-be-open-before-activation)

## Model checks and scope

- **Gas.** Measured on the `hegota-devnet-1` contract and the standalone leanXMSS verifier it calls, in the execution-specs EVM under Glamsterdam rules, with registrations signed by the lean-xmss reference signer. The EVM tests check that both kinds of request are accepted, and that a bad signature, a short fee, a registration with the consolidation prefix and a missing verifier are rejected. The gas figures in the EIP text still describe the earlier 2,064-byte contract, so there is no external cross-check yet.
- **Demand.** The block model's demand comes from our [Glamsterdam fee-market simulation](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957), and its settled state matches the simulator.
- **Tests.** The queue recursion, lockout formula, window search and dynamic fee are unit-tested. The dynamic fee is checked against the contract.

We searched one family of attacks (raise the base fee to one level and keep it there, with one choice of filler and one pre-activation base fee per run), so the windows show what a capable attacker can do, not a proven worst case. An attacker that mixes strategies could do somewhat better. We follow each attack for at most 90 days, the longest period between activation and the deadline; no window reaches that cap, and the longest is 68 days (a 0.02 ETH fee at high demand against 1M ETH, with a 0.03 ETH spending limit). The model assumes builders and the community do not intervene. Honest consolidations share the queue with registrations; we count them among the million honest requests. Other reasons to charge a fee, such as state growth or consensus-layer load, are out of scope. [Model and limitations](../MODEL.md)

## Reproducing the results

From the repository root, with the committed inputs (about 7 minutes):

```bash
bash run_all.sh
```

`bash run_all.sh --all` also regenerates the inputs. It downloads the pinned sources (an execution-specs snapshot carrying the `hegota-devnet-1` contracts, the lean-xmss reference signer, two earlier EIP-8483 revisions from ethereum/EIPs for the dynamic-fee comparison, and the Glamsterdam simulator run `20260907T122124Z`, about 400 MB), checks their hashes, and queries a public beacon node. [Run script](../run_all.sh) · [Inputs](../inputs/README.md)
