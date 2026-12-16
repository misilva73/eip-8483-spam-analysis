# How much can spam delay EIP-8483 registrations?

*Final report · 16 December 2026*

EIP-8483 lets Ethereum validators register post-quantum keys ahead of a migration fork. Registrations wait in a first-in, first-out queue. The contract cannot tell spam from a real registration, so an attacker can make honest validators wait behind spam, or raise the cost of registering until they give up.

The analysis tracks three points in time:

- **Deployment.** The registration contract goes live and starts accepting registrations. Nothing leaves the queue yet.
- **Activation.** The EIP activates, and the network starts taking up to 1,024 registrations per block off the front of the queue.
- **Deadline.** The migration fork. Validators that have not registered by then could be ejected, although the ejection rule is still undecided.

We assume activation comes 30 days after deployment and the deadline 90 days after activation, and also test a shorter 30-day gap between activation and the deadline.

We analyse the contract planned for `hegota-devnet-1` ([sys-asm#62](https://github.com/ethereum/sys-asm/pull/62) at `bc5fa024`, which implements [EIPs#12927](https://github.com/ethereum/EIPs/pull/12927)). It takes two kinds of request into the same queue: a **registration** (2,394 bytes, with a leanXMSS proof of possession at any leaf, checked by a call to a standalone verifier) and a **consolidation** (128 bytes, with no proof of possession). Both pay a constant **0.0005 ETH**, before and after activation. We compare it with charging only gas and with the dynamic post-activation fee of an earlier revision.

**The constant fee shortens the lead time validators need, from about a week to a few hours.** Without it, validators would need to register earlier to stay safe. In the central scenario, a validator willing to spend up to 0.02 ETH needs about **2 hours** of lead time against a 1,000 ETH attacker and **9.2 hours** against 5,000 ETH. Under gas-only, the same validator would need **7.5 days** and **8.3 days**. The difference comes from an attack that the contract makes cheap, in which the attacker rebuilds the queue slowly, block after block, by writing spam over old queue records. The cheapest spam is a consolidation of 128 zero bytes, which needs no signature. Charging a fee on every spam record makes this attack expensive, but it is still the constant fee's worst attack.

## How much lead time does a validator need?

The **exposure window** is the longest registration delay an attacker with a given budget can cause. If the window is two hours and the deadline is noon, a validator that starts registering before 10 a.m. is safe.

The table below shows the exposure windows for a validator spending limit of 0.02 ETH. [All demand cases](tables/windows.md) · [Other spending limits](tables/windows_by_CH.md)

| Network demand | Policy | 100 ETH | 500 ETH | 1,000 ETH | 5,000 ETH |
| --- | --- | ---: | ---: | ---: | ---: |
| Central | Constant fee (EIP) | 15min | 1h12min | 2h | 9h13min |
| | Gas only | 5d3h | 7d7h | 7d13h | 8d7h |
| | Dynamic fee | 2min | 24min | 49min | 4h10min |
| Low (base fee at its floor) | Constant fee (EIP) | 19min | 1h23min | 2h44min | 11h |
| | Gas only | 11d7h | 11d20h | 12d2h | 12d9h |
| | Dynamic fee | 2min | 20min | 43min | 3h42min |
| High | Constant fee (EIP) | 14min | 49min | 1h25min | 6h14min |
| | Gas only | 1h51min | 8h56min | 18h | 3d17h |
| | Dynamic fee | 5min | 34min | 1h8min | 5h32min |

![Exposure window by attacker budget for each policy, one panel per validator spending limit](figures/delta_vs_budget.png)

*Lines are central demand; shaded bands span the low and high demand cases. Dashed lines mark one hour, one day and one week.*

Under the constant fee, a one-day target holds in every demand case and budget up to 5,000 ETH when validators will pay 0.02 or 0.2 ETH; the longest window is 11 hours, at low demand. With a 0.002 ETH spending limit, it holds up to 2,000 ETH in the central case (19.4 hours) and fails beyond: 29.1 hours at 3,000 ETH and 49 hours at 5,000 ETH. At high demand it already fails at 1,500 ETH (27.1 hours), so in every demand case it holds only up to about 1,000 ETH.

**How many validators would miss the deadline?** An attacker gets the most out of an attack by timing it to end at the deadline. Then every validator that starts registering within the last exposure window misses the deadline. Validators that start earlier have time to wait the attack out.

The count therefore depends on how many validators register near the deadline. Suppose half of the million validators register before activation and the other half spread evenly over the 90 days after it. That is about 0.8 registrations per block. In this case:

- **Constant fee:** a 1,000 ETH attacker's two-hour window catches about **460 validators**.
- **Gas-only:** the 7.5-day window catches about **42,000**.
- **Late rush:** if 10% of validators instead register in the final day, the constant fee's two-hour window catches about **8,400**, and gas-only's window, longer than the rush, about **303,000**.

[Misses](tables/misses.md)

## What sets the delay?

We consider four attacks. The first targets the period before activation, and the other three run in the hours or days before the deadline. Three of them put spam ahead of validators in the queue, and one prices validators out:

- **Pre-activation backlog.** The attacker fills the queue before activation, so that it is still full at the deadline. Block space rules this out under every policy. A backlog that survives to the deadline needs 3,072 spam entries per block for 30 days, but only about 368 fit under the state target next to ordinary demand, a factor of 8 short. Even that much spam drains within about 11 days of activation, so a validator that registers before activation is processed by then. Under the constant fee, filling that room for the whole month would cost about 40,000 ETH in fees. [Feasibility](tables/pre_activation.md)
- **Burst.** Shortly before the deadline, the attacker fills whole blocks with spam. Each block adds more spam than the 1,024 registrations drained per block, so the queue jumps. But the base fee climbs 12.5% per full block, so each extra block costs more than the last. It sets the constant-fee window between about 150 and 300 ETH.
- **Rebuild.** The attacker adds spam faster than the queue drains, while keeping blocks at the gas target so the base fee stops rising. The queue grows for hours or days. This is the worst attack under gas-only at every budget, and under the constant fee at 100 ETH and from about 500 ETH up.
- **Lockout.** The attacker fills blocks with its own transactions until registering costs more than validators will pay, and keeps the base fee there. Validators have to wait until the attack ends. This is the dynamic fee's worst attack, and the constant fee's when validators will pay only 0.002 ETH.

We search over how high the attacker pushes the base fee, when it stops and where it writes its spam, and report the attack that causes the longest delay.

![Base fee and spam queue for the best attack with 1,000 ETH under each policy](figures/attack_paths.png)

*Best attack with 1,000 ETH, central demand, 0.02 ETH spending limit. The constant fee's rebuild holds 6.3 gwei for about an hour and leaves a two-hour queue. The dynamic fee locks validators out at 54 gwei for under an hour. Gas-only holds 0.63 gwei for about three days while its queue grows to 7.5 days.*

**How the rebuild works.** The rebuild relies on four details of the registration contract ([gas measurements](tables/gas.md)):

1. **Spam needs no signature.** A consolidation carries no proof of possession, and the contract checks neither of its public keys, only that 32 of its bytes are zero. The cheapest request is therefore a consolidation of 128 zero bytes. Of the five storage slots its record takes, only the one holding the sender's address is non-zero.
2. **Queue slots are reused.** Records are not cleared after they are dequeued, and when the queue empties its pointers reset to zero. A later request overwrites an old record instead of creating new storage, so it pays no state gas.
3. **Rewriting an identical record is almost free.** If a request is identical to the record already stored in its slot, the storage writes change nothing and cost almost no gas.
4. **One request can be replayed.** A relay contract stores one request and calls the registration contract with it repeatedly, up to 767 times per transaction. The transaction base cost is then paid once per transaction instead of once per request.

The attacker combines them in three phases:

- **Prepare, before activation.** Right after deployment, the attacker sends millions of copies of the zero consolidation. They fill the low queue positions with identical records. This is the costly phase: each copy creates one new storage slot and, under the constant fee, pays the fee.
- **Wait, after activation.** The network drains these records over a few days and discards them as invalid, but they stay in storage. Near the deadline, honest validators register less than once per block on average, so the queue empties almost every block and new requests start again at position 0.
- **Rebuild, near the deadline.** The attacker replays the same spam request many times per block. The requests fill the queue from position 0 upward, over the attacker's own identical records, so they cost almost nothing to store. The attacker does not need to hit exact positions, because every position in the prepared range holds the same record. Honest requests that land in that range are few (under 1%) and only make the attacker's writes slightly dearer.

Each spam request in the rebuild costs **22k gas** under the constant fee (13k under gas-only), compared with 72k over an honest validator's old record. Honest validators never get this saving, because their requests always differ from the record they overwrite. At the 100M gas target, a block holds about 4,580 of these spam requests, more than four times the 1,024 drained per block. The attacker can therefore grow the queue quickly while blocks stay at the target, without raising the base fee.

Under gas-only the rebuild is limited only by how many records fit under the state target before activation, about 80 million. Gas-only's windows therefore depend on how long the contract is live before activation (see [Which assumptions matter most?](#which-assumptions-matter-most)). Under the constant fee, every reused record pays the fee twice, once when it is first written and once when it is reused. That is about 1 ETH for every thousand spam records, which makes the rebuild expensive but still the cheapest way to cause a long delay. Under the dynamic fee, more than 512 requests in a block multiply the fee by $e^{1/17}$ each, so the rebuild cannot run at all.

## What do consolidations cost?

Consolidations make spam cheaper. Without them, the attacker's cheapest spam would be a registration instead of a zero consolidation.

A spam registration needs a valid proof of possession, but they can still make it cheaper than an honest validator's registration:

- The attacker creates one leanXMSS key of its own and signs one registration with it.
- It then replays that same request as often as it likes. The contract never checks whether a signature has been used before.
- It sets every field it can to zero. One field, the key's public root, cannot be zero, so the record keeps one more non-zero storage slot than a zero consolidation. (We assume the attacker also spends about 2³² hashes searching for a key whose root ends in four zero bytes; otherwise it would keep two more.)

The spam registration is still about twice as expensive in gas as a zero consolidation:

- Every replay calls the leanXMSS verifier to check the signature.
- Each record has two non-zero storage slots instead of one, so it creates twice as much new state before activation.

| | Zero consolidation | Spam registration |
| --- | ---: | ---: |
| Gas per spam request over the attacker's own records | 22k | 42k |
| Spam requests per block under the state target before activation | 368 | 184 |

[Gas measurements](tables/gas.md)

We compare the constant fee with two alternatives, all at a fee of 0.0002 ETH, the lowest fee that keeps the window under a day against 5,000 ETH at central demand ([Is 0.0005 ETH the right constant fee?](#is-00005-eth-the-right-constant-fee)):

- **No consolidations.** The contract accepts only registrations, so all spam must be registrations.
- **Fee on consolidations only.** Registrations pay only gas, and consolidations pay 0.0002 ETH. The attacker spams with whichever request delays validators longer: free spam registrations or zero consolidations that pay the fee.

The table shows the exposure windows at central demand for a validator spending limit of 0.02 ETH. [All demand cases](tables/consolidations.md) · [Other spending limits](tables/consolidations_by_CH.md) · [Attacks](tables/consolidations_attacks.md)

| Scenario | 100 ETH | 500 ETH | 1,000 ETH | 5,000 ETH |
| --- | ---: | ---: | ---: | ---: |
| Constant fee | 38min | 2h16min | 4h19min | 21h |
| Constant fee, no consolidations | 25min | 52min | 1h33min | 6h58min |
| Fee on consolidations only | 3h59min | 19h | 28h | 50h |
| Gas only | 123h | 175h | 181h | 199h |

![Exposure window by attacker budget with and without consolidations, one panel per validator spending limit](figures/consolidations.png)

*Central demand. Dotted lines mark one hour, one day and one week. The fee on consolidations only gives the same windows as gas-only without consolidations, since free spam registrations set both.*

- **Without consolidations, the constant fee's window falls by about two thirds at central demand:** 1h33min against 4h19min at 1,000 ETH, and 6h58min against 21 hours at 5,000 ETH. That is shorter than the EIP's contract at 0.0005 ETH (9h13min), for 300 ETH less across a million registrations. Spam registrations double the gas of the rebuild, which stays the best attack, now with spam registrations held at about 5–6 gwei. At 5,000 ETH the cut is about half at low demand (13 against 26 hours) and at high demand (4.5 against 10 hours). At a 0.2 ETH spending limit the windows are the same as at 0.02 ETH. At 0.002 ETH the lockout sets both windows (38 hours at 5,000 ETH), and consolidations make no difference.
- **Charging the fee only on consolidations leaves the window much longer than charging it on every request.** The attacker simply spams with registrations instead, which then pay no fee. The window is 28 hours at 1,000 ETH and 50 hours at 5,000 ETH, so it misses a one-day target from between 700 and 1,000 ETH. At low demand it reaches 80 hours at 1,000 ETH. These windows do not depend on the fee, since the spam pays none. Only at high demand, where gas is dear, does the attacker turn to zero consolidations that pay the fee, and the window matches the constant fee (2h6min at 1,000 ETH in both). It is still far better than gas-only, because spam registrations cost twice the gas of zero consolidations and fill twice the state before activation.

What honest validators pay differs too. Wherever a request pays the 0.0002 ETH fee, the fee makes up almost all of its cost:

| Scenario | Registration, before activation | Registration, after activation | All 1,000,000 registrations | Consolidation |
| --- | ---: | ---: | ---: | ---: |
| Constant fee | 0.00022 ETH | 0.00021 ETH | 212 ETH | 0.00021 ETH |
| Constant fee, no consolidations | 0.00022 ETH | 0.00021 ETH | 212 ETH | not possible |
| Fee on consolidations only | 0.000016 ETH | 0.0000064 ETH | 11 ETH | 0.00021 ETH |
| Gas only | 0.000016 ETH | 0.0000064 ETH | 11 ETH | 0.0000049 ETH |

*Central demand, no attack. Gas is priced at the settled base fee plus a typical tip. The total assumes half of the validators register before activation. Consolidations are costed after activation. [Table](tables/consolidations_honest_cost.md)*

## Constant versus dynamic fee

The dynamic fee blocks the rebuild, and its burst lasts a single block. However, it is more exposed to the lockout. Its honest registrations use more gas (368k against 257k after activation), because they also re-create a per-block counter slot. So a lower base fee prices validators out: 54 gwei rather than 76 gwei at a 0.02 ETH spending limit. Even so, because the rebuild sets the constant fee's window, the dynamic fee gives shorter windows unless validators will pay very little:

- At 0.02 ETH, the dynamic fee is shorter at every budget: 2 against 15 minutes at 100 ETH, 49 minutes against 2.0 hours at 1,000 ETH, and 4.2 against 9.2 hours at 5,000 ETH.
- At 0.2 ETH, the dynamic fee is far shorter (20 minutes against 9.2 hours at 5,000 ETH). The lockout needs about 540 gwei, and the constant fee still allows the rebuild.
- At 0.002 ETH, both lock validators out cheaply, and the dynamic fee is slightly worse (53 against 49 hours at 5,000 ETH).

![Exposure window under the constant and dynamic fees for each validator spending limit, at 1,000 and 5,000 ETH](figures/constant_vs_dynamic.png)

*Central demand. The dashed line marks one day. The dynamic fee gives shorter windows unless validators will pay only 0.002 ETH, because only it rules out the rebuild.*

The dynamic fee also costs validators less: about 260 ETH for a million registrations, against 512 ETH, because the fee falls to 1 wei after activation. Gas-only would cost about 11 ETH. [Honest costs](tables/honest_cost.md)

## Is 0.0005 ETH the right constant fee?

Raising the fee has two opposite effects. Every spam record pays the fee, so a higher fee makes spam-based attacks (the burst and the rebuild) more expensive. But honest validators pay the fee too. The more of their spending limit goes to the fee, the less is left for gas, so a smaller rise in the base fee is enough to price them out. This makes the lockout cheaper. At low fees the first effect dominates and the window shrinks as the fee rises; at high fees the second effect takes over and the window grows again. [Fee scan](tables/fee_best.md) · [Fees meeting each target](tables/fee_choice.md)

![Exposure window against the constant fee for two budgets, one panel per spending limit](figures/delta_vs_fee.png)

- **At a 0.02 ETH spending limit, 0.0005 ETH meets a one-day target but sits below the best fee.** Any fee from 0.0002 to 0.015 ETH meets a one-day target at 5,000 ETH, while a zero fee (8.3 days) and 0.0001 ETH (38 hours) do not. The shortest window comes at 0.002 ETH: 3.2 hours against 9.2 hours at 0.0005 ETH (5,000 ETH, central demand). That would cost honest validators four times as much in fees. A one-hour target against 1,000 ETH needs 0.0015 to 0.007 ETH; at 0.0005 ETH the window is 2.0 hours. No fee meets a one-hour target against 5,000 ETH.
- **If validators will pay only 0.002 ETH, no fee meets a one-day target against 5,000 ETH.** The lockout dominates, and smaller fees help a little (38 hours at 0.00015 ETH against 49 hours).
- **If validators will pay 0.2 ETH, larger fees help.** The window falls to 16 minutes at 0.03 ETH, because the rebuild then costs far more and the lockout is still expensive.

Honest validators pay for this protection. Without an attack, a million registrations cost about 11 ETH in gas alone. Each 0.0001 ETH of fee adds about 100 ETH, so the EIP's 0.0005 ETH brings the total to about 512 ETH, and a fee of 0.002 ETH to about 2,000 ETH. The figure below plots each fee's window against this total cost. [Cost by fee](tables/fee_cost.md) · [Honest costs](tables/honest_cost.md)

![Exposure window against the total paid by honest validators, one point per constant fee](figures/fee_tradeoff.png)

*Central demand. Each point is one constant fee; the leftmost point is a zero fee, the circles mark the EIP's 0.0005 ETH and the squares 0.0002 ETH. Moving right, validators pay more. For a 0.02 ETH spending limit, the window stops shrinking at about 2,000 ETH of total cost; paying more makes it longer again.*

## Which assumptions matter most?

**Validator willingness to pay.** It determines how long every lockout lasts. The central 0.02 ETH reflects an estimated ejection and re-entry cost of 0.013–0.06 ETH for a 32 ETH validator. The model gives every validator the same limit and holds it fixed, although it should rise as the deadline nears. [Scenario inputs](../inputs/scenarios.json)

**Network demand.** At low demand the base fee sits at its floor and block space is nearly free. This makes gas-only far worse (11 days at 100 ETH) but changes the constant fee little. Demand elasticity from 0.1 to 1.0 moves the central constant-fee window at 5,000 ETH between 9.2 and 11 hours, and gas-only's between 199 and 246 hours. [Elasticity](tables/elasticity.md)

**Pre-spam capacity.** We cap pre-activation spam at the room left under the 100M state-gas target after ordinary users' state gas. In the central case that is about 368 records per block, or 80 million over the 30 days before activation, so the base fee does not rise. The attacker only pre-spams as many records as its attack will reuse, so the cap binds only for long rebuilds. It sets gas-only's windows: there the budget hardly matters, and a 1,000 ETH attacker spends only about 660 ETH. An attacker willing to raise the base fee before activation could pre-spam more and make gas-only's windows longer still.

**Time between deployment and activation.** We assume 30 days. The pre-spam cap grows with this period. Where the cap sets gas-only's windows, a longer period would give longer windows and a shorter one shorter windows. The constant and dynamic fees would not be affected, because their attacker runs out of budget long before it runs out of prepared records.

## Model checks and scope

- **Gas.** Measured on the `hegota-devnet-1` contract and the standalone leanXMSS verifier it calls, in the execution-specs EVM under Glamsterdam rules, with registrations signed by the lean-xmss reference signer. The EVM tests check that both kinds of request, and the spam registration of the scenario without consolidations, are accepted, and that a bad signature, a short fee, a registration with the consolidation prefix and a missing verifier are rejected. The gas figures in the EIP text still describe the earlier 2,064-byte contract, so there is no external cross-check yet.
- **Demand.** The block model's demand comes from our [Glamsterdam fee-market simulation](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957), and its settled state matches the simulator.
- **Tests.** The queue recursion, lockout formula, window search and dynamic fee are unit-tested. The dynamic fee is checked against the contract.

We searched one family of attacks (raise the base fee to one level and keep it there, with one choice of filler per run), so the windows show what a capable attacker can do, not a proven worst case. An attacker that mixes strategies could do somewhat better. The model assumes builders and the community do not intervene. Honest consolidations share the queue with registrations; we count them among the million honest requests. Other reasons to charge a fee, such as state growth or consensus-layer load, are out of scope. [Model and limitations](../MODEL.md)

## Reproducing the results

From the repository root, with the committed inputs (about 6 minutes):

```bash
bash run_all.sh
```

`bash run_all.sh --all` also regenerates the inputs. It downloads the pinned sources (an execution-specs snapshot carrying the `hegota-devnet-1` contracts, the lean-xmss reference signer, two earlier EIP-8483 revisions from ethereum/EIPs for the dynamic-fee comparison, and the Glamsterdam simulator run `20260907T122124Z`, about 400 MB), checks their hashes, and queries a public beacon node. [Run script](../run_all.sh) · [Inputs](../inputs/README.md)
