"""Honest arrival profiles: when the N_H validators submit their registration (MODEL.md section 6).

Time is in blocks from contract deployment (t_D = 0). Activation is at t_A, the deadline at t_M.
A profile is piecewise uniform: a list of segments, each spreading a share of N_H evenly over
[start, end). Segment boundaries are anchors written as strings:

    "deployment", "activation", "deadline", optionally with an offset, e.g. "deadline-7d",
    "deadline-1d", "activation+12h", "deadline-300b"   (d = days, h = hours, b = blocks)

Profiles are plain dicts, as stored in inputs/scenarios.json:

    {"name": "uniform", "params": {"segments": [
        {"start": "deployment", "end": "activation", "share": 0.5},
        {"start": "activation", "end": "deadline",   "share": 0.5}]}}

Main functions:

    cdf(profile, timeline, t)                   share of N_H registered by block t (vectorised)
    fraction_in_last(profile, timeline, delta)  share registering in the final delta blocks
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from eip8483.constants import BLOCKS_PER_DAY, BLOCKS_PER_HOUR

_UNITS = {"d": BLOCKS_PER_DAY, "h": BLOCKS_PER_HOUR, "b": 1}
_ANCHOR_RE = re.compile(r"^(deployment|activation|deadline)(?:([+-])(\d+(?:\.\d+)?)([dhb]))?$")


@dataclass(frozen=True)
class Timeline:
    """Deployment at block 0, activation at t_A, deadline at t_M (all in blocks)."""

    deploy_to_activation_blocks: int
    activation_to_deadline_blocks: int
    name: str = ""

    @property
    def t_A(self) -> int:
        return self.deploy_to_activation_blocks

    @property
    def t_M(self) -> int:
        return self.deploy_to_activation_blocks + self.activation_to_deadline_blocks

    @classmethod
    def from_days(cls, deploy_to_activation_days: float, activation_to_deadline_days: float, name: str = "") -> "Timeline":
        return cls(
            int(round(deploy_to_activation_days * BLOCKS_PER_DAY)),
            int(round(activation_to_deadline_days * BLOCKS_PER_DAY)),
            name,
        )

    @classmethod
    def from_dict(cls, d: dict) -> "Timeline":
        """Build from a scenarios.json timeline entry."""
        return cls.from_days(d["deploy_to_activation_days"], d["activation_to_deadline_days"], d.get("name", ""))


def anchor_to_block(anchor: str, timeline: Timeline) -> float:
    """Resolve an anchor string such as "deadline-7d" to a block number."""
    m = _ANCHOR_RE.match(anchor.replace(" ", ""))
    if m is None:
        raise ValueError(f"bad anchor {anchor!r}")
    base = {"deployment": 0, "activation": timeline.t_A, "deadline": timeline.t_M}[m.group(1)]
    if m.group(2) is None:
        return float(base)
    off = float(m.group(3)) * _UNITS[m.group(4)]
    return base + off if m.group(2) == "+" else base - off


def segments(profile: dict, timeline: Timeline) -> list[tuple[float, float, float]]:
    """Resolve a profile to [(start_block, end_block, share), ...] and validate it."""
    segs = []
    for s in profile["params"]["segments"]:
        a, b = anchor_to_block(s["start"], timeline), anchor_to_block(s["end"], timeline)
        share = float(s["share"])
        if share < 0:
            raise ValueError(f"negative share in {profile['name']}")
        if share > 0 and not (0 <= a < b <= timeline.t_M):
            raise ValueError(
                f"segment {s} of {profile['name']} resolves to [{a}, {b}), outside [0, {timeline.t_M}] or empty"
            )
        segs.append((a, b, share))
    total = sum(s[2] for s in segs)
    if not np.isclose(total, 1.0, atol=1e-9):
        raise ValueError(f"shares of {profile['name']} sum to {total}, not 1")
    return segs


def cdf(profile: dict, timeline: Timeline, t_blocks_from_deployment) -> np.ndarray | float:
    """Share of N_H that has submitted its registration by block t (0 at deployment, 1 at the deadline)."""
    t = np.asarray(t_blocks_from_deployment, dtype=float)
    out = np.zeros_like(t)
    for a, b, share in segments(profile, timeline):
        if share > 0:
            out += share * np.clip((t - a) / (b - a), 0.0, 1.0)
    out = np.clip(out, 0.0, 1.0)
    return float(out) if out.ndim == 0 else out


def fraction_in_last(profile: dict, timeline: Timeline, delta_blocks) -> np.ndarray | float:
    """Share of N_H registering in the final delta_blocks before the deadline (delta >= 0)."""
    d = np.asarray(delta_blocks, dtype=float)
    if np.any(d < 0):
        raise ValueError("delta_blocks must be non-negative")
    out = 1.0 - np.asarray(cdf(profile, timeline, timeline.t_M - np.minimum(d, timeline.t_M)))
    out = np.clip(out, 0.0, 1.0)
    return float(out) if out.ndim == 0 else out


def expected_misses(profile: dict, timeline: Timeline, delta_blocks, n_h: int) -> np.ndarray | float:
    """MODEL.md section 6: additional misses ~= N_H * P[registration in the last Delta blocks]."""
    return n_h * fraction_in_last(profile, timeline, delta_blocks)
