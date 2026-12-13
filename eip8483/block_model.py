"""Deterministic aggregate block model (MODEL.md section 5).

One block per step, aggregate quantities only (no individual transactions):

- Ordinary demand (5.1): new work m_t E0 execution gas and m_t S0 state gas, with
  m_t = L clamp((Pbar_t / P0)^-eps, r_min, r_max) on an EMA price signal
  Pbar_{t+1} = alpha (B_t + pi_t) + (1 - alpha) Pbar_t, alpha = 2 / (H + 1), where pi_t is
  the mean tip paid by ordinary users (attacker tips excluded).
- Backlog: ordinary work that does not fit carries over. As in the Glamsterdam simulator
  (sim.workload.adapt_bids), a new arrival's fee cap is scaled to the base fee it arrives
  at, so it is always eligible on arrival; it stays eligible while B <= h * B_arrival for
  its headroom class h, and ineligible work stays queued (it is not dropped).
- Packing (5.2): ordinary work tipping above tau_A first, then the attacker, then the rest,
  each to the extent both gas budgets (G each) allow; ordinary keeps its exec/state ratio.
- Base fee (5.3): integer EIP-1559 on U = max(E, S) with T_G = G / 2.

Calibration to the simulator, where MODEL.md is silent (inputs/references/):
- E0, S0 are the simulator's realised arrivals per unit multiplier (its sampler gives about
  3.7% more execution gas per unit than the trace anchors in demand_anchors.json).
- kappa: in the simulator the binding budget max(E_t, S_t) of a stochastic mix is on average
  kappa = 1.058 times the mean execution gas. A deterministic mix would settle about 6%
  more demand at the target, at a much lower price, so the model adds (kappa - 1) times the
  ordinary execution gas included to the usage the base fee sees.
- pi(B): the mean ordinary tip at base fee B, from the cached trace slice with the
  simulator's fee-cap rule, rescaled to the simulator's realised tips at the three settled
  cases.

Attacker strategies are callables strategy(model, view) -> Action, run once per block.
All gas is in gas units, prices and costs in integer wei unless a name says otherwise.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from eip8483 import attacks as A
from eip8483.constants import D_B, G, M_R, T_G, T_R
from eip8483.inputs import GasCase, Inputs

REF_DIR = Path(__file__).resolve().parents[1] / "inputs" / "references"
TIP_CURVE_FILE = "glamsterdam_tip_curve.csv"
CALIB_FILE = "glamsterdam_block_calibration.json"
NO_GAS = GasCase(g=0, s=0, e=0)


# ---------------------------------------------------------------- integer EIP-1559 with a variable target

def next_base_fee(B: int, U: int, floor: int = 1, target: int = T_G) -> int:
    """EIP-1559 integer rule; identical to attacks.next_base_fee at target = T_G."""
    if U > target:
        return B + max(1, B * (U - target) // (target * D_B))
    return max(floor, B - B * (target - U) // (target * D_B))


def min_usage_for(B: int, B_goal: int, floor: int = 1, target: int = T_G, limit: int = G) -> int | None:
    """Smallest integer U with next_base_fee(B, U) >= B_goal, or None if even U = limit is not enough."""
    if next_base_fee(B, limit, floor, target) < B_goal:
        return None
    if B_goal <= B:
        D = B - B_goal
        U = target - (-(-(D + 1) * target * D_B // B)) + 1
    else:
        i = B_goal - B
        U = target + 1 if i <= 1 else target + (-(-i * target * D_B // B))
    U = max(0, min(limit, U))
    while U > 0 and next_base_fee(B, U - 1, floor, target) >= B_goal:
        U -= 1
    while next_base_fee(B, U, floor, target) < B_goal:
        U += 1
    return U


# ---------------------------------------------------------------- parameters

@dataclass(frozen=True)
class TipCurve:
    """Mean ordinary tip pi(B) and share of ordinary gas tipping <= tau_A, on a log grid of B."""

    logB: np.ndarray
    mean_tip: np.ndarray
    share_le_tauA: np.ndarray

    def _interp(self, B: float, y: np.ndarray) -> float:
        return float(np.interp(math.log(max(B, 1.0)), self.logB, y))

    def pi(self, B: float) -> float:
        return self._interp(B, self.mean_tip)

    def phi(self, B: float) -> float:
        return self._interp(B, self.share_le_tauA)


@dataclass(frozen=True)
class DemandParams:
    L: float
    eps: float
    E0: float
    S0: float
    P0_wei: float
    r_min: float
    r_max: float
    H: int
    kappa: float
    tips: TipCurve
    headroom: tuple  # ((h, weight), ...) fee-cap headroom classes, weights sum to 1
    tip_ref_wei: float  # tip seed (simulator: reference tip)

    @property
    def alpha(self) -> float:
        return 2.0 / (self.H + 1)

    def multiplier(self, Pbar: float) -> float:
        if self.eps == 0 or Pbar <= 0:
            return self.L
        return self.L * min(max((Pbar / self.P0_wei) ** (-self.eps), self.r_min), self.r_max)


def load_calibration(ref_dir: Path = REF_DIR) -> tuple[dict, TipCurve]:
    cal = json.loads((ref_dir / CALIB_FILE).read_text())
    tc = pd.read_csv(ref_dir / TIP_CURVE_FILE)
    curve = TipCurve(np.log(tc["B_wei"].to_numpy(float)), tc["mean_tip_wei"].to_numpy(float),
                     tc["share_tip_le_tauA"].to_numpy(float))
    return cal, curve


def demand_params(inp: Inputs, case: str, ref_dir: Path = REF_DIR, H: int | None = None,
                  kappa: float | None = None, eps: float | None = None) -> DemandParams:
    cal, curve = load_calibration(ref_dir)
    dc = inp.demand_cases[case]
    return DemandParams(
        L=dc.L, eps=dc.epsilon if eps is None else eps, E0=cal["E_per_multiplier"], S0=cal["S_per_multiplier"],
        P0_wei=inp.P0_wei, r_min=inp.r_min, r_max=inp.r_max, H=int(cal["H_blocks"] if H is None else H),
        kappa=cal["kappa"] if kappa is None else kappa, tips=curve,
        headroom=tuple((float(h), float(w)) for h, w in cal["headroom_classes"]), tip_ref_wei=cal["reference_tip_wei"])


# ---------------------------------------------------------------- state, actions, records

@dataclass
class Action:
    """What the attacker submits in one block (at tip `tip`, below ordinary work tipping more)."""

    n_reg: int = 0  # registrations (capped by remaining capacity)
    gas_exec: int = 0  # any other execution gas (filler transactions)
    tip: int | None = None  # wei per gas; None = model's tau_A
    phi: float | None = None  # share of ordinary gas packed after the attacker; None = share tipping <= tau_A at B


@dataclass
class State:
    t: int
    B: int
    Pbar: float
    tip_prev: float
    gas_limit: int
    buckets: list  # [threshold_B, exec, state] of queued ordinary work
    q: int = 0  # registration queue (attacker entries; honest ones are not packed)
    X: int = 0  # EIP-8483 excess
    cum_burn: int = 0
    cum_tips: int = 0
    cum_fees: int = 0
    arrived_E: float = 0.0
    arrived_S: float = 0.0
    included_E: float = 0.0
    included_S: float = 0.0
    q_in: int = 0
    q_out: int = 0

    def copy(self) -> "State":
        return replace(self, buckets=[list(b) for b in self.buckets])

    @property
    def cum_spend(self) -> int:
        return self.cum_burn + self.cum_tips + self.cum_fees

    @property
    def backlog_E(self) -> float:
        return sum(b[1] for b in self.buckets)

    @property
    def backlog_S(self) -> float:
        return sum(b[2] for b in self.buckets)


@dataclass(frozen=True)
class FeePolicy:
    """Registration fee charged per attacker registration: constant F (wei) or the EIP-8483 dynamic fee."""

    dynamic: bool = False
    F_wei: int = 0

    def block_fees(self, n: int, X: int) -> int:
        if n <= 0:
            return 0
        return A.block_dynamic_fees(n, X) if self.dynamic else n * self.F_wei


class BlockModel:
    def __init__(self, dp: DemandParams, state: State, reg_gas: GasCase = NO_GAS, reg_extra: GasCase = NO_GAS,
                 fee: FeePolicy = FeePolicy(), tau_A: int = 0, floor: int = 1, gas_limit_target: int = G):
        self.dp, self.s = dp, state
        self.reg, self.extra, self.fee = reg_gas, reg_extra, fee
        self.tau_A, self.floor, self.gas_limit_target = tau_A, floor, gas_limit_target
        self.records: list[dict] = []

    # ------------------------------------------------------------ one block, optionally without committing
    def _block(self, act: Action, commit: bool) -> dict:
        dp, s = self.dp, self.s
        B, Gl = s.B, s.gas_limit
        target = Gl // 2
        m = dp.multiplier(s.Pbar)
        aE, aS = m * dp.E0, m * dp.S0
        new = [[h * B, w * aE, w * aS] for h, w in dp.headroom]
        buckets = s.buckets + new
        elig = [b for b in buckets if b[0] >= B]
        eE = sum(b[1] for b in elig); eS = sum(b[2] for b in elig)
        phi = dp.tips.phi(B) if act.phi is None else float(act.phi)
        RE = RS = float(Gl)

        def take(E, S, RE, RS):
            f = 1.0
            if E > 0:
                f = min(f, RE / E)
            if S > 0:
                f = min(f, RS / S)
            f = max(0.0, f)
            return f, RE - f * E, RS - f * S

        hiE, hiS = (1 - phi) * eE, (1 - phi) * eS
        f_hi, RE, RS = take(hiE, hiS, RE, RS)
        cap_after_hi = (RE, RS)
        # attacker: registrations, then filler
        n = max(0, int(act.n_reg))
        if n:
            caps = []
            if self.reg.e > 0:
                caps.append(int((RE - self.extra.e) // self.reg.e))
            if self.reg.s > 0:
                caps.append(int((RS - self.extra.s) // self.reg.s))
            n = max(0, min([n] + caps))
        rE = n * self.reg.e + (self.extra.e if n else 0)
        rS = n * self.reg.s + (self.extra.s if n else 0)
        RE -= rE; RS -= rS
        gx = max(0, min(int(act.gas_exec), int(RE)))
        RE -= gx
        loE, loS = phi * eE, phi * eS
        f_lo, RE, RS = take(loE, loS, RE, RS)
        ordE = f_hi * hiE + f_lo * loE
        ordS = f_hi * hiS + f_lo * loS
        E_blk = ordE + rE + gx
        S_blk = ordS + rS
        U = int(round(max(E_blk + (dp.kappa - 1.0) * ordE, S_blk)))
        B_next = next_base_fee(B, U, self.floor, target)
        out = dict(t=s.t, base_fee_wei=B, gas_limit=Gl, multiplier=m, price_signal_wei=s.Pbar,
                   arrived_exec=aE, arrived_state=aS, ord_exec=ordE, ord_state=ordS, att_regs=n, att_exec=rE + gx,
                   att_state=rS, att_filler=gx, block_exec=E_blk, block_state=S_blk, U=U, B_next=B_next,
                   cap_exec_after_hi=cap_after_hi[0], cap_state_after_hi=cap_after_hi[1])
        if not commit:
            return out
        # remove included ordinary work proportionally from eligible buckets
        frac = (f_hi * (1 - phi) + f_lo * phi)
        keep = []
        for b in buckets:
            if b[0] >= B:
                b = [b[0], b[1] * (1 - frac), b[2] * (1 - frac)]
            if b[1] > 1e-3 or b[2] > 1e-3:
                keep.append(b)
        # attacker spend
        tip = self.tau_A if act.tip is None else int(act.tip)
        paid = (n * self.reg.g + (self.extra.g if n else 0)) + gx
        burn, tips = paid * B, paid * tip
        fees = self.fee.block_fees(n, s.X)
        if self.fee.dynamic:
            s.X = max(0, s.X + n - T_R)
        # queue: attacker registrations only; drains M_R per block
        q_tot = s.q + n
        drained = min(q_tot, M_R)
        s.q = q_tot - drained
        s.q_in += n; s.q_out += drained
        s.cum_burn += burn; s.cum_tips += tips; s.cum_fees += fees
        s.arrived_E += aE; s.arrived_S += aS
        s.included_E += ordE; s.included_S += ordS
        s.buckets = keep
        # price signal: ordinary tips only (sim.metrics.realized_tip_per_gas, carried forward if empty)
        pi = dp.tips.pi(B) if ordE + ordS > 0 else s.tip_prev
        s.tip_prev = pi
        s.Pbar = dp.alpha * (B + pi) + (1 - dp.alpha) * s.Pbar
        s.B = B_next
        if Gl < self.gas_limit_target:
            s.gas_limit = min(Gl + Gl // 1024, self.gas_limit_target)
        s.t += 1
        out.update(att_burn_wei=burn, att_tips_wei=tips, att_fees_wei=fees, cum_spend_wei=s.cum_spend,
                   cum_burn_wei=s.cum_burn, cum_tips_wei=s.cum_tips, cum_fees_wei=s.cum_fees, queue=s.q,
                   excess=s.X, backlog_exec=s.backlog_E, backlog_state=s.backlog_S, ord_tip_wei=pi)
        return out

    def preview(self, act: Action) -> dict:
        return self._block(act, commit=False)

    def step(self, act: Action | None = None, record: bool = True) -> dict:
        r = self._block(act or Action(), commit=True)
        if record:
            self.records.append(r)
        return r

    # ------------------------------------------------------------ helpers for strategies
    def remaining_after_high_tip(self) -> tuple[float, float]:
        """Execution and state capacity left when the attacker's turn comes."""
        r = self.preview(Action())
        return r["cap_exec_after_hi"], r["cap_state_after_hi"]

    def filler_for_usage(self, U_goal: int) -> int:
        """Smallest filler execution gas with preview U >= U_goal (0 if already there; capacity if unreachable)."""
        base = self.preview(Action())
        if base["U"] >= U_goal:
            return 0
        k = self.dp.kappa
        a = int(math.ceil(U_goal - (base["block_exec"] + (k - 1) * base["ord_exec"])))
        a = max(0, a)
        if self.preview(Action(gas_exec=a))["U"] >= U_goal:
            while a > 0 and self.preview(Action(gas_exec=a - 1))["U"] >= U_goal:
                a -= 1  # rounding only
            return a
        lo, hi = a, int(self.remaining_after_high_tip()[0]) + 1
        while lo < hi:  # low-tip ordinary work crowded out: bisect
            mid = (lo + hi) // 2
            if self.preview(Action(gas_exec=mid))["U"] >= U_goal:
                hi = mid
            else:
                lo = mid + 1
        return lo


# ---------------------------------------------------------------- initial state and warm-up

def initial_state(dp: DemandParams, B_start: int, gas_limit: int = G, Pbar: float | None = None) -> State:
    """The simulator's start: empty mempool, given base fee, price signal at the reference price P0."""
    return State(t=0, B=int(B_start), Pbar=dp.P0_wei if Pbar is None else float(Pbar), tip_prev=dp.tip_ref_wei,
                 gas_limit=int(gas_limit), buckets=[])


def warm_up(dp: DemandParams, B_start: int, blocks: int = 7200, gas_limit_start: int = G, floor: int = 1,
            tau_A: int = 0) -> tuple[BlockModel, pd.DataFrame]:
    """Run without the attacker from the simulator's initial conditions; returns the model and its path."""
    bm = BlockModel(dp, initial_state(dp, B_start, gas_limit_start), floor=floor, tau_A=tau_A)
    for _ in range(blocks):
        bm.step()
    return bm, pd.DataFrame(bm.records)


def settled_stats(path: pd.DataFrame, first: int = 3000, last: int = 7199) -> dict:
    s = path[(path.t >= first) & (path.t <= last)]
    return dict(B0_gwei=float(s.base_fee_wei.median()) / 1e9, B0_mean_gwei=float(s.base_fee_wei.mean()) / 1e9,
                util_exec=float(s.block_exec.median()) / G, util_state=float(s.block_state.median()) / G,
                util_max=float(np.maximum(s.block_exec, s.block_state).median()) / G,
                util_binding=float(s.U.median()) / G,
                price_signal_gwei=float(s.price_signal_wei.median()) / 1e9, demand_multiplier=float(s.multiplier.median()),
                mean_tip_gwei=float(s.ord_tip_wei.median()) / 1e9,
                B_range_gwei=(float(s.base_fee_wei.min()) / 1e9, float(s.base_fee_wei.max()) / 1e9))


def fork(bm: BlockModel, reg_gas: GasCase = NO_GAS, reg_extra: GasCase = NO_GAS, fee: FeePolicy = FeePolicy(),
         tau_A: int | None = None, dp: DemandParams | None = None) -> BlockModel:
    """A fresh model starting from bm's current state (spend and conservation counters reset)."""
    st = bm.s.copy()
    st.t = 0
    st.cum_burn = st.cum_tips = st.cum_fees = 0
    st.arrived_E = st.arrived_S = st.included_E = st.included_S = 0.0
    st.q_in = st.q_out = 0
    st.X = 0
    m = BlockModel(dp or bm.dp, st, reg_gas, reg_extra, fee, bm.tau_A if tau_A is None else tau_A, bm.floor,
                   bm.gas_limit_target)
    m.backlog0 = (st.backlog_E, st.backlog_S)
    return m


# ---------------------------------------------------------------- attacker strategies

Strategy = Callable[[BlockModel], Action]


def no_attack(bm: BlockModel) -> Action:
    return Action()


def fill_block_filler(bm: BlockModel) -> Action:
    """Take all capacity left after higher-tipping ordinary work with filler gas."""
    return Action(gas_exec=int(bm.remaining_after_high_tip()[0]))


def fill_block_registrations(bm: BlockModel) -> Action:
    """Take all capacity left after higher-tipping ordinary work with registrations (a burst block)."""
    return Action(n_reg=10**9)


def fixed_registrations(k: int) -> Strategy:
    return lambda bm: Action(n_reg=k)


def usage_target_filler(U_goal: int) -> Strategy:
    """Add filler gas so that the block's binding usage reaches U_goal."""
    return lambda bm: Action(gas_exec=bm.filler_for_usage(U_goal))


def base_fee_floor_filler(B_need: int) -> Strategy:
    """Base-fee lockout: fill blocks until B >= B_need is reachable, then add just enough gas each block
    to keep next block's base fee >= B_need (lets an overshoot decay back to B_need)."""
    def strat(bm: BlockModel) -> Action:
        s = bm.s
        U_goal = min_usage_for(s.B, B_need, bm.floor, s.gas_limit // 2, s.gas_limit)
        if U_goal is None:
            return fill_block_filler(bm)
        return Action(gas_exec=bm.filler_for_usage(U_goal))
    return strat


def dynamic_fee_lockout(C_H: int, g_h: int, tau_H: int, n_max: int = 10**6, priority_tip: int | None = None,
                        priority_phi: float = 0.99) -> Strategy:
    """EIP-8483 dynamic-fee lockout: the fewest registrations this block such that an honest
    registration next block costs more than C_H: F(X_{t+1}) + g_h (B_{t+1} + tau_H) > C_H.
    Both F(X_{t+1}) and B_{t+1} rise with n, so bisect on n. If the capacity left at tau_A
    (behind higher-tipping ordinary work) cannot lock the next block, e.g. the one-block ramp of
    512 + X* registrations, the attacker bids priority_tip to go ahead of a share priority_phi
    of ordinary work for that block (if given)."""
    def locked_next(bm, n, base):
        r = bm.preview(Action(n_reg=n, tip=base.tip, phi=base.phi))
        X1 = max(0, bm.s.X + r["att_regs"] - T_R)
        return A.dyn_fee(X1) + g_h * (r["B_next"] + tau_H) > C_H, r["att_regs"]

    def smallest(bm, base):
        ok, _ = locked_next(bm, 0, base)
        if ok:
            return True, 0
        hi_ok, cap = locked_next(bm, n_max, base)
        if not hi_ok:
            return False, cap
        lo, hi = 0, cap
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if locked_next(bm, mid, base)[0]:
                hi = mid
            else:
                lo = mid
        return True, hi

    def strat(bm: BlockModel) -> Action:
        ok, n = smallest(bm, Action())
        if ok or priority_tip is None:
            return Action(n_reg=n)
        pr = Action(tip=priority_tip, phi=priority_phi)
        ok2, n2 = smallest(bm, pr)
        return Action(n_reg=n2, tip=priority_tip, phi=priority_phi)
    return strat


# ---------------------------------------------------------------- runs with a stationarity cut-off

def run_until_stationary(bm: BlockModel, strat: Strategy, locked: Callable[[BlockModel], bool], max_blocks: int = 40_000,
                         min_blocks: int = 1200, window: int = 400, rtol: float = 1e-6) -> dict:
    """Run a lockout: blocks until the lockout first holds (ramp), then hold blocks.

    The hold spend per block converges as ordinary demand settles (geometrically, at rate
    1 - alpha per block), possibly with a small integer oscillation (e.g. 494/495
    registrations). The run stops once the mean hold spend of the last `window` blocks
    differs from the previous window's by at most rtol (relative), after min_blocks, or at
    max_blocks. Beyond the run, `invert_spend` extrapolates at the last window's mean cost.
    `unlocked_during_hold` counts hold blocks in which the lockout condition failed (must be 0).
    """
    ramp_blocks = None
    hold = []  # (burn, tips, fees) per hold block
    ramp_split = (0, 0, 0)
    unlocked_during_hold = 0
    stationary = False
    for i in range(max_blocks):
        if ramp_blocks is None and locked(bm):
            ramp_blocks = i
            ramp_split = (bm.s.cum_burn, bm.s.cum_tips, bm.s.cum_fees)
        elif ramp_blocks is not None and not locked(bm):
            unlocked_during_hold += 1
        r = bm.step(strat(bm))
        if ramp_blocks is not None:
            hold.append((r["att_burn_wei"], r["att_tips_wei"], r["att_fees_wei"]))
            k = len(hold)
            if k >= max(min_blocks, 2 * window) and k % window == 0:
                h = np.array(hold[-2 * window:], dtype=float).sum(axis=1)
                m1, m2 = h[:window].mean(), h[window:].mean()
                if abs(m2 - m1) <= rtol * max(abs(m2), 1.0):
                    stationary = True
                    break
        elif i > 5000:
            break  # lockout never reached
    if ramp_blocks is None:
        return dict(status="never_locked", ramp_blocks=None, records=bm.records)
    h = np.array(hold, dtype=float) if hold else np.zeros((0, 3))
    tail = h[-window:].mean(axis=0)
    return dict(status="ok", stationary=stationary, ramp_blocks=ramp_blocks, ramp_split=np.array(ramp_split, float),
                hold=h, tail=tail, unlocked_during_hold=unlocked_during_hold, records=bm.records)


def invert_spend(run: dict, W_wei: float) -> dict:
    """Hold blocks (fractional) that W buys after the ramp, with the cost split; extrapolates at the tail cost."""
    if run["status"] != "ok":
        return dict(delta=float("nan"), burn=float("nan"), tips=float("nan"), fees=float("nan"))
    ramp = run["ramp_split"]
    if ramp.sum() > W_wei:
        return dict(delta=0.0, burn=0.0, tips=0.0, fees=0.0, status="ramp_unaffordable")
    h = run["hold"]
    tot = h.sum(axis=1)
    cum = np.concatenate([[0.0], np.cumsum(tot)])
    left = W_wei - ramp.sum()
    if left <= cum[-1]:
        k = int(np.searchsorted(cum, left, side="right") - 1)
        frac = (left - cum[k]) / tot[k] if k < len(tot) and tot[k] > 0 else 0.0
        split = ramp + h[:k].sum(axis=0) + (frac * h[k] if k < len(tot) else 0)
        return dict(delta=k + frac, burn=split[0], tips=split[1], fees=split[2], status="ok")
    extra = (left - cum[-1]) / run["tail"].sum() if run["tail"].sum() > 0 else float("inf")
    split = ramp + h.sum(axis=0) + extra * run["tail"]
    return dict(delta=len(tot) + extra, burn=split[0], tips=split[1], fees=split[2], status="ok_extrapolated")
