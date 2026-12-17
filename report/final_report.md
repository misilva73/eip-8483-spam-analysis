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

**The constant fee shortens the lead time validators need against attackers with up to about 300k ETH, but not against larger ones.** In the central scenario, a validator willing to spend up to 0.06 ETH needs about **18 hours** of lead time against a 10k ETH attacker and **almost 7 days** against 100k ETH. Under gas-only, the same validator would need **more than 8 days** and **almost 9 days**. The difference comes from an attack that the contract makes cheap, in which the attacker rebuilds the queue slowly, block after block, by writing spam over old queue records. The cheapest spam is a consolidation of 128 zero bytes, which needs no signature. Charging a fee on every spam record makes this attack expensive, but it is still the constant fee's worst attack up to 300k ETH. From 500k ETH, the constant fee and gas-only both give **almost 11 days**. There the attacker locks validators out and, during the lockout, rewrites the records it prepared before activation, so the window is set by how many records it could prepare, not by the fee.

## How much lead time does a validator need?

The **exposure window** is the longest registration delay an attacker with a given budget can cause. If the window is two days and the deadline is noon on a Friday, a validator that starts registering before noon on Wednesday is safe.

The table below shows the exposure windows for a validator spending limit of 0.06 ETH. [All demand cases](tables/windows.md) · [Other spending limits](tables/windows_by_CH.md)

| Network demand | Policy | 10,000 ETH | 100,000 ETH | 500,000 ETH | 1,000,000 ETH |
| --- | --- | ---: | ---: | ---: | ---: |
| Central | Constant fee (EIP) | 18h14min | 6d23h | 10d18h | 10d18h |
| | Gas only | 8d10h | 8d22h | 10d18h | 10d18h |
| | Dynamic fee | 2h34min | 1d2h | 5d10h | 10d20h |
| Low (base fee at its floor) | Constant fee (EIP) | 21h27min | 8d17h | 11d8h | 15d6h |
| | Gas only | 12d13h | 12d21h | 15d6h | 15d6h |
| | Dynamic fee | 2h21min | 23h48min | 4d23h | 9d22h |
| High | Constant fee (EIP) | 11h26min | 4d18h | 10d19h | 10d19h |
| | Gas only | 6d11h | 8d10h | 10d19h | 10d19h |
| | Dynamic fee | 3h11min | 1d8h | 6d15h | 13d6h |

![Exposure window by attacker budget for each policy, one panel per validator spending limit](figures/delta_vs_budget.png)

*Lines are central demand; shaded bands span the low and high demand cases. Dashed lines mark one hour, one day and one week.*

Under the constant fee, a one-day target holds in every demand case only up to 10k ETH: about 18 hours in the central case, 21 hours at low demand and 11 hours at high demand. At central demand it already fails at 15k ETH (just over a day). Up to 100k ETH the rebuild sets these windows, so they are the same for all three spending limits. A one-week target holds up to 100k ETH at central demand, 70k ETH at low demand (about 6 days) and 300k ETH at high demand (almost 7 days). With a 0.8 ETH spending limit, the constant fee's window stays under 8 days at every budget in the central case. At a 0.06 ETH spending limit, gas-only misses a one-week target everywhere except at high demand against 10k ETH (about 6 and a half days).

**How many validators would miss the deadline?** An attacker gets the most out of an attack by timing it to end at the deadline. Then every validator that starts registering within the last exposure window misses the deadline. Validators that start earlier have time to wait the attack out.

The count therefore depends on how many validators register near the deadline. Suppose half of the million validators register before activation and the other half spread evenly over the 90 days after it. That is about 0.8 registrations per block. In this case:

- **Constant fee:** a 10k ETH attacker's 18-hour window catches about **4,200 validators**, and a 100k ETH attacker's window of almost 7 days about **38,700**.
- **Gas-only:** the window of more than 8 days at 10k ETH catches about **46,800**.
- **Largest budgets:** at 1M ETH, both policies' window of almost 11 days catches about **59,800**.
- **Late rush:** if 10% of validators instead register in the final day, the constant fee's 18-hour window at 10k ETH catches about **76,000**, and gas-only's window, longer than the rush, about **309,000**.

[Misses](tables/misses.md)

## What sets the delay?

We consider four attacks. The first targets the period before activation, and the other three run in the hours or days before the deadline. Three of them put spam ahead of validators in the queue, and one prices validators out:

- **Pre-activation backlog.** The attacker fills the queue before activation, so that it is still full at the deadline. Block space rules this out under every policy. A backlog that survives to the deadline needs 3,072 spam entries per block for 30 days, but only about 368 fit under the state target next to ordinary demand, a factor of 8 short. Even that much spam drains within about 11 days of activation, so a validator that registers before activation is processed by then. Under the constant fee, filling that room for the whole month would cost about 40k ETH in fees. [Feasibility](tables/pre_activation.md)
- **Burst.** Shortly before the deadline, the attacker fills whole blocks with spam. Each block adds more spam than the 1,024 registrations drained per block, so the queue jumps. But the base fee climbs 12.5% per full block, so each extra block costs more than the last. It sets no window in the budget range we consider: every budget here buys a longer rebuild or lockout.
- **Rebuild.** The attacker adds spam faster than the queue drains, while keeping blocks at the gas target so the base fee stops rising. The queue grows for days. This is the worst attack under the constant fee up to 300k ETH and under gas-only up to 200k ETH.
- **Lockout.** The attacker fills blocks with its own transactions until registering costs more than validators will pay, and keeps the base fee there. Validators have to wait until the attack ends. This is the dynamic fee's worst attack at every budget. Under the constant fee from 500k ETH, and under gas-only from 300k ETH, the attacker also writes spam during the lockout, so the queue keeps growing while validators are locked out. That spam reuses the records the attacker wrote before activation, so the attack is limited by how many of them fit under the state target: about 80 million, which take almost **11 days** to drain at 1,024 per block.

We search over how high the attacker pushes the base fee, when it stops and where it writes its spam, and report the attack that causes the longest delay.

![Base fee and spam queue for the best attack with 100k ETH under each policy](figures/attack_paths.png)

*Best attack with 100k ETH, central demand, 0.06 ETH spending limit. The constant fee's rebuild holds 10 gwei for almost 4 days, until it has reused every record it prepared, and leaves a queue of almost 7 days. The dynamic fee locks validators out at 163 gwei for about a day. Gas-only holds 97 gwei for almost 2 days while its queue grows to almost 9 days.*

**How the rebuild works.** The rebuild relies on four details of the registration contract ([gas measurements](tables/gas.md)):

1. **Spam needs no signature.** A consolidation carries no proof of possession, and the contract checks neither of its public keys, only that 32 of its bytes are zero. The cheapest request is therefore a consolidation of 128 zero bytes. Of the five storage slots its record takes, only the one holding the sender's address is non-zero.
2. **Queue slots are reused.** Records are not cleared after they are dequeued, and when the queue empties its pointers reset to zero. A later request overwrites an old record instead of creating new storage, so it pays no state gas.
3. **Rewriting an identical record is almost free.** If a request is identical to the record already stored in its slot, the storage writes change nothing and cost almost no gas.
4. **One request can be replayed.** A relay contract stores one request and calls the registration contract with it repeatedly, up to 767 times per transaction. The transaction base cost is then paid once per transaction instead of once per request.

The attacker combines them in three phases:

- **Prepare, before activation.** Right after deployment, the attacker sends millions of copies of the zero consolidation. They fill the low queue positions with identical records. This is the costly phase: each copy creates one new storage slot and, under the constant fee, pays the fee.
- **Wait, after activation.** The network drains these records over up to about 11 days and discards them as invalid, but they stay in storage. Near the deadline, honest validators register less than once per block on average, so the queue empties almost every block and new requests start again at position 0.
- **Rebuild, near the deadline.** The attacker replays the same spam request many times per block. The requests fill the queue from position 0 upward, over the attacker's own identical records, so they cost almost nothing to store. The attacker does not need to hit exact positions, because every position in the prepared range holds the same record. Honest requests that land in that range are few (under 1%) and only make the attacker's writes slightly dearer.

Each spam request in the rebuild costs **22k gas** under the constant fee (13k under gas-only), compared with 72k over an honest validator's old record. Honest validators never get this saving, because their requests always differ from the record they overwrite. At the 100M gas target, a block holds about 4,580 of these spam requests, more than four times the 1,024 drained per block. The attacker can therefore grow the queue quickly while blocks stay at the target, without raising the base fee.

Under gas-only the rebuild is limited mainly by how many records fit under the state target before activation, about 80 million. Gas-only's windows therefore hardly depend on the budget (more than 8 days at 10k ETH and almost 9 at 100k ETH), but they do depend on how long the contract is live before activation (see [How long should registration be open before activation?](#how-long-should-registration-be-open-before-activation)). Under the constant fee, every reused record pays the fee twice, once when it is first written and once when it is reused. That is about 1 ETH for every thousand spam records, which makes the rebuild expensive but still the cheapest way to cause a long delay up to 300k ETH. From about 100k ETH, the constant fee's rebuild also runs out of prepared records, so its window grows by less than a day up to 300k ETH. Under the dynamic fee, more than 512 requests in a block multiply the fee by $e^{1/17}$ each, so the rebuild cannot run at all.

## How long should registration be open before activation?

The attacker prepares its spam between deployment and activation, so the longer the contract is live before activation, the more records it can prepare. At about 368 records per block under the state target, every extra day of pre-registration adds about 2.6 million records, which take about 8 and a half hours to drain at 1,024 per block. We varied this period from one week to two months against the largest attacker we consider, 1M ETH, and kept the 90 days from activation to the deadline.

The table shows the exposure windows at central demand. [Other demand cases](tables/pre_registration_by_demand.md) · [Attacks](tables/pre_registration_attacks.md) · [All spending limits](tables/pre_registration.md)

| Spending limit | Policy | 7 days | 14 days | 21 days | 30 days | 45 days | 60 days |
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

*Attacker budget 1M ETH. Lines are central demand; shaded bands span the low and high demand cases. The vertical line marks the 30 days assumed everywhere else. At 0.06 ETH the constant fee and gas-only lines overlap.*

- **Wherever prepared spam sets the window, the window grows in proportion to the pre-registration period.** The attacker uses every record it prepared, and the window is the time they take to drain: about 2 and a half days per week of pre-registration. At a 0.8 ETH spending limit this holds over the whole range: the constant fee's window rises from about 2 days with one week of pre-registration to almost 8 days with 30 days and almost 16 days with two months; gas-only's from about 2 and a half to about 18 days. At 0.06 ETH it holds from about 3 weeks: both policies go from about 7 and a half days at 21 days to almost 11 at 30, about 16 at 45 and about 21 and a half at 60.
- **Below that, the lockout sets the window and the period does not matter.** With less than about 3 weeks of pre-registration at 0.06 ETH, or less than about 45 days at 0.03 ETH, the attacker gets a longer delay by locking validators out and spamming over honest records, which it does not need to prepare. The constant fee and gas-only then give about 7 and a half days at 0.06 ETH and 15 to 16 days at 0.03 ETH whatever the period. Shortening pre-registration below about 3 weeks therefore buys nothing against a 1M ETH attacker unless validators will pay a lot.
- **The dynamic fee does not depend on the period at all**, because its attacker does not spam. At 0.06 ETH it is therefore worse than the constant fee with less than 30 days of pre-registration (almost 11 days against about 7 and a half) and better with more (almost 11 days against about 21 and a half at two months).
- **Low demand leaves more room for pre-spam**, so the period matters more there. At 0.06 ETH, gas-only's window at low demand runs from almost 7 days with one week of pre-registration to about 30 and a half days with two months. The constant fee stops at about 22 and a half days from 45 days, where the attacker can no longer pay the fee on every record it could prepare.

The pre-activation backlog stays out of reach across the range: even with two months of pre-registration, a backlog still full at the deadline needs 1,536 spam entries per block, more than four times the 368 that fit under the state target.

## Constant versus dynamic fee

The dynamic fee blocks the rebuild, and its burst lasts a single block. However, it is more exposed to the lockout. Its honest registrations use more gas (368k against 257k after activation), because they also re-create a per-block counter slot. So a lower base fee prices validators out: 163 gwei rather than 231 gwei at a 0.06 ETH spending limit. Which effect wins depends on how much validators will pay and on the attacker's budget:

- At 0.06 ETH, the dynamic fee is shorter up to 500k ETH: about 2 and a half hours against about 18 hours at 10k ETH, about a day against almost 7 days at 100k ETH, and about 5 and a half against almost 11 days at 500k ETH. At 1M ETH both give almost 11 days.
- At 0.8 ETH, the dynamic fee is far shorter (less than 18 hours against almost 8 days at 1M ETH). The lockout needs about 2,200 gwei, and the constant fee still allows the rebuild.
- At 0.03 ETH, both lock validators out cheaply against large budgets, and the dynamic fee is worse from 500k ETH: about half a day longer at 500k ETH, where both give about 11 days, and more than three weeks against almost 16 days at 1M ETH. Against smaller budgets it is still shorter (just over 2 days against almost 7 at 100k ETH).

![Exposure window under the constant and dynamic fees for each validator spending limit, at 100k and 1M ETH](figures/constant_vs_dynamic.png)

*Central demand. The dashed line marks one day. At 100k ETH the dynamic fee gives shorter windows at every spending limit. At 1M ETH it is shorter only at 0.8 ETH, about the same at 0.06 ETH and longer at 0.03 ETH.*

The dynamic fee also costs validators less: about 260 ETH for a million registrations, against 512 ETH, because the fee falls to 1 wei after activation. Gas-only would cost about 11 ETH. [Honest costs](tables/honest_cost.md)

## Is 0.0005 ETH the right constant fee?

Raising the fee has two opposite effects. Every spam record pays the fee, so a higher fee makes spam-based attacks (the burst and the rebuild) more expensive. But honest validators pay the fee too. The more of their spending limit goes to the fee, the less is left for gas, so a smaller rise in the base fee is enough to price them out. This makes the lockout cheaper. At low fees the first effect dominates and the window shrinks as the fee rises; at high fees the second effect takes over and the window grows again. [Fee scan](tables/fee_best.md) · [Fees meeting each target](tables/fee_choice.md)

![Exposure window against the constant fee for two budgets, one panel per spending limit](figures/delta_vs_fee.png)

- **At a 0.06 ETH spending limit, 0.0005 ETH meets a one-day target against 10k ETH but not against larger attackers.** Against 10k ETH, any fee from 0.0005 to 0.05 ETH meets it (about 18 hours at 0.0005 ETH), and lower fees do not (just over a day at 0.0003 ETH). Against 100k ETH, a one-day target needs 0.005 to 0.01 ETH. The shortest window there comes at 0.007 ETH, about 20 hours against almost 7 days at 0.0005 ETH, and a one-week target holds from 0.0005 to 0.05 ETH. Against 1M ETH, no fee meets even a one-week target: the shortest window is about 8 and a half days, at 0.007 ETH, against almost 11 days at 0.0005 ETH. No fee meets a one-hour target against 100k or 1M ETH.
- **A fee of 0.0002 ETH gives longer windows than 0.0005 ETH against smaller attackers, and about the same against larger ones.** At central demand it gives almost 2 days against about 18 hours at 10k ETH, and about 7 and a half against almost 7 days at 100k ETH. From 500k ETH the two fees give about the same window (almost 11 days at the 0.06 ETH spending limit), because the limit on prepared records sets it. A million honest registrations would cost about 212 ETH at 0.0002 ETH, against 512 ETH at 0.0005 ETH.
- **If validators will pay only 0.03 ETH, no fee meets a one-day target against 100k ETH, and none meets a one-week target against 1M ETH.** The shortest window against 100k ETH is almost 2 days, at 0.003 ETH. Against 1M ETH the lockout sets the window, and the fee changes it little at low fees: about 15 days with no fee, almost 16 days at 0.0005 ETH and about 17 days at 0.003 ETH. Higher fees make the lockout cheaper and the window longer.
- **If validators will pay 0.8 ETH, larger fees help.** At 0.1 ETH, the largest fee scanned, the window falls to about 80 minutes against 100k ETH and about 14 hours against 1M ETH, because the rebuild then costs far more and the lockout is still expensive. A one-day target against 1M ETH needs 0.05 to 0.1 ETH.

Honest validators pay for this protection. Without an attack, a million registrations cost about 11 ETH in gas alone. Each 0.0001 ETH of fee adds about 100 ETH, so a fee of 0.0002 ETH brings the total to about 212 ETH, the EIP's 0.0005 ETH to about 512 ETH, and 0.007 ETH, the fee with the shortest window at a 0.06 ETH spending limit, to about 7k ETH. Fees below 0.0005 ETH buy little against 100k ETH: the window moves from about 7 and a half days at 0.00001 ETH to almost 7 days at 0.0005 ETH, while the total rises from about 22 to 512 ETH. At these fees the rebuild reuses every record the attacker prepared before activation, so the pre-spam cap, not the fee, sets the window. The figure below plots each fee's window against this total cost. [Cost by fee](tables/fee_cost.md) · [Honest costs](tables/honest_cost.md)

![Exposure window against the total paid by honest validators, one point per constant fee](figures/fee_tradeoff.png)

*Central demand. Each point is one constant fee; the leftmost point is a zero fee, the circles mark the EIP's 0.0005 ETH and the squares 0.0002 ETH. Moving right, validators pay more. For a 0.06 ETH spending limit, the window stops shrinking at about 7k ETH of total cost; paying more makes it longer again. For 0.8 ETH it keeps shrinking up to the largest fee scanned.*

## Which assumptions matter most?

**Validator willingness to pay.** It determines how long every lockout lasts, and so every dynamic-fee window and the windows against the largest attackers. Each spending limit is a validator's lost rewards on ejection: 0.0317 ETH for a 32 ETH validator with today's queues, 0.059 ETH for the same validator when 20,000 ejected validators re-enter at once, and 0.783 ETH for the mean 0x02 validator (790 ETH) with today's queues. The dynamic fee's window at 1M ETH runs from more than three weeks at 0.03 ETH to less than 18 hours at 0.8 ETH. It does not change the constant fee's windows up to 150k ETH, or gas-only's up to 70k ETH, because the rebuild sets them. Validators who do not watch, or whose staking tooling caps fees near normal levels, would pay less, which would make lockouts longer. The model gives every validator the same limit and holds it fixed, although it should rise as the deadline nears. [Scenario inputs](../inputs/scenarios.json)

**Network demand.** At low demand the base fee sits at its floor and block space is nearly free. This makes gas-only far worse (about 12 and a half days at 10k ETH) but changes the constant fee little against small budgets (about 21 against 18 hours at 10k ETH). Against the largest budgets, low demand leaves more room under the state target before activation, so the attacker can prepare more records and the windows are longer (about 15 against almost 11 days at 1M ETH under both the constant fee and gas-only). Demand elasticity from 0.1 to 1.0 moves the central constant-fee window at 100k ETH between about 7 and 8 days, and gas-only's at 10k ETH between about 8 and 10 and a half days. [Elasticity](tables/elasticity.md)

**Pre-spam capacity.** We cap pre-activation spam at the room left under the 100M state-gas target after ordinary users' state gas. In the central case that is about 368 records per block, or 80 million over the 30 days before activation, so the base fee does not rise. The attacker only pre-spams as many records as its attack will reuse, so the cap binds only for long attacks. It sets gas-only's windows, which hardly depend on the budget, and the constant fee's from about 100k ETH, where its rebuild reuses every prepared record. It also sets the windows of both against the largest attackers: from 500k ETH at the 0.06 ETH spending limit, the attacker locks validators out until its prepared records run out, and the window is the time 80 million records take to drain at 1,024 per block, almost 11 days. An attacker willing to raise the base fee before activation could pre-spam more and make these windows longer still.

**Time between deployment and activation.** We assume 30 days. The pre-spam cap grows in proportion to this period, and where the cap sets the window (gas-only at every budget, and the constant fee from about 100k ETH), the window grows with it. Against 1M ETH at a 0.06 ETH spending limit, the constant fee's window is about 7 and a half days with up to 3 weeks of pre-registration, almost 11 days with 30, and about 21 and a half days with two months. With a week, the window at 0.8 ETH falls to about 2 days. The dynamic fee does not depend on the period. The constant fee's windows up to about 70k ETH would not be affected either, because its attacker runs out of budget before it runs out of prepared records. [Pre-registration](#how-long-should-registration-be-open-before-activation)

## Model checks and scope

- **Gas.** Measured on the `hegota-devnet-1` contract and the standalone leanXMSS verifier it calls, in the execution-specs EVM under Glamsterdam rules, with registrations signed by the lean-xmss reference signer. The EVM tests check that both kinds of request are accepted, and that a bad signature, a short fee, a registration with the consolidation prefix and a missing verifier are rejected. The gas figures in the EIP text still describe the earlier 2,064-byte contract, so there is no external cross-check yet.
- **Demand.** The block model's demand comes from our [Glamsterdam fee-market simulation](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957), and its settled state matches the simulator.
- **Tests.** The queue recursion, lockout formula, window search and dynamic fee are unit-tested. The dynamic fee is checked against the contract.

We searched one family of attacks (raise the base fee to one level and keep it there, with one choice of filler per run), so the windows show what a capable attacker can do, not a proven worst case. An attacker that mixes strategies could do somewhat better. We follow each attack for at most 90 days, the longest period between activation and the deadline; no window reaches that cap, and the longest is 68 days (a 0.02 ETH fee at high demand against 1M ETH, with a 0.03 ETH spending limit). The model assumes builders and the community do not intervene. Honest consolidations share the queue with registrations; we count them among the million honest requests. Other reasons to charge a fee, such as state growth or consensus-layer load, are out of scope. [Model and limitations](../MODEL.md)

## Reproducing the results

From the repository root, with the committed inputs (about 7 minutes):

```bash
bash run_all.sh
```

`bash run_all.sh --all` also regenerates the inputs. It downloads the pinned sources (an execution-specs snapshot carrying the `hegota-devnet-1` contracts, the lean-xmss reference signer, two earlier EIP-8483 revisions from ethereum/EIPs for the dynamic-fee comparison, and the Glamsterdam simulator run `20260907T122124Z`, about 400 MB), checks their hashes, and queries a public beacon node. [Run script](../run_all.sh) · [Inputs](../inputs/README.md)
