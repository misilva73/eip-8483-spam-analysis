"""Step 1b: gas per registration, measured on the execution-specs EVM.

    .venv-evm/bin/python scripts/s1b_measure_gas.py      (create the venv with scripts/evm/setup_evm_venv.sh)

Runs the pinned bytecode (inputs/eip8483_pin.json) through the Bogota fork's own
process_transaction. Writes inputs/registration_gas.json with one block per policy:

- constant: the current EIP bytecode (0.0005 ETH fee);
- gas_only: the same bytecode with its fee constant set to zero, so calls carry no value;
- dynamic: the current bytecode plus the per-request extra of the dynamic-fee logic, measured as
  the difference between two earlier revisions that differ only in their fee logic.

Honest requests are sent one per transaction. Attacker requests go through a relay contract that
holds one request and calls the predeploy with it many times, so the transaction base and the
EIP-7976 calldata floor are paid once per transaction; per-request values are marginal costs.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "evm"))

import harness as H  # noqa: E402
import leanxmss as L  # noqa: E402
from pq_requests import honest_request, junk_request  # noqa: E402

FEE, M_R, T_G = 500_000_000_000_000, 1024, 100_000_000
TX_EXEC_CAP = 16_777_216
SENDER, OLD, RELAY = 0xAAAA0001, 0xBBBB0002, 0x5E1A70001
PIN = json.loads((ROOT / "inputs" / "eip8483_pin.json").read_text())


def code(name: str) -> bytes:
    return bytes.fromhex((ROOT / PIN["revisions"][name]["file"]).read_text().strip()[2:])


CURRENT = code("current")
FEE_PUSH = bytes.fromhex("6601c6bf52634000")
assert CURRENT.count(FEE_PUSH) == 1
GAS_ONLY = CURRENT.replace(FEE_PUSH, b"\x66" + bytes(7))  # same length and jump targets; msg.value >= 0 always holds


# ------------------------------------------------------------------ requests and queue records
def with_target(d: bytes, target: bool) -> bytes:
    """2,014-byte request -> current 2,064-byte layout (target_pubkey and sweep_threshold before the signature)."""
    t = (L.k256(b"target" + d[:8]) + L.k256(b"t2" + d[:8]))[:48] if target else bytes(48)
    return d[:120] + t + ((2048).to_bytes(2, "little") if target else bytes(2)) + d[120:]


def words(sender: int, d: bytes) -> list[int]:
    """The stored record: 6 words for the current layout, 5 for the 2,014-byte one."""
    pk, pq = d[:48], d[48:120]
    if len(d) == 2014:
        w = [sender.to_bytes(32, "big"), pk[:32], pk[32:48] + pq[:16], pq[16:48], pq[48:72] + bytes(8)]
    else:
        tg, sw = d[120:168], d[168:170]
        w = [tg[40:48] + sw + bytes(2) + sender.to_bytes(20, "big"), pk[:32], pk[32:48] + pq[:16], pq[16:48], pq[48:72] + tg[:8], tg[8:40]]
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
    chain = H.Chain(c, st)
    r = chain.send(chain.fund(SENDER), H.PREDEPLOY, d, fee)
    assert r.ok, r
    return {"g": r.gas_used, "s": r.state_gas, "e": r.execution_gas, "raw": r.exec_raw}


def replay(c: bytes, d: bytes, n: int, fee: int, prior: str | None) -> H.TxResult:
    """n replays of junk d; prior = what the n target positions held before (None = empty slots)."""
    old = {"own": lambda i: (RELAY, d), "honest": lambda i: (OLD, with_target(honest_request(b"o%d" % i), True)),
           "honest_no_target": lambda i: (OLD, with_target(honest_request(b"o%d" % i), False))}
    if len(d) == 2014:
        old["honest"] = lambda i: (OLD, honest_request(b"o%d" % i))
    st = storage(1000, []) if prior is None else storage(10, [old[prior](i) for i in range(n)])
    chain = H.Chain(c, st)
    a = chain.fund(SENDER)
    rel = chain.deploy(RELAY, relay(fee, len(d)))
    return chain.send(a, rel, n.to_bytes(32, "big") + d, 0, gas=190_000_000)


def marginal(c: bytes, d: bytes, fee: int, prior: str | None, n1: int = 4, n2: int = 14) -> dict:
    """Per-request cost from two batch sizes, both large enough that the transaction is above its calldata floor."""
    r1, r2 = replay(c, d, n1, fee, prior), replay(c, d, n2, fee, prior)
    assert r1.ok and r2.ok
    per = {"g": (r2.gas_used - r1.gas_used) / (n2 - n1), "s": (r2.state_gas - r1.state_gas) / (n2 - n1), "e": (r2.execution_gas - r1.execution_gas) / (n2 - n1)}
    return per | {"tx_overhead_e": r1.execution_gas - n1 * per["e"]}


def policy_block(c: bytes, fee: int) -> dict:
    h, h_old, j = with_target(honest_request(b"1"), True), with_target(honest_request(b"old"), True), with_target(junk_request(b"1"), False)
    assert all(L.verify(d[48:84], L.pop_message(1, d[:48], d[48:84]), d[170:]) for d in (h, j))
    out = {
        "honest_new": direct(c, storage(1000), h, fee),
        "honest": direct(c, storage(10, [(OLD, h_old)]), h, fee),
        "honest_first_queue_empty": direct(c, {k: v for k, v in storage(0, [(OLD, h_old)]).items() if k != 3}, h, fee),
        "attacker_new": marginal(c, j, fee, None),
        "attacker_own": marginal(c, j, fee, "own"),
        "attacker_honest": marginal(c, j, fee, "honest"),
        "attacker_honest_no_target": marginal(c, j, fee, "honest_no_target"),
    }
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
    add = lambda c, de: {k: v + de if k in ("g", "e") else v for k, v in c.items()}  # noqa: E731
    dynamic = {k: add(v, over["honest_e"] if k.startswith("honest") else over["attacker_e"]) for k, v in const.items() if k != "tail_extra"}
    for b in (const, gas_only, dynamic):
        for v in b.values():
            v.pop("raw", None)
    slot = over["count_slot_state"]
    dynamic["first_extra"] = {"g": slot, "s": slot, "e": 0}  # count slot, queue non-empty
    dynamic["tail_extra"] = {"g": 2 * slot, "s": 2 * slot, "e": 0}  # count and tail slots, queue was empty
    dynamic["honest_first_queue_empty"] = {k: dynamic["honest"][k] + dynamic["tail_extra"][k] for k in "gse"}
    j = with_target(junk_request(b"1"), False)
    n_max = int((TX_EXEC_CAP - const["attacker_own"]["tx_overhead_e"]) // const["attacker_own"]["e"])
    ok = replay(CURRENT, j, n_max, FEE, "own").ok
    out = {
        "provenance": {"script": "scripts/s1b_measure_gas.py", "run_date": dt.date.today().isoformat(),
                       "execution_specs_commit": PIN["provenance"]["execution_specs_commit"],
                       "eip_commit": PIN["revisions"]["current"]["commit"], "bytecode_keccak256": PIN["revisions"]["current"]["keccak256"]},
        "units": "g = gas the sender pays, s = state gas, e = gas counted against the block's execution budget (before refunds)",
        "cases": {
            "honest_new": "honest request with a consolidation target, before activation: six new slots",
            "honest": "honest request after activation, overwriting an older honest record",
            "tail_extra": "extra for the first request of a block when the queue was empty at block start",
            "attacker_new": "replayed junk into empty slots (before activation, or past the queue's high-water mark)",
            "attacker_own": "replayed junk over the attacker's own identical earlier records",
            "attacker_honest": "replayed junk over honest records with a target",
            "attacker_honest_no_target": "replayed junk over honest records without a target (sixth word zero)",
        },
        "policies": {"constant": const, "gas_only": gas_only, "dynamic": dynamic},
        "dynamic_overhead": over,
        "replays_per_transaction": {"n_max": n_max, "ok": ok, "limit": "EIP-7825 execution cap of 16,777,216 gas per transaction"},
        "eip_text_check": {"honest_new": 748_421, "first_queue_empty": 258_821, "attacker_new": 258_066, "attacker_own": 42_226, "attacker_honest": 81_781},
    }
    (ROOT / "inputs" / "registration_gas.json").write_text(json.dumps(out, indent=2) + "\n")
    for pol, b in out["policies"].items():
        print(pol, {k: (round(v["g"]), round(v["s"]), round(v["e"])) for k, v in b.items()})
    print("dynamic overhead", over["honest_e"], over["attacker_e"], "n_max", n_max, ok)


if __name__ == "__main__":
    main()
