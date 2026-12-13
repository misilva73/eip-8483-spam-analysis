"""Consistency checks for inputs/registration_gas.json, and EVM spot checks of the key cases.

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
SLOT = 97_920
G, T_G, M_R = 200_000_000, 100_000_000, 1024
REGISTRATION_CASES = ["new_slots", "reused_slots", "attacker_new_slots", "attacker_reused_slots"]


def test_state_gas_per_slot_from_spec():
    assert PIN["fork_rules"]["state_gas"]["per_new_slot"] == SLOT == 64 * 1530


def test_calldata_floor_from_spec():
    f = PIN["fork_rules"]["calldata_floor"]
    assert f["f_R_with_value"] == 12_000 + 3_000 + 6_000 + 2014 * 64 == 149_896
    assert f["f_R_without_value"] == 143_896
    for k in REGISTRATION_CASES:
        assert GAS["cases"][k]["f_R"] == 149_896


@pytest.mark.parametrize("k", REGISTRATION_CASES)
def test_execution_budget_is_max_of_raw_and_floor(k):
    c = GAS["cases"][k]
    assert c["e_R"] == max(c["exec_gas_raw"], c["f_R"])
    assert c["s_R"] % SLOT == 0
    assert c["g_R"] == max(c["exec_gas_raw"] + c["s_R"] - c["refund"], c["f_R"])


def test_slot_counts():
    c = GAS["cases"]
    assert c["new_slots"]["s_R"] == 5 * SLOT
    assert c["reused_slots"]["s_R"] == 0
    assert c["first_in_block_extra"]["s_R"] == SLOT
    assert c["first_in_block_extra"]["second_variant_queue_was_empty"]["s_R"] == 2 * SLOT
    assert c["attacker_new_slots"]["nonzero_words"] == GAS["attacker_word_analysis"]["min_nonzero_words"] == 2
    assert c["attacker_new_slots"]["s_R"] == 2 * SLOT
    assert c["attacker_reused_slots"]["s_R"] == 0


def test_capacity_formula():
    for k, v in GAS["per_block_capacity"].items():
        c = GAS["cases"][k]
        assert v == G // max(c["e_R"], c["s_R"])
        assert GAS["per_block_capacity_at_target"][k] == T_G // max(c["e_R"], c["s_R"])


def test_margin_condition():
    m = GAS["margin_condition"]
    assert m["T_G_over_M_R"] == T_G // M_R == 97_656
    assert m["holds"] == (GAS["cases"]["reused_slots"]["e_R"] >= T_G / M_R)


def test_constant_fee_cross_check_reproduces_existing_analysis():
    # Same state gas; total within the signature-dependent spread of PoP verification and
    # calldata zero bytes (a few hundred gas), since the proofs differ from the original ones.
    x = GAS["constant_fee_contract"]["cross_check_vs_existing_analysis"]
    for k, (gas, state) in x["existing"].items():
        assert x["measured"][k][1] == state
        assert abs(x["measured"][k][0] - gas) <= 600


# --------------------------------------------------------------------------- EVM
try:
    sys.path.insert(0, str(ROOT / "scripts" / "evm"))
    import harness as H  # noqa: E402
    from pq_requests import honest_request, junk_request, queue_words  # noqa: E402

    HAVE_EVM = True
except ImportError:
    HAVE_EVM = False

needs_evm = pytest.mark.skipif(not HAVE_EVM, reason="execution-specs not importable: create .venv-evm (bash scripts/evm/setup_evm_venv.sh) and run with .venv-evm/bin/python -m pytest")


def _code() -> bytes:
    return bytes.fromhex((ROOT / PIN["contracts"]["validator_runtime"]["file"]).read_text().strip()[2:])


def _send(storage: dict, data: bytes, value: int, sender: int = 0xAAAA0001):
    c = H.Chain(_code(), dict(storage))
    a = c.fund(sender)
    return c, c.send(a, H.PREDEPLOY, data, value)


@needs_evm
def test_honest_pre_activation_matches_json():
    _, r = _send({0: 2**256 - 2, 1: 1000, 3: 1000}, honest_request(b"1"), 5 * 10**14)
    assert r.ok
    c = GAS["cases"]["new_slots"]
    assert (r.gas_used, r.state_gas, r.execution_gas) == (c["g_R"], c["s_R"], c["e_R"])


@needs_evm
def test_junk_request_is_accepted_and_writes_two_nonzero_words():
    data = junk_request(b"1")
    chain, r = _send({0: 2**256 - 2, 1: 1000, 3: 1000}, data, 5 * 10**14, sender=0xA77AC0001)
    assert r.ok and r.state_gas == 2 * SLOT
    stored = [chain.sload(4 + 5 * 1000 + w) for w in range(5)]
    assert stored == queue_words(0xA77AC0001, data)
    assert [w != 0 for w in stored] == [True, False, True, False, False]


@needs_evm
def test_corrupted_junk_is_rejected():
    data = bytearray(junk_request(b"1"))
    data[48] ^= 1  # flip a root bit
    _, r = _send({0: 2**256 - 2, 1: 1000, 3: 1000}, bytes(data), 5 * 10**14)
    assert not r.ok


# --------------------------------------------------------------------------- PR #12911 (open)
PR = GAS["pr12911_sensitivity"]


def test_pr12911_floor_and_slots():
    c = PR["cases"]
    assert PR["calldata_bytes"] == 2064 and PR["storage_words_per_request"] == 6
    for k in REGISTRATION_CASES:
        assert c[k]["f_R"] == 12_000 + 3_000 + 6_000 + 2064 * 64 == 153_096
        assert c[k]["e_R"] == max(c[k]["exec_gas_raw"], c[k]["f_R"])
        assert PR["per_block_capacity"][k] == G // max(c[k]["e_R"], c[k]["s_R"])
    assert c["new_slots"]["s_R"] == 6 * SLOT
    assert c["attacker_new_slots"]["s_R"] == 2 * SLOT
    assert PR["min_nonzero_words"] == c["attacker_new_slots"]["nonzero_words"] == 2
    assert c["first_in_block_extra"]["s_R"] == SLOT


def test_pr12911_does_not_touch_merged_cases():
    for k in REGISTRATION_CASES:
        d = PR["delta_vs_merged"][k]
        assert d["f_R"] == 3_200
        assert PR["cases"][k]["g_R"] - GAS["cases"][k]["g_R"] == d["g_R"]


@needs_evm
def test_pr12911_junk_accepted_with_two_nonzero_words():
    from pq_requests import junk_request_pr12911, queue_words_pr12911

    code = bytes.fromhex((ROOT / PIN["contracts"]["pr12911_validator_runtime"]["file"]).read_text().strip()[2:])
    data = junk_request_pr12911(b"1")
    c = H.Chain(code, {0: 2**256 - 2, 1: 1000, 3: 1000})
    a = c.fund(0xA77AC0001)
    r = c.send(a, H.PREDEPLOY, data, 5 * 10**14)
    assert r.ok and r.state_gas == 2 * SLOT
    stored = [c.sload(4 + 6 * 1000 + w) for w in range(6)]
    assert stored == queue_words_pr12911(0xA77AC0001, data)
    assert [w != 0 for w in stored] == [True, False, True, False, False, False]
    # the merged-layout (2014-byte) request is rejected by the PR bytecode
    r2 = c.send(a, H.PREDEPLOY, junk_request(b"1"), 5 * 10**14)
    assert not r2.ok
