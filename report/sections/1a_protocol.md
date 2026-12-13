## Protocol pin and gas per registration

### What is pinned

| Item | Pin |
| --- | --- |
| EIP-8483 text | ethereum/EIPs `03b1c72` (last change to `EIPS/eip-8483.md`, 2026-12-10) |
| Validator runtime bytecode | 1,297 bytes, keccak256 `0x9c834d0c…2c22`, byte-identical to execution-specs' `validator_pq_registration_request.bin` |
| Constant-fee variant | PR #12906 head `bf9a57c` (open), runtime keccak256 `0x4a2bb019…049d`; no count slot and no excess, fee fixed at 0.0005 ETH |
| Fork rules | execution-specs `a8fb5d4` (branch `eips/bogota/eip-8483`), fork `bogota` = Amsterdam rules + EIP-8141 + EIP-8483 |
| Sensitivity only | PR #12911 head `a1ab451` (open), runtime keccak256 `0xeb4f1d03…de37`: measured, but no input uses it (see the end of this section) |

Full hashes, file paths and the extracted constants are in `inputs/eip8483_pin.json`. The predeploy address is still TBD in the EIP, so the runs use execution-specs' provisional address.

### Fork rules that set the cost

These come straight from the spec code (`vm/gas.py`, `transactions/__init__.py`, `vm/instructions/storage.py`).

- **State gas (EIP-8037).** A new storage slot costs $64 \times 1{,}530 = 97{,}920$ state gas. It is charged when an `SSTORE` moves a slot away from zero, where "zero" means its value at the *start of the transaction*. So a slot that the previous block's system call reset to zero (the request count, or head and tail after the queue empties) pays again. A slot that an earlier transaction in the same block already set does not. Overwriting old non-zero data pays no state gas, only `STORAGE_WRITE` = 10,000 execution gas, and nothing if the value is unchanged. Writing zero to an empty slot costs only the 2,100 cold access.
- **Calldata floor: EIP-7976.** Every byte counts as 4 floor tokens at 16 gas, so 64 gas per byte, zero or not. With the EIP-2780 intrinsic base:

$$f_R = 12{,}000 + 3{,}000 + 6{,}000\,[\text{value}>0] + 2{,}014 \times 64 = 149{,}896\ \ (143{,}896 \text{ with value } 0).$$

Every fee policy except gas-only sends value (the dynamic fee is at least 1 wei), so $f_R = 149{,}896$.

- **Floor and state gas.** The sender pays $g_R = \max(\text{exec} + \text{state} - \text{refund},\, f_R)$. The block's execution budget is charged $e_R = \max(\text{exec}_{\text{pre-refund}},\, f_R)$ and its state budget $s_R$. State gas therefore helps to meet the floor for payment, but not in the execution dimension, so $g_R$ can be less than $e_R + s_R$. The header's `gas_used`, which drives the base fee, is $\max(\sum e, \sum s)$. Each budget is capped at $G$. Refunds lower $g_R$ but not $e_R$ (EIP-7778).
- EIP-8279 (BAL byte floor) and EIP-8131 are not in this branch.

### Measured gas per direct registration

Measured by running the pinned bytecode through the fork's own `process_transaction`. Proofs of possession are built with a Python port of the reference leanXMSS verifier, which also verifies execution-specs' five fixture proofs.

| Case | $g_R$ | $s_R$ | $e_R$ | raw exec | per 200M block | per 100M target |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Honest, new slots (before activation) | 649,421 | 489,600 | 159,821 | 159,821 | 408 | 204 |
| Honest, reused slots (after first reset) | 160,126 | 0 | 160,126 | 160,126 | 1,249 | 624 |
| First in block, extra (after activation) | +97,920 | +97,920 | 0 | 0 | – | – |
| Attacker junk, new slots | 324,403 | 195,840 | 149,896 | 128,563 | 1,021 | 510 |
| Attacker junk, reused slots | 149,896 | 0 | 149,896 | 128,868 | 1,334 | 667 |

![Execution and state gas per registration](../figures/s1a_gas_budgets.png)

The dashed line marks $T_G/M_R$ and the dotted line the floor $f_R$.

- **First-in-block extra.** After activation, the system call resets the request count to 0 every block, so the first registration in a block writes it from zero: +1 slot. If the queue was empty at the start of the block, the tail was reset too: +2 slots (195,840). Before activation nothing resets, so there is no extra.
- **Honest $e_R$ is set by execution, not by the floor.** Honest calldata is almost all non-zero bytes (16 gas each), and the dynamic-fee contract also writes the count slot (12,100). Execution then comes to about 160k, just above the floor.
- **PoP gas barely depends on the signature.** Every codeword has digit sum 147, so verification always takes $72\times3-147=69$ chain hashes. Over 40 signatures, execution gas (adjusted for calldata zero bytes) is exactly $160{,}470 - 21\,n_0 + n_1$ (with $n_d$ the number of digits equal to $d$). The extreme histograms give a range of 517 gas, so grinding for a cheap signature is worthless. A codeword takes about 130,000 Keccak tries to find.

### The attacker writes only 2 non-zero words

The contract checks only: calldata size, fee, leaf index 0, digest digit sum 147, and that the Merkle path from leaf 0 reaches `pq_data[0:18]`. The leanXMSS public key is root (18 bytes) followed by a parameter $P$ (18 bytes). $P$ is only ever used as a hash input. The path siblings are free, because only leaf 0 is ever checked, so the attacker never needs a real tree.

| Word | Content | Can be zero? |
| --- | --- | --- |
| w0 | `msg.sender` | No |
| w1 | BLS pubkey [0:32] | Yes: the BLS key is never decoded or checked |
| w2 | BLS pubkey [32:48] ++ root [0:16] | No: 16 bytes of a Keccak output, about $2^{128}$ work |
| w3 | root [16:18] ++ $P$ ++ pq_data [36:48] | Yes: set $P = 0$, grind one sibling until the root ends in two zero bytes (about $2^{16}$ hashes), and leave pq_data[36:48] at zero (never read) |
| w4 | pq_data [48:72] | Yes: never read |

So the cheapest accepted junk writes 2 new slots instead of 5 (3 without the root grinding), which the EVM run confirms. Writing zero to an empty slot is a no-op that costs 2,100 gas and no state gas. Its zero calldata bytes and zero `SSTORE`s also take its execution gas below the floor: $160{,}126 - 3\times10{,}000 - 104\times12 \approx 128{,}900$. Its $e_R$ is therefore exactly $f_R$. In the reused-slot case, junk over old junk with the same zero pattern pays only for w0 and w2. Junk over old honest data pays `STORAGE_WRITE` and gets a clear refund. That lowers $g_R$ but not $e_R$, so it gains nothing. Before activation, state gas is what binds: 1,021 junk registrations per full block, or 510 at the gas target, against 408 and 204 for honest-shaped spam.

### Batching

Ten registrations sent in one transaction through a pre-funded relay contract save the per-transaction base (21,000). They also make the count and tail slots warm and already-written after the first call. The relay's `CALL` costs come back off that saving. Per registration, $e_R$ falls to the batch floor $128{,}896 + 15{,}000/N = 130{,}396$ for $N=10$, both honest and junk. That is 29.7k less for honest and 19.5k less for junk in the reused case. This is **material**: about 1,533 registrations per full block instead of 1,249 to 1,334, and up to about 1,550 as $N$ grows. $s_R$ does not change.

### Margin condition

The burst ceiling needs $e_R \ge T_G/M_R = 97{,}656$, so that 1,024 registrations alone exceed the 100M target. It holds with room to spare in every case: 160,126 for honest (1.64 times), 149,896 for junk (1.53 times) and 130,396 for batched junk (1.34 times). Under gas only, $f_R = 143{,}896$, and batched it comes to about the same 129k–130k. The slow, base-fee-neutral queue growth of MODEL.md §4.2 is ruled out.

### Cross-check against the existing analysis (constant-fee bytecode)

| | Existing | Measured here |
| --- | ---: | ---: |
| Before activation | 637,229 (489,600 state) | 637,180 (489,600) |
| After activation | 149,896 (floor binds) | 149,896 |
| First of block | 245,549 (97,920 state) | 245,500 (97,920) |

The state gas reproduces exactly. The 49-gas gaps come from different proofs, through calldata zero bytes and digit counts. The constant-fee contract has no count slot, so its execution gas (about 147.6k) is about 12.2k below the dynamic-fee contract's and sits under the floor. The dynamic-fee contract's honest $e_R$ sits just above it.

### What changes in MODEL.md

- $e_R$ is 150k–160k, not 101.6k (EIP-7976 instead of EIP-7623). A full burst block holds $a = 1{,}334$ junk registrations (1,533 batched), not about 1,970. Each burst block adds 310 to 509 to the backlog instead of about 950, so it buys 0.30 to 0.50 blocks of delay instead of 0.9. Burst delay per ETH falls by roughly 2 to 3 times.
- The margin condition holds clearly, with 34% to 64% headroom instead of 4%.
- The pre-activation backlog is bounded by state gas, not execution gas. At the target, the attacker adds at most $100\text{M}/195{,}840 = 510$ per block, half the drain rate. Filling the drain capacity then needs $t_A - t_D \gtrsim 2\,(t_M - t_A)$, so the 30 / 30-day timeline is no longer borderline: the backlog cannot reach the deadline. The existing analysis assumed 5 new slots per spam request, but junk needs only 2.
- Use $g_R \approx 160$k (reused) or 649k (new slots) for honest costs, and $g_R = 149{,}896$ (reused) or 324,403 (new) for the attacker.
- Batching is not negligible: use the batched $e_R$ for attacker capacity.

### Sensitivity: PR #12911 (open, measured)

PR #12911 (head `a1ab451`) adds a 48-byte `target_pubkey` and a 2-byte `sweep_threshold`. The contract checks neither, and the proof of possession does not sign them. Calldata grows to 2,064 bytes and a record to 6 words:

- w0 = target[40:48] ++ threshold ++ `0x0000` ++ sender
- w4 = pq_data[48:72] ++ target[0:8]
- w5 = target[8:40]

I ran the same cases on the PR's bytecode, with the two new fields zeroed in the junk request. The table shows the merged revision first and the PR second:

| Case | $g_R$ | $s_R$ | $e_R$ | per 200M block |
| --- | ---: | ---: | ---: | ---: |
| Honest, new slots | 649,421 → 760,659 | 489,600 → 587,520 | 159,821 → 173,139 | 408 → 340 |
| Honest, reused slots | 160,126 → 173,444 | 0 | 160,126 → 173,444 | 1,249 → 1,153 |
| First in block, extra | +97,920 → +97,920 | +97,920 → +97,920 | 0 | – |
| Junk, new slots | 324,403 → 327,133 | 195,840 → 195,840 | 149,896 → 153,096 | 1,021 → 1,021 |
| Junk, reused slots | 149,896 → 153,096 | 0 | 149,896 → 153,096 | 1,334 → 1,306 |
| Junk, batched ($N=10$), reused | 130,396 → 133,596 | 0 | 130,396 → 133,596 | 1,533 → 1,497 |

- **Floor:** it rises by $64	imes50 = 3{,}200$ to 153,096.
- **Honest requests:** each pays one more new slot (+97,920) before activation. It also pays about 13.3k more execution gas: one more `SSTORE` (12,100) plus 50 calldata bytes.
- **Junk:** it still writes only **2 non-zero words** (w0 and w2), which the EVM run confirms. Its state gas is unchanged, and its $e_R$ rises only with the floor.
- **Effect on the attack:** the pre-activation bound (510 junk registrations per block at the target) does not change. Burst capacity falls by about 2%. The margin condition still holds (153,096, or 133,596 batched, against 97,656).

### How to reproduce

From the repo root: `.venv/bin/python scripts/s1a_pin_protocol.py` writes `inputs/eip8483_pin.json` and `inputs/contracts/`. `bash scripts/evm/setup_evm_venv.sh` builds `.venv-evm` from execution-specs `a8fb5d4`, extracted with `git archive` (needs `uv` and PyPI access). `.venv-evm/bin/python scripts/s1b_measure_gas.py` writes `inputs/registration_gas.json` and the figure in under a minute. `--only-pr12911` recomputes only the `pr12911_sensitivity` block. `.venv-evm/bin/python -m pytest tests/test_dynamic_fee.py tests/test_registration_gas.py` checks the contract's fee getter, the excess update and the measured cases against the EVM. Under `.venv`, the pure-Python checks run and the EVM tests are skipped.
