# How much can spam delay EIP-8483 registrations?

*Final report · 15 December 2026*

EIP-8483 lets Ethereum validators register post-quantum keys ahead of a migration fork. Registrations wait in a first-in, first-out queue. The contract cannot tell spam from a real registration, so an attacker can make honest validators wait behind spam, or raise the cost of registering until they give up.

The analysis tracks three points in time:

- **Deployment.** The registration contract goes live and starts accepting registrations. Nothing leaves the queue yet.
- **Activation.** The EIP activates, and the network starts taking up to 1,024 registrations per block off the front of the queue.
- **Deadline.** The migration fork. Validators that have not registered by then could be ejected, although the ejection rule is still undecided.

We assume activation comes 30 days after deployment and the deadline 90 days after activation, and also test a shorter 30-day gap between activation and the deadline.

The EIP charges a constant **0.0005 ETH** per registration, before and after activation ([EIPs `b65a019`](https://github.com/ethereum/EIPs/blob/b65a019600003b4dd7e8a4b39bc7961f7edecd95/EIPS/eip-8483.md)). We compare it with charging only gas and with the dynamic post-activation fee of the earlier revision.

**The constant fee shortens the lead time validators need, from about a day to about an hour.** Without it, validators would need to register earlier to stay safe. In the central scenario, a validator willing to spend up to 0.02 ETH needs about **1 hour** of lead time against a 1,000 ETH attacker and **4.2 hours** against 5,000 ETH. Under gas-only, the same validator would need **28 hours** and **50 hours**. The difference comes from an attack that the contract makes cheap, in which the attacker rebuilds the queue slowly, block after block, by writing spam over old queue records. Charging a fee on every spam record makes this attack expensive.

## How much lead time does a validator need?

The **exposure window** is the longest registration delay an attacker with a given budget can cause. If the window is two hours and the deadline is noon, a validator that starts registering before 10 a.m. is safe.

The table below shows the exposure windows in hours for a validator spending limit of 0.02 ETH. [All demand cases](tables/windows.md) · [Other spending limits](tables/windows_by_CH.md)

| Network demand | Policy | 100 ETH | 500 ETH | 1,000 ETH | 5,000 ETH |
| --- | --- | ---: | ---: | ---: | ---: |
| Central | Constant fee (EIP) | 0.19 | 0.65 | 1.0 | 4.2 |
| | Gas only | 4.0 | 19 | 28 | 50 |
| | Dynamic fee | 0.04 | 0.40 | 0.82 | 4.2 |
| Low (base fee at its floor) | Constant fee (EIP) | 0.24 | 1.1 | 1.7 | 6.0 |
| | Gas only | 51 | 77 | 81 | 93 |
| | Dynamic fee | 0.03 | 0.34 | 0.72 | 3.7 |
| High | Constant fee (EIP) | 0.15 | 0.46 | 0.86 | 4.1 |
| | Gas only | 0.35 | 0.73 | 1.2 | 5.9 |
| | Dynamic fee | 0.08 | 0.57 | 1.1 | 5.6 |

![Exposure window by attacker budget for each policy, one panel per validator spending limit](figures/delta_vs_budget.png)

*Lines are central demand; shaded bands span the low and high demand cases. Dashed lines mark one hour, one day and one week.*

Under the constant fee, a one-day target holds in every demand case and budget up to 5,000 ETH when validators will pay 0.02 or 0.2 ETH. With a 0.002 ETH spending limit, it holds up to about 1,000 ETH and fails beyond: 9.8 hours at 1,000 ETH and 49 hours at 5,000 ETH in the central case.

**How many validators would miss the deadline?** An attacker gets the most out of an attack by timing it to end at the deadline. Then every validator that starts registering within the last exposure window misses the deadline. Validators that start earlier have time to wait the attack out.

The count therefore depends on how many validators register near the deadline. Suppose half of the million validators register before activation and the other half spread evenly over the 90 days after it. That is about 0.8 registrations per block. In this case:

- **Constant fee:** a 1,000 ETH attacker's one-hour window catches about **240 validators**.
- **Gas-only:** the 28-hour window catches about **6,600**.
- **Late rush:** if 10% of validators instead register in the final day, the constant fee's one-hour window catches about **4,400**, and gas-only's 28-hour window about **106,000**.

[Misses](tables/misses.md)

## What sets the delay?

We consider four attacks. The first targets the period before activation, and the other three run in the hours or days before the deadline. Three of them put spam ahead of validators in the queue, and one prices validators out:

- **Pre-activation backlog.** The attacker fills the queue before activation, so that it is still full at the deadline. Block space rules this out under every policy. A backlog that survives to the deadline needs 3,072 spam entries per block for 30 days, but only about 184 fit under the state target next to ordinary demand, a factor of 17 short. A validator that registers before activation is therefore processed within about a week of activation. [Feasibility](tables/pre_activation.md)
- **Burst.** Shortly before the deadline, the attacker fills whole blocks with spam. Each block adds more spam than the 1,024 registrations drained per block, so the queue jumps. But the base fee climbs 12.5% per full block, so each extra block costs more than the last. It sets the constant-fee window below about 300 ETH.
- **Rebuild.** The attacker adds spam a little faster than the queue drains, while keeping blocks at the gas target so the base fee does not rise. The queue grows slowly for hours or days. This is gas-only's worst attack.
- **Lockout.** The attacker fills blocks with its own transactions until registering costs more than validators will pay, and keeps the base fee there. Validators have to wait until the attack ends. Under the constant fee the attacker also fills those blocks with spam, so a queue builds behind the lockout. This sets the window from about 500 ETH up.

We search over how high the attacker pushes the base fee, when it stops and where it writes its spam, and report the attack that causes the longest delay.

![Base fee and spam queue for the best attack with 1,000 ETH under each policy](figures/attack_paths.png)

*Best attack with 1,000 ETH, central demand, 0.02 ETH spending limit. The fee policies ramp to about 54–75 gwei and lock validators out for under an hour. Gas-only holds 0.6 gwei for about five days while its queue grows to 28 hours.*

**How the rebuild works.** The rebuild relies on three details of the registration contract ([gas measurements](tables/gas.md)):

1. **Queue slots are reused.** Records are not cleared after they are dequeued, and when the queue empties its pointers reset to zero. A later request overwrites an old record instead of creating new storage, so it pays no state gas.
2. **Rewriting an identical record is almost free.** If a request is identical to the record already stored in its slot, the storage writes change nothing and cost almost no gas.
3. **One request can be replayed.** A relay contract stores one request and calls the registration contract with it repeatedly, up to 396 times per transaction. The calldata floor is then paid once per transaction instead of once per request.

The attacker combines them in three phases:

- **Prepare, before activation.** Right after deployment, the attacker sends millions of copies of one spam request. They fill the low queue positions with identical records. This is the costly phase: each copy creates new storage and, under the constant fee, pays the fee.
- **Wait, after activation.** The network drains these records over a few days and discards them as invalid, but they stay in storage. Near the deadline, honest validators register less than once per block on average, so the queue empties almost every block and new requests start again at position 0.
- **Rebuild, near the deadline.** The attacker replays the same spam request many times per block. The requests fill the queue from position 0 upward, over the attacker's own identical records, so they cost almost nothing to store. The attacker does not need to hit exact positions, because every position in the prepared range holds the same record. Honest requests that land in that range are few (about 1%) and only make the attacker's writes slightly dearer.

Each spam request in the rebuild costs **42k gas** under the constant fee (33k under gas-only), compared with 92k over an honest validator's old record. Honest validators never get this saving, because their requests always differ from the record they overwrite. At the 100M gas target, a block holds about 2,370 of these spam requests, more than twice the 1,024 drained per block. The attacker can therefore grow the queue while blocks stay at the target, without raising the base fee.

Under gas-only the rebuild is limited only by how many records fit under the state target before activation, about 40 million. Under the constant fee, every reused record pays the fee twice, once when it is first written and once when it is reused. That is about 1 ETH for each block of queue growth, which makes the rebuild expensive. Under the dynamic fee, more than 512 requests in a block multiply the fee by $e^{1/17}$ each, so the rebuild cannot run at all.

## Constant versus dynamic fee

The dynamic fee blocks the rebuild, and its burst lasts a single block. However, it is more exposed to the lockout. Its honest registrations use more gas (369k against 259k after activation), because they also re-create a per-block counter slot. So a lower base fee prices validators out: 54 gwei rather than 75 gwei at a 0.02 ETH spending limit. As a result, the two policies give similar windows:

- At 0.02 ETH, the dynamic fee is shorter for small budgets (2 against 11 minutes at 100 ETH) and equal at 5,000 ETH (4.2 hours).
- At 0.2 ETH, the dynamic fee is far shorter (19 minutes against 3.8 hours at 5,000 ETH). The lockout needs about 540 gwei, and the constant fee still allows the spam queue.
- At 0.002 ETH, both lock validators out cheaply, and the dynamic fee is slightly worse (53 against 49 hours at 5,000 ETH).

![Exposure window under the constant and dynamic fees for each validator spending limit, at 1,000 and 5,000 ETH](figures/constant_vs_dynamic.png)

*Central demand. The dashed line marks one day. The two fees give similar windows unless validators will pay 0.2 ETH, where only the dynamic fee rules out the spam queue.*

The dynamic fee costs validators less: about 260 ETH for a million registrations, against 510 ETH, because the fee falls to 1 wei after activation. Gas-only would cost about 13 ETH. [Honest costs](tables/honest_cost.md)

## Is 0.0005 ETH the right constant fee?

Raising the fee has two opposite effects. Every spam record pays the fee, so a higher fee makes spam-based attacks (the burst and the rebuild) more expensive. But honest validators pay the fee too. The more of their spending limit goes to the fee, the less is left for gas, so a smaller rise in the base fee is enough to price them out. This makes the lockout cheaper. At low fees the first effect dominates and the window shrinks as the fee rises; at high fees the second effect takes over and the window grows again. [Fee scan](tables/fee_best.md) · [Fees meeting each target](tables/fee_choice.md)

![Exposure window against the constant fee for two budgets, one panel per spending limit](figures/delta_vs_fee.png)

- **At a 0.02 ETH spending limit, 0.0005 ETH is a reasonable choice.** Any fee from 0.00001 to 0.015 ETH meets a one-day target at 5,000 ETH, while a zero fee does not. The shortest window comes at 0.0015–0.002 ETH: 3.0 hours against 4.2 hours at 0.0005 ETH (5,000 ETH, central demand). That would cost honest validators three to four times as much in fees. No fee meets a one-hour target against 5,000 ETH.
- **If validators will pay only 0.002 ETH, no fee meets a one-day target against 5,000 ETH.** The lockout dominates, and smaller fees help a little (37 hours at 0.00007 ETH against 49 hours).
- **If validators will pay 0.2 ETH, larger fees help.** The window falls to 15 minutes at 0.02 ETH, because the spam queue then costs far more and the lockout is still expensive.

Honest validators pay for this protection. Without an attack, a million registrations cost about 13 ETH in gas alone. Each 0.0001 ETH of fee adds about 100 ETH, so the EIP's 0.0005 ETH brings the total to about 510 ETH, and a fee of 0.0015–0.002 ETH to 1,500–2,000 ETH. The figure below plots each fee's window against this total cost. [Honest costs](tables/honest_cost.md)

![Exposure window against the total paid by honest validators, one point per constant fee](figures/fee_tradeoff.png)

*Central demand. Each point is one constant fee; the leftmost point is a zero fee and the circles mark the EIP's 0.0005 ETH. Moving right, validators pay more. For a 0.02 ETH spending limit, the window stops shrinking at about 1,500–2,000 ETH of total cost; paying more makes it longer again.*

## Which assumptions matter most?

**Validator willingness to pay.** It determines how long every lockout lasts. The central 0.02 ETH reflects an estimated ejection and re-entry cost of 0.013–0.06 ETH for a 32 ETH validator. The model gives every validator the same limit and holds it fixed, although it should rise as the deadline nears. [Scenario inputs](../inputs/scenarios.json)

**Network demand.** At low demand the base fee sits at its floor and block space is nearly free. This makes gas-only far worse (51 hours at 100 ETH) but changes the constant fee little. Demand elasticity from 0.1 to 1.0 moves the central constant-fee window at 5,000 ETH from 4.2 to 6.7 hours, and gas-only's from 48 to 75 hours. [Elasticity](tables/elasticity.md)

**Pre-spam capacity.** We cap pre-activation spam at the room left under the 100M state-gas target after ordinary users' state gas. In the central case that is about 184 records per block, or 40 million over the 30 days before activation, so the base fee does not rise. The attacker only pre-spams as many records as its attack will reuse, so the cap binds only for long rebuilds. An attacker willing to raise the base fee before activation could pre-spam more. This mainly matters for gas-only, whose windows are already long.

## Model checks and scope

- **Gas.** Measured on the pinned bytecode in the execution-specs EVM under Glamsterdam rules. It agrees with the EIP's [adversarial analysis](https://eips.ethereum.org/assets/eip-8483/adversarial-analysis) to within 300 gas per case.
- **Demand.** The block model's demand comes from our [Glamsterdam fee-market simulation](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957), and its settled state matches the simulator.
- **Tests.** The queue recursion, lockout formula, window search and dynamic fee are unit-tested. The dynamic fee is checked against the contract.

We searched one family of attacks (raise the base fee to one level and keep it there, with one choice of filler per run), so the windows show what a capable attacker can do, not a proven worst case. An attacker that mixes strategies could do somewhat better. The model assumes builders and the community do not intervene, and other reasons to charge a fee, such as state growth or consensus-layer load, are out of scope. [Model and limitations](../MODEL.md)

## Reproducing the results

From the repository root, with the committed inputs (about 6 minutes):

```bash
bash run_all.sh
```

`bash run_all.sh --all` also regenerates the inputs. It downloads the pinned sources (EIP-8483 from ethereum/EIPs, an execution-specs snapshot and the Glamsterdam simulator run `20260907T122124Z`, about 400 MB), checks their hashes, and queries a public beacon node. [Run script](../run_all.sh) · [Inputs](../inputs/README.md)
