import json
import math
from pathlib import Path

import numpy as np
import pytest

from eip8483 import arrivals

ROOT = Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "inputs" / "scenarios.json").read_text())
V = json.loads((ROOT / "inputs" / "validators.json").read_text())


def test_budgets():
    b = S["budgets_eth"]
    assert len(b) == 13 and b == sorted(b) and b[0] == 10_000 and b[-1] == 1_000_000
    assert {10_000, 100_000, 500_000, 1_000_000} <= set(b)
    assert max(np.diff(np.log(b))) <= np.log(5 / 3) + 1e-12  # 1-1.5-2-3-5-7 series


def test_C_H():
    c = S["C_H_eth"]
    assert c["low"] < c["central"] < c["high"]
    lost = S["C_H_evidence"]["miss_cost"]["lost_rewards_eth_by_balance"]
    for k, bal, case in (("low", "32_eth", "todays_queues"), ("central", "32_eth", "mass_reentry_20k"),
                         ("high", "790_eth", "todays_queues")):
        assert math.isclose(c[k], lost[bal][case], rel_tol=0.15), k
    normal = S["C_H_evidence"]["normal_registration_cost"]["rows"]["post_activation_queue_empty@reference"]
    assert c["low"] > normal["total_with_0.0005_fee_eth"]
    assert c["low"] > S["F_const_reference_eth"]
    assert len(S["C_H_justification"]) > 500


def test_lead_times_and_timelines():
    assert S["lead_time_targets_blocks"] == {"1 hour": 300, "1 day": 7200, "1 week": 50400}
    assert S["lead_time_central"] == "1 day"
    names = {t["name"]: t for t in S["timelines"]}
    assert names["30/90"]["central"] and not names["30/30"]["central"]
    assert sum(t["central"] for t in S["timelines"]) == 1
    d = S["pre_registration_days"]
    assert d == sorted(d) and d[0] == 7 and d[-1] == 60 and names["30/90"]["deploy_to_activation_days"] in d


def test_demand_cases_match_csv():
    csv = ROOT / "inputs" / "demand_cases.csv"
    if csv.exists():
        import pandas as pd
        assert S["demand_cases"] == list(pd.read_csv(csv)["case"])
    assert S["demand_central"] in S["demand_cases"]


def test_fee_grid():
    g = S["F_const_grid_eth"]
    assert g[0] == 0 and g == sorted(g) and len(set(g)) == len(g)
    assert S["F_const_reference_eth"] == 0.0005 and 0.0005 in g
    assert 0.09 <= g[-1] <= 0.11


def test_profiles_valid_everywhere():
    assert S["arrival_central"] in {p["name"] for p in S["arrival_profiles"]}
    for p in S["arrival_profiles"]:
        for tl in S["timelines"]:
            T = arrivals.Timeline.from_dict(tl)
            assert arrivals.cdf(p, T, T.t_M) == pytest.approx(1.0)


def test_N_H_matches_validators():
    # Central N_H is the snapshot rounded up to 1,000,000.
    assert S["N_H"] == 1_000_000 >= S["N_H_snapshot"]
    assert S["N_H_snapshot"] == V["N_H_central"] == V["eligible_validators"]
    assert V["eligible_validators"] == sum(V["eligible_by_credential"].values())
    assert S["N_H_range"]["low"] < S["N_H"] <= S["N_H_range"]["high"]
