import random

import numpy as np
import pytest

from eip8483 import block_model as BM
from eip8483.constants import G, T_G
from eip8483.inputs import load_inputs


@pytest.fixture(scope="module")
def inp():
    return load_inputs()


@pytest.fixture(scope="module")
def warm(inp):
    cal = BM.load_calibration()[0]
    return {c: BM.warm_up(BM.demand_params(inp, c), cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"]) for c in inp.demand_cases}


def test_next_base_fee_hand_cases():
    assert BM.next_base_fee(800, G) == 900  # +12.5% for a full block
    assert BM.next_base_fee(800, 0) == 700  # -12.5% for an empty block
    assert BM.next_base_fee(800, T_G) == 800
    assert BM.next_base_fee(7, T_G + 1) == 8  # increment floored at 1 wei
    assert BM.next_base_fee(7, 0) == 7  # decrement floor(7/8) = 0: sticks


def test_min_usage_for_is_minimal():
    rng = random.Random(2)
    for _ in range(500):
        B = rng.randint(10, 10**12)
        goal = int(B * rng.uniform(0.85, 1.14))
        U = BM.min_usage_for(B, goal)
        if U is None:
            assert BM.next_base_fee(B, G) < goal
            continue
        assert BM.next_base_fee(B, U) >= goal
        assert U == 0 or BM.next_base_fee(B, U - 1) < goal


def test_warm_up_near_glamsterdam_settled(inp, warm):
    for c, bm in warm.items():
        st = BM.settled_stats(bm)
        B0 = inp.demand_cases[c].B0_wei
        if B0 > 1000:  # near-target cases
            assert abs(np.log(st["B0_gwei"] * 1e9 / B0)) < np.log(1.25), c
            assert abs(st["util_binding"] - 0.5) < 0.01, c
        else:  # floor regime: the base fee sticks at a few tens of wei, below the target
            assert st["B0_gwei"] * 1e9 < 100 and st["util_binding"] < 0.45, c


def test_no_attacker_steady_state(warm):
    for c, bm in warm.items():
        m2 = BM.fork(bm)
        for _ in range(500):
            m2.step()
        assert m2.s.B == bm.s.B, c
        assert abs(m2.s.included_E / m2.s.arrived_E - 1) < 1e-9, c


def test_hold_run_reaches_and_holds_the_level(warm):
    bm = warm["central"]
    for B_h in (bm.s.B * 3, 10**9, 100 * 10**9):
        r = BM.hold_run(bm, B_h)
        assert r["stationary"]
        ramp = int(np.argmax(r["B"] >= B_h))
        assert ramp <= np.log(B_h / bm.s.B) / np.log(1.125) + 2  # full blocks on the way up
        held = r["B"][ramp + 50:]
        assert held.min() >= B_h and held.max() <= B_h * 1.01


def test_hold_gas_grows_with_the_level(warm):
    """A higher base fee pushes more ordinary demand out, so holding it takes more attacker gas."""
    bm = warm["central"]
    tails = [BM.hold_run(bm, int(b * 1e9))["tail_gas"] for b in (0.01, 1, 100)]
    assert tails[0] < tails[1] < tails[2] < T_G


def test_execution_only_filler_is_unchanged(warm):
    """r = 0: the attacker's gas is capped by the execution budget alone and adds no state gas."""
    bm = BM.fork(warm["central"])
    assert bm.r == 0
    base = bm._block(0, commit=False)
    x = bm._block(10**7, commit=False)
    assert x["ord_state"] == base["ord_state"] and x["U"] == round(max(bm.dp.kappa * x["ord_exec"] + 10**7, x["ord_state"]))


def held_blocks(bm, B_h, r, blocks=1500):
    m = BM.fork(bm, r)
    return [m.step(m.hold_gas(B_h), record=False) for _ in range(blocks)]


def test_state_filler_fills_the_state_target(inp, warm):
    """A state-heavy filler held at a level fills the state budget to the target wherever state, not execution, binds:
    at B0 in the low case (base fee at the floor, blocks below the target), and above B0 in the central case. At B0 in
    the central case execution binds already, so there is no room without raising the base fee."""
    j = inp.gas["constant"].attacker_new
    r = j.s / j.e
    for bm, B_h in ((warm["low"], warm["low"].s.B), (warm["central"], 10**9)):
        held = held_blocks(bm, B_h, r)[-200:]
        S = [x["ord_state"] + r * x["att_gas"] for x in held]
        assert np.allclose(S, T_G, rtol=1e-3)
        assert max(x["att_gas"] / j.e for x in held) <= T_G / j.s
    held = held_blocks(warm["central"], warm["central"].s.B, r)[-200:]
    assert max(x["att_gas"] / j.e for x in held) < 1


def test_pre_spam_rate_rises_with_the_level(inp, warm):
    j = inp.gas["constant"].attacker_new
    bm = warm["central"]
    rates = [BM.hold_run(bm, int(b * 1e9), j.s / j.e)["tail_gas"] / j.e for b in (0.01, 1, 100)]
    assert 0 < rates[0] < rates[1] < rates[2] <= T_G / j.s
