import math

import numpy as np
import pytest

from eip8483 import windows as w
from eip8483.answers import fee_interval, misses
from eip8483.constants import M_R
from eip8483.inputs import Gas, load_inputs


@pytest.fixture(scope="module")
def inp():
    return load_inputs()


def test_queue_follows_the_lindley_recursion():
    rng = np.random.default_rng(0)
    gas = rng.uniform(0, 1.5 * M_R * 40_000, 500)
    j = Gas(40_000, 0, 40_000)
    R, cost, q = w.junk_path(gas, np.ones(500), j, cap=math.inf)
    qq, ref = 0.0, []
    for x in gas / j.e:
        qq = max(0.0, qq + x - M_R)
        ref.append(qq)
    assert np.allclose(q, ref) and np.allclose(cost, np.cumsum(gas))


def test_region_cap_stops_the_writes():
    gas = np.full(100, 2 * M_R * 40_000.0)
    R, _, q = w.junk_path(gas, np.ones(100), Gas(40_000, 0, 40_000), cap=10 * M_R)
    assert R[-1] == 10 * M_R and q.max() == pytest.approx(5 * M_R) and q[-1] == 0


def test_delta_counts_lockout_and_priceout():
    B = np.array([10, 20, 40, 40, 40], float)
    d = w.delta_path(B, np.zeros(5), 30)
    k = math.ceil(math.log(40 / 30) / math.log(8 / 7))
    assert list(d[:2]) == [0, 0] and list(d[2:]) == [1 + k, 2 + k, 3 + k]


def test_window_is_the_best_affordable_prefix():
    cost, d = np.array([1.0, 2, 3, 4]), np.array([0.0, 5, 2, 7])
    got, stop = w.window(cost, d, np.array([0.5, 2.5, 3.5, 10]))
    assert list(got) == [0, 5, 5, 7] and list(stop) == [-1, 1, 2, 3]


def test_b_need_is_the_price_out_level(inp):
    for p in w.policies(inp, F_grid=False):
        for C in inp.C_H_eth.values():
            Bn, C_wei, g = w.b_need(p, int(C * 1e18), inp.tau_H_wei), int(C * 1e18), p.gas.honest_post.g
            assert g * (Bn + inp.tau_H_wei) + p.F_wei > C_wei >= g * (Bn - 1 + inp.tau_H_wei) + p.F_wei


def test_dynamic_fee_attacks_are_small(inp):
    g, B0 = inp.gas["dynamic"], inp.demand_cases["central"].B0_wei
    C = int(inp.C_H_eth["central"] * 1e18)
    assert w.dynamic_burst(5000 * 10**18, B0, inp.tau_A_wei, g, C, inp.tau_H_wei) < 5  # blocks
    one = w.dynamic_lockout(1000 * 10**18, B0, inp.tau_A_wei, g, C, inp.tau_H_wei, inp.F_wei)
    assert 0 < one < 300 and w.dynamic_lockout(2000 * 10**18, B0, inp.tau_A_wei, g, C, inp.tau_H_wei, inp.F_wei) > 1.9 * one


def test_fee_interval():
    F = np.array([0, 1, 2, 3, 4.0])
    r = fee_interval(F, np.array([9, 1, 9, 1, 1.0]), 2, C_H_eth=3.5)
    assert r["F_star_eth"] == 1 and r["F_max_eth"] == 3 and r["interval"] == "1, 3"


def test_infinite_window_misses_everyone_after_deployment(inp):
    tl = inp.timelines[inp.timeline_central]
    prof = next(p for p in inp.profiles if p["name"] == inp.profile_central)
    assert misses(math.inf, prof, tl, 1000) == pytest.approx(1000)
    assert misses(0, prof, tl, 1000) == 0


def test_consolidation_scenarios(inp):
    sc = {(p.name, p.spam): p for p in w.consolidation_scenarios(inp)}
    reg, cons = sc[("hybrid", "registration")], sc[("hybrid", "consolidation")]
    # honest validators pay gas-only gas and no fee; only the consolidation spam pays the fee
    assert reg.F_wei == cons.F_wei == 0 and reg.spam_fee == (0, 0) and cons.spam_fee == (inp.F_cons_wei, inp.F_cons_wei)
    assert reg.gas.honest_post == cons.gas.honest_post == inp.gas["gas_only"].honest_post
    assert cons.gas.attacker_own == inp.gas["constant"].attacker_own
    no = sc[("constant_no_consolidations", "registration")]
    assert no.gas.attacker_own == inp.gas_reg_spam["constant"].attacker_own and no.spam_fee == (inp.F_cons_wei, inp.F_cons_wei)
