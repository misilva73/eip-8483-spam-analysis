"""Step 1b: gas per registration, measured on the execution-specs EVM.

    .venv-evm/bin/python scripts/s1b_measure_gas.py      (create the venv with scripts/evm/setup_evm_venv.sh)

Runs the pinned bytecode (inputs/eip8483_pin.json) through the Bogota fork's own
process_transaction. Writes inputs/registration_gas.json with one block per policy:

- constant: the current contract (0.0005 ETH fee), with the standalone leanXMSS verifier it calls;
- gas_only: the same bytecode with its fee constant set to zero, so calls carry no value;
- dynamic: the current bytecode plus the per-request extra of the dynamic-fee logic, measured as
  the difference between two earlier revisions that differ only in their fee logic.

Honest requests are signed 2,394-byte registrations sent one per transaction. Junk is the cheapest
request the contract accepts: a 128-byte consolidation of zero bytes, which needs no proof of
possession. It goes through a relay contract that holds one request and calls the predeploy with it
many times, so the transaction base and the EIP-7976 calldata floor are paid once per transaction;
per-request values are marginal costs.

For the scenario of a contract without consolidations, junk is the cheapest registration instead
(attacker_reg_*): one signed request with zero keys, replayed. Its record keeps three non-zero words;
an attacker grinding the key (2^32 hashes) keeps two, so the cost of one non-zero word, measured on
consolidations, is subtracted.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "evm"))

import harness as H  # noqa: E402
from pq_requests import JUNK, JUNK_ONE_MORE_WORD, consolidation, honest_request, junk_registration, junk_request, registration  # noqa: E402

FEE, M_R, T_G = 500_000_000_000_000, 1024, 100_000_000
TX_EXEC_CAP = 16_777_216
SENDER, OLD, RELAY = 0xAAAA0001, 0xBBBB0002, 0x5E1A70001
PIN = json.loads((ROOT / "inputs" / "eip8483_pin.json").read_text())


def code(name: str) -> bytes:
    return bytes.fromhex((ROOT / PIN["revisions"][name]["file"]).read_text().strip()[2:])


CURRENT, VERIFIER = code("current"), bytes.fromhex((ROOT / PIN["verifier"]["file"]).read_text().strip()[2:])
FEE_PUSH = bytes.fromhex("6601c6bf52634000")
assert CURRENT.count(FEE_PUSH) == 1
GAS_ONLY = CURRENT.replace(FEE_PUSH, b"\x66" + bytes(7))  # same length and jump targets; msg.value >= 0 always holds


# ------------------------------------------------------------------ requests and queue records
def words(sender: int, d: bytes) -> list[int]:
    """The 5 stored words: current layout (2,394-byte registration or 128-byte consolidation) or 2,014-byte one."""
    pk = d[:48]
    if len(d) == 2014:
        pq = d[48:120]
        w = [sender.to_bytes(32, "big"), pk[:32], pk[32:48] + pq[:16], pq[16:48], pq[48:72] + bytes(8)]
    else:
        pq, sw = d[48:128], (d[128:130] if len(d) == 2394 else bytes(2))
        w = [sw + bytes(10) + sender.to_bytes(20, "big"), pk[:32], pk[32:48] + pq[:16], pq[16:48], pq[48:80]]
    return [int.from_bytes(x, "big") for x in w]


def storage(tail: int, records: list[tuple[int, bytes]] = ()) -> dict:
    """Queue with the given tail; records written at positions tail, tail + 1, ..."""
    st = {3: tail}
    for i, (sender, d) in enumerate(records):
        n = len(words(sender, d))
        st.update({4 + n * (tail + i) + w: v for w, v in enumerate(words(sender, d)) if v})
    return st


def relay(fee: int, size: int) -> bytes:
    """calldata = n (32 bytes) ++ request: copy the request once, then CALL the predeploy with it n times."""
    addr, sz = bytes(H.PREDEPLOY), size.to_bytes(2, "big")
    pre = b"\x61" + sz + b"\x60\x20\x5f\x37" + b"\x5f\x35"
    body = b"\x5b\x5f\x5f\x61" + sz + b"\x5f\x7f" + fee.to_bytes(32, "big") + b"\x73" + addr + b"\x5a\xf1"
    body += b"\x15\x61RR\x57" + b"\x60\x01\x90\x03" + b"\x80\x61" + len(pre).to_bytes(2, "big") + b"\x57\x00"
    return pre + body.replace(b"RR", (len(pre) + len(body)).to_bytes(2, "big")) + b"\x5b\x5f\x5f\xfd"


def direct(c: bytes, st: dict, d: bytes, fee: int) -> dict:
    chain = H.Chain(c, st, verifier=VERIFIER)
    r = chain.send(chain.fund(SENDER), H.PREDEPLOY, d, fee)
    assert r.ok, r
    return {"g": r.gas_used, "s": r.state_gas, "e": r.execution_gas, "raw": r.exec_raw, "floor": r.floor}


def replay(c: bytes, d: bytes, n: int, fee: int, prior: str | None) -> H.TxResult:
    """n replays of junk d; prior = what the n target positions held before (None = empty slots)."""
    honest = honest_request if len(d) == 2014 else registration
    old = {"own": lambda i: (RELAY, d), "honest": lambda i: (OLD, honest(b"o%d" % i))}
    st = storage(1000, []) if prior is None else storage(10, [old[prior](i) for i in range(n)])
    chain = H.Chain(c, st, verifier=VERIFIER)
    a = chain.fund(SENDER)
    rel = chain.deploy(RELAY, relay(fee, len(d)))
    return chain.send(a, rel, n.to_bytes(32, "big") + d, 0, gas=190_000_000)


def marginal(c: bytes, d: bytes, fee: int, prior: str | None, n1: int = 4, n2: int = 14) -> dict:
    """Per-request cost from two batch sizes, both large enough that the transaction is above its calldata floor."""
    r1, r2 = replay(c, d, n1, fee, prior), replay(c, d, n2, fee, prior)
    assert r1.ok and r2.ok and r1.exec_raw > r1.floor
    per = {"g": (r2.gas_used - r1.gas_used) / (n2 - n1), "s": (r2.state_gas - r1.state_gas) / (n2 - n1), "e": (r2.execution_gas - r1.execution_gas) / (n2 - n1)}
    return per | {"tx_overhead_e": r1.execution_gas - n1 * per["e"]}


def policy_block(c: bytes, fee: int) -> dict:
    h, h_old = registration(b"1"), registration(b"old")
    queue_empty = {k: v for k, v in storage(0, [(OLD, h_old)]).items() if k != 3}  # tail slot zero, old record at position 0
    out = {
        "honest_new": direct(c, storage(1000), h, fee),
        "honest": direct(c, storage(10, [(OLD, h_old)]), h, fee),
        "honest_first_queue_empty": direct(c, queue_empty, h, fee),
        "consolidation_first_queue_empty": direct(c, queue_empty, consolidation(b"1"), fee),
        "attacker_new": marginal(c, JUNK, fee, None),
        "attacker_own": marginal(c, JUNK, fee, "own"),
        "attacker_honest": marginal(c, JUNK, fee, "honest"),
    }
    jr = junk_registration()
    for prior, k in ((None, "new"), ("own", "own"), ("honest", "honest")):
        m = marginal(c, jr, fee, prior)
        if prior != "own":  # over identical records the extra word is a no-op too
            more, base = marginal(c, JUNK_ONE_MORE_WORD, fee, prior), out[f"attacker_{k}"]
            m = {x: v - (more[x] - base[x]) if x in "gse" else v for x, v in m.items()}
        out[f"attacker_reg_{k}"] = m
    out["tail_extra"] = {k: out["honest_first_queue_empty"][k] - out["honest"][k] for k in "gse"}
    return out


def dynamic_overhead() -> dict:
    """Extra gas of the dynamic-fee logic: dynamic_reference minus constant_reference, 2,014-byte requests."""
    dyn, cst = code("dynamic_reference"), code("constant_reference")
    h, h_old, j = honest_request(b"1"), honest_request(b"old"), junk_request(b"1")
    post = lambda st, dynamic: st | ({1: 5} if dynamic else {})  # noqa: E731  dynamic: per-block count slot non-zero
    d_h = direct(dyn, post(storage(10, [(OLD, h_old)]), True), h, 1)["raw"] - direct(cst, storage(10, [(OLD, h_old)]), h, FEE)["raw"]

    def own(c, dynamic, fee):
        st = post(storage(10, [(RELAY, j)] * 14), dynamic)
        r1, r2 = (H.Chain(c, dict(st)), H.Chain(c, dict(st)))
        res = []
        for chain, n in ((r1, 4), (r2, 14)):
            a = chain.fund(SENDER)
            rel = chain.deploy(RELAY, relay(fee, 2014))
            res.append(chain.send(a, rel, n.to_bytes(32, "big") + j, 0, gas=190_000_000).exec_raw)
        return (res[1] - res[0]) / 10

    return {"honest_e": d_h, "attacker_e": own(dyn, True, 1) - own(cst, False, FEE),
            "count_slot_state": PIN["fork_rules"]["state_gas_per_new_slot"],
            "note": "The dynamic-fee bytecode also re-creates its per-block request-count slot on the first registration of each block (one new slot), plus the tail when the queue was empty."}


def main() -> None:
    const, gas_only, over = policy_block(CURRENT, FEE), policy_block(GAS_ONLY, 0), dynamic_overhead()
    slot = over["count_slot_state"]

    def dyn(k: str, c: dict) -> dict:
        """Constant-fee case plus the dynamic-fee overhead. Honest requests are sent alone, so the calldata
        floor is re-applied to their pre-refund execution gas (they get no refund); the first request of a
        block also re-creates the count slot. Junk replays are far above their transaction's floor."""
        if "raw" not in c:
            return {**c, "g": c["g"] + over["attacker_e"], "e": c["e"] + over["attacker_e"]}
        raw, s = c["raw"] + over["honest_e"], c["s"] + (slot if k.endswith("first_queue_empty") else 0)
        return {"g": max(raw + s, c["floor"]), "s": s, "e": max(raw, c["floor"])}

    dynamic = {k: dyn(k, v) for k, v in const.items() if k != "tail_extra"}
    for b in (const, gas_only, dynamic):
        for v in b.values():
            v.pop("raw", None), v.pop("floor", None)
    dynamic["first_extra"] = {"g": slot, "s": slot, "e": 0}  # count slot, queue non-empty
    dynamic["tail_extra"] = {k: dynamic["honest_first_queue_empty"][k] - dynamic["honest"][k] for k in "gse"}  # count and tail slots
    n_max = int((TX_EXEC_CAP - const["attacker_own"]["tx_overhead_e"]) // const["attacker_own"]["e"])
    ok = replay(CURRENT, JUNK, n_max, FEE, "own").ok
    out = {
        "provenance": {"script": "scripts/s1b_measure_gas.py", "run_date": dt.date.today().isoformat(),
                       "execution_specs_commit": PIN["provenance"]["execution_specs_commit"],
                       "contract": PIN["revisions"]["current"]["source"], "bytecode_keccak256": PIN["revisions"]["current"]["keccak256"],
                       "verifier_keccak256": PIN["verifier"]["keccak256"]},
        "units": "g = gas the sender pays, s = state gas, e = gas counted against the block's execution budget (before refunds)",
        "cases": {
            "honest_new": "honest registration before activation: five new slots",
            "honest": "honest registration after activation, overwriting an older honest record",
            "honest_first_queue_empty": "honest registration alone in its block with the queue empty (re-creates the tail slot)",
            "consolidation_first_queue_empty": "honest consolidation, as honest_first_queue_empty",
            "tail_extra": "extra for the first request of a block when the queue was empty at block start",
            "attacker_new": "replayed junk consolidation (128 zero bytes) into empty slots (before activation, or past the queue's high-water mark)",
            "attacker_own": "replayed junk over the attacker's own identical earlier records",
            "attacker_honest": "replayed junk over honest registration records",
            "attacker_reg_new": "as attacker_new, for junk registrations (zero keys, one signature replayed; scenario without consolidations)",
            "attacker_reg_own": "as attacker_own, for junk registrations",
            "attacker_reg_honest": "as attacker_honest, for junk registrations",
        },
        "policies": {"constant": const, "gas_only": gas_only, "dynamic": dynamic},
        "dynamic_overhead": over,
        "replays_per_transaction": {"n_max": n_max, "ok": ok, "limit": "EIP-7825 execution cap of 16,777,216 gas per transaction"},
    }
    (ROOT / "inputs" / "registration_gas.json").write_text(json.dumps(out, indent=2) + "\n")
    for pol, b in out["policies"].items():
        print(pol, {k: (round(v["g"]), round(v["s"]), round(v["e"])) for k, v in b.items()})
    print("dynamic overhead", over["honest_e"], over["attacker_e"], "n_max", n_max, ok)


if __name__ == "__main__":
    main()
