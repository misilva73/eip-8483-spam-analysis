"""Step 1c: ordinary-demand inputs from the Glamsterdam fee-market analysis.

Reads the published run 20260907T122124Z of the Glamsterdam gas-limit simulator (the simulator
is NOT run): by default the run's release archive, downloaded and checked by scripts/sources.py,
or with --repo a local checkout at the pinned commit. Writes:

- inputs/demand_cases.csv      low / central / high demand cases (MODEL.md 5.1, 7.3)
- inputs/demand_grid.csv       the full 12-cell grid, with the three chosen cells marked
- inputs/demand_anchors.json   E0, S0, P0, N_B, tau_A, tau_H, base-fee floor, H, r_min, r_max
- inputs/tip_distribution.csv  gas-weighted ordinary tip quantiles
- report/figures/s1c_*.png

Usage:
    .venv/bin/python scripts/s1c_glamsterdam_inputs.py [--repo PATH] [--allow-other-commit]

Definitions (also written into the outputs):

- Steady window: simulation positions 3,000-7,199 of every one of the 50 runs per cell,
  the window the published report uses for all settled-period medians. The gas limit is
  200M throughout it (the ramp ends at block 1,234).
- B0: median base fee over all blocks in the steady window (50 runs x 4,200 blocks).
- util_exec, util_state, util_max: medians of block execution gas / G, state gas / G and
  max(execution, state) / G over the same blocks.
- Regime: near_target if 0.45 <= util_max <= 0.55; floor if util_max < 0.45 and
  B0 < 1e-6 gwei (1,000 wei). Anything else is an error, so a new run cannot be silently
  misclassified.
- tau_H: gas-weighted median of the historical effective tip of ordinary transactions.
- tau_A: gas-weighted 1st percentile of strictly positive historical effective tips among
  transactions included in source blocks that had spare room (gas_used < gas target).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from eip8483.constants import D_B, G, T_G, WEI_PER_GWEI  # noqa: E402
from sources import SIM_RUN as RUN, SIM_URL, sim_dir  # noqa: E402

PINNED_COMMIT = "5f520edc39d9fa8f51135bb632a6ffc54bccde84"  # the release tag run-<RUN> points here
SOURCE_RANGE = (25_168_786, 25_319_985)
ANALYSIS_CONFIG_HASH = "0xaf08989bd9afb7230bf74365d93b4f328ae7dc142f83ce863eecabda4679f347"
STEADY_FIRST, STEADY_LAST = 3_000, 7_199  # report: "blocks 3,000-7,199"

# Replay-row slice cached by the simulator (the only cached part of the trace with the run's
# analysis_config_hash and enough blocks to measure tips), and its headers.
TIP_SLICE_TX = "data/cache/tx_gas_results-afeabda3c66ef310.parquet"
TIP_SLICE_HEADERS = "data/cache/block_headers-e2d92d3d6eb84b09.parquet"

# Which grid cells are low / central / high (see MODEL.md section 7).
# Elasticity is held at 0.2, the grid value nearest the central empirical estimate 0.175
# quoted in the Glamsterdam METHODOLOGY (section 6.1); only the demand level moves.
ROLES = {
    "low": (1.0, 0.2),  # 1x is the included-demand lower bound; settles in the floor regime
    "central": (1.5, 0.2),  # middle of the simulator's default level grid (1, 1.5, 2)
    "high": (2.5, 0.2),  # highest level swept; highest settled base fee
}

NEAR_TARGET_BAND = (0.45, 0.55)
FLOOR_B0_MAX_GWEI = 1e-6  # 1,000 wei
QUANTILES = [0.0, 0.01, 0.02, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50,
             0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.98, 0.99, 0.999]
TAU_A_QUANTILE = 0.01


# ---------------------------------------------------------------------------- helpers

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    paths = sorted(path.glob("*.parquet")) if path.is_dir() else [path]
    for p in paths:
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()


def git_head(repo: Path) -> str:
    return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()


def git_dirty_tracked(repo: Path) -> list[str]:
    out = subprocess.check_output(
        ["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=no"], text=True
    )
    return [line for line in out.splitlines() if line.strip()]


def simulator_source(repo: Path | None, allow_other_commit: bool = False) -> tuple[Path, str, str]:
    """(directory laid out like the simulator repo, its commit, where it came from)."""
    if repo is None:
        return sim_dir(), PINNED_COMMIT, SIM_URL
    repo = repo.expanduser().resolve()
    head = git_head(repo)
    if head != PINNED_COMMIT and not allow_other_commit:
        sys.exit(f"{repo} is at {head}, expected {PINNED_COMMIT} (pass --allow-other-commit to override)")
    dirty = git_dirty_tracked(repo)
    if dirty:
        print("WARNING: tracked files modified in the Glamsterdam repo:", dirty)
    return repo, head, str(repo)


def weighted_quantiles(values: np.ndarray, weights: np.ndarray, qs) -> np.ndarray:
    """Inverse CDF: smallest value whose cumulative weight share is >= q."""
    order = np.argsort(values, kind="stable")
    v = np.asarray(values, dtype=np.float64)[order]
    c = np.cumsum(np.asarray(weights, dtype=np.float64)[order])
    c /= c[-1]
    idx = np.searchsorted(c, np.asarray(qs, dtype=np.float64), side="left")
    return v[np.minimum(idx, v.size - 1)]


def effective_tip(is_legacy, max_fee, prio, base_fee) -> np.ndarray:
    """Same rule as glamsterdam sim.metrics.tip_given_legacy_mask, floored at zero."""
    headroom = max_fee - base_fee
    return np.clip(np.where(is_legacy, headroom, np.minimum(prio, headroom)), 0, None)


def adapted_tip(is_legacy, max_fee, prio, anchor_base_fee, base_fee: float) -> np.ndarray:
    """Tip a source transaction pays inside the simulation at simulated base fee `base_fee`.

    Mirrors glamsterdam sim.workload.adapt_bids: dynamic-fee caps are scaled by
    base_fee / anchor, legacy caps are shifted by base_fee - anchor.
    """
    mf = max_fee.astype(np.float64)
    b0 = anchor_base_fee.astype(np.float64)
    scaled = np.rint(mf * base_fee / b0)
    shifted = mf + (base_fee - b0)
    new_cap = np.where(is_legacy, shifted, scaled)
    return effective_tip(is_legacy, new_cap, prio.astype(np.float64), base_fee)


def full_blocks_to_multiply(b0_wei: int, factor: float) -> int:
    """Full blocks (U = G) for the integer EIP-1559 rule to raise b0 by `factor`."""
    b, n, goal = int(b0_wei), 0, b0_wei * factor
    while b < goal:
        b = b + max(1, b * (G - T_G) // T_G // D_B)
        n += 1
    return n


def classify(util_max: float, b0_gwei: float) -> str:
    lo, hi = NEAR_TARGET_BAND
    if lo <= util_max <= hi:
        return "near_target"
    if util_max < lo and b0_gwei < FLOOR_B0_MAX_GWEI:
        return "floor"
    raise ValueError(f"unclassified cell: util_max={util_max:.3f}, B0={b0_gwei:.3g} gwei")


# ---------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", type=Path, help="local glamsterdam-gas-limit-sim checkout (default: the run's release archive)")
    ap.add_argument("--allow-other-commit", action="store_true")
    ap.add_argument("--out", type=Path, default=ROOT / "inputs")
    ap.add_argument("--figures", type=Path, default=ROOT / "report/figures")
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args()
    repo, head, origin = simulator_source(args.repo, args.allow_other_commit)

    run_dir = repo / "output" / RUN
    analysis_dir = repo / "output" / "analysis" / RUN
    manifest = json.loads((run_dir / "manifest.json").read_text())
    cfg, res = manifest["config"], manifest["resolved"]
    assert manifest["completed"] is True
    assert tuple(cfg["source_block_range"]) == SOURCE_RANGE
    assert cfg["analysis_config_hash"] == ANALYSIS_CONFIG_HASH
    assert cfg["glamsterdam_gas_limit"] == G
    assert cfg["simulation_horizon_blocks"] == 7_200

    # --- demand anchors: E0, S0, N_B, P0 --------------------------------------------
    outcomes = pd.read_csv(run_dir / "replay_outcome_summary.csv")
    exec_total = int(outcomes["execution_gas"].sum())
    state_total = int(outcomes["state_gas"].sum())
    ref_gas = float(res["demand_reference_gas"])  # mean over cohorts of sum(exec + state)
    n_b_float = (exec_total + state_total) / ref_gas
    n_b = round(n_b_float)
    assert abs(n_b_float - n_b) < 1e-3, n_b_float
    E0, S0 = exec_total / n_b, state_total / n_b
    P0 = res["demand_anchor_price_wei"] / WEI_PER_GWEI
    P0_tip = res["demand_reference_tip_wei"] / WEI_PER_GWEI

    # --- settled grid from per-step output -------------------------------------------
    cols = ["aggregate_elasticity", "demand_level", "run_index", "simulation_position",
            "base_fee_per_gas", "gas_limit", "block_execution_gas_used", "block_state_gas_used",
            "priority_fees_wei", "sender_gas_used", "demand_price_signal",
            "realized_demand_multiplier", "demand_multiplier_clamped", "base_fee_clamped"]
    per_step = pd.read_parquet(run_dir / "per_step", columns=cols)
    per_step = per_step.rename(columns={"aggregate_elasticity": "epsilon", "demand_level": "L"})

    paths = (per_step.groupby(["L", "epsilon", "simulation_position"])["base_fee_per_gas"]
             .quantile([0.1, 0.5, 0.9]).unstack().reset_index())

    st = per_step[per_step["simulation_position"].between(STEADY_FIRST, STEADY_LAST)].copy()
    assert (st["gas_limit"] == G).all()
    st["u_exec"] = st["block_execution_gas_used"] / G
    st["u_state"] = st["block_state_gas_used"] / G
    st["u_max"] = np.maximum(st["u_exec"], st["u_state"])
    st["above_target"] = st["u_max"] > 0.5
    st["state_binds"] = st["u_state"] > st["u_exec"]
    g = st.groupby(["L", "epsilon"])
    grid = pd.DataFrame({
        "B0_wei": g["base_fee_per_gas"].median(),
        "B0_p10_wei": g["base_fee_per_gas"].quantile(0.1),
        "B0_p90_wei": g["base_fee_per_gas"].quantile(0.9),
        "util_exec": g["u_exec"].median(),
        "util_state": g["u_state"].median(),
        "util_max": g["u_max"].median(),
        "util_max_mean": g["u_max"].mean(),
        "share_blocks_above_target": g["above_target"].mean(),
        "share_blocks_state_binds": g["state_binds"].mean(),
        "mean_tip_sim_gwei": g["priority_fees_wei"].sum() / g["sender_gas_used"].sum() / WEI_PER_GWEI,
        "price_signal_gwei": g["demand_price_signal"].median() / WEI_PER_GWEI,
        "demand_multiplier": g["realized_demand_multiplier"].median(),
        "multiplier_clamped_share": g["demand_multiplier_clamped"].mean(),
        "base_fee_clamped_share": g["base_fee_clamped"].mean(),
        "n_blocks": g.size(),
    }).reset_index()
    assert (grid["multiplier_clamped_share"] == 0).all() and (grid["base_fee_clamped_share"] == 0).all()
    grid["B0_gwei"] = grid["B0_wei"] / WEI_PER_GWEI
    grid["B0_p10_gwei"] = grid["B0_p10_wei"] / WEI_PER_GWEI
    grid["B0_p90_gwei"] = grid["B0_p90_wei"] / WEI_PER_GWEI
    grid["regime"] = [classify(u, b) for u, b in zip(grid["util_max"], grid["B0_gwei"])]
    grid["full_blocks_to_10x_B0"] = [full_blocks_to_multiply(max(1, int(b)), 10) for b in grid["B0_wei"]]
    grid["cell"] = [f"e{e:g}_d{l:g}_p16" for e, l in zip(grid["epsilon"], grid["L"])]
    grid["case"] = ""
    for role, (L, eps) in ROLES.items():
        m = (grid["L"] == L) & (grid["epsilon"] == eps)
        assert m.sum() == 1
        grid.loc[m, "case"] = role

    # Cross-check against the published 20,000-block sample the report's table used.
    pub = pd.read_parquet(analysis_dir / "steady_3000_7200.parquet")
    pub_med = pub.groupby(["demand_level", "elasticity"])["base_fee_gwei"].median()
    grid["B0_published_sample_gwei"] = [pub_med.loc[(l, e)] for l, e in zip(grid["L"], grid["epsilon"])]
    rel = np.abs(np.log(grid["B0_gwei"] / grid["B0_published_sample_gwei"]))
    assert (rel < 0.15).all(), grid[["cell", "B0_gwei", "B0_published_sample_gwei"]]

    # --- tips from the cached slice of the source trace ------------------------------
    prov = json.loads((repo / TIP_SLICE_TX.replace(".parquet", ".provenance.json")).read_text())
    assert prov["analysis_config_hash"] == ANALYSIS_CONFIG_HASH and prov["schedule_name"] == cfg["schedule_name"]
    lo_b, hi_b = prov["observed_block_range"]
    assert SOURCE_RANGE[0] <= lo_b and hi_b <= SOURCE_RANGE[1]
    tx = pd.read_parquet(repo / TIP_SLICE_TX, columns=[
        "block_number", "tx_type", "max_fee_per_gas", "max_priority_fee_per_gas",
        "schedule_gas_used", "execution_gas", "state_gas"])
    hdr = pd.read_parquet(repo / TIP_SLICE_HEADERS).drop_duplicates("block_number").set_index("block_number")
    b_hist = hdr["base_fee_per_gas"].reindex(tx["block_number"]).to_numpy()
    assert not np.isnan(b_hist.astype(float)).any()
    spare = (hdr["gas_used"] < hdr["gas_limit"] // 2).reindex(tx["block_number"]).to_numpy()
    legacy = tx["tx_type"].isin([0, 1]).to_numpy()
    mf = tx["max_fee_per_gas"].to_numpy()
    pr = tx["max_priority_fee_per_gas"].to_numpy()
    w = tx["schedule_gas_used"].to_numpy().astype(np.float64)  # same weight as P0 in the sim
    tip_hist = effective_tip(legacy, mf, pr, b_hist).astype(np.float64)

    slice_mean_tip = float((tip_hist * w).sum() / w.sum()) / WEI_PER_GWEI
    slice_mean_price = float(((tip_hist + b_hist) * w).sum() / w.sum()) / WEI_PER_GWEI
    n_slice_blocks = int(tx["block_number"].nunique())
    tau_H = float(weighted_quantiles(tip_hist, w, [0.5])[0]) / WEI_PER_GWEI
    pos_spare = (tip_hist > 0) & spare
    tau_A = float(weighted_quantiles(tip_hist[pos_spare], w[pos_spare], [TAU_A_QUANTILE])[0]) / WEI_PER_GWEI
    zero_tip_gas_share = float(w[tip_hist == 0].sum() / w.sum())
    min_tip_spare_blocks = (pd.Series(tip_hist[spare]).groupby(tx["block_number"].to_numpy()[spare]).min())
    mode_tip = pd.Series(w).groupby(tip_hist).sum().idxmax() / WEI_PER_GWEI
    mode_tip_share = float(pd.Series(w).groupby(tip_hist).sum().max() / w.sum())

    tipq = pd.DataFrame({"quantile": QUANTILES,
                         "tip_gwei": weighted_quantiles(tip_hist, w, QUANTILES) / WEI_PER_GWEI})

    # Tips as the simulation itself would pay them at each case's settled base fee.
    grid["tau_H_sim_gwei"] = np.nan
    grid["mean_tip_reconstructed_gwei"] = np.nan
    for i, row in grid.iterrows():
        t_sim = adapted_tip(legacy, mf, pr, b_hist, float(row["B0_wei"]))
        grid.loc[i, "tau_H_sim_gwei"] = weighted_quantiles(t_sim, w, [0.5])[0] / WEI_PER_GWEI
        grid.loc[i, "mean_tip_reconstructed_gwei"] = (t_sim * w).sum() / w.sum() / WEI_PER_GWEI
        if row["case"]:
            tipq[f"tip_gwei_sim_{row['case']}"] = weighted_quantiles(t_sim, w, QUANTILES) / WEI_PER_GWEI

    # --- write outputs ----------------------------------------------------------------
    args.out.mkdir(parents=True, exist_ok=True)
    src_cases = (f"glamsterdam-gas-limit-sim@{PINNED_COMMIT[:12]} output/{RUN}/per_step "
                 f"(positions {STEADY_FIRST}-{STEADY_LAST}, all 50 runs): median base_fee_per_gas, "
                 f"block_execution_gas_used/G, block_state_gas_used/G, max of the two /G")
    keep = ["case", "L", "epsilon", "regime", "B0_gwei", "util_exec", "util_state", "util_max",
            "B0_p10_gwei", "B0_p90_gwei", "share_blocks_above_target", "share_blocks_state_binds",
            "price_signal_gwei", "demand_multiplier", "mean_tip_sim_gwei", "tau_H_sim_gwei",
            "full_blocks_to_10x_B0", "B0_published_sample_gwei", "cell"]
    grid_out = grid[keep].copy()
    grid_out["source"] = src_cases
    order = {"low": 0, "central": 1, "high": 2}
    cases = grid_out[grid_out["case"] != ""].sort_values("case", key=lambda s: s.map(order))
    float_fmt = "%.6g"
    cases.to_csv(args.out / "demand_cases.csv", index=False, float_format=float_fmt)
    grid_out.sort_values(["L", "epsilon"]).to_csv(args.out / "demand_grid.csv", index=False, float_format=float_fmt)

    tipq.to_csv(args.out / "tip_distribution.csv", index=False, float_format=float_fmt)

    files = {
        "manifest": run_dir / "manifest.json",
        "replay_outcome_summary": run_dir / "replay_outcome_summary.csv",
        "per_step": run_dir / "per_step",
        "steady_sample": analysis_dir / "steady_3000_7200.parquet",
        "tip_slice_tx": repo / TIP_SLICE_TX,
        "tip_slice_headers": repo / TIP_SLICE_HEADERS,
    }
    anchors = {
        "E0": E0,
        "S0": S0,
        "P0_gwei": P0,
        "N_B": n_b,
        "tau_A_gwei": tau_A,
        "tau_H_gwei": tau_H,
        "base_fee_floor_gwei": 1 / WEI_PER_GWEI,
        "H_blocks": cfg["price_ema_blocks"],
        "r_min": cfg["demand_multiplier_bounds"][0],
        "r_max": cfg["demand_multiplier_bounds"][1],
        "P0_tip_gwei": P0_tip,
        "P0_base_fee_gwei": P0 - P0_tip,
        "starting_base_fee_gwei": res["starting_base_fee_wei"] / WEI_PER_GWEI,
        "demand_multiplier_at_target": float(grid.loc[grid["regime"] == "near_target", "demand_multiplier"].median()),
        "definitions": {
            "E0, S0": "trace totals of execution_gas = max(total - state, calldata floor) and state_gas over all replay rows (replay_outcome_summary.csv, all outcomes), divided by N_B. Units: gas per source block, Glamsterdam (amsterdam) schedule, pre-refund.",
            "N_B": "number of non-empty source blocks (cohorts) = (sum exec + sum state) / manifest resolved.demand_reference_gas; the block range has 151,200 numbers, 56 contribute no rows.",
            "P0_gwei": "manifest resolved.demand_anchor_price_wei: gas-weighted (schedule_gas_used) mean of historical base fee + realised tip over the whole trace.",
            "tau_H_gwei": "gas-weighted (schedule_gas_used) median of the historical effective tip, min(max_priority_fee, max_fee - base_fee) or gas_price - base_fee for legacy, over the cached trace slice.",
            "tau_A_gwei": "gas-weighted 1st percentile of strictly positive historical effective tips among transactions in source blocks with gas_used < gas_limit/2 (spare room), cached trace slice. Zero-tip transactions are excluded: they are presumably paid out of band (bundles, builder transactions), which a spam attacker cannot rely on.",
            "base_fee_floor_gwei": "MIN_BASE_FEE = 1 wei in glamsterdam config.py. The integer EIP-1559 decrement floor(B (T-U) / T / 8) is zero once B < 8T/(T-U), so the settled floor-regime base fee sticks at 13-25 wei, not 1 wei; use B0 from demand_cases.csv, not this value, as the starting base fee.",
            "H_blocks, r_min, r_max": "manifest config.price_ema_blocks and config.demand_multiplier_bounds.",
            "demand_multiplier_at_target": "median realised demand multiplier in near-target cells: the quantity, in units of E0+S0, that fills the 100M target under this mix (report: about 2.54).",
        },
        "tau_sensitivity_gwei": {
            "tau_A_literal_minimum": 0.0,
            "zero_tip_gas_share": zero_tip_gas_share,
            "median_per_block_min_tip_in_spare_blocks": float(min_tip_spare_blocks.median()) / WEI_PER_GWEI,
            "most_common_tip": mode_tip,
            "most_common_tip_gas_share": mode_tip_share,
            "tip_p05_all": float(weighted_quantiles(tip_hist, w, [0.05])[0]) / WEI_PER_GWEI,
        },
        "tip_slice_check": {
            "blocks": n_slice_blocks,
            "block_range": [lo_b, hi_b],
            "timestamps_utc": [prov["block_timestamp_coverage"]["min"], prov["block_timestamp_coverage"]["max"]],
            "share_of_trace_blocks": n_slice_blocks / n_b,
            "slice_mean_tip_gwei": slice_mean_tip,
            "trace_mean_tip_gwei": P0_tip,
            "slice_mean_price_gwei": slice_mean_price,
            "trace_mean_price_gwei": P0,
            "slice_E0": float(tx["execution_gas"].sum() / n_slice_blocks),
            "slice_S0": float(tx["state_gas"].sum() / n_slice_blocks),
        },
        "provenance": {
            "source": "Glamsterdam gas-limit simulation, run " + RUN + " (https://ethresear.ch/t/from-60m-to-200m-simulating-glamsterdam-s-fee-market/25957)",
            "origin": origin,
            "commit": head,
            "commit_pinned": PINNED_COMMIT,
            "run": RUN,
            "source_block_range": list(SOURCE_RANGE),
            "analysis_config_hash": ANALYSIS_CONFIG_HASH,
            "schedule_name": cfg["schedule_name"],
            "steady_window_positions": [STEADY_FIRST, STEADY_LAST],
            "input_sha256": {k: sha256(p) for k, p in files.items()},
            "input_paths": {k: str(p.relative_to(repo)) for k, p in files.items()},
            "tip_slice_note": "Only 3,999 of the trace's 151,144 source blocks are in the simulator's cache (one ~13 h window on 2026-06-12); tips come from that slice. The full trace needs ClickHouse access and was not fetched.",
            "script": "scripts/s1c_glamsterdam_inputs.py",
            "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }
    (args.out / "demand_anchors.json").write_text(json.dumps(anchors, indent=2) + "\n")

    # --- figures -----------------------------------------------------------------------
    if not args.no_figures:
        make_figures(grid, paths, args.figures, res["starting_base_fee_wei"])

    pd.set_option("display.width", 220)
    print(grid[["case", "L", "epsilon", "regime", "B0_gwei", "B0_published_sample_gwei", "util_exec",
                "util_state", "util_max", "mean_tip_sim_gwei", "mean_tip_reconstructed_gwei",
                "tau_H_sim_gwei", "full_blocks_to_10x_B0"]].to_string(index=False))
    print(json.dumps({k: v for k, v in anchors.items() if k not in ("provenance", "definitions")}, indent=1))


def make_figures(grid: pd.DataFrame, paths: pd.DataFrame, fig_dir: Path, start_fee_wei: int) -> None:
    os.environ.setdefault("MPLCONFIGDIR", os.environ.get("TMPDIR", "/tmp"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns

    sns.set_theme(style="whitegrid", context="notebook")
    fig_dir.mkdir(parents=True, exist_ok=True)

    # B0 across the grid
    fig, ax = plt.subplots(figsize=(7, 4.2))
    d = grid.assign(elasticity=grid["epsilon"].map(lambda e: f"{e:g}"))
    sns.lineplot(data=d, x="L", y="B0_gwei", hue="elasticity", marker="o", ax=ax, palette="viridis")
    for _, r in grid[grid["case"] != ""].iterrows():
        ax.scatter(r["L"], r["B0_gwei"], s=220, facecolors="none", edgecolors="black", linewidths=1.5, zorder=5)
        ax.annotate(r["case"], (r["L"], r["B0_gwei"]), textcoords="offset points", xytext=(8, -14))
    ax.axhline(start_fee_wei / WEI_PER_GWEI, ls="--", c="grey", lw=1)
    ax.text(1.0, start_fee_wei / WEI_PER_GWEI * 1.4, "starting base fee", color="grey", fontsize=9)
    ax.axhspan(1e-9, FLOOR_B0_MAX_GWEI, color="tab:red", alpha=0.08)
    ax.text(2.0, 3e-9, "floor regime (base fee stuck at tens of wei)", color="tab:red", fontsize=9)
    ax.set_yscale("log")
    ax.set_ylim(1e-9, 2)
    ax.set_xticks([1.0, 1.5, 2.0, 2.5])
    ax.set_xlabel("demand level L (multiple of trace-average gas at P0)")
    ax.set_ylabel("settled median base fee B0 (gwei)")
    ax.set_title("Settled base fee at 200M, blocks 3,000-7,199")
    fig.tight_layout()
    fig.savefig(fig_dir / "s1c_b0_by_case.png", dpi=150)
    plt.close(fig)

    # Base-fee paths of the three cases
    fig, ax = plt.subplots(figsize=(7, 4.2))
    colors = dict(zip(["low", "central", "high"], sns.color_palette("deep", 3)))
    for role, (L, eps) in ROLES.items():
        p = paths[(paths["L"] == L) & (paths["epsilon"] == eps)]
        x = p["simulation_position"]
        ax.plot(x, p[0.5] / WEI_PER_GWEI, color=colors[role], lw=1, label=f"{role} (L={L:g}, eps={eps:g})")
        ax.fill_between(x, p[0.1] / WEI_PER_GWEI, p[0.9] / WEI_PER_GWEI, color=colors[role], alpha=0.2, lw=0)
    ax.axvspan(STEADY_FIRST, STEADY_LAST, color="grey", alpha=0.08)
    ax.axvline(1234, ls=":", c="grey", lw=1)
    ax.text(1260, 3e-9, "200M reached", color="grey", fontsize=9)
    ax.text(STEADY_FIRST + 60, 3e-9, "steady window", color="grey", fontsize=9)
    ax.set_yscale("log")
    ax.set_xlabel("simulated block")
    ax.set_ylabel("base fee (gwei)")
    ax.set_title("Base-fee path of the three cases (median, p10-p90 over 50 runs)")
    ax.legend(fontsize=9, loc="upper right")
    fig.tight_layout()
    fig.savefig(fig_dir / "s1c_base_fee_paths.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
