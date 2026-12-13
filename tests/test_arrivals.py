import numpy as np
import pytest

from eip8483 import arrivals
from eip8483.constants import BLOCKS_PER_DAY, BLOCKS_PER_HOUR

UNIFORM = {"name": "uniform", "params": {"segments": [
    {"start": "deployment", "end": "activation", "share": 0.5},
    {"start": "activation", "end": "deadline", "share": 0.5}]}}
LATE = {"name": "late_rush", "params": {"segments": [
    {"start": "deployment", "end": "activation", "share": 0.2},
    {"start": "activation", "end": "deadline-7d", "share": 0.5},
    {"start": "deadline-7d", "end": "deadline-1d", "share": 0.2},
    {"start": "deadline-1d", "end": "deadline", "share": 0.1}]}}
T90 = arrivals.Timeline.from_days(30, 90)
T30 = arrivals.Timeline.from_days(30, 30)


@pytest.mark.parametrize("p", [UNIFORM, LATE])
@pytest.mark.parametrize("T", [T90, T30])
def test_cdf_endpoints_and_monotone(p, T):
    assert arrivals.cdf(p, T, 0) == 0.0
    assert arrivals.cdf(p, T, T.t_M) == pytest.approx(1.0)
    assert arrivals.cdf(p, T, -10) == 0.0 and arrivals.cdf(p, T, T.t_M + 10) == pytest.approx(1.0)
    t = np.linspace(-100, T.t_M + 100, 5001)
    c = arrivals.cdf(p, T, t)
    assert np.all(np.diff(c) >= -1e-15)
    assert np.all((c >= 0) & (c <= 1))


def test_uniform_values():
    assert arrivals.cdf(UNIFORM, T90, T90.t_A) == pytest.approx(0.5)
    assert arrivals.fraction_in_last(UNIFORM, T90, BLOCKS_PER_DAY) == pytest.approx(0.5 / 90)
    assert arrivals.fraction_in_last(UNIFORM, T90, BLOCKS_PER_HOUR) == pytest.approx(0.5 / 90 / 24)


def test_late_rush_values():
    assert arrivals.fraction_in_last(LATE, T90, BLOCKS_PER_DAY) == pytest.approx(0.1)
    assert arrivals.fraction_in_last(LATE, T90, 7 * BLOCKS_PER_DAY) == pytest.approx(0.3)
    assert arrivals.fraction_in_last(LATE, T30, BLOCKS_PER_HOUR) == pytest.approx(0.1 / 24)
    assert arrivals.cdf(LATE, T30, T30.t_A) == pytest.approx(0.2)


def test_fraction_in_last_edges():
    assert arrivals.fraction_in_last(UNIFORM, T90, 0) == 0.0
    assert arrivals.fraction_in_last(UNIFORM, T90, T90.t_M) == pytest.approx(1.0)
    assert arrivals.fraction_in_last(UNIFORM, T90, 10 * T90.t_M) == pytest.approx(1.0)
    d = np.array([0, 1, 300, 7200])
    assert arrivals.fraction_in_last(LATE, T90, d).shape == (4,)
    with pytest.raises(ValueError):
        arrivals.fraction_in_last(UNIFORM, T90, -1)


def test_densities_sum_to_one():
    for p in (UNIFORM, LATE):
        assert sum(s for _, _, s in arrivals.segments(p, T90)) == pytest.approx(1.0)
        edges = np.arange(0, T90.t_M + 1, 600)
        assert np.diff(arrivals.cdf(p, T90, edges)).sum() == pytest.approx(1.0)


def test_expected_misses_scales():
    assert arrivals.expected_misses(UNIFORM, T90, BLOCKS_PER_DAY, 900_000) == pytest.approx(5000)


def test_anchors_and_validation():
    assert arrivals.anchor_to_block("deadline-1d", T90) == T90.t_M - BLOCKS_PER_DAY
    assert arrivals.anchor_to_block("activation+12h", T90) == T90.t_A + 12 * BLOCKS_PER_HOUR
    assert arrivals.anchor_to_block("deadline-300b", T90) == T90.t_M - 300
    with pytest.raises(ValueError):
        arrivals.anchor_to_block("fork+1d", T90)
    bad = {"name": "bad", "params": {"segments": [{"start": "deployment", "end": "deadline", "share": 0.9}]}}
    with pytest.raises(ValueError):
        arrivals.cdf(bad, T90, 0)
    rev = {"name": "rev", "params": {"segments": [{"start": "deadline", "end": "activation", "share": 1.0}]}}
    with pytest.raises(ValueError):
        arrivals.cdf(rev, T90, 0)
    short = arrivals.Timeline.from_days(1, 3)  # last week extends before deployment
    with pytest.raises(ValueError):
        arrivals.cdf(LATE, short, 0)
