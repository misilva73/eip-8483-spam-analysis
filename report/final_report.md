# Should EIP-8483 charge a fee to deter registration spam?

*Final report · 13 December 2026*

EIP-8483 lets Ethereum validators register post-quantum keys ahead of a migration fork. Registrations wait in a first-in, first-out queue. After activation, the network processes up to 1,024 per block. Junk requests can delay a genuine registration, and high prices can keep a validator from submitting one at all. Missing the deadline could mean ejection, although the ejection rule is still undecided.

**We recommend charging only gas if the modelled delays are acceptable.** In the central scenario, a validator willing to spend up to 0.02 ETH needs about 1 hour 31 minutes of lead time against an attacker with 5,000 ETH. That rises to 1 hour 38 minutes with a constant registration fee of 0.0005 ETH and 1 hour 42 minutes under EIP-8483, which charges 0.0005 ETH before activation and a dynamic fee afterwards. All three policies miss a one-hour target.

The choice matters more when validators will spend only 0.002 ETH. Against the same attacker, gas-only and EIP-8483 stay within a one-day target, at 18.4 and 20.7 hours respectively. The constant fee pushes the delay to **26.5 hours**. It uses up a quarter of a validator’s spending limit before gas is counted. A smaller rise in the network base fee can then put registration out of reach.

## How much lead time does a validator need?

The **exposure window** is the longest registration delay in the model. For example, if the window is two hours and the deadline is noon, a validator that starts trying to register before 10 a.m. has enough time for its request to clear. After 10 a.m., an attack could push it past the deadline.

The table gives approximate lead times for three attacker budgets, assuming central network demand, 30 days before activation and 90 days from activation to the deadline. [Exposure results](tables/s5_q1q2_window.md)

| Validator spending limit | Registration policy | 100 ETH attacker | 1,000 ETH attacker | 5,000 ETH attacker |
| --- | --- | ---: | ---: | ---: |
| 0.002 ETH | Gas-only | 21 min | 3 h 41 min | 18 h 25 min |
|  | Constant 0.0005 ETH | 31 min | 5 h 18 min | 26 h 30 min |
|  | EIP-8483 | 24 min | 4 h 9 min | 20 h 44 min |
| 0.02 ETH | Gas-only | 9 min | 17 min | 1 h 31 min |
|  | Constant 0.0005 ETH | 8 min | 18 min | 1 h 38 min |
|  | EIP-8483 | 2 min | 19 min | 1 h 42 min |
| 0.2 ETH | Gas-only | 9 min | 11 min | 13 min |
|  | Constant 0.0005 ETH | 8 min | 11 min | 13 min |
|  | EIP-8483 | 11 s | 2 min | 9 min |

The dynamic fee earns its clearest advantage when the alternative is a last-minute burst of junk. With a 100 ETH attacker and a validator spending limit of 0.02 ETH, EIP-8483 cuts the delay from about nine minutes under gas-only to two minutes. Both meet the shortest target tested. Across the scenarios we tested, whenever either fee policy met a one-hour, one-day or one-week target, gas-only met it too. [Policy comparisons](sections/5_answers.md)

![Exposure window by attacker budget, grouped by validator spending limit](figures/s5_delta_vs_budget.png)

*Each panel fixes the validator’s spending limit. Follow a policy’s line from left to right to see how much more delay a larger budget buys. The dotted lines mark one hour, one day and one week.*

## What sets the delay?

**Before activation, block space limits the backlog.** Even with 30 days to build a queue, the available capacity is only one-sixth of what would be needed to keep that queue from clearing over the following 90 days. With only 30 days to clear it, capacity still falls short by a factor of two. This holds under all three policies. [Capacity estimates](tables/s3_capacity.md) · [Backlog calculation](sections/3_bounds.md)

**Near the deadline, a burst can briefly overwhelm the queue.** Under gas-only, the burst sets the delay for small budgets in the central scenario and throughout the tested budget range when validators will pay 0.2 ETH. EIP-8483 caps the burst at one block. Across all scenarios tested, even the longest delay attributable to a burst is under 33 minutes. [Burst results](sections/5_answers.md)

**The longest delays come from pricing validators out.** A base-fee lockout lasts as long as registration costs more than validators will pay. This can happen under every policy because every registration uses gas. EIP-8483 also allows a lockout through the registration fee itself. Capping a burst therefore does little for a validator who still cannot afford to submit a request.

The table compares the two lockouts in the central case at a 0.02 ETH spending limit and a 5,000 ETH attacker budget. The formulas estimate the cost to start and sustain each lockout. The block model estimates its duration while ordinary users adjust their gas use as prices rise. [Attack costs and windows](tables/s5_attack_fee_effect.md)

| Source of lockout | Policy | Setup cost, formula (ETH) | Cost per block, formula (ETH) | Window, block model (hours) |
| --- | --- | ---: | ---: | ---: |
| Network base fee | Gas-only | 235 | 13.9 | 1.52 |
| Network base fee | Constant 0.0005 ETH | 214 | 13.0 | 1.63 |
| Network base fee | EIP-8483 | 210 | 12.5 | 1.70 |
| Registration fee | EIP-8483 | 0.31 | 10.4 | 1.62 |

Under EIP-8483, a registration-fee lockout costs much less to start. At a large budget, the recurring cost matters more. Ordinary users continue buying some block space while the network base fee is high. EIP-8483 also uses more gas per registration, so a smaller rise in the base fee can price validators out. At this budget, the resulting base-fee lockout lasts about five minutes longer than the registration-fee lockout. [Block-model results](sections/4_refinement.md)

## What would validators pay?

Gas-only has the simplest contract and the lowest cost for validators. Under central demand, the estimated total for one million registrations is about 10 ETH if half register before activation. EIP-8483’s total depends strongly on *when* validators register. Its fee drops to 1 wei after activation when the queue is empty. The constant-fee proposal charges for every registration. [Constant-fee proposal](https://github.com/ethereum/EIPs/pull/12906) · [Validator cost calculations](tables/s5_honest_cost.md)

| Total paid by one million validators, including gas, without an attack | Half register before activation | 20% register before activation (late rush) |
| --- | ---: | ---: |
| Gas-only | 9.9 ETH | 6.2 ETH |
| Constant 0.0005 ETH | 510 ETH | 506 ETH |
| EIP-8483 | 260 ETH | 107 ETH |

During a lockout the price sits just above the assumed spending limit. At a 0.02 ETH limit, nearly the entire price goes to gas in a base-fee lockout. In a dynamic-fee lockout, most goes to the registration fee. Validators who stick to their spending limit must wait in either case. [Validator costs during an attack](tables/s5_honest_cost_attack.md)

## Should there be a constant registration fee?

**For the deadline targets we tested, set the constant fee to zero.** Zero met the target in 576 of 648 scenarios. In the remaining 72, every tested fee missed. A positive fee can shorten a last-minute burst, but even with a zero fee every modelled burst fits within the shortest target of one hour. [Results for all budgets and targets](tables/s5_q3_all_budgets.md)

A positive fee can also turn a pass into a miss. Under central demand, with a 5,000 ETH attacker and validators willing to spend 0.002 ETH, the constant-fee contract gives a **19.3-hour** window with its fee set to zero. Raising the fee to 0.0005 ETH pushes the window to **26.5 hours**, beyond the one-day target. The fee leaves validators less to spend on gas, so the attacker can price them out for longer. [Fee comparison](tables/s5_q3_fee.md)

Removing the fee logic altogether saves a little more gas than setting the fee to zero. That is why the gas-only implementation gives an estimated **18.4-hour** window in the same scenario. [Gas estimates](tables/s3_capacity.md)

## Which assumptions matter most?

**Validator willingness to pay is the largest uncertainty.** The model gives every validator the same spending limit and holds it fixed through the deadline. The central value of 0.02 ETH reflects an estimated ejection and re-entry cost of 0.013–0.059 ETH for a 32 ETH validator. The eventual ejection rule and the value validators place on avoiding it could change that limit. In a lockout, the window scales roughly inversely with willingness to pay. [Validator assumptions](sections/2_scenarios.md)

**Network demand can change whether a policy meets a target.** With a 5,000 ETH attacker and a 0.002 ETH validator limit, the gas-only window ranges from 15.6 hours in low demand to 28.6 hours in high demand. The one-day result in the opening therefore depends on demand. At a 0.02 ETH spending limit, the corresponding range is much narrower, 1.37 to 1.90 hours. [Demand and timeline results](tables/s5_q1q2_sensitivity.md)

**How strongly demand responds to price matters too.** We use the Glamsterdam fee-market simulation at a 200 million gas limit, with central demand elasticity of 0.2. Lockout prices extend far beyond the range used to calibrate ordinary demand. Varying elasticity from 0.1 to 1.0 moves the central gas-only result from 1.85 to 1.18 hours at a 0.02 ETH spending limit and a 5,000 ETH attacker budget. At the lower spending limit of 0.002 ETH, the constant fee of 0.0005 ETH misses the one-day target at elasticities of 0.1 and 0.2 and meets it from 0.3 upwards in the sweep. [Glamsterdam fee-market study](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957) · [Elasticity results](tables/s4_elasticity.md)

## Model checks and scope

We compared closed-form calculations with a deterministic block model across 12 attacker budgets from 100 to 5,000 ETH. With ordinary demand switched off, the model reproduces the formula checks. With demand responding to prices, base-fee lockouts last 1.2–4.8 times as long as the formula predicts. Of 72 cases flagged as close to a target, 22 moved from meeting it to missing it. The model also matches the pinned contract’s dynamic-fee calculation and accounts for queue entries and attacker spending exactly. [Validation](sections/6_validation.md) · [Changes from the intermediate analysis](sections/4_refinement.md)

These windows describe three families of delay under the model’s assumptions. It treats ordinary demand in aggregate, gives the attacker control over its own transactions and assumes builders and the community do not intervene. Gas costs come from the fork’s EVM, except for the gas-only contract, whose cost is estimated. Other reasons to charge a fee, including state growth and load on the consensus layer, fall outside this comparison. [Full model](../MODEL.md) · [Protocol and gas measurements](sections/1a_protocol.md)

## Reproducing the results

Run from the repository root using the committed inputs.

```bash
bash run_all.sh
```

To regenerate the inputs as well, use `bash run_all.sh --all`. This requires local clones of ethereum/EIPs, execution-specs and the Glamsterdam simulator at `5f520ed` with run `20260907T122124Z`, plus `uv` and access to a public beacon node. The repository includes the full scenario tables, derivations and validation checks. [Run script](../run_all.sh) · [Detailed results](sections/5_answers.md) · [Analysis plan](../PLAN.md)
