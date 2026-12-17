"""Turn exposure windows into answers (MODEL.md section 6): misses, honest cost, fee choice, tables."""

from __future__ import annotations

import numpy as np
import pandas as pd

from eip8483 import arrivals
from eip8483.constants import BLOCKS_PER_DAY, WEI_PER_ETH
from eip8483.inputs import Inputs


def misses(delta_blocks, profile: dict, tl: arrivals.Timeline, n_h: int):
    """Extra deadline misses: N_H times the share registering in the last Delta blocks. An attack runs after activation,
    so a finite window reaches back at most to activation; an infinite one (priced out without an attack) misses
    everyone after deployment."""
    d = np.asarray(delta_blocks, dtype=float)
    return arrivals.expected_misses(profile, tl, np.where(np.isfinite(d), np.clip(d, 0.0, tl.t_M - tl.t_A), tl.t_M), n_h)


def honest_cost(inp: Inputs, policy: str, F_eth: float, B0_wei: int, share_pre: float) -> dict:
    """Cost of one honest registration without an attack (ETH), before and after activation and on average.

    Gas is priced at the settled base fee plus the honest tip. After activation a registration is
    usually the only one in its block with the queue empty, so it re-creates the tail slot.
    """
    g = inp.gas[policy]
    F_pre = {"gas_only": 0.0, "dynamic": inp.F_eth}.get(policy, F_eth)
    F_post = {"gas_only": 0.0, "dynamic": 1 / WEI_PER_ETH}.get(policy, F_eth)
    price = (B0_wei + inp.tau_H_wei) / WEI_PER_ETH
    pre, post = g.honest_new.g * price + F_pre, g.honest_post.g * price + F_post
    return dict(cost_pre_eth=pre, cost_post_eth=post, cost_avg_eth=share_pre * pre + (1 - share_pre) * post,
                fee_avg_eth=share_pre * F_pre + (1 - share_pre) * F_post)


def fee_interval(F: np.ndarray, d: np.ndarray, target: float, C_H_eth: float) -> dict:
    """Constant fees (sorted grid F, windows d) below C_H with Delta <= target: smallest, largest, and the runs as text."""
    ok = (F < C_H_eth) & np.isfinite(d) & (d <= target)
    if not ok.any():
        return dict(F_star_eth=np.nan, F_max_eth=np.nan, interval="none")
    edges = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0]))
    txt = ", ".join(f"{F[a]:g}" if a == b - 1 else f"{F[a]:g}–{F[b - 1]:g}" for a, b in zip(edges[::2], edges[1::2]))
    return dict(F_star_eth=float(F[ok][0]), F_max_eth=float(F[ok][-1]), interval=txt)


def md_table(df: pd.DataFrame, fmt="{:,.3g}") -> str:
    """Markdown table; fmt is a format string or a function for float cells."""
    f = fmt if callable(fmt) else fmt.format

    def cell(v):
        if isinstance(v, (bool, np.bool_)):
            return "yes" if v else "no"
        if isinstance(v, (float, np.floating)):
            return "–" if np.isnan(v) else "∞" if np.isinf(v) else f(v)
        if isinstance(v, (int, np.integer)):
            return f"{v:,}"
        return str(v)
    head = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + " --- |" * len(df.columns)]
    return "\n".join(head + ["| " + " | ".join(cell(v) for v in r) + " |" for r in df.itertuples(index=False)]) + "\n"


def fmt_days(x: float, horizon_days: float) -> str:
    """Days to three significant figures, without an exponent; a window capped at the horizon as "≥90"."""
    if np.isinf(x):
        return "∞"
    if x >= horizon_days * (1 - 1e-9):
        return f"≥{horizon_days:g}"
    return np.format_float_positional(x, precision=3, unique=False, fractional=False, trim="-")


def days(blocks):
    return np.asarray(blocks, dtype=float) / BLOCKS_PER_DAY
