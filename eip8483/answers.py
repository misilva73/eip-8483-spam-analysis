"""Step 5: turn exposure windows into answers (PLAN.md step 5, MODEL.md section 6).

Inputs are the per-scenario windows from step 3 (results/s3_*.csv) or, when present, the
refined windows from step 4 (results/s4_*.csv, same rows plus *_refined columns).

Main functions:

    load_windows(results_dir, kind)        windows table, preferring s4 refined values; returns (df, source)
    add_misses(df, profiles, timelines, n_h_values)
                                           extra deadline misses N_H * share registering in the last Delta blocks
    honest_gas(inp)                        honest gas per registration by policy, before and after activation
    honest_cost_no_attack(inp, profiles)   cost per registration and total honest cost per policy, no attack
    feasible_fees(sub, target_blocks, C_H_eth)
                                           Q3 for one scenario: feasible grid fees, F*, interval, blocking attack
    fee_selection(fg, inp, gas_avg)        Q3 over the whole fee grid
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from eip8483 import arrivals
from eip8483.attacks import dyn_fee
from eip8483.constants import BLOCKS_PER_HOUR, F_PRE_WEI, WEI_PER_ETH
from eip8483.inputs import TX_VALUE_COST, Inputs

# columns the step 4 refinement replaces, and the refined column that replaces each
REFINED = {
    "delta_blocks": "delta_blocks_refined",
    "delta_hours": "delta_hours_refined",
    "setting_attack": "setting_attack_refined",
    "cost_burn_eth": "cost_burn_eth_refined",
    "cost_tips_eth": "cost_tips_eth_refined",
    "cost_fees_eth": "cost_fees_eth_refined",
}
S3_REGEN = "MPLCONFIGDIR=$TMPDIR/mpl .venv/bin/python scripts/s3_bounds.py"
POLICY_LABEL = {"gas_only": "gas-only", "constant": "constant 0.0005 ETH", "eip8483": "EIP-8483"}
ATTACK_LABEL = {"burst": "deadline burst", "lockout_base_fee": "base-fee lockout", "lockout_dynamic_fee": "dynamic-fee lockout",
                "pre_activation": "pre-activation backlog", "none": "none", "priced_out": "fee alone prices out honest validators"}
ATTACK_LETTER = {"burst": "b", "lockout_base_fee": "L", "lockout_dynamic_fee": "D", "pre_activation": "P", "none": "-"}


def _warn(msg: str) -> None:
    print(f"WARNING: {msg}", file=sys.stderr)


# ---------------------------------------------------------------- loading

def load_windows(results_dir: str | Path, kind: str = "exposure", warn=_warn) -> tuple[pd.DataFrame, str]:
    """Load the windows table `kind` ("exposure" or "fee_grid").

    Prefers results/s4_<kind>.csv and its refined columns, which then replace delta_blocks,
    delta_hours, setting_attack and the cost split (the step 3 values are kept as *_formula).
    Falls back to results/s3_<kind>.csv with a printed warning. Adds:
      source                's4' or 's3'
      delta_lock_base_used  block-model base-fee lockout if available, else the formula floor
      delta_lock_dyn_used   same for the dynamic-fee lockout
      delta_burst_used      step 4 burst incl. the burst's own price-out (delta_burst_refined) if available, else the formula
      refined, close_call   from s4; False / NaN on s3
    """
    d = Path(results_dir)
    s4, s3 = d / f"s4_{kind}.csv", d / f"s3_{kind}.csv"
    df, source = None, None
    if s4.exists():
        df = pd.read_csv(s4)
        missing = [c for c in REFINED.values() if c not in df.columns]
        if missing:
            warn(f"{s4} lacks refined columns {missing}; falling back to {s3} (step 3 formula windows)")
            df = None
        else:
            source = "s4"
    elif s3.exists():
        warn(f"{s4} not found; using {s3} (step 3 formula windows, not refined by the block model)")
    if df is None:
        if not s3.exists():
            raise FileNotFoundError(f"neither {s4} nor {s3} exists; regenerate step 3 with: {S3_REGEN}")
        df = pd.read_csv(s3)
        source = "s3"
    for base, ref in REFINED.items():
        df[f"{base}_formula"] = df[base]
        if source == "s4":
            df[base] = df[ref].where(df[ref].notna(), df[base])
    for comp, model in (("delta_lock_base", "delta_lock_base_model"), ("delta_lock_dyn", "delta_lock_dyn_model"),
                        ("delta_burst", "delta_burst_refined")):
        if comp not in df.columns:
            continue
        if model in df.columns:
            df[f"{comp}_used"] = df[model].where(df[model].notna(), df[comp])
        else:
            df[f"{comp}_used"] = df[comp]
    if "refined" not in df.columns:
        df["refined"] = False
    if "close_call" not in df.columns:
        df["close_call"] = np.nan
    df["source"] = source
    return df, source


def load_profiles(inputs_dir: str | Path) -> list[dict]:
    """Arrival profiles from scenarios.json (piecewise uniform, see arrivals.py)."""
    sc = json.loads((Path(inputs_dir) / "scenarios.json").read_text())
    return sc["arrival_profiles"]


def n_h_values(inputs_dir: str | Path) -> list[int]:
    """Central N_H first, then the other values in N_H_range."""
    sc = json.loads((Path(inputs_dir) / "scenarios.json").read_text())
    out = [int(sc["N_H"])]
    for v in sc.get("N_H_range", {}).values():
        if int(v) not in out:
            out.append(int(v))
    return out


def arrival_timeline(tl) -> arrivals.Timeline:
    """inputs.Timeline (days) -> arrivals.Timeline (blocks)."""
    return arrivals.Timeline.from_days(tl.pre_days, tl.post_days, tl.name)


# ---------------------------------------------------------------- Q1 / Q2: misses

def misses(delta_blocks, profile: dict, timeline: arrivals.Timeline, n_h: int):
    """Extra deadline misses: N_H times the share registering in the final Delta blocks (MODEL.md section 6).

    An infinite Delta (honest validators priced out) counts everyone still to register: the whole
    post-deployment population, capped by the profile at N_H.
    """
    d = np.asarray(delta_blocks, dtype=float)
    d = np.where(np.isfinite(d), np.maximum(d, 0.0), timeline.t_M)
    return arrivals.expected_misses(profile, timeline, d, n_h)


def add_misses(df: pd.DataFrame, profiles: list[dict], timelines: dict[str, arrivals.Timeline],
               n_h_list: list[int]) -> pd.DataFrame:
    """Add misses_<profile>_<N_H> and share_<profile> columns, using each row's timeline and delta_blocks."""
    out = df.copy()
    for p in profiles:
        share = np.full(len(out), np.nan)
        for name, tl in timelines.items():
            m = (out["timeline"] == name).to_numpy()
            if m.any():
                share[m] = misses(out.loc[m, "delta_blocks"].to_numpy(), p, tl, 1)
        out[f"share_{p['name']}"] = share
        for n in n_h_list:
            out[f"misses_{p['name']}_{n}"] = share * n
    return out


# ---------------------------------------------------------------- Q2: honest cost

def honest_gas(inp: Inputs) -> pd.DataFrame:
    """Honest gas per registration under each policy's bytecode.

    pre: new slots, before activation. post: reused slots after the first queue reset (the step 3
    convention). post_first_empty: a registration that is first in its block with an empty queue,
    which pays the extra state gas for the reset slots (count and tail under EIP-8483, tail only
    under the constant-fee and gas-only bytecodes). With about 0.8 honest registrations per block
    after activation, most honest registrations are in this case.
    """
    gas = json.loads((Path(inp.source_dir) / "registration_gas.json").read_text())
    new_8483 = int(gas["cases"]["new_slots"]["g_R"])
    cn = gas["constant_fee_contract"]["new_slots"]
    new_const = int(cn["g_R"])
    f_go = int(gas["gas_only_policy"]["f_R"])
    new_go = int(cn["s_R"]) + max(int(cn["exec_gas_raw"]) - TX_VALUE_COST, f_go)
    rows = []
    for pol, g_new, extra in (("gas_only", new_go, inp.tail_extra_const.g), ("constant", new_const, inp.tail_extra_const.g),
                              ("eip8483", new_8483, inp.first_extra_empty.g)):
        g_post = inp.honest_reused_by_policy[pol].g
        rows.append(dict(policy=pol, gas_pre=g_new, gas_post=g_post, gas_post_first_empty=g_post + extra))
    return pd.DataFrame(rows)


def policy_fees_wei(inp: Inputs, policy: str, F_const_eth: float | None = None) -> tuple[int, int]:
    """(fee before activation, fee after activation with an empty queue) in wei."""
    if policy == "gas_only":
        return 0, 0
    if policy == "constant":
        f = int(round((inp.F_ref_eth if F_const_eth is None else F_const_eth) * WEI_PER_ETH))
        return f, f
    if policy == "eip8483":
        return F_PRE_WEI, dyn_fee(0)
    raise ValueError(policy)


def total_cost(n_h: int, share_pre: float, cost_pre: float, cost_post: float) -> float:
    """Total honest cost: N_H times the profile-weighted cost per registration."""
    return n_h * (share_pre * cost_pre + (1.0 - share_pre) * cost_post)


def honest_cost_no_attack(inp: Inputs, profiles: list[dict], n_h_list: list[int]) -> pd.DataFrame:
    """Cost per registration and total honest cost per policy, demand case, timeline and profile, without an attack.

    Gas is priced at the demand case's settled base fee B0 plus the honest tip tau_H.
    """
    hg = honest_gas(inp).set_index("policy")
    rows = []
    for pol in ("gas_only", "constant", "eip8483"):
        F_pre, F_post = policy_fees_wei(inp, pol)
        for dn, dc in inp.demand_cases.items():
            price = dc.B0_wei + inp.tau_H_wei
            gas_pre = hg.loc[pol, "gas_pre"] * price
            gas_post = hg.loc[pol, "gas_post"] * price
            gas_post_x = hg.loc[pol, "gas_post_first_empty"] * price
            for tl in inp.timelines:
                atl = arrival_timeline(tl)
                for p in profiles:
                    share_pre = float(arrivals.cdf(p, atl, atl.t_A))
                    row = dict(policy=pol, demand=dn, timeline=tl.name, profile=p["name"], share_pre=share_pre,
                               price_gwei=price / 1e9, fee_pre_eth=F_pre / WEI_PER_ETH, fee_post_eth=F_post / WEI_PER_ETH,
                               gas_pre_eth=gas_pre / WEI_PER_ETH, gas_post_eth=gas_post / WEI_PER_ETH,
                               gas_post_first_empty_eth=gas_post_x / WEI_PER_ETH,
                               cost_pre_eth=(gas_pre + F_pre) / WEI_PER_ETH, cost_post_eth=(gas_post + F_post) / WEI_PER_ETH)
                    row["cost_avg_eth"] = share_pre * row["cost_pre_eth"] + (1 - share_pre) * row["cost_post_eth"]
                    row["gas_avg_eth"] = share_pre * row["gas_pre_eth"] + (1 - share_pre) * row["gas_post_eth"]
                    for n in n_h_list:
                        row[f"total_fees_eth_{n}"] = total_cost(n, share_pre, row["fee_pre_eth"], row["fee_post_eth"])
                        row[f"total_gas_eth_{n}"] = total_cost(n, share_pre, row["gas_pre_eth"], row["gas_post_eth"])
                        row[f"total_cost_eth_{n}"] = total_cost(n, share_pre, row["cost_pre_eth"], row["cost_post_eth"])
                    rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- Q3: fee selection

def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Index runs [(i0, i1), ...] where mask is True (inclusive)."""
    runs, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        if not v and start is not None:
            runs.append((start, i - 1)); start = None
    if start is not None:
        runs.append((start, len(mask) - 1))
    return runs


def fmt_fee(f: float) -> str:
    return "0" if f == 0 else f"{f:g}"


def feasible_fees(sub: pd.DataFrame, target_blocks: float, C_H_eth: float) -> dict:
    """Q3 for one scenario (one C_H, demand, timeline, W_p): rows = the fee grid.

    A fee is admissible if it is below C_H and does not price honest validators out without an
    attack (finite window). It is feasible if it is admissible and Delta(W_p; F) <= Delta*.
    Returns F* (smallest feasible), F_max, whether the feasible set is one contiguous run of the
    grid, the interval text, and, when no fee is feasible, the attack that blocks it.
    """
    s = sub.sort_values("F_const_eth").reset_index(drop=True)
    F = s["F_const_eth"].to_numpy(dtype=float)
    d = s["delta_blocks"].to_numpy(dtype=float)
    status = s["lock_base_status"].astype(str).to_numpy() if "lock_base_status" in s else np.array([""] * len(s))
    admissible = (F < C_H_eth) & np.isfinite(d) & (status != "priced_out_without_attack")
    feasible = admissible & (d <= target_blocks)
    lb0 = s.loc[F == 0, "delta_lock_base_used"] if (F == 0).any() else pd.Series(dtype=float)
    base_exceeds_F0 = bool(len(lb0) and lb0.iloc[0] > target_blocks)
    out = dict(n_grid=len(s), n_admissible=int(admissible.sum()), n_feasible=int(feasible.sum()),
               base_lock_exceeds_at_F0=base_exceeds_F0, delta_at_F0_blocks=float(d[F == 0][0]) if (F == 0).any() else np.nan)
    if feasible.any():
        runs = _runs(feasible)
        idx = np.flatnonzero(feasible)
        nxt = idx[-1] + 1
        upper = "grid_end" if nxt >= len(F) else ("target" if admissible[nxt] else "priced_out")
        out.update(F_star_eth=float(F[idx[0]]), F_max_eth=float(F[idx[-1]]), contiguous=len(runs) == 1, upper_limit_by=upper,
                   interval=", ".join(fmt_fee(F[a]) if a == b else f"{fmt_fee(F[a])}–{fmt_fee(F[b])}" for a, b in runs),
                   delta_at_F_star_blocks=float(d[idx[0]]), set_by_at_F_star=str(s.loc[idx[0], "setting_attack"]),
                   blocking_attack="", min_delta_blocks=float(np.min(d[admissible])))
    else:
        if not admissible.any():
            block = "priced_out"
        elif base_exceeds_F0:
            block = "lockout_base_fee"
        else:
            block = str(s.loc[np.flatnonzero(admissible)[np.argmin(d[admissible])], "setting_attack"])
        out.update(F_star_eth=np.nan, F_max_eth=np.nan, contiguous=False, interval="none", upper_limit_by="",
                   delta_at_F_star_blocks=np.nan, set_by_at_F_star="", blocking_attack=block,
                   min_delta_blocks=float(np.min(d[admissible])) if admissible.any() else np.inf)
    return out


def fee_selection(fg: pd.DataFrame, inp: Inputs, gas_avg: dict, n_h: int) -> pd.DataFrame:
    """Q3 over every W_p, Delta*, C_H, demand case and timeline in the fee grid.

    gas_avg[(demand, timeline)] is the honest gas cost per registration (ETH) under the constant-fee
    bytecode, averaged over the central arrival profile. Total honest cost at F* is
    N_H (F* + gas_avg); the reference is N_H (F_ref + gas_avg).
    """
    rows = []
    keys = ["C_H", "C_H_eth", "demand", "timeline", "W_eth"]
    for k, sub in fg.groupby(keys, sort=False):
        kd = dict(zip(keys, k))
        g = gas_avg[(kd["demand"], kd["timeline"])]
        for tname, tb in inp.targets_blocks.items():
            r = feasible_fees(sub, tb, kd["C_H_eth"])
            r.update(kd, target=tname, target_blocks=tb, gas_avg_eth=g)
            r["total_cost_at_F_star_eth"] = n_h * (r["F_star_eth"] + g)
            r["total_fees_at_F_star_eth"] = n_h * r["F_star_eth"]
            r["total_cost_ref_eth"] = n_h * (inp.F_ref_eth + g)
            r["total_fees_at_F_max_eth"] = n_h * r["F_max_eth"]
            r["cost_vs_ref"] = r["total_cost_at_F_star_eth"] / r["total_cost_ref_eth"]
            r["ref_feasible"] = bool(np.isfinite(r["F_star_eth"]) and r["F_star_eth"] <= inp.F_ref_eth <= r["F_max_eth"]
                                     and _fee_feasible(sub, inp.F_ref_eth, tb, kd["C_H_eth"]))
            rows.append(r)
    cols = keys + ["target", "target_blocks", "F_star_eth", "F_max_eth", "interval", "upper_limit_by", "contiguous", "n_feasible",
                   "n_admissible", "n_grid", "blocking_attack", "base_lock_exceeds_at_F0", "delta_at_F0_blocks",
                   "delta_at_F_star_blocks", "set_by_at_F_star", "min_delta_blocks", "ref_feasible", "gas_avg_eth",
                   "total_fees_at_F_star_eth", "total_cost_at_F_star_eth", "total_cost_ref_eth", "cost_vs_ref",
            "total_fees_at_F_max_eth"]
    return pd.DataFrame(rows)[cols]


def _fee_feasible(sub: pd.DataFrame, F: float, target_blocks: float, C_H_eth: float) -> bool:
    r = sub[np.isclose(sub["F_const_eth"], F, rtol=0, atol=1e-15)]
    if r.empty:
        return False
    r = r.iloc[0]
    return bool(F < C_H_eth and np.isfinite(r["delta_blocks"]) and r["lock_base_status"] != "priced_out_without_attack"
                and r["delta_blocks"] <= target_blocks)


# ---------------------------------------------------------------- formatting

def md_table(df: pd.DataFrame, floatfmt: str = "{:,.3g}") -> str:
    def fmt(v):
        if isinstance(v, (bool, np.bool_)):
            return "yes" if v else "no"
        if isinstance(v, (float, np.floating)):
            if np.isnan(v):
                return "–"
            if np.isinf(v):
                return "∞"
            return floatfmt.format(v)
        if isinstance(v, (int, np.integer)):
            return f"{v:,}"
        return str(v)
    lines = ["| " + " | ".join(map(str, df.columns)) + " |", "| " + " | ".join("---" for _ in df.columns) + " |"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(fmt(v) for v in r.values) + " |")
    return "\n".join(lines) + "\n"


def hours(blocks: float) -> float:
    return blocks / BLOCKS_PER_HOUR
