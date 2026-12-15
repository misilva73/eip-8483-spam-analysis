"""Dynamic registration fee of the comparison policy, in exact integer arithmetic.

Port of the pseudocode of EIP-8483 at EIPs commit c589aaac (get_fee, update_excess, fake_exponential).
"""

from functools import lru_cache

from eip8483.constants import D_R, F_MIN_WEI, T_R


def fake_exponential(factor: int, numerator: int, denominator: int) -> int:
    """Integer approximation of factor * e**(numerator / denominator), as in the EIP."""
    i, output, acc = 1, 0, factor * denominator
    while acc > 0:
        output += acc
        acc = (acc * numerator) // (denominator * i)
        i += 1
    return output // denominator


def fee_wei(excess: int, count: int) -> int:
    """Fee of the next registration given the stored excess and this block's count so far."""
    return fake_exponential(F_MIN_WEI, excess + max(0, count - T_R), D_R)


def next_excess(excess: int, count: int) -> int:
    """Excess after the end-of-block system call."""
    return max(0, excess + count - T_R)


@lru_cache(maxsize=None)
def dyn_fee(y: int) -> int:
    return fake_exponential(F_MIN_WEI, y, D_R)


def block_fees(c: int, X: int) -> int:
    """Total fee of c registrations in one block with stored excess X."""
    return sum(dyn_fee(X + max(0, k - T_R)) for k in range(c))
