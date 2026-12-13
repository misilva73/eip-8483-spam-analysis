from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from eip8483 import answers as Q
from eip8483 import arrivals
from eip8483.constants import BLOCKS_PER_DAY, BLOCKS_PER_HOUR
from eip8483.inputs import load_inputs

ROOT = Path(__file__).resolve().parents[1]
UNIFORM = {"name": "uniform", "params": {"segments": [
    {"start": "deployment", "end": "activation", "share": 0.5},
    {"start": "activation", "end": "deadline", "share": 0.5}]}}
LATE = {"name": "late_rush", "params": {"segments": [
    {"start": "deployment", "end": "activation", "share": 0.2},
    {"start": "activation", "end": "deadline-7d", "share": 0.5},
    {"start": "deadline-7d", "end": "deadline-1d", "share": 0.2},
    {"start": "deadline-1d", "end": "deadline", "share": 0.1}]}}
T90 = arrivals.Timeline.from_days(30, 90, "30/90")
T30 = arrivals.Timeline.from_days(30, 30, "30/30")


# ---------------------------------------------------------------- misses

@pytest.mark.parametrize("p", [UNIFORM, LATE])
@pytest.mark.parametrize("T", [T90, T30])
def test_misses_monotone_in_delta(p, T):
    d = np.concatenate([[0], np.geomspace(0.1, 2 * T.t_M, 400)])
    m = Q.misses(d, p, T, 1_000_000)
    assert m[0] == pytest.approx(0, abs=1e-6)
    assert np.all(np.diff(m) >= -1e-9)
    assert m[-1] == pytest.approx(1_000_000)


def test_misses_values_and_infinite_window():
    assert Q.misses(BLOCKS_PER_DAY, LATE, T90, 1_000_000) == pytest.approx(100_000)
    assert Q.misses(BLOCKS_PER_HOUR, UNIFORM, T90, 1_000_000) == pytest.approx(1_000_000 * 0.5 / 90 / 24)
    assert Q.misses(np.inf, UNIFORM, T90, 500_000) == pytest.approx(500_000)
    # linear in N_H
    assert Q.misses(300, LATE, T30, 500_000) == pytest.approx(Q.misses(300, LATE, T30, 1_000_000) / 2)


def test_add_misses_uses_row_timeline():
    df = pd.DataFrame({"timeline": ["30/90", "30/30"], "delta_blocks": [BLOCKS_PER_DAY, BLOCKS_PER_DAY]})
    out = Q.add_misses(df, [UNIFORM], {"30/90": T90, "30/30": T30}, [1_000_000, 500_000])
    assert out["misses_uniform_1000000"].tolist() == pytest.approx([1e6 * 0.5 / 90, 1e6 * 0.5 / 30])
    assert out["misses_uniform_500000"].tolist() == pytest.approx([5e5 * 0.5 / 90, 5e5 * 0.5 / 30])


# ---------------------------------------------------------------- fee selection

GRID = [0.0, 1e-5, 1e-4, 5e-4, 1e-3, 2e-3, 1e-2, 0.02, 0.1]


def _scenario(delta, lock_base, setting="lockout_base_fee", status=None):
    n = len(GRID)
    return pd.DataFrame({"F_const_eth": GRID, "delta_blocks": delta, "delta_lock_base_used": lock_base,
                         "setting_attack": [setting] * n if isinstance(setting, str) else setting,
                         "lock_base_status": status or ["ok"] * n})


def test_F_star_is_smallest_feasible_grid_fee():
    # burst sets Delta at low fees (falls with F), base-fee lockout at high fees (rises with F)
    delta = [400, 380, 320, 250, 260, 290, 600, np.inf, np.inf]
    s = _scenario(delta, [100, 105, 120, 150, 180, 250, 600, np.inf, np.inf],
                  setting=["burst"] * 5 + ["lockout_base_fee"] * 4,
                  status=["ok"] * 7 + ["priced_out_without_attack"] * 2)
    r = Q.feasible_fees(s, 300, C_H_eth=0.02)
    assert r["F_star_eth"] == 5e-4
    assert r["F_max_eth"] == 2e-3
    assert r["contiguous"] and r["interval"] == "0.0005–0.002" and r["upper_limit_by"] == "target"
    feasible = [f for f, d in zip(GRID, delta) if d <= 300 and f < 0.02 and np.isfinite(d)]
    assert r["F_star_eth"] == min(feasible) and r["n_feasible"] == len(feasible)
    assert r["blocking_attack"] == ""


def test_fees_at_or_above_C_H_are_infeasible():
    delta = [10.0] * len(GRID)  # every fee meets the target on windows alone
    r = Q.feasible_fees(_scenario(delta, delta), 300, C_H_eth=0.002)
    assert r["upper_limit_by"] == "priced_out"
    assert r["F_max_eth"] == 1e-3  # 0.002 itself is excluded: F >= C_H prices out the C_H population
    assert r["n_admissible"] == 5


def test_non_contiguous_set_reported_as_runs():
    delta = [100, 400, 100, 100, 400, 100, 400, 400, 400]
    r = Q.feasible_fees(_scenario(delta, delta), 300, C_H_eth=1.0)
    assert not r["contiguous"]
    assert r["interval"] == "0, 0.0001–0.0005, 0.002"


def test_none_flagged_when_base_lockout_exceeds_target_at_F0():
    lock = [350, 360, 380, 400, 450, 500, 900, np.inf, np.inf]
    delta = lock  # base-fee lockout sets Delta everywhere
    r = Q.feasible_fees(_scenario(delta, lock), 300, C_H_eth=0.02)
    assert r["interval"] == "none" and np.isnan(r["F_star_eth"])
    assert r["base_lock_exceeds_at_F0"]
    assert r["blocking_attack"] == "lockout_base_fee"
    # even when a burst would set Delta at F = 0, the base-fee lockout alone is named as the blocker
    r2 = Q.feasible_fees(_scenario([500] + lock[1:], lock, setting=["burst"] + ["lockout_base_fee"] * 8), 300, 0.02)
    assert r2["blocking_attack"] == "lockout_base_fee"


def test_none_from_other_attack_and_from_pricing_out():
    delta = [400] * 7 + [np.inf] * 2
    r = Q.feasible_fees(_scenario(delta, [100] * 9, setting="burst"), 300, C_H_eth=0.02)
    assert r["interval"] == "none" and not r["base_lock_exceeds_at_F0"] and r["blocking_attack"] == "burst"
    r2 = Q.feasible_fees(_scenario([np.inf] * 9, [np.inf] * 9, status=["priced_out_without_attack"] * 9), 300, 1.0)
    assert r2["blocking_attack"] == "priced_out"


# ---------------------------------------------------------------- loader

S3_ROW = dict(policy="gas_only", C_H="central", demand="central", timeline="30/90", W_eth=1000.0, delta_blocks=55.0,
              delta_hours=55 / 300, setting_attack="lockout_base_fee", cost_burn_eth=999.0, cost_tips_eth=1.0,
              cost_fees_eth=0.0, delta_lock_base=55.0, delta_lock_dyn=np.nan)


def test_loader_falls_back_to_s3(tmp_path, capsys):
    pd.DataFrame([S3_ROW]).to_csv(tmp_path / "s3_exposure.csv", index=False)
    df, src = Q.load_windows(tmp_path, "exposure")
    assert src == "s3" and (df.source == "s3").all()
    assert "WARNING" in capsys.readouterr().err
    assert df.delta_blocks.iloc[0] == 55.0 and df.delta_blocks_formula.iloc[0] == 55.0
    assert df.delta_lock_base_used.iloc[0] == 55.0 and not df.refined.iloc[0]


def test_loader_prefers_s4_refined(tmp_path):
    pd.DataFrame([S3_ROW]).to_csv(tmp_path / "s3_exposure.csv", index=False)
    s4 = dict(S3_ROW, delta_lock_base_model=80.0, delta_lock_dyn_model=np.nan, delta_blocks_refined=80.0,
              delta_hours_refined=80 / 300, setting_attack_refined="lockout_base_fee", cost_burn_eth_refined=999.5,
              cost_tips_eth_refined=0.5, cost_fees_eth_refined=0.0, close_call=True, refined=True)
    pd.DataFrame([s4]).to_csv(tmp_path / "s4_exposure.csv", index=False)
    df, src = Q.load_windows(tmp_path, "exposure")
    assert src == "s4"
    assert df.delta_blocks.iloc[0] == 80.0 and df.delta_blocks_formula.iloc[0] == 55.0
    assert df.delta_lock_base_used.iloc[0] == 80.0 and df.refined.iloc[0]


def test_loader_rejects_s4_without_refined_columns(tmp_path, capsys):
    pd.DataFrame([S3_ROW]).to_csv(tmp_path / "s3_exposure.csv", index=False)
    pd.DataFrame([dict(S3_ROW, delta_blocks=1.0)]).to_csv(tmp_path / "s4_exposure.csv", index=False)
    df, src = Q.load_windows(tmp_path, "exposure")
    assert src == "s3" and df.delta_blocks.iloc[0] == 55.0
    assert "lacks refined columns" in capsys.readouterr().err


def test_loader_on_real_s3_alone(tmp_path):
    s3 = ROOT / "results" / "s3_exposure.csv"
    if not s3.exists():
        pytest.skip("results/s3_exposure.csv not generated")
    (tmp_path / "s3_exposure.csv").write_bytes(s3.read_bytes())
    df, src = Q.load_windows(tmp_path, "exposure", warn=lambda m: None)
    assert src == "s3" and len(df) == len(pd.read_csv(s3))
    assert df.setting_attack.isin(list(Q.ATTACK_LETTER)).all()


def test_loader_missing_everything(tmp_path):
    with pytest.raises(FileNotFoundError):
        Q.load_windows(tmp_path, "exposure", warn=lambda m: None)


# ---------------------------------------------------------------- cost arithmetic

def test_total_cost_arithmetic():
    assert Q.total_cost(1_000_000, 0.5, 0.0005, 1e-18) == pytest.approx(250.0)
    assert Q.total_cost(1_000_000, 0.2, 0.0005, 1e-18) == pytest.approx(100.0)
    assert Q.total_cost(500_000, 1.0, 0.0005, 0.0) == pytest.approx(250.0)


@pytest.fixture(scope="module")
def inp():
    return load_inputs(ROOT / "inputs")


def test_honest_cost_no_attack(inp):
    hc = Q.honest_cost_no_attack(inp, [UNIFORM, LATE], [1_000_000, 500_000])
    g = Q.honest_gas(inp).set_index("policy")
    dc = inp.demand_cases["central"]
    price = (dc.B0_wei + inp.tau_H_wei) / 1e18
    r = hc[(hc.policy == "eip8483") & (hc.demand == "central") & (hc.timeline == "30/90") & (hc.profile == "uniform")].iloc[0]
    assert r.share_pre == pytest.approx(0.5)
    assert r.fee_pre_eth == 0.0005 and r.fee_post_eth == pytest.approx(1e-18)
    assert r.cost_post_eth == pytest.approx(g.loc["eip8483", "gas_post"] * price + 1e-18)
    assert r.cost_pre_eth == pytest.approx(g.loc["eip8483", "gas_pre"] * price + 0.0005)
    assert r.total_fees_eth_1000000 == pytest.approx(250.0 + 0.5e6 * 1e-18)
    assert r.total_cost_eth_1000000 == pytest.approx(1e6 * (0.5 * r.cost_pre_eth + 0.5 * r.cost_post_eth))
    assert r.total_cost_eth_500000 == pytest.approx(r.total_cost_eth_1000000 / 2)
    c = hc[(hc.policy == "constant") & (hc.profile == "late_rush")]
    assert c.total_fees_eth_1000000.to_numpy() == pytest.approx(500.0)
    assert (hc[hc.policy == "gas_only"].total_fees_eth_1000000 == 0).all()
    # gas only: new-slot gas = state gas + max(constant-fee raw exec - 6,000, gas-only floor)
    assert g.loc["gas_only", "gas_pre"] == 489_600 + 143_896


def test_fee_selection_total_cost(inp):
    rows = []
    for ch, C in inp.C_H_eth.items():
        for f in GRID:
            rows.append(dict(C_H=ch, C_H_eth=C, demand="central", timeline="30/90", W_eth=1000.0, F_const_eth=f,
                             delta_blocks=100.0 + 1000 * f, delta_lock_base_used=100.0 + 1000 * f,
                             setting_attack="lockout_base_fee", lock_base_status="ok"))
    fs = Q.fee_selection(pd.DataFrame(rows), inp, {("central", "30/90"): 1e-5}, 1_000_000)
    r = fs[(fs.C_H == "central") & (fs.target == "1 day")].iloc[0]
    assert r.F_star_eth == 0.0
    assert r.total_cost_at_F_star_eth == pytest.approx(1e6 * 1e-5)
    assert r.total_cost_ref_eth == pytest.approx(1e6 * (0.0005 + 1e-5))
    assert r.cost_vs_ref == pytest.approx(1e-5 / (0.0005 + 1e-5))
    assert r.F_max_eth == 1e-2 and r.ref_feasible
