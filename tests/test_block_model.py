"""Tests for the step 4 aggregate block model (eip8483.block_model) and the s4 output files."""

import random
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from eip8483 import attacks as A
from eip8483 import block_model as BM
from eip8483.constants import D_B, G, M_R, T_G
from eip8483.inputs import eth_to_wei, load_inputs

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


@pytest.fixture(scope="module")
def inp():
    return load_inputs(ROOT / "inputs")


@pytest.fixture(scope="module")
def cal():
    return BM.load_calibration()[0]


@pytest.fixture(scope="module")
def warm(inp, cal):
    out = {}
    for c in inp.demand_cases:
        dp = BM.demand_params(inp, c)
        out[c] = BM.warm_up(dp, cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"], floor=inp.base_fee_floor_wei,
                            tau_A=inp.tau_A_wei)
    return out


# ---------------------------------------------------------------- integer base-fee rule

def test_next_base_fee_matches_attacks_and_hand_cases():
    rng = random.Random(1)
    for _ in range(2000):
        B, U = rng.randint(1, 10**13), rng.randint(0, G)
        assert BM.next_base_fee(B, U, 0) == A.next_base_fee(B, U, 0)
    assert BM.next_base_fee(800, G, 1) == 900  # +12.5% for a full block
    assert BM.next_base_fee(800, 0, 1) == 700  # -12.5% for an empty block
    assert BM.next_base_fee(800, T_G, 1) == 800
    assert BM.next_base_fee(7, T_G + 1, 1) == 8  # increment floored at 1 wei
    assert BM.next_base_fee(7, 0, 1) == 7  # decrement floor(7/8) = 0: sticks
    assert BM.next_base_fee(1600, 3 * T_G // 2, 1, target=T_G) == 1700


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


# ---------------------------------------------------------------- warm-up and steady state

def test_warm_up_near_glamsterdam_settled(inp, warm):
    for c, (bm, path) in warm.items():
        st = BM.settled_stats(path)
        dc = inp.demand_cases[c]
        if dc.regime == "near_target":
            assert abs(np.log(st["B0_gwei"] * 1e9 / dc.B0_wei)) < np.log(1.25), c
            assert abs(st["util_binding"] - 0.5) < 0.01, c
        else:  # floor regime: base fee sticks at a few tens of wei, below the target
            assert st["B0_gwei"] * 1e9 < 100 and st["util_binding"] < 0.45, c
        assert abs(st["demand_multiplier"] / dc.demand_multiplier - 1) < 0.02, c


def test_no_attacker_steady_state(warm):
    for c, (bm, _) in warm.items():
        B, Pbar = bm.s.B, bm.s.Pbar
        m2 = BM.fork(bm)
        for _ in range(500):
            m2.step()
        assert m2.s.B == B, c
        assert abs(m2.s.Pbar / Pbar - 1) < 1e-9, c
        # everything that arrives is included (left-over backlog from the warm-up's start is ineligible and stays)
        assert abs(m2.s.included_E / m2.s.arrived_E - 1) < 1e-9 and m2.s.q == 0 and m2.s.cum_spend == 0


# ---------------------------------------------------------------- conservation

def test_conservation_burst_and_lockout(inp, warm):
    bm0 = warm["central"][0]
    m = BM.fork(bm0, inp.attacker_reused, BM.NO_GAS)
    for _ in range(60):
        m.step(BM.Action(n_reg=10**9, phi=1.0))
    for _ in range(200):
        m.step()
    s = m.s
    assert abs(s.arrived_E - s.included_E - (s.backlog_E - m.backlog0[0])) < 1e-6 * s.arrived_E
    assert abs(s.arrived_S - s.included_S - (s.backlog_S - m.backlog0[1])) < 1e-6 * s.arrived_S
    assert s.q_in - s.q_out == s.q
    rec = pd.DataFrame(m.records)
    assert sum(int(x) for x in rec.att_burn_wei) + sum(int(x) for x in rec.att_tips_wei) == s.cum_spend
    assert (rec.att_exec + rec.ord_exec <= G + 1e-6).all() and (rec.att_state + rec.ord_state <= G + 1e-6).all()
    # queue: each full burst block adds a - M_R entries
    a = A.per_block_capacity(inp.attacker_reused, BM.NO_GAS, G)
    assert rec.att_regs.iloc[0] == a


def test_budget_inversion_never_overspends(inp, warm):
    g_h = inp.honest_reused_by_policy["gas_only"].g
    C = eth_to_wei(0.02)
    bn = (C - g_h * inp.tau_H_wei) // g_h + 1
    run = BM.run_until_stationary(BM.fork(warm["central"][0]), BM.base_fee_floor_filler(bn), lambda m: m.s.B >= bn)
    assert run["unlocked_during_hold"] == 0
    for W in (300, 1000, 5000, 50_000):
        iv = BM.invert_spend(run, W * 10**18)
        assert iv["burn"] + iv["tips"] + iv["fees"] <= W * 10**18 * (1 + 1e-9)
        assert iv["burn"] + iv["tips"] + iv["fees"] >= W * 10**18 * (1 - 1e-6)


# ---------------------------------------------------------------- refined against formula

def test_no_demand_reproduces_formula(inp):
    dp = BM.demand_params(inp, "central")
    dp0 = BM.DemandParams(**{**dp.__dict__, "L": 0.0})
    B0 = inp.demand_cases["central"].B0_wei
    g_h = inp.honest_reused_by_policy["gas_only"].g
    C = eth_to_wei(0.02)
    bn = (C - g_h * inp.tau_H_wei) // g_h + 1
    bm = BM.BlockModel(dp0, BM.initial_state(dp0, B0), tau_A=inp.tau_A_wei, floor=inp.base_fee_floor_wei)
    run = BM.run_until_stationary(bm, BM.base_fee_floor_filler(bn), lambda m: m.s.B >= bn, min_blocks=50, window=20)
    lb = A.lockout_base_fee(eth_to_wei(5000), B0, inp.tau_A_wei, inp.tau_H_wei, C, 0, g_h, inp.base_fee_floor_wei)
    assert run["ramp_blocks"] == lb["ramp_blocks"]
    assert BM.invert_spend(run, eth_to_wei(5000))["delta"] == pytest.approx(lb["delta_lock"], rel=1e-9)


def test_refined_base_fee_lockout_at_least_formula():
    df = pd.read_csv(RESULTS / "s4_exposure.csv")
    fg = pd.read_csv(RESULTS / "s4_fee_grid.csv")
    for d in (df, fg):
        ok = np.isfinite(d.delta_lock_base) & np.isfinite(d.delta_lock_base_model)
        assert ok.sum() > 100
        assert (d.delta_lock_base_model[ok] >= d.delta_lock_base[ok] - 1e-9).all()
        assert (d.delta_burst_refined >= d.delta_burst - 1e-12).all()
        assert (d.delta_blocks_refined >= np.maximum(d.delta_burst_refined, d.delta_pre) - 1e-9).all()


def test_output_columns():
    for s3, s4 in (("s3_exposure.csv", "s4_exposure.csv"), ("s3_fee_grid.csv", "s4_fee_grid.csv")):
        a = pd.read_csv(RESULTS / s3)
        b = pd.read_csv(RESULTS / s4)
        new = ["delta_lock_base_model", "delta_lock_dyn_model", "delta_burst_priceout", "delta_burst_refined",
               "delta_blocks_refined", "delta_hours_refined", "setting_attack_refined", "cost_burn_eth_refined",
               "cost_tips_eth_refined", "cost_fees_eth_refined", "close_call", "refined"]
        assert list(b.columns[: len(a.columns)]) == list(a.columns)
        for c in new:
            assert c in b.columns, (s4, c)
        assert len(a) == len(b)
        pd.testing.assert_frame_equal(a[["policy", "C_H", "demand", "timeline", "W_eth"]], b[["policy", "C_H", "demand", "timeline", "W_eth"]])
        assert np.allclose(a.delta_blocks, b.delta_blocks, equal_nan=True)
        assert b.close_call.dtype == bool and b.refined.dtype == bool
        assert b.loc[b.policy != "eip8483", "delta_lock_dyn_model"].isna().all()
        assert set(b.setting_attack_refined) <= {"pre_activation", "burst", "lockout_base_fee", "lockout_dynamic_fee", "none"}


# ---------------------------------------------------------------- elasticity sensitivity (scripts/s4_elasticity.py)

def test_elasticity_windows_fall_toward_formula():
    d = pd.read_csv(RESULTS / "s4_elasticity.csv")
    d = d[d.r_min == 0.05]
    for _, g in d.groupby(["policy", "C_H", "W_eth"]):
        g = g.sort_values("epsilon")
        m = g.delta_lock_base_model.to_numpy()
        assert (np.diff(m) <= 1e-9).all(), g[["epsilon", "delta_lock_base_model"]]
        assert (g.delta_lock_base_model >= g.delta_lock_base - 1e-9).all()
    # the most elastic stress case is within 5% of the formula
    s = d[d.epsilon == 1.0]
    assert ((s.delta_lock_base_model / s.delta_lock_base) < 1.05).all()


def test_lower_demand_floor_never_lengthens_the_base_fee_lockout():
    d = pd.read_csv(RESULTS / "s4_elasticity.csv")
    a = d[(d.epsilon == 1.0) & (d.r_min == 0.05)].set_index(["policy", "C_H", "W_eth"]).delta_lock_base_model
    b = d[(d.epsilon == 1.0) & (d.r_min == 0.01)].set_index(["policy", "C_H", "W_eth"]).delta_lock_base_model
    assert (b <= a.reindex(b.index) + 1e-9).all()
