"""Check eip8483/dynamic_fee.py against the EIP text and against the pinned contract bytecode.

Pure-Python tests run in .venv. The contract tests run the pinned runtime bytecode in the
execution-specs EVM and need .venv-evm (bash scripts/evm/setup_evm_venv.sh); they are skipped
otherwise. To run them:  .venv-evm/bin/python -m pytest tests/test_dynamic_fee.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eip8483.constants import D_R, F_MIN_WEI, F_PRE_WEI, T_R  # noqa: E402
from eip8483.dynamic_fee import fake_exponential, fee_wei, next_excess  # noqa: E402

EXCESS_PRE_FORK = 2**256 - 2
EXCESS_INHIBITOR = 2**256 - 1
U256 = 2**256


def fake_exponential_u256(factor: int, numerator: int, denominator: int) -> int:
    """fake_exponential with every operation reduced mod 2**256, as the EVM computes it."""
    i, output, acc = 1, 0, (factor * denominator) % U256
    while acc > 0:
        output = (output + acc) % U256
        acc = ((acc * numerator) % U256) // ((denominator * i) % U256)
        i += 1
    return output // denominator


def first_divergence() -> int:
    x = 0
    while fake_exponential_u256(F_MIN_WEI, x, D_R) == fake_exponential(F_MIN_WEI, x, D_R):
        x += 1
    return x


# --------------------------------------------------------------------------- pure Python
def test_min_fee_up_to_target():
    for count in (0, 1, 256, T_R):
        assert fee_wei(0, count) == 1


def test_fee_counts_requests_above_target_in_block():
    for k in (1, 10, 590):
        assert fee_wei(0, T_R + k) == fee_wei(k, 0) == fake_exponential(1, k, D_R)


def test_growth_factor_close_to_e_to_one_seventeenth():
    a, b = fee_wei(1000, 0), fee_wei(1001, 0)
    assert math.isclose(b / a, math.exp(1 / D_R), rel_tol=1e-4)  # integer truncation of the series


def test_lockout_ramp_about_17_ln_ch():
    # MODEL.md 4.3: about 17 ln(C_H / 1 wei) excess requests reach C_H = 0.001 ETH (~590)
    c_h = 10**15
    x = next(x for x in range(5000) if fee_wei(x, 0) >= c_h)
    assert abs(x - 17 * math.log(c_h)) <= 2
    assert 585 <= x <= 590


def test_next_excess():
    assert next_excess(0, 0) == 0
    assert next_excess(0, 512) == 0
    assert next_excess(0, 1024) == 512
    assert next_excess(100, 400) == 0
    assert next_excess(100, 500) == 88


def test_python_matches_u256_arithmetic_for_all_economic_fees():
    # Python ints are unbounded, the EVM wraps at 2**256. They agree while the fee is far
    # above the ETH supply (~1.2e26 wei), so the model's arithmetic is exact where it matters.
    x = first_divergence()
    assert x > 2800
    assert fee_wei(x - 1, 0) > 10**60


# --------------------------------------------------------------------------- contract
EVM = ROOT / ".venv-evm"
try:
    sys.path.insert(0, str(ROOT / "scripts" / "evm"))
    import harness as H  # noqa: E402

    HAVE_EVM = True
except ImportError:
    HAVE_EVM = False

needs_evm = pytest.mark.skipif(
    not HAVE_EVM,
    reason="execution-specs not importable: create .venv-evm (bash scripts/evm/setup_evm_venv.sh) and run with .venv-evm/bin/python -m pytest",
)


def _code() -> bytes:
    return bytes.fromhex((ROOT / "inputs/contracts/validator_runtime_eip8483.hex").read_text().strip()[2:])


def getter(excess: int, count: int):
    c = H.Chain(_code(), {0: excess, 1: count})
    a = c.fund(0x1234)
    r = c.send(a, H.PREDEPLOY, b"", 0)
    return int.from_bytes(r.return_data, "big") if r.ok else None


CASES = [(0, 0), (0, 1), (0, 512), (0, 513), (0, 600), (5, 0), (17, 0), (590, 0), (590, 512), (512 + 590, 0), (0, 512 + 590), (300, 900), (1000, 0), (2000, 0), (2800, 0)]


@needs_evm
@pytest.mark.parametrize("excess,count", CASES)
def test_fee_getter_matches_python(excess, count):
    assert getter(excess, count) == fee_wei(excess, count)


@needs_evm
@pytest.mark.parametrize("excess", [2900, 3000, 5000, 20000])
def test_fee_getter_wraps_like_u256_beyond_economic_range(excess):
    assert getter(excess, 0) == fake_exponential_u256(F_MIN_WEI, excess, D_R)


@needs_evm
@pytest.mark.parametrize("count", [0, 1, 700, 10**6])
def test_fee_getter_pre_fork_is_fixed(count):
    assert getter(EXCESS_PRE_FORK, count) == F_PRE_WEI


@needs_evm
def test_fee_getter_inhibitor_reverts():
    assert getter(EXCESS_INHIBITOR, 0) is None


@needs_evm
@pytest.mark.parametrize("excess,count", [(0, 0), (0, 600), (590, 512), (1102, 0)])
def test_registration_charges_exactly_the_fee(excess, count):
    from pq_requests import honest_request

    data = honest_request(b"fee")
    fee = fee_wei(excess, count)
    for value, ok in ((fee, True), (fee - 1, False)):
        c = H.Chain(_code(), {0: excess, 1: count, 3: 7})
        a = c.fund(0x1234, wei=10**40)
        r = c.send(a, H.PREDEPLOY, data, value)
        assert r.ok is ok
        if ok:
            assert c.sload(1) == count + 1


@needs_evm
@pytest.mark.parametrize("excess,count", [(0, 0), (0, 512), (0, 1024), (100, 400), (100, 500), (590, 600), (EXCESS_PRE_FORK, 5000), (EXCESS_INHIBITOR, 3)])
def test_system_call_updates_excess(excess, count):
    c = H.Chain(_code(), {0: excess, 1: count})
    c.end_block(system_call=True)
    expected = 0 if excess in (EXCESS_PRE_FORK, EXCESS_INHIBITOR) else next_excess(excess, count)
    assert c.sload(0) == expected
    assert c.sload(1) == 0
