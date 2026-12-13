"""Step 1b: measure gas per EIP-8483 registration with the execution-specs EVM.

Run with the EVM venv (create it once with `bash scripts/evm/setup_evm_venv.sh`):

    .venv-evm/bin/python scripts/s1b_measure_gas.py                  # everything
    .venv-evm/bin/python scripts/s1b_measure_gas.py --only-pr12911   # only the PR #12911 block

Executes registrations against the pinned bytecode (inputs/contracts/, written by
s1a_pin_protocol.py) with the Bogota fork of execution-specs a8fb5d4, calling the fork's own
process_transaction. Proofs of possession are built by scripts/evm/leanxmss.py, a port of the
leanxmss-evm-verifier reference verifier, and checked against execution-specs' PoP fixtures.
Writes inputs/registration_gas.json and report/figures/s1a_pop_gas.png.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "evm"))

import harness as H  # noqa: E402
import leanxmss as L  # noqa: E402
from pq_requests import (  # noqa: E402
    HONEST_BLS,
    honest_request,
    honest_request_pr12911,
    junk_request,
    junk_request_pr12911,
    queue_words,
    queue_words_pr12911,
)

G = 200_000_000
T_G = 100_000_000
M_R = 1024
EXCESS_PRE_FORK = 2**256 - 2
PRE_FEE = 500_000_000_000_000
SENDER, OLD_SENDER, ATTACKER, RELAY = 0xAAAA0001, 0xBBBB0002, 0xA77AC0001, 0x5E1A70001

PIN = json.loads((ROOT / "inputs" / "eip8483_pin.json").read_text())


def load(name: str) -> bytes:
    return bytes.fromhex((ROOT / PIN["contracts"][name]["file"]).read_text().strip()[2:])


EIP_CODE = load("validator_runtime")
CF_CODE = load("constant_fee_validator_runtime")


def queue_slot(index: int, word: int) -> int:
    return 4 + 5 * index + word


def prefill(storage: dict, index: int, sender: int, data: bytes) -> None:
    for w, v in enumerate(queue_words(sender, data)):
        if v:
            storage[queue_slot(index, w)] = v


def one(code: bytes, storage: dict, data: bytes, value: int, sender: int = SENDER) -> H.TxResult:
    chain = H.Chain(code, dict(storage))
    a = chain.fund(sender)
    r = chain.send(a, H.PREDEPLOY, data, value)
    assert r.ok, r
    return r


def case(r: H.TxResult, description: str, **extra) -> dict:
    return {"g_R": r.gas_used, "s_R": r.state_gas, "e_R": r.execution_gas, "f_R": r.floor, "exec_gas_raw": r.exec_raw, "refund": r.refund} | extra | {"description": description}


def diff(a: H.TxResult, b: H.TxResult, description: str) -> dict:
    a, b = case(a, ""), case(b, "")
    out = {k: a[k] - b[k] for k in ["g_R", "s_R", "e_R", "exec_gas_raw"]}
    return out | {"f_R": 0, "description": description}


def relay_code(n: int, fee: int, size: int = 2014) -> bytes:
    """Unrolled relay: for each i, copy calldata[i*size:(i+1)*size] and CALL the predeploy with `fee`."""
    addr = bytes(H.PREDEPLOY)
    body = b""
    for i in range(n):
        off = (i * size).to_bytes(2, "big")
        sz = size.to_bytes(2, "big")
        body += b"\x61" + sz + b"\x61" + off + b"\x5f\x37"  # CALLDATACOPY(0, off, size)
        body += b"\x5f\x5f\x61" + sz + b"\x5f" + b"\x7f" + fee.to_bytes(32, "big") + b"\x73" + addr + b"\x5a\xf1"  # CALL(gas, addr, fee, 0, 2014, 0, 0)
        body += b"\x15\x61\xff\xff\x57"  # ISZERO, PUSH2 <revert>, JUMPI (patched below)
    body += b"\x00"
    rev = len(body).to_bytes(2, "big")
    body = body.replace(b"\x15\x61\xff\xff\x57", b"\x15\x61" + rev + b"\x57")
    return body + b"\x5b\x5f\x5f\xfd"


def batch(code: bytes, storage: dict, datas: list[bytes], fee: int) -> list[H.TxResult]:
    chain = H.Chain(code, dict(storage))
    a = chain.fund(SENDER)
    relay = chain.deploy(RELAY, relay_code(len(datas), fee, len(datas[0])))
    r = chain.send(a, relay, b"".join(datas), 0)
    assert r.ok, r
    return r


def pr12911_block(merged: dict) -> dict:
    """Same cases on the bytecode of open PR #12911 (6-word record, 2,064-byte calldata)."""
    code = load("pr12911_validator_runtime")
    words = 6

    def fill(st: dict, index: int, sender: int, data: bytes) -> None:
        for w, v in enumerate(queue_words_pr12911(sender, data)):
            if v:
                st[4 + words * index + w] = v

    honest, honest_old = honest_request_pr12911(b"1"), honest_request_pr12911(b"old")
    junk, junk_old = junk_request_pr12911(b"1"), junk_request_pr12911(b"old")
    for d in (honest, junk):
        pk = d[48:84]
        assert len(d) == 2064 and L.verify(pk, L.pop_message(1, d[:48], pk), d[170:])
    nz = sum(1 for w in queue_words_pr12911(ATTACKER, junk) if w)
    nz_honest = sum(1 for w in queue_words_pr12911(SENDER, honest) if w)

    pre = {0: EXCESS_PRE_FORK, 1: 1000, 3: 1000}
    post = {1: 5, 3: 10}
    reused = dict(post)
    fill(reused, 10, OLD_SENDER, honest_old)
    reused_junk = dict(post)
    fill(reused_junk, 10, OLD_SENDER, junk_old)
    first = {k: v for k, v in reused.items() if k != 1}
    empty_first = {k: v for k, v in first.items() if k != 3}
    fill(empty_first, 0, OLD_SENDER, honest_old)

    r_new, r_reused = one(code, pre, honest, PRE_FEE), one(code, reused, honest, 1)
    r_first, r_empty_first = one(code, first, honest, 1), one(code, empty_first, honest, 1)
    a_new, a_reused = one(code, pre, junk, PRE_FEE, ATTACKER), one(code, reused_junk, junk, 1, ATTACKER)
    # the stored record of the junk request: only two words non-zero
    chain = H.Chain(code, dict(pre))
    acc = chain.fund(ATTACKER)
    assert chain.send(acc, H.PREDEPLOY, junk, PRE_FEE).ok
    stored = [chain.sload(4 + words * 1000 + w) for w in range(words)]
    assert stored == queue_words_pr12911(ATTACKER, junk)

    N = 10
    js = [junk_request_pr12911(b"b" + str(i).encode()) for i in range(N)]
    stj = dict(post)
    for i in range(N):
        fill(stj, 10 + i, OLD_SENDER, junk_request_pr12911(b"bo" + str(i).encode()))
    b_reused, b_new = batch(code, stj, js, 1), batch(code, pre, js, PRE_FEE)
    per = lambda r: {"g_R": r.gas_used / N, "s_R": r.state_gas / N, "e_R": r.execution_gas / N, "f_R": r.floor / N, "exec_gas_raw": r.exec_raw / N}  # noqa: E731

    cases = {
        "new_slots": case(r_new, "honest, before activation, all 6 words into empty slots", nonzero_words=nz_honest),
        "reused_slots": case(r_reused, "honest, after activation, overwriting old honest data, not first in block"),
        "first_in_block_extra": diff(r_first, r_reused, "first registration of a block after activation: count slot from zero"),
        "attacker_new_slots": case(a_new, "junk with target_pubkey and sweep_threshold zeroed, empty slots, before activation", nonzero_words=nz),
        "attacker_reused_slots": case(a_reused, "same junk after activation over earlier junk with the same zero pattern", nonzero_words=nz),
    }
    cases["first_in_block_extra"]["second_variant_queue_was_empty"] = diff(r_empty_first, r_reused, "queue empty at block start: count and tail from zero")
    batched = {"n_per_tx": N, "attacker_reused_slots": per(b_reused), "attacker_new_slots": per(b_new)}
    cap = lambda c, b: int(b // max(c["e_R"], c["s_R"]))  # noqa: E731
    keys = ["new_slots", "reused_slots", "attacker_new_slots", "attacker_reused_slots"]
    pin = PIN["contracts"]["pr12911_validator_runtime"]
    return {
        "status": "open PR, unmerged: sensitivity only; the main cases above use the merged revision 03b1c72",
        "pr": 12911,
        "head": next(p["head"] for p in PIN["unmerged_prs_sensitivity_only"] if p["pr"] == 12911),
        "bytecode_keccak256": pin["keccak256"],
        "calldata_bytes": 2064,
        "storage_words_per_request": words,
        "layout": "w0 = target[40:48] ++ sweep ++ 0x0000 ++ sender; w1 = pubkey[0:32]; w2 = pubkey[32:48] ++ pq_data[0:16]; w3 = pq_data[16:48]; w4 = pq_data[48:72] ++ target[0:8]; w5 = target[8:40]",
        "cases": cases,
        "per_block_capacity": {k: cap(cases[k], G) for k in keys},
        "per_block_capacity_at_target": {k: cap(cases[k], T_G) for k in keys},
        "batching": batched,
        "per_block_capacity_batched": {k: cap(batched[k], G) for k in ["attacker_new_slots", "attacker_reused_slots"]},
        "min_nonzero_words": nz,
        "delta_vs_merged": {k: {f: cases[k][f] - merged[k][f] for f in ["g_R", "s_R", "e_R", "f_R", "exec_gas_raw"]} for k in keys},
    }


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--only-pr12911", action="store_true", help="recompute only the pr12911_sensitivity block of the existing JSON")
    args = ap.parse_args()
    out_path = ROOT / "inputs" / "registration_gas.json"
    if args.only_pr12911:
        out = json.loads(out_path.read_text())
        out["pr12911_sensitivity"] = pr12911_block(out["cases"])
        out_path.write_text(json.dumps(out, indent=2, default=float) + "\n")
        print(json.dumps(out["pr12911_sensitivity"], indent=1, default=float))
        return
    honest = honest_request(b"1")
    honest_old = honest_request(b"old")
    junk = junk_request(b"1")
    junk_old = junk_request(b"old")
    junk3 = junk_request(b"3", zero_root_suffix=0)
    for d in (honest, honest_old, junk, junk_old, junk3):
        pk = d[48:84]
        assert L.verify(pk, L.pop_message(1, d[:48], pk), d[120:])
    nz = lambda d, s=ATTACKER: sum(1 for w in queue_words(s, d) if w)  # noqa: E731

    # ---------------- EIP-8483 (dynamic fee) contract ----------------
    # Pre-activation: excess = EXCESS_PRE_FORK, count and tail only grow (no system call).
    pre = {0: EXCESS_PRE_FORK, 1: 1000, 3: 1000}
    # Post-activation, not the first registration of the block, queue non-empty (head 0, tail 10).
    post = {1: 5, 3: 10}
    post_reused = dict(post)
    prefill(post_reused, 10, OLD_SENDER, honest_old)
    post_reused_junk = dict(post)
    prefill(post_reused_junk, 10, OLD_SENDER, junk_old)
    post_first = {k: v for k, v in post_reused.items() if k != 1}  # count = 0 after system call
    post_empty_first = {k: v for k, v in post_first.items() if k != 3}  # queue empty: tail = 0
    for i in range(1):
        prefill(post_empty_first, 0, OLD_SENDER, honest_old)

    r_new = one(EIP_CODE, pre, honest, PRE_FEE)
    r_new_post = one(EIP_CODE, post, honest, 1)
    r_reused = one(EIP_CODE, post_reused, honest, 1)
    r_first = one(EIP_CODE, post_first, honest, 1)
    r_empty_first = one(EIP_CODE, post_empty_first, honest, 1)
    r_first_pre = one(EIP_CODE, {0: EXCESS_PRE_FORK}, honest, PRE_FEE)  # very first registration ever

    a_new = one(EIP_CODE, pre, junk, PRE_FEE, ATTACKER)
    a_new_3w = one(EIP_CODE, pre, junk3, PRE_FEE, ATTACKER)
    a_reused = one(EIP_CODE, post_reused_junk, junk, 1, ATTACKER)
    a_reused_over_honest = one(EIP_CODE, post_reused, junk, 1, ATTACKER)
    a_new_post = one(EIP_CODE, post, junk, 1, ATTACKER)

    cases = {
        "new_slots": case(r_new, "all 5 queue words written to empty slots; measured before activation (excess = EXCESS_PRE_FORK, fixed fee, count and tail non-zero)"),
        "reused_slots": case(r_reused, "after activation, queue words overwrite old non-zero honest data; not the first registration of the block; fee 1 wei"),
        "first_in_block_extra": diff(r_first, r_reused, "extra for the first registration of a block after activation: the request-count slot, reset to 0 by the system call, is written from zero (one new slot). Add second_variant if the queue was empty (tail also reset to 0)"),
        "attacker_new_slots": case(a_new, "cheapest junk request that still verifies, into empty slots before activation: zero BLS key, zero leanXMSS parameter, root ground to end in 2 zero bytes, zero pq_data[36:72]; only w0 and w2 non-zero", nonzero_words=nz(junk)),
        "attacker_reused_slots": case(a_reused, "same junk request after activation, overwriting an earlier junk record with the same zero pattern (w0 and w2 change, zero words stay zero)", nonzero_words=nz(junk)),
    }
    cases["first_in_block_extra"]["second_variant_queue_was_empty"] = diff(r_empty_first, r_reused, "first registration of a block when the queue was empty at block start: count and tail both written from zero (two new slots)")
    variants = {
        "new_slots_after_activation": case(r_new_post, "honest, after activation, queue past its high-water mark (empty slots), not first in block, fee 1 wei"),
        "first_registration_ever": case(r_first_pre, "very first registration after deployment: count and tail also written from zero (7 new slots)"),
        "attacker_new_slots_no_root_grinding": case(a_new_3w, "junk without grinding the root: w0, w2, w3 non-zero", nonzero_words=nz(junk3)),
        "attacker_reused_over_honest_data": case(a_reused_over_honest, "junk over old honest data: zero writes clear 3 slots (refund, not counted by block accounting)", nonzero_words=nz(junk)),
        "attacker_new_slots_after_activation": case(a_new_post, "junk into empty slots after activation", nonzero_words=nz(junk)),
    }

    # ---------------- constant-fee contract (PR #12906) ----------------
    cf_new = one(CF_CODE, {3: 1000}, honest, PRE_FEE)
    cf_reused_st = {3: 10}
    prefill(cf_reused_st, 10, OLD_SENDER, honest_old)
    cf_reused = one(CF_CODE, cf_reused_st, honest, PRE_FEE)
    cf_first_st = {}
    prefill(cf_first_st, 0, OLD_SENDER, honest_old)
    cf_first = one(CF_CODE, cf_first_st, honest, PRE_FEE)
    cf_a_new = one(CF_CODE, {3: 1000}, junk, PRE_FEE, ATTACKER)
    cf_junk_st = {3: 10}
    prefill(cf_junk_st, 10, OLD_SENDER, junk_old)
    cf_a_reused = one(CF_CODE, cf_junk_st, junk, PRE_FEE, ATTACKER)
    constant_fee = {
        "new_slots": case(cf_new, "constant-fee bytecode, honest, empty slots"),
        "reused_slots": case(cf_reused, "constant-fee bytecode, honest, overwrite old data, queue non-empty"),
        "first_in_block_queue_was_empty": case(cf_first, "constant-fee bytecode, honest, queue empty at block start: tail written from zero, queue words overwrite old data"),
        "attacker_new_slots": case(cf_a_new, "constant-fee bytecode, junk, empty slots", nonzero_words=nz(junk)),
        "attacker_reused_slots": case(cf_a_reused, "constant-fee bytecode, junk over junk", nonzero_words=nz(junk)),
        "cross_check_vs_existing_analysis": {
            "existing": {"new_slots": [637229, 489600], "after_activation": [149896, 0], "first_of_block": [245549, 97920]},
            "measured": {"new_slots": [cf_new.gas_used, cf_new.state_gas], "after_activation": [cf_reused.gas_used, cf_reused.state_gas], "first_of_block": [cf_first.gas_used, cf_first.state_gas]},
        },
    }

    # ---------------- gas-only hypothetical: no value sent ----------------
    gas_only = {"note": "Gas-only policy: a contract with no fee would take value 0, so TX_VALUE_COST (6,000) drops out of both the intrinsic cost and the floor. Estimated from the constant-fee bytecode with the 6,000 removed analytically (the bytecodes require msg.value >= fee > 0).", "f_R": PIN["fork_rules"]["calldata_floor"]["f_R_without_value"]}

    # ---------------- PoP verification gas vs signature ----------------
    sigs = []
    n_sig = int(os.environ.get("N_SIG", "40"))
    for i in range(n_sig):
        d = honest_request(b"1", r_seed=b"pop" + str(i).encode())  # same key and message, different randomizer and digits
        r = one(EIP_CODE, post_reused, d, 1)  # fresh state for every sample
        x = L.digits(L.message_digest(d[124:142], d[66:84], d[48:66], 0, L.pop_message(1, HONEST_BLS, d[48:84])))
        hist = Counter(x)
        zeros = d.count(0)
        sigs.append({"exec_raw": r.exec_raw, "calldata_zero_bytes": zeros, "n0": hist[0], "n1": hist[1], "n2": hist[2], "n3": hist[3]})
    # remove the calldata part (12 gas less per zero byte) to isolate the verifier
    for s in sigs:
        s["exec_raw_excl_calldata"] = s["exec_raw"] + 12 * s["calldata_zero_bytes"]
    ev = [s["exec_raw_excl_calldata"] for s in sigs]
    pop = {"samples": len(sigs), "exec_raw_excl_calldata_min": min(ev), "exec_raw_excl_calldata_max": max(ev), "range": max(ev) - min(ev), "chain_hashes_per_signature": 72 * 3 - 147, "samples_detail": sigs}
    # per-digit marginal cost by least squares on (n0, n1, n2) with n3 implied (fixed count and sum)
    try:
        import numpy as np

        X = np.array([[1, s["n0"], s["n1"]] for s in sigs], float)
        y = np.array(ev, float)
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        pop["fit"] = {"model": "exec = c + a*n0 + b*n1 (n2, n3 implied by 72 digits summing to 147)", "c": coef[0], "a": coef[1], "b": coef[2], "max_abs_residual": float(np.abs(X @ coef - y).max())}
        # extreme histograms: n0+n1+n2+n3=72, n1+2n2+3n3=147
        vals = []
        for n0 in range(73):
            for n1 in range(73 - n0):
                rem = 72 - n0 - n1
                n3 = 147 - n1 - 2 * rem  # from n1 + 2 n2 + 3 n3 = 147 with n2 = rem - n3
                n2 = rem - n3
                if n3 >= 0 and n2 >= 0:
                    vals.append(coef[0] + coef[1] * n0 + coef[2] * n1)
        pop["fit"]["model_extreme_min"], pop["fit"]["model_extreme_max"] = float(min(vals)), float(max(vals))
    except ImportError:
        pass

    # ---------------- batching ----------------
    N = 10
    hs = [honest_request(str(i).encode()) for i in range(N)]
    st = dict(post)
    for i in range(N):
        prefill(st, 10 + i, OLD_SENDER, honest_request(b"old" + str(i).encode()))
    b_reused = batch(EIP_CODE, st, hs, 1)
    b_new = batch(EIP_CODE, pre, hs, PRE_FEE)
    js = [junk_request(b"b" + str(i).encode()) for i in range(N)]
    stj = dict(post)
    for i in range(N):
        prefill(stj, 10 + i, OLD_SENDER, junk_request(b"bo" + str(i).encode()))
    b_a_reused = batch(EIP_CODE, stj, js, 1)
    b_a_new = batch(EIP_CODE, pre, js, PRE_FEE)
    per = lambda r: {"g_R": r.gas_used / N, "s_R": r.state_gas / N, "e_R": r.execution_gas / N, "f_R": r.floor / N, "exec_gas_raw": r.exec_raw / N}  # noqa: E731
    batching = {
        "n_per_tx": N,
        "method": "one transaction (value 0) to a pre-funded relay contract that CALLs the predeploy N times with the fee",
        "reused_slots": per(b_reused),
        "new_slots": per(b_new),
        "attacker_reused_slots": per(b_a_reused),
        "attacker_new_slots": per(b_a_new),
    }
    batching["per_registration_saving_gas"] = round(cases["reused_slots"]["e_R"] - batching["reused_slots"]["e_R"])
    batching["per_registration_saving_e_R_attacker_reused"] = round(cases["attacker_reused_slots"]["e_R"] - batching["attacker_reused_slots"]["e_R"])
    batching["material"] = batching["per_registration_saving_gas"] / cases["reused_slots"]["e_R"] > 0.05
    batching["note"] = "Batching saves the per-transaction base (12,000 + 3,000 + 6,000) and makes the count and tail slots warm and already-modified after the first call (no second cold access or STORAGE_WRITE), minus the relay's CALL overhead. The floor per registration falls to 128,896 + 15,000/N."

    # ---------------- capacity and margin ----------------
    def cap(c: dict, budget: int) -> int:
        return budget // max(c["e_R"], c["s_R"])

    capacity = {
        "new_slots": cap(cases["new_slots"], G),
        "reused_slots": cap(cases["reused_slots"], G),
        "attacker_new_slots": cap(cases["attacker_new_slots"], G),
        "attacker_reused_slots": cap(cases["attacker_reused_slots"], G),
    }
    capacity_target = {k: cap(cases[k], T_G) for k in capacity}
    capacity_batched = {k: int(G // max(batching[k]["e_R"], batching[k]["s_R"])) for k in ["new_slots", "reused_slots", "attacker_new_slots", "attacker_reused_slots"]}
    margin = {
        "T_G_over_M_R": T_G // M_R,
        "e_R_reused": cases["reused_slots"]["e_R"],
        "holds": cases["reused_slots"]["e_R"] >= T_G / M_R,
        "e_R_attacker_reused": cases["attacker_reused_slots"]["e_R"],
        "holds_attacker": cases["attacker_reused_slots"]["e_R"] >= T_G / M_R,
        "e_R_attacker_reused_batched": batching["attacker_reused_slots"]["e_R"],
        "holds_attacker_batched": batching["attacker_reused_slots"]["e_R"] >= T_G / M_R,
        "ratio_attacker_batched": batching["attacker_reused_slots"]["e_R"] / (T_G / M_R),
    }

    word_analysis = {
        "word_0": "msg.sender (CALLER), right-aligned: always non-zero",
        "word_1": "validator_pubkey[0:32]: the contract never checks the BLS key (no decoding, subgroup or non-zero check); only the PoP message hashes it. Can be zero.",
        "word_2": "validator_pubkey[32:48] ++ pq_data[0:16]: pubkey part can be zero, but pq_data[0:16] is the first 16 bytes of the leanXMSS root, a Keccak output the verifier compares with the path it computes. Zeroing 16 bytes needs ~2^128 work: always non-zero.",
        "word_3": "pq_data[16:48] = root[16:18] ++ parameter P (18 bytes) ++ pq_data[36:48]. P is a free public parameter (verifier only uses it as hash input), so it can be zero. root[16:18] is ground to zero in ~2^16 hashes by varying a path sibling (siblings are free: only leaf 0 is ever checked). pq_data[36:48] is never read. Can be zero.",
        "word_4": "pq_data[48:72] (24 bytes, last 8 bytes of the word are padding): never read by the contract. Can be zero.",
        "min_nonzero_words": nz(junk),
        "nonzero_words_without_root_grinding": nz(junk3),
        "checks_in_bytecode": "calldatasize == 2014; msg.value >= fee; signature leaf index (bytes 120:124) == 0; digest digit sum == 147; path from leaf 0 reaches pq_data[0:18]. Nothing else.",
    }

    notes = [
        f"Proofs of possession are made with scripts/evm/leanxmss.py; the port verifies the 5 execution-specs fixture proofs (chain 1). Measurements use chain id {H.CHAIN_ID}.",
        "Honest e_R is set by execution gas (about 160k), not by the calldata floor (149,896): the dynamic-fee bytecode writes the count slot (12,100 gas) and the honest calldata is almost all non-zero bytes at 16 gas.",
        "Junk requests have about 104 more zero calldata bytes and 3 zero SSTOREs (2,100 each instead of 12,100), so their execution gas falls below the floor and e_R = f_R.",
        "In the reused-slot case, writing zero over old non-zero data costs STORAGE_WRITE and earns a refund the sender keeps (g_R falls) but block accounting ignores (EIP-7778), so e_R is unchanged.",
        "Before activation the count and tail slots never reset, so there is no first-in-block extra; after activation the count resets every block (+1 new slot for the first registration) and the tail resets when the queue empties.",
        "per_block_capacity uses G = 200M on the larger of the two budgets; per_block_capacity_at_target uses T_G = 100M, the relevant cap for a sustained pre-activation backlog that does not raise the base fee without bound.",
    ]

    out = {
        "provenance": {
            "script": "scripts/s1b_measure_gas.py",
            "command": ".venv-evm/bin/python scripts/s1b_measure_gas.py  (after: bash scripts/evm/setup_evm_venv.sh)",
            "run_date": dt.date.today().isoformat(),
            "execution_specs_commit": PIN["provenance"]["execution_specs_commit"],
            "fork": "bogota",
            "bytecode_keccak256": PIN["contracts"]["validator_runtime"]["keccak256"],
            "constant_fee_bytecode_keccak256": PIN["contracts"]["constant_fee_validator_runtime"]["keccak256"],
            "eips_commit": PIN["provenance"]["eips_repo_commit"],
            "leanxmss_reference": "ethereum/leanxmss-evm-verifier b7378cb contracts/test/helpers/LeanXmssReference.sol (leanVM bindings-v0.23.0-beta.3)",
        },
        "cases": cases,
        "attacker_word_analysis": word_analysis,
        "per_block_capacity": capacity,
        "per_block_capacity_at_target": capacity_target,
        "per_block_capacity_batched": capacity_batched,
        "margin_condition": margin,
        "batching": batching,
        "variants": variants,
        "constant_fee_contract": constant_fee,
        "gas_only_policy": gas_only,
        "pop_verification_gas": pop,
        "notes": notes,
    }
    out["pr12911_sensitivity"] = pr12911_block(cases)
    (ROOT / "inputs" / "registration_gas.json").write_text(json.dumps(out, indent=2, default=float) + "\n")

    # figure
    try:
        os.environ.setdefault("MPLCONFIGDIR", os.environ.get("TMPDIR", "/tmp"))
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import seaborn as sns

        sns.set_theme(style="whitegrid")
        rows = [("honest, new slots", cases["new_slots"]), ("honest, reused slots", cases["reused_slots"]), ("attacker, new slots", cases["attacker_new_slots"]), ("attacker, reused slots", cases["attacker_reused_slots"])]
        fig, ax = plt.subplots(figsize=(7.5, 3.2))
        labels = [r[0] for r in rows]
        e = [r[1]["e_R"] / 1e3 for r in rows]
        s = [r[1]["s_R"] / 1e3 for r in rows]
        y = range(len(rows))
        ax.barh([i + 0.2 for i in y], e, height=0.4, label="execution budget $e_R$", color="#4C72B0")
        ax.barh([i - 0.2 for i in y], s, height=0.4, label="state budget $s_R$", color="#DD8452")
        ax.axvline(T_G / M_R / 1e3, color="k", ls="--", lw=1)
        ax.text(T_G / M_R / 1e3, len(rows) - 0.45, " $T_G/M_R$", fontsize=8)
        ax.axvline(cases["new_slots"]["f_R"] / 1e3, color="gray", ls=":", lw=1)
        ax.set_yticks(list(y), labels)
        ax.invert_yaxis()
        ax.set_xlabel("gas per registration (thousands)")
        ax.legend(loc="lower right", fontsize=8)
        fig.tight_layout()
        figdir = ROOT / "report" / "figures"
        figdir.mkdir(parents=True, exist_ok=True)
        fig.savefig(figdir / "s1a_gas_budgets.png", dpi=150)
    except ImportError:
        print("matplotlib/seaborn not in .venv-evm: figure skipped (run scripts/s1a_figure.py from .venv)")

    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "description"} for k, v in cases.items()}, indent=1, default=float))
    print("capacity", capacity, capacity_target, capacity_batched)
    print("margin", margin)
    print("cf", constant_fee["cross_check_vs_existing_analysis"])
    print("pop", {k: v for k, v in pop.items() if k != "samples_detail"})
    print("batching", {k: v for k, v in batching.items()})


if __name__ == "__main__":
    main()
