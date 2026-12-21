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

Delta(W) is the largest Delta_t over blocks whose cumulative cost fits in W, capped at the horizon (the longest
activation-to-deadline period): a capped window is an attack that lasts the whole period. Truncated in the ramp
this is a burst; with B_h above B_need a lockout; below it a slow queue rebuild.

Variants (where the junk is written; the contract reuses queue slots below its high-water mark):
    base    no registrations, gas only (the base-fee lockout)
    own     over the attacker's own identical records, pre-spammed before activation (cheapest gas,
            each record first costs a new-slot write and the pre-activation fee); slots are reused only once the
            queue has emptied, so the pre-spam and honest pre-activation backlog drains at M_R first, within the
            activation-to-deadline period
    honest  over honest pre-activation records, no pre-spam, at most N_H x share registered before activation

Pre-spam (PreRuns): before activation the attacker holds the base fee at a level B_pre with new-slot junk as a
state-heavy filler (block_model.hold_run with r = s / e), from the same warmed-up state as the attack runs. A higher
B_pre crowds out more ordinary state demand, so more junk fits per block, at a higher gas price. The own variant's
cap is the records written over the deployment-to-activation period at B_pre, each costing their mean pre-activation
gas and the pre-activation fee; the window search maximises over B_pre too. The cap grows with that period;
with_pre_registration() changes it, and hold_windows() reruns the window search with it on the same runs.

The dynamic-fee policy cannot use junk as filler (more than T_R = 512 per block multiplies the fee by
e^(1/17) each), so it has the base variant plus a fee-driven burst in closed form.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from eip8483.block_model import demand_params, hold_run, load_calibration, warm_up
from eip8483.constants import BLOCKS_PER_DAY, G, M_R, T_R
from eip8483.dynamic_fee import block_fees, dyn_fee
from eip8483.inputs import Gas, Inputs, PolicyGas, Timeline, eth_to_wei

LN_87 = math.log(8 / 7)
B_GRID_GWEI = np.geomspace(1e-8, 1e4, 61)  # hold levels, 5 per decade
PRE_MAX_GWEI, PRE_STEP = 1e3, 2  # pre-spam levels: B0, then every PRE_STEP-th hold level up to PRE_MAX_GWEI


# ---------------------------------------------------------------- block-model runs

@dataclass
class PreRuns:
    """Pre-spam hold runs before activation, one per level B_pre (B0 first), with new-slot junk as the filler."""

    B_pre: np.ndarray  # levels, wei
    runs: list  # block_model.hold_run results (attacker execution gas per block)
    e: int  # execution gas per junk record

    def rate(self) -> np.ndarray:
        """Stationary records per block at each level."""
        return np.array([x["tail_gas"] for x in self.runs]) / self.e

    def totals(self, t_A: int, g: int, tau_A: int) -> tuple[np.ndarray, np.ndarray]:
        """Records written in the first t_A blocks at each level and their gas cost (wei, g (B_t + tau_A) each),
        the runs extended with their stationary tail."""
        N, C = [], []
        for x in self.runs:
            n, B, pad = x["gas"][:t_A] / self.e, x["B"][:t_A], max(0, t_A - len(x["gas"]))
            tail = x["tail_gas"] / self.e
            N.append(n.sum() + pad * tail)
            C.append(g * (n @ (B + tau_A) + pad * tail * (x["tail_B"] + tau_A)))
        return np.array(N), np.array(C)


@dataclass
class Runs:
    """Hold runs for one demand case, extended to the horizon with their stationary tail."""

    B_h: np.ndarray  # hold levels, wei
    runs: list  # block_model.hold_run results
    ramp: np.ndarray  # blocks until the base fee first reaches B_h
    B0: int  # settled base fee without attack
    pre: PreRuns  # pre-spam runs before activation
    horizon: int  # blocks; the longest window

    def path(self, r: int) -> tuple[np.ndarray, np.ndarray]:
        """Base fee and attacker gas per block of run r, extended to the horizon with its stationary tail."""
        x = self.runs[r]
        pad = max(0, self.horizon - len(x["B"]))
        return (np.concatenate([x["B"], np.full(pad, x["tail_B"])])[: self.horizon],
                np.concatenate([x["gas"], np.full(pad, x["tail_gas"])])[: self.horizon])


def hold_levels(B0: int, extra_levels=()) -> list[int]:
    """Hold levels above B0 (wei): the grid rounded to 4 figures, and extra_levels exact, since a price-out level
    rounded down would hold the base fee just below it and miss the lockout."""
    return sorted({b for b in [*(int(float(f"{x:.4g}")) for x in B_GRID_GWEI * 1e9), *map(int, extra_levels)] if b > 1.02 * B0})


def hold_runs(inp: Inputs, case: str, eps: float | None = None, extra_levels=(), horizon: int | None = None) -> Runs:
    """Hold runs at the grid levels and at extra_levels (wei; the exact price-out levels B_need) above B0,
    extended to horizon blocks (default inp.horizon_blocks), and the pre-spam runs from the same warmed-up state:
    B0 and every PRE_STEP-th grid level up to PRE_MAX_GWEI, with the constant fee's new-slot junk as the filler."""
    cal, _ = load_calibration()
    dp = demand_params(inp, case, eps)
    warm = warm_up(dp, cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"])
    B0 = warm.s.B
    levels = hold_levels(B0, extra_levels)
    out = [hold_run(warm, Bh) for Bh in levels]
    ramp = [int(np.argmax(x["B"] >= Bh)) if (x["B"] >= Bh).any() else len(x["B"]) for x, Bh in zip(out, levels)]
    j = inp.gas["constant"].attacker_new
    pre_levels = [B0, *[b for b in hold_levels(B0) if b <= PRE_MAX_GWEI * 1e9][::PRE_STEP]]
    pre = PreRuns(np.array(pre_levels, float), [hold_run(warm, b, j.s / j.e) for b in pre_levels], j.e)
    return Runs(np.array(levels, float), out, np.array(ramp), B0, pre, horizon or inp.horizon_blocks)


# ---------------------------------------------------------------- policies

@dataclass(frozen=True)
class Policy:
    name: str
    gas: PolicyGas
    F_wei: int  # fee after activation (dynamic: the fee at zero excess)
    F_pre_wei: int  # fee before activation
    junk: bool  # whether junk registrations can be the hold filler


def policies(inp: Inputs, F_grid: bool = True) -> list[Policy]:
    """gas-only, dynamic fee, and the constant fee at every grid value (the reference fee among them)."""
    out = [Policy("gas_only", inp.gas["gas_only"], 0, 0, True), Policy("dynamic", inp.gas["dynamic"], dyn_fee(0), inp.F_wei, False)]
    fees = sorted(set(inp.F_grid_eth) | {inp.F_eth}) if F_grid else [inp.F_eth]
    # a zero fee sends no value, so it pays gas-only gas
    out += [Policy("constant", inp.gas["gas_only" if f == 0 else "constant"], eth_to_wei(f), eth_to_wei(f), True) for f in fees]
    return out


def b_need(p: Policy, C_H_wei: int, tau_H: int) -> int:
    """Smallest base fee at which an honest registration costs more than C_H (0 if it already does at B = 0)."""
    return max(0, (C_H_wei - p.F_wei - p.gas.honest_post.g * tau_H) // p.gas.honest_post.g + 1)


def pre_spam(inp: Inputs, runs: Runs, p: Policy, t_A: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pre-spam over t_A blocks before activation at each level: (B_pre, records, cost per record = mean gas cost
    + pre-activation fee), in wei. Records are counted by state gas, the same for every policy's new-slot junk."""
    N, C = runs.pre.totals(t_A, p.gas.attacker_new.g, inp.tau_A_wei)
    return runs.pre.B_pre, N, C / np.maximum(N, 1e-9) + p.F_pre_wei


def region_caps(inp: Inputs, runs: Runs, p: Policy) -> dict:
    """Most junk writes per region. own: (B_pre, cap, cost per record) for each pre-spam level over the central
    deployment-to-activation period, cheapest records first, without dominated levels (no more records than a level
    with cheaper records); honest: honest records written before activation."""
    B, N, c = pre_spam(inp, runs, p, inp.timelines[inp.timeline_central].t_A)
    keep, top = [], 0.0
    for k in np.argsort(c, kind="stable"):
        if N[k] > top:
            keep.append(k)
            top = N[k]
    return dict(own=(B[keep], N[keep], c[keep]), honest=honest_records(inp))


def honest_records(inp: Inputs) -> int:
    """Honest records written before activation: N_H x the share registering before activation."""
    return int(inp.N_H * inp.pre_activation_share)


# ---------------------------------------------------------------- paths and windows

def junk_path(gas_row: np.ndarray, price: np.ndarray, j: Gas, cap: float):
    """Registrations per block, cumulative count and gas cost (without fees) when the filler is junk."""
    R = np.minimum(np.cumsum(gas_row / j.e), cap)
    regs = np.diff(R, prepend=0.0)
    cost_gas = np.cumsum((gas_row - regs * j.e + regs * j.g) * price)
    S = np.cumsum(regs - M_R)
    q = S - np.minimum(0.0, np.minimum.accumulate(S))
    return R, cost_gas, q


def delta_path(B: np.ndarray, q: np.ndarray, Bn: int, horizon: int, logB: np.ndarray | None = None) -> np.ndarray:
    """Delta_t per block (logB: log(max(B, 1)), if precomputed)."""
    d = q / M_R
    locked = B >= Bn
    if not locked.any():
        return np.minimum(d, horizon, out=d)
    a = int(np.argmax(locked))  # blocks before the first lock are not locked
    lk, t = locked[a:], np.arange(a, len(B))
    t0 = np.maximum.accumulate(np.where(lk, a - 1, t))
    k = np.ceil(((np.log(np.maximum(B[a:], 1)) if logB is None else logB[a:]) - math.log(max(Bn, 1))) / LN_87)
    d[a:] = np.where(lk, (t - t0) + np.maximum(k, d[a:]), d[a:])
    return np.minimum(d, horizon, out=d)


def window(cost: np.ndarray, d: np.ndarray, W: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Delta(W) for each budget and the block at which the attacker stops."""
    i = np.searchsorted(cost, W, side="right") - 1
    ok = i >= 0
    out = np.zeros(len(W))
    if not ok.any():
        return out, i
    u = np.unique(i[ok])  # best prefix maxima at the stopping blocks: segment maxima, then their running maximum
    best = np.maximum.accumulate(np.maximum.reduceat(d[: u[-1] + 1], np.r_[0, u[:-1] + 1]))
    out[ok] = best[np.searchsorted(u, i[ok])]
    return out, i


def variants(inp: Inputs, runs: Runs, p: Policy) -> list:
    """[(variant, junk Gas or None, region cap, fee per junk record, B_pre)] for policy p: base, own at each pre-spam
    level (cheapest records first), honest."""
    out = [("base", None, 0.0, 0, math.nan)]
    if p.junk:
        caps = region_caps(inp, runs, p)
        out += [("own", p.gas.attacker_own, N, p.F_wei + c, b) for b, N, c in zip(*caps["own"])]
        out.append(("honest", p.gas.attacker_honest, caps["honest"], p.F_wei, math.nan))
    return out


def variant_path(B: np.ndarray, gas: np.ndarray, price: np.ndarray, j: Gas | None, cap: float, per_reg: float):
    """Cumulative cost, registrations and queue of one variant on a run."""
    if j is None:
        zero = np.zeros_like(B)
        return np.cumsum(gas * price), zero, zero
    R, cg, q = junk_path(gas, price, j, cap)
    return cg + R * per_reg, R, q


def prefix(ok, n: int) -> int:
    """Number of leading indices i < n with ok(i), for ok true on a prefix, by bisection."""
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (mid + 1, hi) if ok(mid) else (lo, mid)
    return lo


def affordable(cg: np.ndarray, R: np.ndarray | None, per_reg: float, W: float) -> int:
    """Number of leading blocks whose cumulative cost cg + R per_reg (nondecreasing) is at most W."""
    return prefix(lambda i: cg[i] + (0.0 if R is None else R[i] * per_reg) <= W, len(cg))


def drained(R: np.ndarray, honest: int, period: int) -> int:
    """Number of leading blocks at which the own variant can stop: its slots are reused only after the queue has
    emptied, so the backlog of the R_t pre-spam records it reuses and the honest pre-activation records drains at M_R
    first, and drain plus attack must fit in the activation-to-deadline period: (R_t + honest) / M_R + t + 1 <= period."""
    return prefix(lambda i: (R[i] + honest) / M_R + i + 1 <= period, len(R))


def hold_windows(inp: Inputs, runs: Runs, pols: list[Policy]) -> list[dict]:
    """Best hold-family window per policy, C_H and budget, with the run, variant and pre-spam level that achieve it.
    Ties keep the first: the lower run, then base, own (cheaper pre-spam first), honest.

    The own variant stops only where its pre-spam backlog has drained in time (drained()). Own options are tried in
    order of cost per record. Once one's cap is not reached up to the first block it cannot stop at, it equals the
    uncapped path there, and every dearer option (larger cap, dearer records) is no better: the rest are skipped, and
    that option shares the uncapped junk path."""
    W = np.array(inp.budgets_eth) * 1e18
    tl = inp.timelines[inp.timeline_central]
    honest, period = honest_records(inp), tl.t_M - tl.t_A
    best, opts = {}, []
    for p in pols:
        live = []
        for C_name, C_eth in inp.C_H_eth.items():
            Bn = b_need(p, int(C_eth * 1e18), inp.tau_H_wei)
            if Bn > runs.B0:
                live.append((C_name, Bn))
                continue
            for w in inp.budgets_eth:  # honest validators are priced out without an attack
                best[(p.name, p.F_wei, C_name, w)] = dict(delta_blocks=math.inf, run=-1, variant="", stop=-1, B_need=Bn, B_pre=math.nan)
        if live:
            opts.append((p, live, variants(inp, runs, p)))
    for r in range(len(runs.B_h)):
        B, gas = runs.path(r)
        price, logB = B + inp.tau_A_wei, np.log(np.maximum(B, 1))
        free = {}  # junk -> uncapped junk_path
        todo = {}  # (junk, cap) -> [(policy, variant, fee per junk record, B_pre, live C_H)]
        for p, live, vs in opts:
            own_done = False
            for v, j, cap, per_reg, b in vs:
                if v == "own":
                    if own_done:
                        continue
                    if j not in free:
                        free[j] = junk_path(gas, price, j, math.inf)
                    R, cg, _ = free[j]
                    n = min(affordable(cg, R, per_reg, W[-1]), drained(R, honest, period))
                    own_done = R[min(n, len(R) - 1)] < cap  # the cap does not bind up to the first block it cannot stop at
                    cap = math.inf if own_done else cap
                todo.setdefault((j, cap), []).append((p, v, per_reg, b, live))
        for (j, cap), uses in todo.items():
            if j is None:
                R, cg, q = None, np.cumsum(gas * price), None
            else:
                R, cg, q = free[j] if cap == math.inf else junk_path(gas, price, j, cap)
            for p, v, per_reg, b, live in uses:
                n = affordable(cg, R, per_reg, W[-1])
                if v == "own":
                    n = min(n, drained(R, honest, period))
                cost = cg[:n] if R is None else cg[:n] + R[:n] * per_reg
                qn = np.zeros(n) if q is None else q[:n]
                for C_name, Bn in live:
                    d, stop = window(cost, delta_path(B[:n], qn, Bn, runs.horizon, logB[:n]), W)
                    for k, w in enumerate(inp.budgets_eth):
                        key = (p.name, p.F_wei, C_name, w)
                        if key not in best or d[k] > best[key]["delta_blocks"]:
                            best[key] = dict(delta_blocks=float(d[k]), run=r, variant=v, stop=int(stop[k]), B_need=Bn, B_pre=b)
    rows = []
    for (pol, F, C_name, w), b in best.items():
        att = "priced out" if b["run"] < 0 else label(runs, b["run"], b["variant"], b["stop"], b["B_need"], b["B_pre"])
        p = next(x for x in pols if x.name == pol and x.F_wei == F)
        B_honest = runs.B0 if math.isnan(b["B_pre"]) else b["B_pre"]  # the base fee honest validators face before activation
        rows.append(dict(policy=pol, F_eth=F / 1e18, C_H=C_name, W_eth=w, delta_blocks=b["delta_blocks"], attack=att,
                         variant=b["variant"], run=b["run"], B_h_gwei=runs.B_h[b["run"]] / 1e9 if b["run"] >= 0 else math.nan,
                         stop_block=b["stop"], B_pre_gwei=b["B_pre"] / 1e9,
                         honest_pre_cost_eth=(p.gas.honest_new.g * (B_honest + inp.tau_H_wei) + p.F_pre_wei) / 1e18))
    return rows


def with_pre_registration(inp: Inputs, days: float) -> Inputs:
    """inp with the contract deployed `days` before activation in the central timeline. Of the windows, only the
    pre-spam cap of the own variant depends on it: the block-model runs, the horizon, the activation-to-deadline period
    its backlog drains in and the honest pre-activation share do not."""
    tl = inp.timelines[inp.timeline_central]
    tl = Timeline(int(round(days * BLOCKS_PER_DAY)), tl.activation_to_deadline_blocks, tl.name)
    return replace(inp, timelines={**inp.timelines, inp.timeline_central: tl})


def example_path(inp: Inputs, runs: Runs, p: Policy, r: int, variant: str, C_H_eth: float, stop: int,
                 B_pre: float = math.nan) -> dict:
    """Per-block path of one attack (run r, variant, pre-spam level B_pre in wei for the own variant) up to the
    block where the attacker stops, for figures."""
    B, gas = runs.path(r)
    _, j, cap, per_reg, _ = next(x for x in variants(inp, runs, p) if x[0] == variant and (variant != "own" or math.isclose(x[4], B_pre, rel_tol=1e-9)))
    cost, R, q = variant_path(B, gas, B + inp.tau_A_wei, j, cap, per_reg)
    d = delta_path(B[: stop + 1], q[: stop + 1], b_need(p, int(C_H_eth * 1e18), inp.tau_H_wei), runs.horizon)
    n = int(np.argmax(d)) + 1  # the attacker stops where the window peaks
    d = d[:n]
    return dict(t=np.arange(n), B_gwei=B[:n] / 1e9, gas=gas[:n], regs=np.diff(R[:n], prepend=0.0), queue=q[:n],
                cost_eth=cost[:n] / 1e18, delta_blocks=d)


def label(runs: Runs, r: int, variant: str, stop: int, Bn: int, B_pre: float = math.nan) -> str:
    if stop < 0:
        return "none"
    locked = runs.path(r)[0][: stop + 1].max() >= Bn
    if variant == "base":
        return "lockout" if locked else "none"
    where = f"own, pre-spam at {B_pre / 1e9:.3g} gwei" if variant == "own" else variant
    if locked:
        return f"lockout + junk ({where})"
    return f"burst ({where})" if stop < runs.ramp[r] else f"rebuild ({where})"


# ---------------------------------------------------------------- dynamic-fee burst (closed form)

def dynamic_burst(W_wei: int, B0: int, tau_A: int, g: PolicyGas, C_H_wei: int, tau_H: int, horizon: int) -> float:
    """One full block of junk over honest records at B0, as many as the budget buys; Delta from the queue left
    and from the excess (honest fee above C_H until the excess decays by T_R per block), at most horizon."""
    j = g.attacker_honest
    lo, hi = 0, G // j.e
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if block_fees(mid, 0) + mid * j.g * (B0 + tau_A) <= W_wei else (lo, mid - 1)
    X, x_star = max(0, lo - T_R), excess_limit(g, B0, C_H_wei, tau_H)
    return min(max(math.ceil((X - x_star) / T_R) if X > x_star else 0, max(0, lo - M_R) / M_R), horizon)


def excess_limit(g: PolicyGas, B: int, C_H_wei: int, tau_H: int) -> int:
    """Largest excess at which an honest registration still costs at most C_H (-1 if none)."""
    budget = C_H_wei - g.honest_post.g * (B + tau_H)
    x = -1
    while dyn_fee(x + 1) <= budget:
        x += 1
    return x


# ---------------------------------------------------------------- pre-activation backlog

def pre_activation(inp: Inputs, runs: Runs, p: Policy, tl: Timeline, W_wei: int) -> dict:
    """A backlog at the deadline needs M_R x (activation-to-deadline blocks) junk entries before activation, written as
    new slots by the pre-spam runs. per_block_max is the highest stationary pre-spam rate over the levels; the backlog
    uses the level that writes the most records within W over the deployment-to-activation period."""
    need = M_R * (tl.t_M - tl.t_A)
    B, N, c = pre_spam(inp, runs, p, tl.t_A)
    n = np.minimum(N, W_wei / c)
    k = int(np.argmax(n))
    return dict(per_block_max=float(runs.pre.rate().max()), per_block_needed=need / tl.t_A, B_pre_gwei=B[k] / 1e9,
                records=float(n[k]), cost_eth=float(n[k] * c[k]) / 1e18, delta_blocks=max(0.0, n[k] - need) / M_R)
