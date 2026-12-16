"""Exposure windows (MODEL.md section 4).

One attack family covers every block-space attack: the attacker drives the base fee to a level B_h
with full blocks (the ramp) and then holds it there by topping blocks up with its own gas (the hold).
That gas can be junk registrations. The block model is run once per demand case and B_h
(block_model.hold_run); everything that depends on the policy, the fee or C_H is applied after:

    regs_t = gas_t / e           junk registrations per block (variant "own" or "honest" region)
    q_t    = max(0, q_{t-1} + regs_t - M_R)          queue length
    cost_t = sum (gas - regs e)(B + tau_A) + regs (g (B + tau_A) + fee per registration)
    Delta_t = q_t / M_R                              if honest registration is affordable at B_t
            = (t - t_lock) + max(k_t, q_t / M_R)     if it is not (B_t >= B_need); k_t blocks of price-out
                                                     remain after the attacker stops, at 12.5% per block

Delta(W) is the largest Delta_t over blocks whose cumulative cost fits in W. Truncated in the ramp
this is a burst; with B_h above B_need a lockout; below it a slow queue rebuild.

Variants (where the junk is written; the contract reuses queue slots below its high-water mark):
    base    no registrations, gas only (the base-fee lockout)
    own     over the attacker's own identical records, pre-spammed before activation (cheapest gas,
            each record first costs a new-slot write and the pre-activation fee)
    honest  over honest pre-activation records, no pre-spam, at most N_H x share registered before activation

consolidation_scenarios() adds two alternatives: no consolidations (junk registrations as spam) and a fee on
consolidations only (honest registrations and junk registrations pay gas only).

The dynamic-fee policy cannot use junk as filler (more than T_R = 512 per block multiplies the fee by
e^(1/17) each), so it has the base variant plus two fee-driven attacks in closed form.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from eip8483 import arrivals
from eip8483.block_model import demand_params, hold_run, load_calibration, warm_up
from eip8483.constants import BLOCKS_PER_DAY, G, M_R, T_G, T_R
from eip8483.dynamic_fee import block_fees, dyn_fee
from eip8483.inputs import Gas, Inputs, PolicyGas, eth_to_wei

HORIZON = 30 * BLOCKS_PER_DAY  # longest attack considered (the shorter timeline's activation-to-deadline period)
LN_87 = math.log(8 / 7)
B_GRID_GWEI = np.geomspace(1e-8, 1e4, 61)  # hold levels, 5 per decade


# ---------------------------------------------------------------- block-model runs

@dataclass
class Runs:
    """Hold runs for one demand case, extended to HORIZON blocks with their stationary tail."""

    B_h: np.ndarray  # hold levels, wei
    runs: list  # block_model.hold_run results
    ramp: np.ndarray  # blocks until the base fee first reaches B_h
    B0: int  # settled base fee without attack
    S_ord: float  # settled ordinary state gas per block
    horizon: int = HORIZON

    def path(self, r: int) -> tuple[np.ndarray, np.ndarray]:
        """Base fee and attacker gas per block of run r, extended to the horizon with its stationary tail."""
        x = self.runs[r]
        pad = max(0, self.horizon - len(x["B"]))
        return (np.concatenate([x["B"], np.full(pad, x["tail_B"])])[: self.horizon],
                np.concatenate([x["gas"], np.full(pad, x["tail_gas"])])[: self.horizon])


def hold_runs(inp: Inputs, case: str, eps: float | None = None, extra_levels=(), horizon: int = HORIZON) -> Runs:
    """Hold runs at the grid levels and at extra_levels (wei; the exact price-out levels B_need) above B0."""
    cal, _ = load_calibration()
    dp = demand_params(inp, case, eps)
    warm = warm_up(dp, cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"])
    S_ord = float(np.median([r["ord_state"] for r in warm.records[3000:]]))
    B0 = warm.s.B
    levels = sorted({int(float(f"{b:.4g}")) for b in [*(B_GRID_GWEI * 1e9), *extra_levels] if b > 1.02 * B0})
    out = [hold_run(warm, Bh) for Bh in levels]
    ramp = [int(np.argmax(x["B"] >= Bh)) if (x["B"] >= Bh).any() else len(x["B"]) for x, Bh in zip(out, levels)]
    return Runs(np.array(levels, float), out, np.array(ramp), B0, S_ord, horizon)


# ---------------------------------------------------------------- policies

@dataclass(frozen=True)
class Policy:
    name: str
    gas: PolicyGas
    F_wei: int  # fee after activation (dynamic: the fee at zero excess)
    F_pre_wei: int  # fee before activation
    junk: bool  # whether junk registrations can be the hold filler
    spam: str = "consolidation"  # the junk request: a zero consolidation, or a junk registration
    F_spam_wei: int | None = None  # fee on each junk request before and after activation, if not the honest fee

    @property
    def spam_fee(self) -> tuple[int, int]:
        """Fee on a junk request after and before activation."""
        return (self.F_wei, self.F_pre_wei) if self.F_spam_wei is None else (self.F_spam_wei, self.F_spam_wei)


def policies(inp: Inputs, F_grid: bool = True) -> list[Policy]:
    """gas-only, dynamic fee, and the constant fee at every grid value (the reference fee among them)."""
    out = [Policy("gas_only", inp.gas["gas_only"], 0, 0, True), Policy("dynamic", inp.gas["dynamic"], dyn_fee(0), inp.F_wei, False)]
    fees = sorted(set(inp.F_grid_eth) | {inp.F_eth}) if F_grid else [inp.F_eth]
    # a zero fee sends no value, so it pays gas-only gas
    out += [Policy("constant", inp.gas["gas_only" if f == 0 else "constant"], eth_to_wei(f), eth_to_wei(f), True) for f in fees]
    return out


def consolidation_scenarios(inp: Inputs) -> list[Policy]:
    """Alternatives to consolidations without a proof of possession, at the fee F of the consolidation scenarios:
    - no consolidations, constant fee or gas-only: the cheapest spam is a junk registration;
    - hybrid: registrations pay only gas and consolidations pay F. Honest validators pay gas-only gas and no fee;
      the attacker spams with free junk registrations or paid zero consolidations, whichever delays more
      (two policies named "hybrid", so hold_windows keeps the better)."""
    F, go, go_reg, con = inp.F_cons_wei, inp.gas["gas_only"], inp.gas_reg_spam["gas_only"], inp.gas["constant"]
    paid_cons = replace(go, attacker_new=con.attacker_new, attacker_own=con.attacker_own, attacker_honest=con.attacker_honest)
    return [Policy("constant_no_consolidations", inp.gas_reg_spam["constant"], F, F, True, "registration"),
            Policy("gas_only_no_consolidations", go_reg, 0, 0, True, "registration"),
            Policy("hybrid", go_reg, 0, 0, True, "registration"),
            Policy("hybrid", paid_cons, 0, 0, True, "consolidation", F)]


def b_need(p: Policy, C_H_wei: int, tau_H: int) -> int:
    """Smallest base fee at which an honest registration costs more than C_H (0 if it already does at B = 0)."""
    return max(0, (C_H_wei - p.F_wei - p.gas.honest_post.g * tau_H) // p.gas.honest_post.g + 1)


def region_caps(inp: Inputs, runs: Runs, p: Policy) -> dict:
    """Most junk writes per region: own = new-slot junk that fits under the state target before activation
    next to ordinary state gas; honest = honest records written before activation."""
    tl = inp.timelines[inp.timeline_central]
    prof = next(x for x in inp.profiles if x["name"] == inp.profile_central)
    per_block = max(0, int((T_G - runs.S_ord) // p.gas.attacker_new.s))
    return dict(own=per_block * tl.t_A, honest=int(inp.N_H * arrivals.cdf(prof, tl, tl.t_A)))


# ---------------------------------------------------------------- paths and windows

def junk_path(gas_row: np.ndarray, price: np.ndarray, j: Gas, cap: float):
    """Registrations per block, cumulative count and gas cost (without fees) when the filler is junk."""
    R = np.minimum(np.cumsum(gas_row / j.e), cap)
    regs = np.diff(R, prepend=0.0)
    cost_gas = np.cumsum((gas_row - regs * j.e + regs * j.g) * price)
    S = np.cumsum(regs - M_R)
    q = S - np.minimum(0.0, np.minimum.accumulate(S))
    return R, cost_gas, q


def delta_path(B: np.ndarray, q: np.ndarray, Bn: int) -> np.ndarray:
    t = np.arange(len(B))
    locked = B >= Bn
    if not locked.any():
        return q / M_R
    t0 = np.maximum.accumulate(np.where(locked, -1, t))
    k = np.ceil(np.log(np.maximum(B, 1) / max(Bn, 1)) / LN_87)
    return np.where(locked, (t - t0) + np.maximum(k, q / M_R), q / M_R)


def window(cost: np.ndarray, d: np.ndarray, W: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Delta(W) for each budget and the block at which the attacker stops."""
    i = np.searchsorted(cost, W, side="right") - 1
    if len(cost) == 0:
        return np.zeros(len(W)), i
    best = np.maximum.accumulate(d)
    ok = i >= 0
    return np.where(ok, best[np.maximum(i, 0)], 0.0), i


def variants(inp: Inputs, runs: Runs, p: Policy, B: np.ndarray, gas: np.ndarray, cache: dict | None = None) -> list:
    """[(variant, cumulative cost, cumulative registrations, queue)] for one run under policy p."""
    tA = inp.tau_A_wei
    price = B + tA
    zero = np.zeros_like(B)
    out = [("base", np.cumsum(gas * price), zero, zero)]
    if p.junk:
        caps = region_caps(inp, runs, p)
        cache = {} if cache is None else cache
        for v, j in (("own", p.gas.attacker_own), ("honest", p.gas.attacker_honest)):
            if (j, caps[v]) not in cache:
                cache[(j, caps[v])] = junk_path(gas, price, j, caps[v])
            R, cg, q = cache[(j, caps[v])]
            F, F_pre = p.spam_fee
            per_reg = F + (F_pre + p.gas.attacker_new.g * (runs.B0 + tA) if v == "own" else 0)
            out.append((v, cg + R * per_reg, R, q))
    return out


def hold_windows(inp: Inputs, runs: Runs, pols: list[Policy]) -> list[dict]:
    """Best hold-family window per policy, C_H and budget, with the run and variant that achieve it."""
    W = np.array(inp.budgets_eth) * 1e18
    best = {}
    for r in range(len(runs.B_h)):
        B, gas = runs.path(r)
        cache = {}
        for p in pols:
            vs = variants(inp, runs, p, B, gas, cache)
            for C_name, C_eth in inp.C_H_eth.items():
                Bn = b_need(p, int(C_eth * 1e18), inp.tau_H_wei)
                if Bn <= runs.B0:  # honest validators are priced out without an attack
                    for w in inp.budgets_eth:
                        best[(p.name, p.F_wei, C_name, w)] = dict(delta_blocks=math.inf, run=-1, variant="", stop=-1, B_need=Bn, spam="")
                    continue
                for v, cost, R, q in vs:
                    n = int(np.searchsorted(cost, W[-1], side="right"))
                    d, stop = window(cost[:n], delta_path(B[:n], q[:n], Bn), W)
                    for k, w in enumerate(inp.budgets_eth):
                        key = (p.name, p.F_wei, C_name, w)
                        if key not in best or d[k] > best[key]["delta_blocks"]:
                            best[key] = dict(delta_blocks=float(d[k]), run=r, variant=v, stop=int(stop[k]), B_need=Bn,
                                             spam=p.spam if v != "base" else "")
    rows = []
    for (pol, F, C_name, w), b in best.items():
        att = "priced out" if b["run"] < 0 else label(runs, b["run"], b["variant"], b["stop"], b["B_need"])
        rows.append(dict(policy=pol, F_eth=F / 1e18, C_H=C_name, W_eth=w, delta_blocks=b["delta_blocks"], attack=att,
                         variant=b["variant"], spam=b["spam"], run=b["run"], B_h_gwei=runs.B_h[b["run"]] / 1e9 if b["run"] >= 0 else math.nan,
                         stop_block=b["stop"]))
    return rows


def example_path(inp: Inputs, runs: Runs, p: Policy, r: int, variant: str, C_H_eth: float, stop: int) -> dict:
    """Per-block path of one attack (run r, variant) up to the block where the attacker stops, for figures."""
    B, gas = runs.path(r)
    _, cost, R, q = next(x for x in variants(inp, runs, p, B, gas) if x[0] == variant)
    d = delta_path(B[: stop + 1], q[: stop + 1], b_need(p, int(C_H_eth * 1e18), inp.tau_H_wei))
    n = int(np.argmax(d)) + 1  # the attacker stops where the window peaks
    d = d[:n]
    return dict(t=np.arange(n), B_gwei=B[:n] / 1e9, gas=gas[:n], regs=np.diff(R[:n], prepend=0.0), queue=q[:n],
                cost_eth=cost[:n] / 1e18, delta_blocks=d)


def label(runs: Runs, r: int, variant: str, stop: int, Bn: int) -> str:
    if stop < 0:
        return "none"
    locked = runs.path(r)[0][: stop + 1].max() >= Bn
    if variant == "base":
        return "lockout" if locked else "none"
    if locked:
        return f"lockout + junk ({variant})"
    return f"burst ({variant})" if stop < runs.ramp[r] else f"rebuild ({variant})"


# ---------------------------------------------------------------- dynamic-fee attacks (closed form)

def dynamic_burst(W_wei: int, B0: int, tau_A: int, g: PolicyGas, C_H_wei: int, tau_H: int) -> float:
    """One full block of junk over honest records at B0, as many as the budget buys; Delta from the queue left
    and from the excess (honest fee above C_H until the excess decays by T_R per block)."""
    j = g.attacker_honest
    lo, hi = 0, G // j.e
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if block_fees(mid, 0) + mid * j.g * (B0 + tau_A) <= W_wei else (lo, mid - 1)
    X, x_star = max(0, lo - T_R), excess_limit(g, B0, C_H_wei, tau_H)
    return max(math.ceil((X - x_star) / T_R) if X > x_star else 0, max(0, lo - M_R) / M_R)


def excess_limit(g: PolicyGas, B: int, C_H_wei: int, tau_H: int) -> int:
    """Largest excess at which an honest registration still costs at most C_H (-1 if none)."""
    budget = C_H_wei - g.honest_post.g * (B + tau_H)
    x = -1
    while dyn_fee(x + 1) <= budget:
        x += 1
    return x


def dynamic_lockout(W_wei: int, B0: int, tau_A: int, g: PolicyGas, C_H_wei: int, tau_H: int, F_pre: int) -> float:
    """Raise the excess past the honest limit, then hold it with T_R junk registrations per block over the
    attacker's own pre-spammed records (each paying the held fee, its gas at B0 and its pre-spam)."""
    x_star = excess_limit(g, B0, C_H_wei, tau_H)
    if x_star < 0:
        return math.inf
    j = g.attacker_own
    pre = g.attacker_new.g * (B0 + tau_A) + F_pre
    X_goal, X, ramp = x_star + 1, 0, 0
    while X < X_goal:
        c = min(G // j.e, T_R + X_goal - X)
        ramp += block_fees(c, X) + c * (j.g * (B0 + tau_A) + pre)
        X += c - T_R
    hold = T_R * (dyn_fee(X_goal) + j.g * (B0 + tau_A) + pre)
    return 0.0 if ramp > W_wei else (W_wei - ramp) / hold + 1


# ---------------------------------------------------------------- pre-activation backlog

def pre_activation(inp: Inputs, runs: Runs, p: Policy, tl: arrivals.Timeline, W_wei: int) -> dict:
    """A backlog at the deadline needs M_R x (activation-to-deadline blocks) junk entries before activation,
    written as new slots under the state target (above it the base fee climbs for weeks)."""
    per_block = max(0, int((T_G - runs.S_ord) // p.gas.attacker_new.s))
    need = M_R * (tl.t_M - tl.t_A)
    cost = p.gas.attacker_new.g * (runs.B0 + inp.tau_A_wei) + p.spam_fee[1]
    n = min(per_block * tl.t_A, W_wei // max(cost, 1))
    return dict(per_block_max=per_block, per_block_needed=need / tl.t_A, delta_blocks=max(0, n - need) / M_R)
