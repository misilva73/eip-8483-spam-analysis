import math

import numpy as np
import pytest

from eip8483 import arrivals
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
    d = w.delta_path(B, np.zeros(5), 30, horizon=100)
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
    H = inp.horizon_blocks
    assert w.dynamic_burst(1_000_000 * 10**18, B0, inp.tau_A_wei, g, C, inp.tau_H_wei, H) < 5  # blocks
    one = w.dynamic_lockout(100_000 * 10**18, B0, inp.tau_A_wei, g, C, inp.tau_H_wei, inp.F_wei, H)
    assert 0 < one < 7200 and w.dynamic_lockout(200_000 * 10**18, B0, inp.tau_A_wei, g, C, inp.tau_H_wei, inp.F_wei, H) > 1.9 * one


def test_windows_never_exceed_the_horizon(inp):
    H = inp.horizon_blocks
    assert H == max(tl.t_M - tl.t_A for tl in inp.timelines.values()) == 90 * 7200
    # a lockout held for the whole run plus a long price-out tail, and a queue longer than the run
    B = np.full(H, 1e12)
    assert w.delta_path(B, np.zeros(H), 1e9, H).max() == H
    assert w.delta_path(np.ones(10), np.full(10, 1e9), 1e9, 10).max() == 10
    # the dynamic-fee lockout at 1M ETH: held at a low spending limit it would outlast the run
    g, B0 = inp.gas["dynamic"], inp.demand_cases["central"].B0_wei
    d = w.dynamic_lockout(1_000_000 * 10**18, B0, inp.tau_A_wei, g, 10**15, inp.tau_H_wei, inp.F_wei, H)
    assert d == H
    for C in inp.C_H_eth.values():
        assert w.dynamic_lockout(1_000_000 * 10**18, B0, inp.tau_A_wei, g, int(C * 1e18), inp.tau_H_wei, inp.F_wei, H) <= H
    # a fee alone above the spending limit prices honest validators out without an attack
    assert w.dynamic_lockout(10**18, B0, inp.tau_A_wei, g, 0, inp.tau_H_wei, inp.F_wei, H) == math.inf


def test_fee_interval():
    F = np.array([0, 1, 2, 3, 4.0])
    r = fee_interval(F, np.array([9, 1, 9, 1, 1.0]), 2, C_H_eth=3.5)
    assert r["F_star_eth"] == 1 and r["F_max_eth"] == 3 and r["interval"] == "1, 3"


def test_infinite_window_misses_everyone_after_deployment(inp):
    tl = inp.timelines[inp.timeline_central]
    prof = next(p for p in inp.profiles if p["name"] == inp.profile_central)
    assert misses(math.inf, prof, tl, 1000) == pytest.approx(1000)
    assert misses(0, prof, tl, 1000) == 0


def test_window_at_the_horizon_misses_everyone_after_activation(inp):
    prof = next(p for p in inp.profiles if p["name"] == inp.profile_central)
    for tl in inp.timelines.values():  # 30/90 and 30/30: the horizon is the longer period
        after = 1 - float(arrivals.cdf(prof, tl, tl.t_A))
        assert misses(inp.horizon_blocks, prof, tl, 1000) == pytest.approx(1000 * after)


def synthetic_pre(rates, B_pre, e=31_823, blocks=100):
    """PreRuns with constant records per block at each level (no ramp)."""
    runs = [dict(B=np.full(blocks, float(b)), gas=np.full(blocks, n * e), tail_gas=n * e, tail_B=float(b)) for n, b in zip(rates, B_pre)]
    return w.PreRuns(np.array(B_pre, float), runs, e)


def test_pre_spam_totals_extend_the_tail():
    pre = synthetic_pre([100, 300], [10, 1000], blocks=50)
    N, C = pre.totals(200, g=2, tau_A=1)
    assert np.allclose(N, [100 * 200, 300 * 200]) and np.allclose(C, [2 * 11 * 100 * 200, 2 * 1001 * 300 * 200])
    assert np.allclose(pre.rate(), [100, 300])


def test_pre_registration_scales_only_the_pre_spam_cap(inp):
    pre = synthetic_pre([100, 300, 200], [10, 1000, 10**5])  # the top level writes less at a higher price: dominated
    runs = w.Runs(np.array([]), [], np.array([]), B0=10, pre=pre, horizon=inp.horizon_blocks)
    p = next(x for x in w.policies(inp, F_grid=False) if x.name == "gas_only")
    tl = inp.timelines[inp.timeline_central]
    assert tl.t_A == 30 * 7200 and 30 in inp.pre_registration_days
    base, x = w.region_caps(inp, runs, p), w.region_caps(w.with_pre_registration(inp, 60), runs, p)
    assert list(base["own"][0]) == [10, 1000]  # the dominated level is dropped
    assert np.allclose(x["own"][1], 2 * base["own"][1]) and np.allclose(x["own"][2], base["own"][2])
    assert x["honest"] == base["honest"]
    longer = w.with_pre_registration(inp, 60)
    assert longer.horizon_blocks == inp.horizon_blocks and inp.timelines[inp.timeline_central] == tl  # inp unchanged


def test_window_search_raises_B_pre_only_when_it_pays(inp):
    """A synthetic rebuild writing 2 M_R junk records per block: the higher pre-spam level (10x the cap) is chosen
    only when its cap binds within the run; when neither cap binds the windows tie and the cheaper level is kept."""
    p = next(x for x in w.policies(inp, F_grid=False) if x.name == "gas_only")
    j = p.gas.attacker_own
    t_A = inp.timelines[inp.timeline_central].t_A
    pre = synthetic_pre([100 * M_R / t_A, 1000 * M_R / t_A], [10, 10**9])  # caps of 100 and 1,000 blocks of drain
    for H, B_pre, delta in ((2000, 1.0, 500), (40, 1e-8, 40)):
        run = dict(B=np.full(H, 10.0), gas=np.full(H, 2.0 * M_R * j.e), tail_gas=2.0 * M_R * j.e, tail_B=10.0)
        runs = w.Runs(np.array([20.0]), [run], np.array([0]), B0=10, pre=pre, horizon=H)
        for r in w.hold_windows(inp, runs, [p]):
            assert r["variant"] == "own" and r["B_pre_gwei"] == B_pre and r["delta_blocks"] == pytest.approx(delta, abs=1)


def test_hold_levels_keep_the_exact_price_out_levels(inp):
    need = [w.b_need(p, int(c * 1e18), inp.tau_H_wei) for p in w.policies(inp, F_grid=False) for c in inp.C_H_eth.values()]
    assert set(need) <= set(w.hold_levels(1, need))
