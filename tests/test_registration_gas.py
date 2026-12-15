"""Consistency checks for inputs/registration_gas.json, and EVM spot checks on the pinned bytecode.

Pure tests run in .venv; EVM tests need .venv-evm (bash scripts/evm/setup_evm_venv.sh) and are
skipped otherwise:  .venv-evm/bin/python -m pytest tests/test_registration_gas.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GAS = json.loads((ROOT / "inputs/registration_gas.json").read_text())
PIN = json.loads((ROOT / "inputs/eip8483_pin.json").read_text())
P = GAS["policies"]
SLOT = 97_920
T_G, M_R = 100_000_000, 1024


def test_state_gas_per_slot_and_calldata_floor():
    r = PIN["fork_rules"]
    assert r["state_gas_per_new_slot"] == SLOT
    assert r["calldata_floor_2064"]["with_value"] == 21_000 + 2064 * 64 == 153_096


@pytest.mark.parametrize("pol", list(P))
def test_slot_counts(pol):
    c = P[pol]
    assert c["honest_new"]["s"] == 6 * SLOT
    assert c["honest"]["s"] == c["attacker_own"]["s"] == c["attacker_honest_no_target"]["s"] == 0
    assert c["attacker_new"]["s"] == 2 * SLOT  # the cheapest junk leaves four of the six words zero
    assert c["honest_first_queue_empty"]["g"] == c["honest"]["g"] + c["tail_extra"]["g"]


@pytest.mark.parametrize("pol", list(P))
def test_junk_is_cheapest_over_own_records_and_below_the_growth_threshold(pol):
    c = P[pol]
    assert c["attacker_own"]["e"] < c["attacker_honest_no_target"]["e"] < c["attacker_honest"]["e"]
    assert M_R * c["attacker_own"]["e"] < T_G  # junk alone can outpace the drain at the gas target
    assert T_G // c["attacker_new"]["s"] < M_R // 2 + 1  # past the high-water mark it cannot


def test_policies_differ_as_expected():
    con, go, dyn, over = P["constant"], P["gas_only"], P["dynamic"], GAS["dynamic_overhead"]
    for k in ("honest", "attacker_own"):
        assert go[k]["e"] < con[k]["e"]  # no value transfer: no CALL value cost
        assert dyn[k]["e"] - con[k]["e"] == (over["honest_e"] if k == "honest" else over["attacker_e"])
    assert dyn["tail_extra"]["s"] == 2 * SLOT and con["tail_extra"]["s"] == SLOT


def test_matches_eip_text_within_300_gas():
    chk = GAS["eip_text_check"]
    c = P["constant"]
    ours = {"honest_new": c["honest_new"]["g"], "first_queue_empty": c["honest_first_queue_empty"]["g"],
            "attacker_new": c["attacker_new"]["g"], "attacker_own": c["attacker_own"]["g"], "attacker_honest": c["attacker_honest"]["g"]}
    for k, v in chk.items():
        assert abs(ours[k] - v) <= 300, k


# --------------------------------------------------------------------------- EVM
try:
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts" / "evm")]
    import s1b_measure_gas as M  # noqa: E402
    HAVE_EVM = True
except Exception:  # noqa: BLE001
    HAVE_EVM = False
needs_evm = pytest.mark.skipif(not HAVE_EVM, reason="execution-specs not importable: use .venv-evm")


@needs_evm
def test_junk_is_accepted_and_stored_as_two_nonzero_words():
    d = M.with_target(M.junk_request(b"1"), False)
    chain = M.H.Chain(M.CURRENT, M.storage(1000))
    r = chain.send(chain.fund(M.SENDER), M.H.PREDEPLOY, d, M.FEE)
    assert r.ok and r.state_gas == 2 * SLOT
    stored = [chain.sload(4 + 6 * 1000 + w) for w in range(6)]
    assert stored == M.words(M.SENDER, d)
    assert sum(w != 0 for w in stored) == 2


@needs_evm
def test_corrupted_junk_and_short_fee_are_rejected():
    d = bytearray(M.with_target(M.junk_request(b"1"), False))
    d[48] ^= 1  # flip a root bit
    chain = M.H.Chain(M.CURRENT, M.storage(1000))
    a = chain.fund(M.SENDER)
    assert not chain.send(a, M.H.PREDEPLOY, bytes(d), M.FEE).ok
    assert not chain.send(a, M.H.PREDEPLOY, M.with_target(M.junk_request(b"1"), False), M.FEE - 1).ok


@needs_evm
def test_gas_only_bytecode_accepts_zero_value():
    d = M.with_target(M.junk_request(b"1"), False)
    chain = M.H.Chain(M.GAS_ONLY, M.storage(1000))
    assert chain.send(chain.fund(M.SENDER), M.H.PREDEPLOY, d, 0).ok


@needs_evm
def test_honest_new_matches_json():
    r = M.direct(M.CURRENT, M.storage(1000), M.with_target(M.honest_request(b"1"), True), M.FEE)
    c = P["constant"]["honest_new"]
    assert (r["g"], r["s"], r["e"]) == (c["g"], c["s"], c["e"])
