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
    assert r["calldata_floor"]["2394"]["with_value"] == 21_000 + 2394 * 64 == 174_216
    assert r["calldata_floor"]["128"]["with_value"] == 21_000 + 128 * 64


@pytest.mark.parametrize("pol", list(P))
def test_slot_counts(pol):
    c = P[pol]
    assert c["honest_new"]["s"] == 5 * SLOT
    assert c["honest"]["s"] == c["attacker_own"]["s"] == c["attacker_honest"]["s"] == 0
    assert c["attacker_new"]["s"] == SLOT  # a zero consolidation leaves four of the five words zero
    assert c["honest_first_queue_empty"]["g"] == c["honest"]["g"] + c["tail_extra"]["g"]


@pytest.mark.parametrize("pol", ["constant", "gas_only"])
def test_honest_registration_pays_the_calldata_floor(pol):
    c, value = P[pol], pol == "constant"
    floor = PIN["fork_rules"]["calldata_floor"]["2394"]["with_value" if value else "without_value"]
    assert c["honest"]["g"] == c["honest"]["e"] == floor


@pytest.mark.parametrize("pol", list(P))
def test_junk_is_cheapest_over_own_records_and_below_the_growth_threshold(pol):
    c = P[pol]
    assert c["attacker_own"]["e"] < c["attacker_honest"]["e"]
    assert M_R * c["attacker_own"]["e"] < T_G  # junk alone can outpace the drain at the gas target
    assert T_G // c["attacker_new"]["s"] < M_R  # past the high-water mark it cannot, at the target


@pytest.mark.parametrize("pol", list(P))
def test_junk_registration_costs_more_than_a_zero_consolidation(pol):
    c = P[pol]
    assert c["attacker_reg_new"]["s"] == 2 * SLOT  # sender and root[0:16]; root[16:20] ground to zero
    assert c["attacker_reg_own"]["s"] == c["attacker_reg_honest"]["s"] == 0
    for k in ("new", "own", "honest"):
        assert c[f"attacker_reg_{k}"]["e"] > c[f"attacker_{k}"]["e"]  # the verifier call and the larger calldata copy


def test_policies_differ_as_expected():
    con, go, dyn, over = P["constant"], P["gas_only"], P["dynamic"], GAS["dynamic_overhead"]
    for k in ("honest", "attacker_own"):
        assert go[k]["e"] < con[k]["e"]  # no value transfer: no CALL value cost, lower calldata floor
    assert dyn["attacker_own"]["e"] - con["attacker_own"]["e"] == over["attacker_e"]
    assert dyn["honest"]["e"] == con["honest"]["e"]  # the overhead stays under the calldata floor
    assert dyn["tail_extra"]["s"] == 2 * SLOT and con["tail_extra"]["s"] == SLOT


# --------------------------------------------------------------------------- EVM
try:
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts" / "evm")]
    import s1b_measure_gas as M  # noqa: E402
    HAVE_EVM = True
except Exception:  # noqa: BLE001
    HAVE_EVM = False
needs_evm = pytest.mark.skipif(not HAVE_EVM, reason="execution-specs not importable: use .venv-evm")


@needs_evm
def test_junk_is_accepted_and_stored_as_one_nonzero_word():
    chain = M.H.Chain(M.CURRENT, M.storage(1000), verifier=M.VERIFIER)
    r = chain.send(chain.fund(M.SENDER), M.H.PREDEPLOY, M.JUNK, M.FEE)
    assert r.ok and r.state_gas == SLOT
    stored = [chain.sload(4 + 5 * 1000 + w) for w in range(5)]
    assert stored == M.words(M.SENDER, M.JUNK)
    assert sum(w != 0 for w in stored) == 1


@needs_evm
def test_rejections():
    h, j = M.registration(b"1"), M.JUNK
    bad_sig = h[:-1] + bytes([h[-1] ^ 1])
    zero_prefix = h[:48] + bytes(32) + h[80:]  # a registration may not start pq_data with 32 zero bytes
    bad_consolidation = j[:48] + b"\x01" + j[49:]  # a consolidation must
    chain = M.H.Chain(M.CURRENT, M.storage(1000), verifier=M.VERIFIER)
    a = chain.fund(M.SENDER)
    for d, fee in ((bad_sig, M.FEE), (zero_prefix, M.FEE), (bad_consolidation, M.FEE), (h, M.FEE - 1), (j, M.FEE - 1), (j[:127], M.FEE)):
        assert not chain.send(a, M.H.PREDEPLOY, d, fee).ok
    assert chain.send(a, M.H.PREDEPLOY, h, M.FEE).ok


@needs_evm
def test_registration_needs_the_verifier():
    chain = M.H.Chain(M.CURRENT, M.storage(1000))  # no code at the verifier address
    a = chain.fund(M.SENDER)
    assert not chain.send(a, M.H.PREDEPLOY, M.registration(b"1"), M.FEE).ok
    assert chain.send(a, M.H.PREDEPLOY, M.JUNK, M.FEE).ok


@needs_evm
def test_gas_only_bytecode_accepts_zero_value():
    chain = M.H.Chain(M.GAS_ONLY, M.storage(1000), verifier=M.VERIFIER)
    a = chain.fund(M.SENDER)
    assert chain.send(a, M.H.PREDEPLOY, M.JUNK, 0).ok and chain.send(a, M.H.PREDEPLOY, M.registration(b"1"), 0).ok


@needs_evm
def test_honest_new_matches_json():
    r = M.direct(M.CURRENT, M.storage(1000), M.registration(b"1"), M.FEE)
    c = P["constant"]["honest_new"]
    assert (r["g"], r["s"], r["e"]) == (c["g"], c["s"], c["e"])


@needs_evm
def test_junk_registration_is_accepted_and_stored_as_three_nonzero_words():
    d = M.junk_registration()
    chain = M.H.Chain(M.CURRENT, M.storage(1000), verifier=M.VERIFIER)
    r = chain.send(chain.fund(M.SENDER), M.H.PREDEPLOY, d, M.FEE)
    stored = [chain.sload(4 + 5 * 1000 + w) for w in range(5)]
    assert r.ok and r.state_gas == 3 * SLOT and stored == M.words(M.SENDER, d)
    assert [w != 0 for w in stored] == [True, False, True, True, False]
