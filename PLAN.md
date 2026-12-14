# EIP-8483 spam analysis — implementation plan

## Goals

Answer three policy questions:

1. **Gas-only:** If registrations pay only gas, how close to the deadline can an attacker with a given budget make it unsafe to register, and how?
2. **Constant versus dynamic fee:** How much does a registration fee change that, and does replacing EIP-8483's dynamic post-activation fee with a constant fee make validators safer or less safe, or change what they pay?
3. **Fee selection:** What is the lowest constant fee that meets a stated security target, and what does it cost honest validators?

Compare three policies: gas-only; a constant fee, with 0.0005 ETH as the reference; and EIP-8483, which charges a fixed 0.0005 ETH before activation and a dynamic fee afterward.

## Approach

The headline result is the **exposure window** $\Delta(W)$: the longest delay an attacker with budget $W$ can cause. Validators who register earlier than $\Delta(W)$ before the deadline are safe; those who register later may miss it. For example, if a 5,000 ETH attacker can cause at most 3 hours of delay, then anyone who registers more than 3 hours before the deadline is safe. How many validators miss then depends only on how many register in those last hours, so that number is calculated from the arrival profile instead of being simulated.

The security target is a **promised lead time** $\Delta^*$: "anyone who registers at least $\Delta^*$ before the deadline is safe against an attacker with budget $W_p$". A policy meets the target if the attacker's best delay is no longer than the promise, $\Delta(W_p) \le \Delta^*$. For example, with $\Delta^* = 1$ day and $W_p = 5{,}000$ ETH, the policy is secure if 5,000 ETH cannot buy more than one day of delay. A stricter target, "no validator ever misses", cannot be met by any policy: a validator that registers in the very last block misses after even one block of delay.

Three attacks can create an exposure window:

1. **Pre-activation backlog:** fill the queue before it starts draining.
2. **Deadline burst:** fill whole blocks with registrations just before the deadline so the queue grows faster than it drains. Assuming no other transactions get in makes this a ceiling on what a burst can do.
3. **Lockout:** keep the price of registering above what honest validators will pay, either through the base fee (all policies) or through the dynamic fee (EIP-8483 only).

Each attack has a simple cost formula. The aggregate block model is used only to refine a formula when its result is close to a threshold. The details are in [MODEL.md](MODEL.md).

## Key steps

Status (13 December 2026): all steps are done. See [report/final_report.md](report/final_report.md) for the answers; [report/intermediate_report.md](report/intermediate_report.md) records steps 1–3 as they stood before the block-model refinement.

### 1. Pin and measure the inputs

- Pin the EIP-8483 revision, validator-contract bytecode and fork rules.
- Pin the prepared aggregate-demand dataset from the [Glamsterdam fee-market analysis](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957), its demand cases and the ordinary-tip distribution.
- From the same analysis's published settled results, record for each demand case the starting base fee, utilisation and regime: near the gas target, or below it with the base fee at its floor and spare capacity. The formulas in step 3 use these directly. Their precision matters little, because burst length and lockout ramp depend only on the logarithm of the starting base fee.
- Measure gas per direct registration: execution gas, state gas and calldata floor. Check once whether batching lowers the cost materially.
- Snapshot the eligible-validator count.

### 2. Fix the scenarios

- Attacker budgets, honest willingness to pay $C_H$, candidate lead-time targets $\Delta^*$, timelines, demand cases and honest arrival profiles.
- Honest willingness to pay drives the lockout attack, so its values need a stated justification, based on what missing the deadline costs a validator.

### 3. Bound each attack with its formula

- For each policy and budget, calculate the exposure window from each of the three attacks, and take the largest.
- Pre-activation backlog: check whether the affordable backlog would last until the deadline. If it would not, it cannot cause misses.
- Deadline burst: calculate how many full blocks the budget buys while the base fee rises, and the backlog they leave.
- Lockout: calculate the cost per block of keeping the honest price above $C_H$ through the base fee and, for EIP-8483, through the dynamic fee.

### 4. Refine only the close calls

- Run the aggregate block model only where a formula result lies within a factor of about 2 of a threshold: the lead-time target $\Delta^*$, or the activation-to-deadline window for the pre-activation backlog.
- Expected runs, from the step 3 close calls ([report/tables/s3_close_calls.md](report/tables/s3_close_calls.md)):
  - Holding a base-fee lockout while ordinary demand reacts, for cases near the 1-hour and 1-day targets. The formula's hold cost is an upper bound, so these windows can only grow.
  - The base fee while a dynamic-fee lockout holds, which step 3 takes from a static equilibrium.
  - One combined case: a lockout that ends in a burst.
- The pre-activation backlog needs no run. Block space rules it out in both timelines (shortfall 2.0 at 30 / 30 days), whatever the budget.
- Start each run with a short warm-up without the attacker, so the attack does not begin while the model is still adjusting from its initial values.
- Do not simulate quiet periods; queue arithmetic covers them.

### 5. Turn windows into answers

- Questions 1 and 2: the exposure window per policy and budget, the attack that sets it, and the resulting additional misses under each arrival profile.
- Question 3: for each protected budget and lead-time target, the smallest constant fee that meets the target, and the honest cost at that fee. Report it explicitly if no constant fee meets the target.

### 6. Validate and report

- Check the formulas against the block model on a few cases, the exact dynamic-fee arithmetic against the contract, queue and budget conservation, and that the block model's warm-up lands near Glamsterdam's settled base fee and utilisation.
- Reproduce the existing analysis's 80%-of-target attacker as a cross-check.

## Deliverables

A short report with one section per question. Attacker costs separate base-fee burn, tips and registration fees.

### 1. Gas-only

- Exposure window against budget, for the tested budgets, with the attack that sets it.
- Additional deadline misses at each budget, under the uniform and late-arrival profiles.
- Whether the pre-activation backlog can reach the deadline in any tested timeline.

### 2. Constant versus dynamic fee

- The same exposure-window curve for the 0.0005 ETH constant fee and for EIP-8483.
- For each attack, how each fee changes its cost. In particular, compare the base-fee and dynamic-fee lockouts at the same honest willingness to pay.
- Honest cost per registration under each policy, with and without an attack.

### 3. Fixed-fee selection

- For each protected budget and lead-time target: the lowest constant fee that meets it, or a statement that none does and which attack prevents it.
- Total honest cost at that fee, and how it compares with the 0.0005 ETH reference.

### Supporting evidence

- Measured registration gas and maximum registrations per block.
- The starting base fee and regime used for each demand case.
- The base-fee and queue paths for each refined attack.
- The assumptions that change a headline answer, especially honest willingness to pay.

## Starting references

- [EIP-8483](https://eips.ethereum.org/EIPS/eip-8483)
- [Glamsterdam fee-market analysis](https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957)
- [Constant-fee proposal, PR #12906](https://github.com/ethereum/EIPs/pull/12906)
- [Adversarial analysis, pinned revision](https://github.com/nerolation/EIPs/blob/f7bab7555b5a505a883a102089d7aedeef267cfa/assets/eip-8483/adversarial-analysis.md)
- [Registration workstream report](https://hackmd.io/hrc20b1QRpiWGMpSlNS3aw)
