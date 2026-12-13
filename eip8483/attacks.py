"""Closed-form and block-by-block bounds for the three attacks (MODEL.md section 4).

All prices and costs are integer wei; gas is integer gas units; durations are blocks.
Each function returns a plain dict so results can go straight into a DataFrame.
"""

from __future__ import annotations

import math
from functools import lru_cache

from eip8483.constants import D_B, D_R, F_MIN_WEI, G, M_R, T_G, T_R
from eip8483.dynamic_fee import fake_exponential
from eip8483.inputs import GasCase

INF = float("inf")


# ---------------------------------------------------------------- base fee and capacity

def next_base_fee(B: int, U: int, floor: int = 0) -> int:
    """EIP-1559 integer rule (MODEL 5.3) with U = max(exec, state) gas used."""
    if U > T_G:
        return B + max(1, B * (U - T_G) // (T_G * D_B))
    return max(floor, B - B * (T_G - U) // (T_G * D_B))


def per_block_capacity(gas: GasCase, extra: GasCase, limit: int = G) -> int:
    """Largest a with a*e + extra.e <= limit and a*s + extra.s <= limit (both EIP-8037 budgets)."""
    caps = []
    if gas.e > 0:
        caps.append((limit - extra.e) // gas.e)
    if gas.s > 0:
        caps.append((limit - extra.s) // gas.s)
    return max(0, min(caps))


NO_EXTRA = GasCase(g=0, s=0, e=0)


def policy_first_extra(bytecode: str, queue_was_empty: bool, count_extra: GasCase, count_tail_extra: GasCase,
                       tail_extra: GasCase) -> GasCase:
    """Extra gas of the first registration of a block after activation, per policy bytecode.

    EIP-8483: the system call resets the request-count slot every block, so the first registration
    re-creates it (count_extra), plus the tail if the queue was empty (count_tail_extra).
    Constant fee (PR #12906) and gas only (derived from it): no count slot; only the tail is
    re-created, and only when the queue was empty at block start (tail_extra), else nothing.
    """
    if bytecode == "eip8483":
        return count_tail_extra if queue_was_empty else count_extra
    if bytecode in ("constant", "gas_only"):
        return tail_extra if queue_was_empty else NO_EXTRA
    raise ValueError(f"unknown bytecode {bytecode!r}")


def block_usage(a: int, gas: GasCase, extra: GasCase) -> int:
    """U = max(exec, state) of a block holding a registrations (and the first-in-block extra)."""
    if a == 0:
        return 0
    return max(a * gas.e + extra.e, a * gas.s + extra.s)


# ---------------------------------------------------------------- dynamic fee helpers

@lru_cache(maxsize=None)
def _fee_table(n: int) -> tuple[list[int], list[int]]:
    """E[y] = fake_exponential(F_min, y, D_R) for y < n and prefix sums P[y] = sum_{z<y} E[z]."""
    E = [fake_exponential(F_MIN_WEI, y, D_R) for y in range(n)]
    P = [0]
    for v in E:
        P.append(P[-1] + v)
    return E, P


def _table_for(y_max: int):
    n = 256
    while n <= y_max + 1:
        n *= 2
    return _fee_table(n)


def dyn_fee(y: int) -> int:
    E, _ = _table_for(y)
    return E[y]


def block_dynamic_fees(c: int, X: int) -> int:
    """Total dynamic fee of c registrations in one block with stored excess X.

    The (k+1)-th registration pays fake_exponential(1, X + max(0, k - T_R), 17)
    (eip8483.dynamic_fee.fee_wei), so k = 0..T_R pay E[X] and k > T_R pay E[X + k - T_R].
    """
    if c <= 0:
        return 0
    E, P = _table_for(X + max(0, c - 1 - T_R))
    flat = min(c, T_R + 1)
    total = flat * E[X]
    if c > T_R + 1:
        total += P[X + c - T_R] - P[X + 1]
    return total


# ---------------------------------------------------------------- 4.1 pre-activation backlog

def pre_activation(W_wei: int, att_new: GasCase, extra: GasCase, pre_blocks: int, post_blocks: int,
                   F_wei: int, B_eq_wei: int, tau_A_wei: int) -> dict:
    """Block-space feasibility first, then a cost floor at B_eq = B0 (ordinary demand ignored).

    The attacker can add at most r_target registrations per block while blocks stay at the
    100M target (above it the base fee rises without limit over weeks). It needs
    N_needed = M_R * post_blocks entries spread over pre_blocks blocks.
    """
    r_target = per_block_capacity(att_new, extra, T_G)
    r_full = per_block_capacity(att_new, extra, G)
    N_needed = M_R * post_blocks
    required_per_block = N_needed / pre_blocks
    N_space = r_target * pre_blocks
    cost_each = att_new.g * (B_eq_wei + tau_A_wei) + F_wei
    extra_per_block = extra.g * (B_eq_wei + tau_A_wei)
    cost_needed_floor = N_needed * cost_each + pre_blocks * extra_per_block
    N_afford = W_wei // cost_each if cost_each > 0 else N_space
    N_A = min(N_space, N_afford)
    feasible_space = N_space > N_needed
    delta = N_A / M_R if N_A > N_needed else 0.0
    return dict(
        r_target=r_target, r_full=r_full, required_per_block=required_per_block,
        space_ratio=required_per_block / r_target if r_target else INF,
        feasible_space=feasible_space, N_needed=N_needed, N_space=N_space, N_afford=N_afford,
        cost_needed_floor_wei=cost_needed_floor, delta_pre=delta,
    )


# ---------------------------------------------------------------- 4.2 deadline burst

def burst_constant_fee(W_wei: int, B0: int, tau_A: int, gas: GasCase, extra: GasCase, F_wei: int,
                       floor: int = 0, max_blocks: int = 1_000_000) -> dict:
    """Whole blocks of a = capacity registrations at tip tau_A, iterated with the integer base-fee rule.

    Returns the largest n whose cumulative cost fits in W, and Delta_burst = n (a - M_R) / M_R.
    """
    a = per_block_capacity(gas, extra, G)
    U = block_usage(a, gas, extra)
    gas_block = a * gas.g + extra.g
    if a <= M_R:
        return dict(a=a, n=0, backlog=0, delta_burst=0.0, burn_wei=0, tips_wei=0, fees_wei=0,
                    B_end=B0, U=U, note="a <= M_R: a full block cannot grow the queue")
    B = B0
    n = burn = tips = fees = 0
    while n < max_blocks:
        c_burn, c_tip, c_fee = gas_block * B, gas_block * tau_A, a * F_wei
        if burn + tips + fees + c_burn + c_tip + c_fee > W_wei:
            break
        burn += c_burn; tips += c_tip; fees += c_fee
        n += 1
        B = next_base_fee(B, U, floor)
    backlog = n * (a - M_R)
    return dict(a=a, n=n, backlog=backlog, delta_burst=backlog / M_R, burn_wei=burn, tips_wei=tips,
                fees_wei=fees, B_end=B, U=U, note="")


def burst_closed_form_cost(n: int, a: int, g: int, B0: int, tau_A: int, F_wei: int, r: float = 1.125) -> float:
    """MODEL 4.2: C ~ a [g B0 (r^n - 1)/(r - 1) + n (g tau_A + F)]."""
    return a * (g * B0 * (r ** n - 1) / (r - 1) + n * (g * tau_A + F_wei))


def burst_closed_form_n(W_wei: int, a: int, g: int, B0: int, tau_A: int, F_wei: int, r: float = 1.125) -> int:
    n = 0
    while burst_closed_form_cost(n + 1, a, g, B0, tau_A, F_wei, r) <= W_wei:
        n += 1
        if n > 1_000_000:
            break
    return n


def burst_dynamic_fee(W_wei: int, B0: int, tau_A: int, gas: GasCase, extra: GasCase, X0: int = 0,
                      floor: int = 0) -> dict:
    """EIP-8483 burst: the attacker picks per-block counts to maximise the backlog left.

    Searched exactly over one block (any c) and two blocks (any c1 >= M_R, any c2). A block
    with c >= M_R adds c - T_R >= 512 to the excess, multiplying every later fee by >= e^30,
    so a third block cannot help either (checked: the two-block optimum never beats one block).
    """
    a = per_block_capacity(gas, extra, G)

    def gas_cost(c, B):
        return (c * gas.g + extra.g) * (B + tau_A) if c else 0, (c * gas.g + extra.g) * B if c else 0

    def one_block(budget, X, B):
        lo, hi = 0, a  # largest c with cost <= budget (cost is increasing in c)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if block_dynamic_fees(mid, X) + gas_cost(mid, B)[0] <= budget:
                lo = mid
            else:
                hi = mid - 1
        return lo

    c1 = one_block(W_wei, X0, B0)
    best = dict(blocks=1, counts=(c1,), backlog=max(0, c1 - M_R))
    fees1 = block_dynamic_fees(c1, X0)
    tot, burn = gas_cost(c1, B0)
    best.update(fees_wei=fees1, burn_wei=burn, tips_wei=tot - burn)

    two_best = dict(backlog=-1)
    for ca in range(M_R, a + 1):
        cost_a = block_dynamic_fees(ca, X0) + gas_cost(ca, B0)[0]
        if cost_a > W_wei:
            break
        X1 = max(0, X0 + ca - T_R)
        B1 = next_base_fee(B0, block_usage(ca, gas, extra), floor)
        cb = one_block(W_wei - cost_a, X1, B1)
        q = max(0, max(0, ca - M_R) + cb - M_R)
        if q > two_best["backlog"]:
            two_best = dict(backlog=q, counts=(ca, cb))
    if two_best["backlog"] > best["backlog"]:
        raise AssertionError("two-block dynamic-fee burst beat one block; the collapse argument fails")
    best.update(a=a, delta_burst=best["backlog"] / M_R, two_block_best_backlog=max(0, two_best["backlog"]),
                two_block_counts=two_best.get("counts"))
    return best


# ---------------------------------------------------------------- 4.3 lockout

def honest_cost(g_h: int, B: int, tau_H: int, F: int) -> int:
    return g_h * (B + tau_H) + F


def lockout_base_fee(W_wei: int, B0: int, tau_A: int, tau_H: int, C_H_wei: int, F_wei: int, g_h: int,
                     floor: int = 0) -> dict:
    """Ramp the base fee by full blocks until an honest registration costs > C_H, then hold.

    Hold cost per block is the upper bound T_G (B_hold + tau_A): ordinary users fully cut back
    and the attacker pays for the whole gas target. So Delta_lock here is a floor on the
    true base-fee lockout window (step 4 adds the demand response).
    """
    B_star = (C_H_wei - F_wei) / g_h - tau_H  # wei per gas (real)
    out = dict(B_star_wei=B_star)
    if honest_cost(g_h, B0, tau_H, F_wei) > C_H_wei:
        out.update(status="priced_out_without_attack", ramp_blocks=0, ramp_wei=0, B_hold=B0,
                   hold_per_block_wei=0, delta_lock=INF, burn_wei=0, tips_wei=0)
        return out
    B_need = (C_H_wei - F_wei - g_h * tau_H) // g_h + 1  # smallest integer B with honest cost > C_H
    B, ramp_blocks, r_burn, r_tip = B0, 0, 0, 0
    while B < B_need:
        if next_base_fee(B, G, floor) < B_need:
            U = G  # full block
        else:  # last ramp block: just enough gas to land on B_need, not a 12.5% overshoot
            d = B_need - B
            U = T_G + 1 if d <= 1 else T_G + -(-d * T_G * D_B // B)
            U = min(U, G)
        r_burn += U * B; r_tip += U * tau_A
        B = next_base_fee(B, U, floor)
        ramp_blocks += 1
    ramp = r_burn + r_tip
    hold = T_G * (B + tau_A)
    if ramp > W_wei:
        out.update(status="ramp_unaffordable", ramp_blocks=ramp_blocks, ramp_wei=ramp, B_hold=B,
                   hold_per_block_wei=hold, delta_lock=0.0, burn_wei=0, tips_wei=0)
        return out
    d = (W_wei - ramp) / hold
    out.update(status="ok", ramp_blocks=ramp_blocks, ramp_wei=ramp, B_hold=B, hold_per_block_wei=hold,
               delta_lock=d, burn_wei=r_burn + d * T_G * B, tips_wei=r_tip + d * T_G * tau_A)
    return out


# ---------------------------------------------------------------- static ordinary demand (MODEL 5.1 without lags)

def ordinary_multiplier(P_wei: float, L: float, eps: float, P0_wei: float, r_min: float, r_max: float) -> float:
    """m = L clamp((P / P0)^-eps, r_min, r_max), the settled demand level at users' price P = B + tip."""
    return L * min(max((P_wei / P0_wei) ** (-eps), r_min), r_max)


def static_hold_base_fee(B0: int, add_exec: float, add_state: float, tip_ord: float, L: float, eps: float,
                         E0: float, S0: float, P0_wei: float, r_min: float, r_max: float) -> int:
    """Base fee at which settled ordinary demand plus a constant attacker load fills the target exactly.

    Static equilibrium (demand fully adjusted, no backlog): the smallest B >= B0 with
    max(m E0 + add_exec, m S0 + add_state) <= T_G. If the load fits at B0 (floor regime), B0.
    """
    def U(B):
        m = ordinary_multiplier(B + tip_ord, L, eps, P0_wei, r_min, r_max)
        return max(m * E0 + add_exec, m * S0 + add_state)
    if U(B0) <= T_G:
        return B0
    lo, hi = B0, max(B0, 1) * 2
    while U(hi) > T_G:
        lo, hi = hi, hi * 2
        if hi > 10**16:
            return INF  # ordinary demand cannot cut back enough (clamp at r_min)
    while hi - lo > max(1, lo // 10**6):
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if U(mid) > T_G else (lo, mid)
    return hi


def base_lock_static_hold(B_hold: int, tau_A: int, tip_ord: float, L: float, eps: float, E0: float, S0: float,
                          P0_wei: float, r_min: float, r_max: float) -> float:
    """Indicative base-fee hold cost per block with settled ordinary demand: attacker tops exec gas up to T_G."""
    m = ordinary_multiplier(B_hold + tip_ord, L, eps, P0_wei, r_min, r_max)
    if m * S0 > T_G:
        return 0.0
    return max(0.0, T_G - m * E0) * (B_hold + tau_A)


def lockout_dynamic_fee(W_wei: int, B0: int, tau_A: int, tau_H: int, C_H_wei: int, g_h: int,
                        att: GasCase, extra: GasCase, B_hold: int | None = None) -> dict:
    """EIP-8483 dynamic-fee lockout with exact fees.

    Ramp: registrations above T_R until an honest registration (which sees fee E[X]) plus its
    gas at B0 costs more than C_H. Hold: exactly T_R attacker registrations per block keep X
    constant, each paying E[X*], plus their gas and the first-in-block extra at B0.
    B_hold is the base fee while holding (default B0): the attacker's 512 registrations add
    load, which in a near-target regime raises the base fee; honest gas and the attacker's
    hold gas are priced at B_hold, the one-block ramp at B0.
    """
    B_hold = B0 if B_hold is None else B_hold
    gas_h = g_h * (B_hold + tau_H)
    a = per_block_capacity(att, extra, G)
    if g_h * (B0 + tau_H) + dyn_fee(0) > C_H_wei:
        return dict(status="priced_out_without_attack", B_hold=B_hold, X_star=0, ramp_blocks=0, ramp_wei=0,
                    hold_per_block_wei=0, delta_lock=INF, burn_wei=0, tips_wei=0, fees_wei=0, fee_hold_wei=dyn_fee(0))
    X_star = 0
    while gas_h + dyn_fee(X_star) <= C_H_wei:
        X_star += 1
    X, ramp_blocks, r_fee, r_burn, r_tip = 0, 0, 0, 0, 0
    while X < X_star:
        c = min(a, T_R + (X_star - X))
        r_fee += block_dynamic_fees(c, X)
        gb = c * att.g + extra.g
        r_burn += gb * B0; r_tip += gb * tau_A
        X += c - T_R
        ramp_blocks += 1
    ramp = r_fee + r_burn + r_tip
    gb = T_R * att.g + extra.g
    h_fee = block_dynamic_fees(T_R, X_star)
    h_burn, h_tip = gb * B_hold, gb * tau_A
    hold = h_fee + h_burn + h_tip
    base = dict(B_hold=B_hold, X_star=X_star, fee_hold_wei=dyn_fee(X_star), ramp_blocks=ramp_blocks, ramp_wei=ramp,
                ramp_fees_wei=r_fee, hold_per_block_wei=hold, hold_fees_per_block_wei=h_fee)
    if ramp > W_wei:
        base.update(status="ramp_unaffordable", delta_lock=0.0, burn_wei=0, tips_wei=0, fees_wei=0)
        return base
    d = (W_wei - ramp) / hold
    base.update(status="ok", delta_lock=d, burn_wei=r_burn + d * h_burn, tips_wei=r_tip + d * h_tip,
                fees_wei=r_fee + d * h_fee)
    return base
