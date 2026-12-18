import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from eip8483 import windows as w
from eip8483.answers import fee_elbow, fee_interval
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


def test_dynamic_fee_burst_is_small(inp):
    g, B0 = inp.gas["dynamic"], inp.demand_cases["central"].B0_wei
    C = int(inp.C_H_eth["central"] * 1e18)
    assert w.dynamic_burst(1_000_000 * 10**18, B0, inp.tau_A_wei, g, C, inp.tau_H_wei, inp.horizon_blocks) < 5  # blocks


def test_windows_never_exceed_the_horizon(inp):
    H = inp.horizon_blocks
    assert H == max(tl.t_M - tl.t_A for tl in inp.timelines.values()) == 90 * 7200
    # a lockout held for the whole run plus a long price-out tail, and a queue longer than the run
    B = np.full(H, 1e12)
    assert w.delta_path(B, np.zeros(H), 1e9, H).max() == H
    assert w.delta_path(np.ones(10), np.full(10, 1e9), 1e9, 10).max() == 10


def test_fee_interval():
    F = np.array([0, 1, 2, 3, 4.0])
    r = fee_interval(F, np.array([9, 1, 9, 1, 1.0]), 2, C_H_eth=3.5)
    assert r["F_star_eth"] == 1 and r["F_max_eth"] == 3 and r["interval"] == "1, 3"


def test_fee_elbow():
    # window 1/x on cost x = 1..10, average return 0.1 per unit: the marginal return 1/(x(x-1)) is last at least 0.1
    # at x = 3; the points past the shortest window are not on the branch
    x = np.arange(1, 13.0)
    assert fee_elbow(x, np.r_[1 / x[:10], 0.5, np.inf]) == (2, 9)
    # a plateau after a small first step, then a drop: the small step is not the elbow, the end of the steep drop is
    assert fee_elbow(np.arange(7.0), np.array([10, 9.9, 9.9, 9.9, 5, 4.5, 4.2])) == (4, 6)
    assert fee_elbow(x[:2], np.array([2, 1.0])) == (1, 1)  # fewer than 3 points: the endpoint


RES = Path(__file__).resolve().parents[1] / "results"


@pytest.mark.skipif(not (RES / "s3_fee_pre_registration.csv").exists(), reason="needs step 3 results")
def test_fee_sweep_matches_the_other_window_runs(inp):
    """At 0.0005 ETH and the largest budget, the fee sweep's windows equal the pre-registration sweep's at each of its
    periods, and the central timeline's window rows at 30 days."""
    key = ["demand", "C_H", "delta_blocks", "attack"]
    pick = lambda d: d[np.isclose(d.F_eth, inp.F_eth, rtol=0, atol=1e-15) & (d.W_eth == inp.budgets_eth[-1])]  # noqa: E731
    fee = pick(pd.read_csv(RES / "s3_fee_pre_registration.csv"))
    pre = pick(pd.read_csv(RES / "s3_pre_registration.csv").query("policy == 'constant'"))
    win = pick(pd.read_csv(RES / "s3_windows.csv").query("policy == 'constant' and not sensitivity"))
    for days in inp.fee_sweep_pre_registration_days:
        a, b = (x[x.pre_registration_days == days][key].sort_values(key[:2]).reset_index(drop=True) for x in (fee, pre))
        assert len(a) == 9 and a.equals(b)
    a, b = (x[key].sort_values(key[:2]).reset_index(drop=True) for x in (pre[pre.pre_registration_days == 30], win))
    assert len(a) == 9 and a.equals(b)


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


def lockout_case(inp, gas, B, pre, horizon):
    p = next(x for x in w.policies(inp, F_grid=False) if x.name == "gas_only")
    run = dict(B=np.asarray(B, float), gas=np.asarray(gas, float), tail_gas=float(gas[-1]), tail_B=float(B[-1]))
    return p, w.Runs(np.array([float(B[-1])]), [run], np.array([0]), B0=10, pre=pre, horizon=horizon)


def brute_force(inp, runs, p):
    """Best window per (C_H, budget) over every variant and pre-spam level, without pruning."""
    B, gas = runs.path(0)
    tl = inp.timelines[inp.timeline_central]
    W, best = np.array(inp.budgets_eth) * 1e18, {}
    for v, j, cap, per_reg, _ in w.variants(inp, runs, p):
        cost, R, q = w.variant_path(B, gas, B + inp.tau_A_wei, j, cap, per_reg)
        n = len(cost) if v != "own" else w.drained(R, w.honest_records(inp), tl.t_M - tl.t_A)
        for C_name, C in inp.C_H_eth.items():
            d, _ = w.window(cost[:n], w.delta_path(B[:n], q[:n], w.b_need(p, int(C * 1e18), inp.tau_H_wei), runs.horizon), W)
            for k, x in enumerate(inp.budgets_eth):
                best[(C_name, x)] = max(best.get((C_name, x), 0.0), float(d[k]))
    return best


def test_pruned_search_equals_brute_force(inp):
    """1.5 M_R own records per block and one 250M-record spike at block 1,000, with records pre-spammed at 1,000 gwei
    (about 0.12 ETH each). Uncapped, the spike is unaffordable; with the 3M cap only 1.5M of it are paid for. Skipping
    the dearer level (6M) must not drop the capped option."""
    p = next(x for x in w.policies(inp, F_grid=False) if x.name == "gas_only")
    H, e = 5000, p.gas.attacker_own.e
    gas = np.full(H, 1.5 * M_R * e)
    gas[1000] = 250e6 * e
    t_A = inp.timelines[inp.timeline_central].t_A
    pre = synthetic_pre([3e6 / t_A, 6e6 / t_A], [10**12, 2 * 10**12])
    p, runs = lockout_case(inp, gas, np.full(H, 10.0), pre, H)
    got = {(r["C_H"], r["W_eth"]): r["delta_blocks"] for r in w.hold_windows(inp, runs, [p])}
    ref = brute_force(inp, runs, p)
    assert got.keys() == ref.keys() and all(got[k] == pytest.approx(ref[k]) for k in ref)
    assert max(got.values()) > 1500  # the capped option reaches past the spike


def test_long_drain_shortens_the_own_window(inp):
    """A rebuild over own records (2 M_R per block, the queue grows by M_R per block) after honest pre-activation
    records that take all but `left` blocks of the activation-to-deadline period to drain. The attack can stop only
    while drain plus attack fit: R_t / M_R + t + 1 = 3 (t + 1) <= left, so the window is left / 3 blocks."""
    tl = inp.timelines[inp.timeline_central]
    period, H = tl.t_M - tl.t_A, 4000
    for left, expect in ((300, 100), (0, 0)):
        x = replace(inp, N_H=int((period - left) * M_R / inp.pre_activation_share))
        assert w.honest_records(x) == (period - left) * M_R
        p = next(y for y in w.policies(x, F_grid=False) if y.name == "gas_only")
        pre = synthetic_pre([10 * H * M_R / tl.t_A], [10])  # the pre-spam cap does not bind
        _, runs = lockout_case(x, np.full(H, 2.0 * M_R * p.gas.attacker_own.e), np.full(H, 10.0), pre, H)
        for r in w.hold_windows(x, runs, [p]):
            assert r["delta_blocks"] == pytest.approx(expect)
            assert r["variant"] == ("own" if expect else "base")
