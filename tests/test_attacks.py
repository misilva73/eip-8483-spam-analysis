"""Tests for step 3 (eip8483.attacks, eip8483.window, eip8483.inputs) on the provisional fixtures."""

import json
import math
import shutil
from pathlib import Path

import pytest

from eip8483 import attacks as A
from eip8483 import window as Wn
from eip8483.constants import D_B, G, M_R, T_G, T_R, WEI_PER_ETH
from eip8483.dynamic_fee import fee_wei, next_excess
from eip8483.inputs import GasCase, InputError, eth_to_wei, load_inputs

FIX = Path(__file__).parent / "fixtures" / "provisional"
ETH = WEI_PER_ETH
REUSED = GasCase(g=149_896, s=0, e=149_896)
EXTRA = GasCase(g=95_653, s=97_920, e=0)
NOEXTRA = GasCase(g=0, s=0, e=0)
B0, TAU_A, TAU_H = 10_000_000, 10_000_000, 50_000_000


@pytest.fixture(scope="module")
def inp():
    return load_inputs(FIX)


# ---------------------------------------------------------------- inputs

def test_loader_reads_fixture(inp):
    assert inp.attacker_new.s == 195_840 and inp.honest_new.s == 489_600
    assert "registration_gas.json" in inp.provisional


def test_loader_fails_loudly_on_missing_file(tmp_path):
    for f in FIX.iterdir():
        shutil.copy(f, tmp_path / f.name)
    (tmp_path / "scenarios.json").unlink()
    with pytest.raises(InputError, match="scenarios.json"):
        load_inputs(tmp_path)


def test_loader_fails_loudly_on_missing_key(tmp_path):
    for f in FIX.iterdir():
        shutil.copy(f, tmp_path / f.name)
    g = json.loads((tmp_path / "registration_gas.json").read_text())
    del g["cases"]["attacker_new_slots"]
    (tmp_path / "registration_gas.json").write_text(json.dumps(g))
    with pytest.raises(InputError, match="attacker_new_slots"):
        load_inputs(tmp_path)


# ---------------------------------------------------------------- base-fee rule and capacity

def test_integer_base_fee_rule():
    assert A.next_base_fee(10**9, G) == 10**9 + 10**9 // 8  # full block: +12.5%
    assert A.next_base_fee(10**9, T_G) == 10**9  # at target: unchanged
    assert A.next_base_fee(10**9, 0) == 10**9 - 10**9 // 8  # empty: -12.5%
    assert A.next_base_fee(7, G) == 8  # max(1, .) increment at tiny base fees
    assert A.next_base_fee(7, 0) == 7  # floor(7/8) = 0 decrease
    assert A.next_base_fee(100, 0, floor=95) == 95
    B, U = 123_456_789, 150_000_000
    assert A.next_base_fee(B, U) == B + B * (U - T_G) // T_G // D_B  # two-step floor identical


def test_capacity_both_budgets():
    assert A.per_block_capacity(REUSED, EXTRA) == 1334
    assert A.per_block_capacity(REUSED, EXTRA, T_G) == 667
    honest_new = GasCase(g=637_229, s=489_600, e=149_896)
    assert A.per_block_capacity(honest_new, EXTRA) == 408  # state-limited
    assert A.per_block_capacity(honest_new, EXTRA, T_G) == 204


# ---------------------------------------------------------------- burst

def test_burst_closed_form_matches_iteration():
    for W in (10, 100, 1000, 5000):
        it = A.burst_constant_fee(eth_to_wei(W), B0, TAU_A, REUSED, NOEXTRA, 0)
        r_eff = 1 + (it["U"] - T_G) / (T_G * D_B)
        cf = A.burst_closed_form_n(eth_to_wei(W), it["a"], REUSED.g, B0, TAU_A, 0, r_eff)
        assert abs(cf - it["n"]) <= 1
        assert it["delta_burst"] == pytest.approx(it["n"] * (it["a"] - M_R) / M_R)


def test_burst_budget_conservation_and_maximality():
    W = eth_to_wei(1000)
    it = A.burst_constant_fee(W, B0, TAU_A, REUSED, EXTRA, eth_to_wei(0.0005))
    spent = it["burn_wei"] + it["tips_wei"] + it["fees_wei"]
    assert spent <= W
    # one more block would not fit
    a, gb = it["a"], it["a"] * REUSED.g + EXTRA.g
    nxt = gb * (it["B_end"] + TAU_A) + a * eth_to_wei(0.0005)
    assert spent + nxt > W
    assert it["fees_wei"] == it["n"] * a * eth_to_wei(0.0005)
    # queue conservation: entries in = entries drained + backlog
    assert it["n"] * a == it["n"] * M_R + it["backlog"]


def test_burst_budget_too_small_for_one_block():
    it = A.burst_constant_fee(eth_to_wei(1e-6), B0, TAU_A, REUSED, EXTRA, 0)
    assert it["n"] == 0 and it["delta_burst"] == 0 and it["burn_wei"] == 0


def test_burst_new_slots_cannot_grow_queue():
    honest_new = GasCase(g=637_229, s=489_600, e=149_896)
    assert A.burst_constant_fee(eth_to_wei(5000), B0, TAU_A, honest_new, EXTRA, 0)["delta_burst"] == 0


def test_burst_monotone_in_W_and_F():
    d = [A.burst_constant_fee(eth_to_wei(W), B0, TAU_A, REUSED, EXTRA, 0)["delta_burst"] for W in (100, 300, 1000, 5000)]
    assert d == sorted(d)
    f = [A.burst_constant_fee(eth_to_wei(100), B0, TAU_A, REUSED, EXTRA, eth_to_wei(F))["delta_burst"] for F in (0, 1e-4, 1e-3, 1e-2)]
    assert f == sorted(f, reverse=True)


def test_dynamic_block_fees_match_contract_loop():
    for X in (0, 5, 300):
        for c in (0, 1, 512, 513, 514, 900):
            direct, x = 0, X
            for k in range(c):
                direct += fee_wei(X, k)
            assert A.block_dynamic_fees(c, X) == direct


def test_dynamic_burst_collapses_to_one_block():
    for W in (1, 100, 5000):
        r = A.burst_dynamic_fee(eth_to_wei(W), B0, TAU_A, REUSED, EXTRA)
        assert r["blocks"] == 1
        assert r["delta_burst"] < (A.per_block_capacity(REUSED, EXTRA) - M_R) / M_R + 1e-12  # under one block
        assert r["two_block_best_backlog"] <= r["backlog"]


# ---------------------------------------------------------------- lockout

def test_base_fee_lockout_threshold_and_conservation():
    C_H = eth_to_wei(0.001)
    r = A.lockout_base_fee(eth_to_wei(1000), B0, TAU_A, TAU_H, C_H, 0, REUSED.g)
    assert r["status"] == "ok"
    assert A.honest_cost(REUSED.g, r["B_hold"], TAU_H, 0) > C_H
    # the last ramp block is partial, so the hold price overshoots B* by at most a few wei (one gas unit of U)
    assert r["B_hold"] - r["B_star_wei"] < 1 + r["B_hold"] / (T_G * D_B) + 1
    assert r["burn_wei"] + r["tips_wei"] == pytest.approx(eth_to_wei(1000), rel=1e-9)
    assert r["B_star_wei"] == pytest.approx(C_H / REUSED.g - TAU_H)


def test_base_fee_lockout_monotone_in_W_and_F():
    C_H = eth_to_wei(0.001)
    d = [A.lockout_base_fee(eth_to_wei(W), B0, TAU_A, TAU_H, C_H, 0, REUSED.g)["delta_lock"] for W in (100, 500, 5000)]
    assert d == sorted(d)
    f = [A.lockout_base_fee(eth_to_wei(1000), B0, TAU_A, TAU_H, C_H, eth_to_wei(F), REUSED.g)["delta_lock"]
         for F in (0, 1e-4, 5e-4, 9e-4)]
    assert f == sorted(f)  # a constant fee makes the base-fee lockout cheaper


def test_base_fee_lockout_edge_cases():
    C_H = eth_to_wei(0.001)
    assert A.lockout_base_fee(eth_to_wei(0.01), B0, TAU_A, TAU_H, C_H, 0, REUSED.g)["delta_lock"] == 0
    assert math.isinf(A.lockout_base_fee(eth_to_wei(1), B0, TAU_A, TAU_H, C_H, C_H, REUSED.g)["delta_lock"])


def test_dynamic_lockout_exact():
    C_H = eth_to_wei(0.001)
    W = eth_to_wei(1000)
    r = A.lockout_dynamic_fee(W, B0, TAU_A, TAU_H, C_H, REUSED.g, REUSED, EXTRA)
    gas_h = REUSED.g * (B0 + TAU_H)
    X = r["X_star"]
    assert gas_h + fee_wei(X, 0) > C_H >= gas_h + fee_wei(X - 1, 0)
    assert fee_wei(X, T_R) == fee_wei(X, 0)  # the honest 513th registration still sees E[X]
    assert next_excess(X, T_R) == X  # holding with 512 keeps the excess
    assert r["burn_wei"] + r["tips_wei"] + r["fees_wei"] == pytest.approx(W, rel=1e-9)
    # MODEL: ramp ~ 17.5 C_H in fees
    assert 15 * C_H < r["ramp_fees_wei"] < 20 * C_H
    assert r["delta_lock"] > A.lockout_base_fee(W, B0, TAU_A, TAU_H, C_H, 1, REUSED.g)["delta_lock"]


def test_lockout_windows_proportional_to_budget():
    C_H = eth_to_wei(0.001)
    r1 = A.lockout_dynamic_fee(eth_to_wei(1000), B0, TAU_A, TAU_H, C_H, REUSED.g, REUSED, EXTRA)
    r2 = A.lockout_dynamic_fee(eth_to_wei(2000), B0, TAU_A, TAU_H, C_H, REUSED.g, REUSED, EXTRA)
    assert r2["delta_lock"] - r1["delta_lock"] == pytest.approx(eth_to_wei(1000) / r1["hold_per_block_wei"])


# ---------------------------------------------------------------- pre-activation and window

def test_pre_activation_block_space():
    att = GasCase(g=345_736, s=195_840, e=149_896)
    r = A.pre_activation(eth_to_wei(1e9), att, EXTRA, 30 * 7200, 30 * 7200, 0, B0, TAU_A)
    assert r["r_target"] == 510 and not r["feasible_space"] and r["delta_pre"] == 0
    assert r["space_ratio"] == pytest.approx(1024 / 510)
    # a fictitious long pre-activation period makes it feasible and positive
    r = A.pre_activation(eth_to_wei(1e9), att, EXTRA, 90 * 7200, 30 * 7200, 0, B0, TAU_A)
    assert r["feasible_space"] and r["delta_pre"] > 30 * 7200


def test_exposure_is_max_of_components(inp):
    df = Wn.exposure_table(inp)
    comp = df[["delta_pre", "delta_burst", "delta_lock_base", "delta_lock_dyn"]].max(axis=1, skipna=True)
    assert (df.delta_blocks == comp).all()
    for _, g in df.groupby(["policy", "C_H", "demand", "timeline"]):
        assert g.sort_values("W_eth").delta_blocks.is_monotonic_increasing


# ---------------------------------------------------------------- real-input schema, batching, static demand

def test_loader_batched_attacker_and_policy_gas(inp):
    assert inp.attacker_reused.e == 130_396 and inp.attacker_reused_direct.e == 149_896
    assert A.per_block_capacity(inp.attacker_reused, inp.first_extra) == 1533
    assert inp.honest_reused_by_policy["gas_only"].g == 143_896  # value cost dropped, floor binds
    assert inp.honest_reused_by_policy["constant"].g == 149_896
    assert inp.batching_checks["over_honest_under_floor"]
    assert inp.first_extra_empty.s == 2 * inp.first_extra.s


def test_static_hold_base_fee_fills_target():
    dm = dict(tip_ord=72_676_500, L=1.5, eps=0.2, E0=36e6, S0=25e6, P0_wei=1e9, r_min=0.05, r_max=20)
    add = 512 * 130_396
    B = A.static_hold_base_fee(2_132_610, add, 195_840, **dm)
    m = A.ordinary_multiplier(B + dm["tip_ord"], 1.5, 0.2, 1e9, 0.05, 20)
    assert m * 36e6 + add == pytest.approx(T_G, rel=1e-4)
    # no attacker load and spare room: stays at B0
    assert A.static_hold_base_fee(20, 0, 0, **{**dm, "L": 0.5}) == 20


def test_dynamic_lockout_priced_at_hold_base_fee():
    C_H = eth_to_wei(0.02)
    lo = A.lockout_dynamic_fee(eth_to_wei(1000), B0, TAU_A, TAU_H, C_H, 160_126, REUSED, EXTRA)
    hi = A.lockout_dynamic_fee(eth_to_wei(1000), B0, TAU_A, TAU_H, C_H, 160_126, REUSED, EXTRA, B_hold=10 * 10**9)
    assert hi["X_star"] < lo["X_star"]  # dearer honest gas: a lower excess already locks
    assert hi["burn_wei"] > lo["burn_wei"]


def test_real_inputs_load_if_present():
    real = Path(__file__).resolve().parents[1] / "inputs"
    if not (real / "registration_gas.json").exists():
        pytest.skip("real inputs not present")
    r = load_inputs(real)
    assert not r.provisional and r.honest_reused.g == 160_126


def test_first_in_block_extra_per_policy(inp):
    cnt, cnt_tail, tail = inp.first_extra, inp.first_extra_empty, inp.tail_extra_const
    assert A.policy_first_extra("eip8483", False, cnt, cnt_tail, tail).s == 97_920
    assert A.policy_first_extra("eip8483", True, cnt, cnt_tail, tail).s == 195_840
    for b in ("constant", "gas_only"):
        assert A.policy_first_extra(b, False, cnt, cnt_tail, tail) == A.NO_EXTRA  # no count slot
        assert A.policy_first_extra(b, True, cnt, cnt_tail, tail).s == 97_920  # tail only
    # constant-fee burst pays no per-block extra, so it spends slightly less per block than EIP-8483 bytecode would
    W = eth_to_wei(1000)
    no = A.burst_constant_fee(W, B0, TAU_A, REUSED, A.NO_EXTRA, 0)
    yes = A.burst_constant_fee(W, B0, TAU_A, REUSED, cnt, 0)
    assert no["n"] >= yes["n"]
