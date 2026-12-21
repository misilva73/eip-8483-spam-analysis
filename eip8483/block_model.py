"""Deterministic aggregate block model (MODEL.md section 5).

One block per step, aggregate quantities only (no individual transactions):

- Ordinary demand: new work m_t E0 execution gas and m_t S0 state gas, with
  m_t = L clamp((Pbar_t / P0)^-eps, r_min, r_max) on an EMA price signal
  Pbar_{t+1} = alpha (B_t + pi_t) + (1 - alpha) Pbar_t, alpha = 2 / (H + 1), where pi_t is
  the mean tip paid by ordinary users.
- Backlog: ordinary work that does not fit carries over. As in the Glamsterdam simulator, a new
  arrival's fee cap is scaled to the base fee it arrives at; it stays eligible while
  B <= h * B_arrival for its headroom class h.
- Packing: ordinary work tipping above the attacker first, then the attacker's gas, then the rest,
  each to the extent both gas budgets (G each) allow; ordinary work keeps its exec/state ratio.
- Base fee: integer EIP-1559 on U = max(E, S) with T_G = G / 2.

Calibration to the simulator (inputs/references/): E0 and S0 are the simulator's arrivals per unit
multiplier; kappa (about 1.06) is the simulator's mean max(E, S) over mean E, added to the usage the
base fee sees; pi(B) is the mean ordinary tip at base fee B from the trace.

The attacker's gas is execution gas gx plus r gx state gas, r the filler's state gas per unit of execution gas:
r = 0 for junk registrations that overwrite non-zero slots (the attack after activation), r = s / e for new-slot
junk (the pre-spam before activation). Its gas is capped by both budgets left after the higher-tipping work, and the
block usage is U = max(ordE + gx + (kappa - 1) ordE, ordS + r gx). windows.py turns the gas into registrations, fees
and queue length for each policy.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from eip8483.constants import D_B, G, T_G
from eip8483.inputs import Inputs

REF_DIR = Path(__file__).resolve().parents[1] / "inputs" / "references"


def next_base_fee(B: int, U: int, floor: int = 1, target: int = T_G) -> int:
    """EIP-1559 integer rule."""
    if U > target:
        return B + max(1, B * (U - target) // (target * D_B))
    return max(floor, B - B * (target - U) // (target * D_B))


def min_usage_for(B: int, B_goal: int, floor: int = 1, target: int = T_G, limit: int = G) -> int | None:
    """Smallest integer U with next_base_fee(B, U) >= B_goal, or None if even U = limit is not enough."""
    if next_base_fee(B, limit, floor, target) < B_goal:
        return None
    if B_goal <= B:
        U = target - (-(-(B - B_goal + 1) * target * D_B // B)) + 1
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

    def pi(self, B: float) -> float:
        return float(np.interp(math.log(max(B, 1.0)), self.logB, self.mean_tip))

    def phi(self, B: float) -> float:
        return float(np.interp(math.log(max(B, 1.0)), self.logB, self.share_le_tauA))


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
    headroom: tuple  # ((h, weight), ...) fee-cap headroom classes
    tip_ref_wei: float

    @property
    def alpha(self) -> float:
        return 2.0 / (self.H + 1)

    def multiplier(self, Pbar: float) -> float:
        if self.eps == 0 or Pbar <= 0:
            return self.L
        return self.L * min(max((Pbar / self.P0_wei) ** (-self.eps), self.r_min), self.r_max)


def load_calibration(ref_dir: Path = REF_DIR) -> tuple[dict, TipCurve]:
    cal = json.loads((ref_dir / "glamsterdam_block_calibration.json").read_text())
    tc = pd.read_csv(ref_dir / "glamsterdam_tip_curve.csv")
    return cal, TipCurve(np.log(tc["B_wei"].to_numpy(float)), tc["mean_tip_wei"].to_numpy(float), tc["share_tip_le_tauA"].to_numpy(float))


def demand_params(inp: Inputs, case: str, eps: float | None = None, L: float | None = None) -> DemandParams:
    cal, curve = load_calibration()
    dc = inp.demand_cases[case]
    return DemandParams(L=dc.L if L is None else L, eps=dc.epsilon if eps is None else eps, E0=cal["E_per_multiplier"],
                        S0=cal["S_per_multiplier"], P0_wei=inp.P0_wei, r_min=inp.r_min, r_max=inp.r_max, H=int(cal["H_blocks"]),
                        kappa=cal["kappa"], tips=curve, headroom=tuple((float(h), float(w)) for h, w in cal["headroom_classes"]),
                        tip_ref_wei=cal["reference_tip_wei"])


# ---------------------------------------------------------------- the model

@dataclass
class State:
    t: int
    B: int
    Pbar: float
    tip_prev: float
    gas_limit: int
    buckets: list  # [threshold_B, exec, state] of queued ordinary work
    cum_attacker_gas: float = 0.0
    arrived_E: float = 0.0
    included_E: float = 0.0


class BlockModel:
    def __init__(self, dp: DemandParams, state: State, floor: int = 1, gas_limit_target: int = G, r: float = 0.0):
        self.dp, self.s, self.floor, self.gas_limit_target = dp, state, floor, gas_limit_target
        self.r = r  # attacker state gas per unit of attacker execution gas
        self.records: list[dict] = []

    def _block(self, gas: int, commit: bool) -> dict:
        """One block with `gas` attacker execution gas and r x gas state gas (capped by what both budgets leave after
        higher-tipping work)."""
        dp, s = self.dp, self.s
        B, Gl = s.B, s.gas_limit
        m = dp.multiplier(s.Pbar)
        aE, aS = m * dp.E0, m * dp.S0
        buckets = s.buckets + [[h * B, w * aE, w * aS] for h, w in dp.headroom]
        elig = [b for b in buckets if b[0] >= B]
        eE, eS = sum(b[1] for b in elig), sum(b[2] for b in elig)
        phi = dp.tips.phi(B)

        def take(E, S, RE, RS):
            f = min(1.0, RE / E if E > 0 else 1.0, RS / S if S > 0 else 1.0)
            return max(0.0, f), RE - max(0.0, f) * E, RS - max(0.0, f) * S

        f_hi, RE, RS = take((1 - phi) * eE, (1 - phi) * eS, float(Gl), float(Gl))
        r = self.r
        cap = min(RE, RS / r) if r > 0 else RE
        gx = max(0, min(int(gas), int(cap)))
        f_lo, RE, RS = take(phi * eE, phi * eS, RE - gx, RS - r * gx)
        ordE = f_hi * (1 - phi) * eE + f_lo * phi * eE
        ordS = f_hi * (1 - phi) * eS + f_lo * phi * eS
        U = int(round(max(ordE + gx + (dp.kappa - 1.0) * ordE, ordS + r * gx)))
        out = dict(t=s.t, base_fee_wei=B, multiplier=m, ord_exec=ordE, ord_state=ordS, att_gas=gx, U=U,
                   B_next=next_base_fee(B, U, self.floor, Gl // 2), cap_after_hi=cap)
        if not commit:
            return out
        frac = f_hi * (1 - phi) + f_lo * phi
        s.buckets = [[b[0], b[1] * (1 - frac), b[2] * (1 - frac)] if b[0] >= B else b for b in buckets]
        s.buckets = [b for b in s.buckets if b[1] > 1e-3 or b[2] > 1e-3]
        pi = dp.tips.pi(B) if ordE + ordS > 0 else s.tip_prev
        s.tip_prev, s.Pbar = pi, dp.alpha * (B + pi) + (1 - dp.alpha) * s.Pbar
        s.B = out["B_next"]
        s.cum_attacker_gas += gx
        s.arrived_E += aE
        s.included_E += ordE
        if Gl < self.gas_limit_target:
            s.gas_limit = min(Gl + Gl // 1024, self.gas_limit_target)
        s.t += 1
        return out

    def step(self, gas: int = 0, record: bool = True) -> dict:
        r = self._block(gas, commit=True)
        if record:
            self.records.append(r)
        return r

    def gas_for_usage(self, U_goal: int) -> int:
        """Smallest attacker gas with block usage >= U_goal (all capacity left if unreachable)."""
        base = self._block(0, commit=False)
        if base["U"] >= U_goal:
            return 0
        lo, hi = 0, int(base["cap_after_hi"]) + 1
        a = self._guess(base, U_goal, math.ceil)
        if self._block(a, commit=False)["U"] >= U_goal:
            hi = a
        while lo < hi:  # low-tip ordinary work may be crowded out: bisect
            mid = (lo + hi) // 2
            lo, hi = (lo, mid) if self._block(mid, commit=False)["U"] >= U_goal else (mid + 1, hi)
        return lo

    def gas_within_usage(self, U_max: int) -> int:
        """Largest attacker gas with block usage <= U_max (0 if none)."""
        base = self._block(0, commit=False)
        if base["U"] > U_max:
            return 0
        lo, hi = 0, int(base["cap_after_hi"])
        a = min(hi, self._guess(base, U_max, math.floor))
        if self._block(a, commit=False)["U"] <= U_max:
            if a == hi or self._block(a + 1, commit=False)["U"] > U_max:
                return a
            lo = a
        while lo < hi:
            mid = (lo + hi + 1) // 2
            lo, hi = (mid, hi) if self._block(mid, commit=False)["U"] <= U_max else (lo, mid - 1)
        return lo

    def _guess(self, base: dict, U: float, rnd) -> int:
        """Attacker gas that brings the usage to U if no ordinary work is crowded out: the smaller of the gas that
        does it through the execution budget and through the state budget."""
        a = U - self.dp.kappa * base["ord_exec"]
        if self.r > 0:
            a = min(a, (U - base["ord_state"]) / self.r)
        return max(0, int(rnd(a)))

    def hold_gas(self, B_h: int) -> int:
        """Attacker gas this block to reach and hold base fee B_h: full blocks on the way up, then up to the
        gas target (more if needed to keep the base fee at B_h, less to let an overshoot decay).

        A state-heavy filler (r > 0) instead writes as much as it can without pushing the next base fee above B_h
        (or above where ordinary work alone takes it): with U = max(E, S), state gas up to the execution usage does
        not move the base fee, so it fills the state budget to the target wherever state, not execution, binds."""
        s = self.s
        U = min_usage_for(s.B, B_h, self.floor, s.gas_limit // 2, s.gas_limit)
        if U is None:
            return int(self._block(0, commit=False)["cap_after_hi"])
        if self.r > 0:
            X = max(B_h, self._block(0, commit=False)["B_next"])
            U_over = min_usage_for(s.B, X + 1, self.floor, s.gas_limit // 2, s.gas_limit)
            return self.gas_within_usage(s.gas_limit if U_over is None else U_over - 1)
        if s.B <= B_h:
            U = max(U, s.gas_limit // 2)
        return self.gas_for_usage(U)


def warm_up(dp: DemandParams, B_start: int, blocks: int = 7200, gas_limit_start: int = G, floor: int = 1) -> BlockModel:
    """Run without the attacker from the simulator's start (empty mempool, price signal at P0)."""
    bm = BlockModel(dp, State(t=0, B=int(B_start), Pbar=dp.P0_wei, tip_prev=dp.tip_ref_wei, gas_limit=int(gas_limit_start), buckets=[]), floor)
    for _ in range(blocks):
        bm.step()
    return bm


def settled_stats(bm: BlockModel, first: int = 3000, last: int = 7199) -> dict:
    p = pd.DataFrame(bm.records)
    s = p[(p.t >= first) & (p.t <= last)]
    return dict(B0_gwei=float(s.base_fee_wei.median()) / 1e9, util_binding=float(s.U.median()) / G,
                util_exec=float(s.ord_exec.median()) / G, demand_multiplier=float(s.multiplier.median()))


def fork(bm: BlockModel, r: float | None = None) -> BlockModel:
    """A fresh model starting from bm's current state (attacker state gas per execution gas r, default bm's)."""
    st = replace(bm.s, buckets=[list(b) for b in bm.s.buckets], t=0, cum_attacker_gas=0.0, arrived_E=0.0, included_E=0.0)
    return BlockModel(bm.dp, st, bm.floor, bm.gas_limit_target, bm.r if r is None else r)


def hold_run(warm: BlockModel, B_h: int, r: float = 0.0, min_blocks: int = 1200, window: int = 400, max_blocks: int = 20_000,
             rtol: float = 1e-6) -> dict:
    """Ramp the base fee to B_h and hold it there with attacker gas (execution gas, plus r state gas per unit),
    until the gas per block is stationary.

    Returns per-block arrays (base fee, attacker execution gas) and the stationary tail (mean gas per block over
    the last window, at base fee B_h), which windows.py uses to extend the path.
    """
    bm = fork(warm, r)
    gas, B = [], []
    for i in range(max_blocks):
        r = bm.step(bm.hold_gas(B_h), record=False)
        gas.append(r["att_gas"]); B.append(r["base_fee_wei"])
        if i + 1 >= min_blocks and (i + 1) % window == 0:
            a, b = np.mean(gas[-2 * window:-window]), np.mean(gas[-window:])
            if abs(b - a) <= rtol * max(b, 1.0):
                break
    return dict(B_h=B_h, B=np.array(B, float), gas=np.array(gas, float), tail_gas=float(np.mean(gas[-window:])),
                tail_B=float(np.mean(B[-window:])), stationary=len(gas) < max_blocks)
