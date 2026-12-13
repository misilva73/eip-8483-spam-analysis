## Validator count and scenarios

This section fixes the inputs that are choices rather than measurements: how many validators must register, how much each will pay, how strong the attacker is, the timelines, the security targets and when validators register. All values are in `inputs/validators.json` and `inputs/scenarios.json`.

### Validators that must register, $N_H$

The migration fork is planned to eject every validator that still has only BLS keys (registration workstream report, Timeline; EIP-8483 itself leaves this to the migration fork). So every validator still in the set at the deadline must register. EIP-8483 accepts registrations only for validators with `0x02` (compounding) credentials. `0x00` and `0x01` validators must convert first, but they still have to register, so we count all credential types. Validators already exiting or slashed are excluded, since they leave anyway.

Snapshot at finalized slot 15,852,928 (2026-12-12), from the standard Beacon API of a public Lodestar node:

| Credentials | Active (not exiting) or pending | Mean effective balance |
| --- | --- | --- |
| `0x00` (BLS) | 8,504 | 32 ETH |
| `0x01` (execution) | 640,925 | 32 ETH |
| `0x02` (compounding) | 28,270 | about 790 ETH |
| **Total, $N_H$** | **677,699** | |

The total includes 2,220 new validators waiting in the pending-deposit queue. Another 48,868 validators are exiting and are not counted. Only 4% of the validators that must register can register today; the other 96% must first convert to `0x02` credentials.

We round the snapshot up and use $N_H = 1{,}000{,}000$ as the central value, a conservative choice that also matches the EIP's adversarial analysis. We test down to 500,000. The count is unlikely to grow before a deadline one or two years away. Since EIP-7251, new stake can enter as a few large validators, and the set is shrinking through consolidation: `0x02` validators already hold about 790 ETH on average. Converting to `0x02`, which registration requires, is a natural moment to consolidate, which pushes $N_H$ further down. $N_H$ only scales deadline misses and total honest fees; it does not change any exposure window.

### Honest willingness to pay, $C_H$

$C_H$ is the most a validator will pay for one registration before it waits instead. It sets the cost of the lockout attack: holding the price above $C_H$ costs the attacker about $1{,}000\,C_H$ per block through the base fee, or $512\,C_H$ through the dynamic fee (MODEL.md 4.3). So the lockout window scales as $1/C_H$.

**What missing the deadline costs.** An ejected validator does not lose its stake: the stake goes to the withdrawal address. It loses rewards while it exits, withdraws and re-enters, and it pays the operational cost of re-entering. With about 44.3M ETH staked, consensus issuance gives 2.5% a year; adding about 0.3% for tips and MEV gives about 2.8%. The time out of the validator set is the 256-epoch withdrawal delay (1.1 days), the wait for the withdrawal sweep (on average 2.9 days at 16 withdrawals per block), and re-entry through the activation queue:

| Re-entry case | Days out | 32 ETH validator | 790 ETH validator |
| --- | --- | --- | --- |
| Empty queues | 5 | 0.013 ETH | 0.31 ETH |
| Today's deposit queue (7.9 days) | 13 | 0.032 ETH | 0.78 ETH |
| 20,000 ejected validators re-enter at once | 24 | 0.059 ETH | 1.46 ETH |

These are lower bounds on the cost of missing: they leave out operational cost, and they also leave out inactivity penalties, which apply if ejected validators wait in the exit queue unable to sign.

**What registering normally costs.** After activation, with the queue empty, a registration uses about 160k gas. At 1.1 gwei, the price the EIP's adversarial analysis assumes, the gas costs 0.00018 ETH, or about 0.0007 ETH with the 0.0005 ETH fee. Glamsterdam's settled prices are lower still, under 0.4 gwei in every demand case. Even at ten times 1.1 gwei, a registration costs 0.0023 ETH.

**How much a validator would actually pay.** A validator that believes a lockout will last until the deadline should pay anything up to its cost of missing. Most will pay less, for three reasons: a price spike looks temporary, so waiting seems sensible; wallets and staking tools cap fees near normal levels; and many owners will not be watching.

| Case | $C_H$ | Who it represents |
| --- | --- | --- |
| Low | 0.002 ETH | About 3 times the normal cost. Inattentive owners, and tools whose fee cap is set near normal prices. |
| Central | 0.02 ETH | About 30 times the normal cost, between the empty-queue and today's-queue cost of missing for a 32 ETH validator. An informed solo staker or small operator that sees the attack but is not sure it will last. |
| High | 0.2 ETH | An attentive operator that pays up to its cost of missing: a 32 ETH validator in a mass re-entry, plus operational cost, or a large `0x02` validator, which loses 0.3 to 1.5 ETH. |

Large operators register many validators, but each validator is ejected separately. Their willingness to pay per registration is therefore the per-validator cost of missing, the same as for anyone else. They are also the most attentive, so they sit at the high end of the range.

**Which way the assumptions push the result.** Each of the following makes the lockout result pessimistic, that is, it overstates the exposure window or the number of validators who miss:

- The low and central values sit below the cost of missing for most stake, and the lockout window scales as $1/C_H$.
- One $C_H$ for everyone overstates misses: the attacker only excludes the validators whose willingness is below the price it holds.
- $C_H$ is held fixed, although it should rise as the deadline approaches and the lockout starts to look permanent.

One uncertainty pushes the other way: the ejection rule is still to be decided. If unregistered validators were instead left with BLS keys open to a quantum attacker, their whole stake would be at risk, and $C_H$ would be far higher than 0.2 ETH.

For the fee sweep, note that a constant fee at or above $C_H$ prices out the validators that $C_H$ represents even without an attack. Fees above 0.002 ETH in the grid are therefore infeasible in the low-$C_H$ case.

### Other scenarios

| Input | Values |
| --- | --- |
| Attacker budget $W$ | 100, 150, 200, 300, 500, 700, 1,000, 1,500, 2,000, 3,000, 4,000, 5,000 ETH |
| Lead-time target $\Delta^*$ | 1 hour (300 blocks), **1 day (7,200)**, 1 week (50,400) |
| Deployment to activation / activation to deadline | **30 / 90 days**, 30 / 30 days |
| Demand case | low, **central**, high (from `inputs/demand_cases.csv`) |
| Constant fee $F_{\mathrm{const}}$ | reference 0.0005 ETH; sweep over 0 and 1, 1.5, 2, 3, 5 and 7 per decade from $10^{-5}$ to 0.1 ETH (26 values) |

Central values are in bold. The budgets are close to evenly spaced on a log scale, with steps of 1.25 to 1.5 times.

### When validators register

The number of validators who miss is $N_H$ times the share that registers in the final $\Delta$ blocks (MODEL.md 6). Both profiles spread registrations evenly within segments:

- **Uniform (central):** half of $N_H$ registers evenly between deployment and activation, the other half evenly between activation and the deadline.
- **Late rush (stress):** 20% register before activation, 50% between activation and one week before the deadline, 20% in the last week except the last day, and 10% in the last day.

![Cumulative registrations under each profile](../figures/s2_arrival_cdf.png)

| Share registering in the last … | Uniform, 30/90 | Uniform, 30/30 | Late rush, either timeline |
| --- | --- | --- | --- |
| block | 0.0001% | 0.0002% | 0.0014% |
| hour | 0.023% | 0.069% | 0.42% |
| day | 0.56% | 1.7% | 10% |
| week | 3.9% | 12% | 30% |

![Share of validators registering in the last Δ blocks](../figures/s2_share_last_delta.png)

We found no Ethereum precedent for a hard deadline that applies to every validator, so the late rush is a stress assumption, not a fitted profile. It puts 18 times as many registrations in the last day as the uniform profile, and treats that day itself as uniform. If arrivals bunch further into the final hours, misses from windows shorter than a day grow in proportion. The profiles are piecewise uniform, so other shapes can be added in `scenarios.json` without code changes.

### How to reproduce

Run `.venv/bin/python scripts/s1d_validator_count.py --slot 15852928` to rebuild the snapshot. Without `--slot`, the script takes the latest finalized slot. It downloads about 350 MB from the public Lodestar node and retries when rate-limited. Then run `MPLCONFIGDIR=$TMPDIR .venv/bin/python scripts/s2_scenarios.py` to write `inputs/scenarios.json` and the two figures. `pytest tests/test_arrivals.py tests/test_scenarios.py` checks the arrival functions and the scenario file.
