"""EIP-8483 post-activation dynamic registration fee, in exact integer arithmetic.

Port of the pseudocode in EIPS/eip-8483.md (get_fee, update_excess, fake_exponential).
"""

from eip8483.constants import D_R, F_MIN_WEI, T_R


def fake_exponential(factor: int, numerator: int, denominator: int) -> int:
    """Integer approximation of factor * e**(numerator / denominator), as in the EIP."""
    i = 1
    output = 0
    numerator_accum = factor * denominator
    while numerator_accum > 0:
        output += numerator_accum
        numerator_accum = (numerator_accum * numerator) // (denominator * i)
        i += 1
    return output // denominator


def fee_wei(excess: int, count: int) -> int:
    """Fee paid by the next registration, given the stored excess and this block's count so far.

    The (k+1)-th registration of a block sees count == k.
    """
    if count > T_R:
        excess += count - T_R
    return fake_exponential(F_MIN_WEI, excess, D_R)


def next_excess(excess: int, count: int) -> int:
    """Excess after the end-of-block system call (EIP-7002-style update)."""
    return max(0, excess + count - T_R)
