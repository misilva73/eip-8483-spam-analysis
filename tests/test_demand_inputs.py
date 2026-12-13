"""Well-formedness and consistency of the step-1c demand inputs (inputs/README.md)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

INPUTS = Path(__file__).resolve().parents[1] / "inputs"


@pytest.fixture(scope="module")
def cases():
    return pd.read_csv(INPUTS / "demand_cases.csv")


@pytest.fixture(scope="module")
def grid():
    return pd.read_csv(INPUTS / "demand_grid.csv", keep_default_na=False)


@pytest.fixture(scope="module")
def anchors():
    return json.loads((INPUTS / "demand_anchors.json").read_text())


@pytest.fixture(scope="module")
def tips():
    return pd.read_csv(INPUTS / "tip_distribution.csv")


def test_cases_schema(cases):
    required = ["case", "L", "epsilon", "regime", "B0_gwei", "util_exec", "util_state", "util_max", "source"]
    assert all(c in cases.columns for c in required)
    assert list(cases["case"]) == ["low", "central", "high"]
    assert set(cases["regime"]) <= {"near_target", "floor"}
    assert cases[required].notna().all().all()


def test_cases_values(cases, anchors):
    assert (cases["B0_gwei"] > 0).all()
    assert cases["B0_gwei"].is_monotonic_increasing
    for col in ["util_exec", "util_state", "util_max"]:
        assert cases[col].between(0, 1).all()
    assert np.allclose(cases["util_max"], np.maximum(cases["util_exec"], cases["util_state"]), atol=0.02)
    floor = anchors["base_fee_floor_gwei"]
    for _, r in cases.iterrows():
        if r["regime"] == "floor":
            assert r["util_max"] < 0.5
            assert floor <= r["B0_gwei"] < 100 * floor  # tens of wei
        else:
            assert 0.45 <= r["util_max"] <= 0.55
            assert r["B0_gwei"] > 1e-6


def test_cases_are_grid_cells(cases, grid):
    assert len(grid) == 12
    marked = grid[grid["case"] != ""].set_index("case")
    for _, r in cases.iterrows():
        g = marked.loc[r["case"]]
        assert (g["L"], g["epsilon"]) == (r["L"], r["epsilon"])
        assert np.isclose(g["B0_gwei"], r["B0_gwei"])


def test_b0_matches_published_sample(grid):
    ratio = grid["B0_gwei"].astype(float) / grid["B0_published_sample_gwei"].astype(float)
    assert ratio.between(0.85, 1.15).all()


def test_anchors(anchors):
    keys = ["E0", "S0", "P0_gwei", "N_B", "tau_A_gwei", "tau_H_gwei", "base_fee_floor_gwei",
            "H_blocks", "r_min", "r_max", "provenance"]
    assert all(k in anchors for k in keys)
    assert anchors["provenance"]["commit"] == "5f520edc39d9fa8f51135bb632a6ffc54bccde84"
    # E0 + S0 equals the simulator's demand reference gas (61.33M per source block)
    assert anchors["E0"] + anchors["S0"] == pytest.approx(61_334_918, rel=1e-6)
    assert anchors["N_B"] <= 25_319_985 - 25_168_786 + 1
    assert 0 < anchors["tau_A_gwei"] < anchors["tau_H_gwei"] < anchors["P0_gwei"]
    assert anchors["P0_tip_gwei"] < anchors["P0_gwei"]
    assert (anchors["H_blocks"], anchors["r_min"], anchors["r_max"]) == (200, 0.05, 20.0)


def test_tip_distribution(tips, anchors):
    assert {"quantile", "tip_gwei"} <= set(tips.columns)
    assert tips["quantile"].between(0, 1).all() and tips["quantile"].is_monotonic_increasing
    for col in [c for c in tips.columns if c.startswith("tip_gwei")]:
        assert (tips[col] >= 0).all() and tips[col].is_monotonic_increasing
    median = tips.loc[np.isclose(tips["quantile"], 0.5), "tip_gwei"].item()
    assert median == pytest.approx(anchors["tau_H_gwei"], rel=1e-5)
