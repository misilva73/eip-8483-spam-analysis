"""Step 4 sensitivity: refined lockout windows and the constant-fee verdicts (question 3) against the
price elasticity of ordinary demand and the demand floor r_min.

Variants at the central demand level L = 1.5:
- eps = 0.1 and 0.3: calibrated by Glamsterdam (inputs/demand_grid.csv); each gets its own warm-up
  from the simulator's start and its own settled B0 and regime (eps = 0.1 is in the floor regime).
- eps = 0.2: the main case.
- eps = 0.5 and 1.0: stress cases with no Glamsterdam calibration. They start from the eps = 0.2
  settled state, with the demand curve pivoted through that state: P0' = Pbar_s (m_s / L)^(1/eps),
  so the settled state stays a steady state and only the response to a price change differs.
- r_min = 0.01 instead of 0.05, at eps = 0.2 and 1.0.

Writes results/s4_elasticity.csv, results/s4_elasticity_q3.csv, report/tables/s4_elasticity.md and
report/figures/s4_elasticity.png. Reuses the run functions of scripts/s4_refine.py.

    .venv/bin/python scripts/s4_elasticity.py [--no-figures]
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from eip8483 import block_model as BM  # noqa: E402
from eip8483 import window as Wn  # noqa: E402
from eip8483.constants import BLOCKS_PER_DAY, BLOCKS_PER_HOUR  # noqa: E402
from eip8483.inputs import DemandCase, eth_to_wei, gwei_to_wei, load_inputs  # noqa: E402
from s3_bounds import write_table  # noqa: E402
from s4_refine import POLICY_LABEL, b_need, base_lock_run, burst_path, dyn_lock_run, refine_table  # noqa: E402

CASE = "central"
W_ROWS = (1000, 5000)
W_Q3 = (500, 1000, 3000, 4000, 5000)
C_H_ROWS = ("low", "central")
VARIANTS = [  # (label, eps, r_min, calibrated)
    ("ε = 0.1 (calibrated)", 0.1, 0.05, True),
    ("ε = 0.2 (main)", 0.2, 0.05, True),
    ("ε = 0.3 (calibrated)", 0.3, 0.05, True),
    ("ε = 0.5 (stress)", 0.5, 0.05, False),
    ("ε = 1.0 (stress)", 1.0, 0.05, False),
    ("ε = 0.2, r_min = 0.01", 0.2, 0.01, False),
    ("ε = 1.0, r_min = 0.01 (stress)", 1.0, 0.01, False),
]
MAIN = "ε = 0.2 (main)"


def variant_setup(inp, cal, grid, wu_main, label, eps, r_min, calibrated):
    """Return (inputs for the formulas, warm model for the runs, warm-up row)."""
    dc0 = inp.demand_cases[CASE]
    if calibrated:
        g = grid[(grid.L == dc0.L) & (np.isclose(grid.epsilon, eps))].iloc[0]
        dp = replace(BM.demand_params(inp, CASE), eps=eps, r_min=r_min)
        wu, path = BM.warm_up(dp, cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"], floor=inp.base_fee_floor_wei,
                              tau_A=inp.tau_A_wei)
        st = BM.settled_stats(path)
        dc = DemandCase(CASE, str(g.regime), max(1, gwei_to_wei(float(g.B0_gwei))), L=dc0.L, epsilon=eps,
                        tip_ord_wei=gwei_to_wei(float(g.mean_tip_sim_gwei)), demand_multiplier=float(g.demand_multiplier))
        inp_v = replace(inp, demand_cases={CASE: dc}, r_min=r_min)
        wrow = {"variant": label, "regime (Glamsterdam)": g.regime, "B0 Glamsterdam (gwei)": g.B0_gwei, "B0 model (gwei)": st["B0_gwei"],
                "binding usage / G, Glamsterdam": g.util_max, "binding usage / G, model": st["util_binding"],
                "demand multiplier, Glamsterdam": g.demand_multiplier, "demand multiplier, model": st["demand_multiplier"],
                "price signal, Glamsterdam (gwei)": g.price_signal_gwei, "price signal, model (gwei)": st["price_signal_gwei"]}
        return inp_v, wu, wrow
    # eps = 0.2 main, or stress / floor variants pivoted through the eps = 0.2 settled state
    dp_main = wu_main.dp
    m_s = dp_main.multiplier(wu_main.s.Pbar)
    P0p = dp_main.P0_wei if eps == 0.2 else wu_main.s.Pbar * (m_s / dp_main.L) ** (1.0 / eps)
    dp = replace(dp_main, eps=eps, r_min=r_min, P0_wei=P0p)
    wu = BM.fork(wu_main, dp=dp)
    dc = replace(dc0, epsilon=eps)
    inp_v = replace(inp, demand_cases={CASE: dc}, r_min=r_min, P0_wei=P0p)
    wrow = {"variant": label, "regime (Glamsterdam)": "n/a (starts from the ε = 0.2 settled state)" if label != MAIN else dc0.regime,
            "B0 Glamsterdam (gwei)": dc0.B0_wei / 1e9 if label == MAIN else np.nan, "B0 model (gwei)": wu.s.B / 1e9,
            "binding usage / G, Glamsterdam": np.nan, "binding usage / G, model": np.nan,
            "demand multiplier, Glamsterdam": np.nan, "demand multiplier, model": dp.multiplier(wu.s.Pbar),
            "price signal, Glamsterdam (gwei)": np.nan, "price signal, model (gwei)": wu.s.Pbar / 1e9,
            "pivot P0' (gwei)": P0p / 1e9}
    return inp_v, wu, wrow


def run_variant(inp_v, wu, tl):
    """Formula rows for the variant (central demand, timeline tl) and their refinement."""
    pols = Wn.policies(inp_v)
    rows = []
    for pol in pols:
        for ch in C_H_ROWS:
            for W in W_ROWS:
                rows.append(Wn.evaluate(inp_v, pol, ch, CASE, tl, W))
    for f in inp_v.F_grid_eth:
        pol = dict(policy="constant", bytecode="constant", F_const_eth=f, F_pre=eth_to_wei(f), F_post=eth_to_wei(f))
        for ch in C_H_ROWS:
            for W in W_Q3:
                r = Wn.evaluate(inp_v, pol, ch, CASE, tl, W)
                r["grid"] = True
                rows.append(r)
    df = pd.DataFrame(rows)
    df["grid"] = df["grid"].fillna(False).astype(bool) if "grid" in df else False
    base_runs, dyn_runs, bursts = {}, {}, {}
    for _, r in df.iterrows():
        if r["lock_base_status"] != "priced_out_without_attack":
            k = (CASE, b_need(inp_v, r))
            if k not in base_runs:
                base_runs[k] = base_lock_run(wu, k[1])
        if r["policy"] != "eip8483" and r["burst_blocks"] > 0:
            k = (CASE, int(r["burst_blocks"]))
            if k not in bursts:
                bursts[k] = burst_path(inp_v, wu, k[1])
    g8 = inp_v.honest_reused_by_policy["eip8483"].g
    for ch in C_H_ROWS:
        dyn_runs[(CASE, ch)] = dyn_lock_run(inp_v, wu, eth_to_wei(inp_v.C_H_eth[ch]), g8)
    grid_flag = df.pop("grid")
    out = refine_table(inp_v, df, wu, base_runs, dyn_runs, bursts, set(), None)
    out["grid"] = grid_flag.values
    return out


def fee_intervals(q3: pd.DataFrame, targets: dict) -> pd.DataFrame:
    rows = []
    for (var, ch, W), g in q3.groupby(["variant", "C_H_eth", "W_eth"], sort=False):
        g = g.sort_values("F_const_eth")
        for tname, tb in targets.items():
            ok = g[g.delta_blocks_refined <= tb].F_const_eth.to_numpy()
            if ok.size == 0:
                txt = "none"
            else:
                allf = g.F_const_eth.to_numpy()
                i0, i1 = np.searchsorted(allf, ok.min()), np.searchsorted(allf, ok.max())
                contiguous = ok.size == i1 - i0 + 1
                txt = f"{ok.min():g}–{ok.max():g}" + ("" if contiguous else " (gaps)")
            ref = g[np.isclose(g.F_const_eth, 0.0005)]
            rows.append({"variant": var, "C_H (ETH)": ch, "target": tname, "W_p (ETH)": W, "feasible constant fees (ETH)": txt,
                         "0.0005 ETH meets": bool((ref.delta_blocks_refined <= tb).iloc[0]),
                         "feasible set": tuple(np.round(ok, 8))})
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.time()
    inp = load_inputs(ROOT / "inputs")
    cal, _ = BM.load_calibration()
    grid = pd.read_csv(ROOT / "inputs" / "demand_grid.csv")
    tl = next(t for t in inp.timelines if t.central)
    res, tab, fig = ROOT / "results", ROOT / "report" / "tables", ROOT / "report" / "figures"
    dp0 = BM.demand_params(inp, CASE)
    wu_main, _ = BM.warm_up(dp0, cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"], floor=inp.base_fee_floor_wei, tau_A=inp.tau_A_wei)

    allrows, wrows = [], []
    for label, eps, r_min, calib in VARIANTS:
        inp_v, wu, wrow = variant_setup(inp, cal, grid, wu_main, label, eps, r_min, calib)
        wrows.append(wrow)
        out = run_variant(inp_v, wu, tl)
        out.insert(0, "variant", label); out.insert(1, "epsilon", eps); out.insert(2, "r_min", r_min)
        allrows.append(out)
        print(f"[{time.time()-t0:5.1f}s] {label}")
    df = pd.concat(allrows, ignore_index=True)
    main_rows = df[~df.grid].copy()
    main_rows["ratio_base_model_formula"] = main_rows.delta_lock_base_model / main_rows.delta_lock_base
    main_rows["ratio_refined_formula"] = main_rows.delta_blocks_refined / main_rows.delta_blocks
    keep = ["variant", "epsilon", "r_min", "policy", "C_H", "C_H_eth", "W_eth", "B0_gwei", "regime", "delta_lock_base",
            "delta_lock_base_model", "delta_lock_dyn", "delta_lock_dyn_model", "delta_burst", "delta_burst_refined",
            "delta_blocks", "delta_hours", "setting_attack", "delta_blocks_refined", "delta_hours_refined",
            "setting_attack_refined", "ratio_base_model_formula", "ratio_refined_formula"]
    main_rows[keep].to_csv(res / "s4_elasticity.csv", index=False)
    q3 = df[df.grid].copy()
    q3[["variant", "epsilon", "r_min", "F_const_eth", "C_H", "C_H_eth", "W_eth", "delta_blocks", "delta_lock_base",
        "delta_lock_base_model", "delta_burst_refined", "delta_blocks_refined", "setting_attack_refined"]].to_csv(res / "s4_elasticity_q3.csv", index=False)
    iv = fee_intervals(q3, inp.targets_blocks)
    mref = iv[iv.variant == MAIN].set_index(["C_H (ETH)", "target", "W_p (ETH)"])
    iv["differs from ε = 0.2"] = [r["feasible set"] != mref.loc[(r["C_H (ETH)"], r["target"], r["W_p (ETH)"]), "feasible set"]
                                  for _, r in iv.iterrows()]
    iv["verdict differs"] = [(r["feasible constant fees (ETH)"] == "none") != (mref.loc[(r["C_H (ETH)"], r["target"], r["W_p (ETH)"]), "feasible constant fees (ETH)"] == "none")
                             or r["0.0005 ETH meets"] != mref.loc[(r["C_H (ETH)"], r["target"], r["W_p (ETH)"]), "0.0005 ETH meets"]
                             for _, r in iv.iterrows()]
    iv.drop(columns="feasible set").to_csv(res / "s4_elasticity_q3_intervals.csv", index=False)

    # ---- tables
    warm = pd.DataFrame(wrows)
    head = main_rows.copy()
    head["policy"] = head.policy.map(POLICY_LABEL)
    piv = head.pivot_table(index=["C_H_eth", "W_eth", "policy"], columns="variant", values="delta_hours_refined", sort=False)
    piv = piv[[v[0] for v in VARIANTS]]
    form = head[head.variant == MAIN].set_index(["C_H_eth", "W_eth", "policy"])["delta_hours"]
    piv.insert(0, "formula (step 3)", form.reindex(piv.index).values)
    piv = piv.reset_index().rename(columns={"C_H_eth": "C_H (ETH)", "W_eth": "W (ETH)"})
    sett = head.pivot_table(index=["C_H_eth", "W_eth", "policy"], columns="variant", values="setting_attack_refined", aggfunc="first", sort=False)
    sett = sett[[v[0] for v in VARIANTS]].reset_index().rename(columns={"C_H_eth": "C_H (ETH)", "W_eth": "W (ETH)"})
    sett = sett.replace({"lockout_base_fee": "L", "lockout_dynamic_fee": "D", "burst": "b", "none": "–"})
    ratio = head.pivot_table(index=["C_H_eth", "W_eth", "policy"], columns="variant", values="ratio_base_model_formula", sort=False)
    ratio = ratio[[v[0] for v in VARIANTS]].reset_index().rename(columns={"C_H_eth": "C_H (ETH)", "W_eth": "W (ETH)"})
    changed = iv[iv["verdict differs"] | iv["differs from ε = 0.2"]].drop(columns=["feasible set"])
    changed = changed[changed.variant != MAIN]
    focus = iv[((iv["C_H (ETH)"] == 0.02) & (iv.target == "1 hour") & iv["W_p (ETH)"].isin([4000, 5000]))
               | ((iv["C_H (ETH)"] == 0.002) & (iv.target == "1 hour"))
               | ((iv["C_H (ETH)"] == 0.002) & (iv.target == "1 day") & (iv["W_p (ETH)"] == 5000))].drop(columns=["feasible set"])

    parts = []
    from s3_bounds import md_table
    parts.append("**Sensitivity of the refined windows to the elasticity ε and the demand floor r_min (central demand level L = 1.5, timeline 30/90)**\n")
    parts.append("Warm-up of each variant. ε = 0.1 and 0.3 start from the simulator's initial conditions and are compared with Glamsterdam's settled values for that cell (inputs/demand_grid.csv). "
                 "The stress variants have no Glamsterdam cell: they start from the ε = 0.2 settled state, with the demand curve pivoted through it (P0' = P̄_s (m_s/L)^{1/ε}), so only the response to a price change differs.\n")
    parts.append(md_table(warm, "{:,.4g}"))
    parts.append("\n**Refined exposure window Δ (hours)**: max of burst + price-out, base-fee lockout (model) and, for EIP-8483, dynamic-fee lockout (model). 'formula (step 3)' is the upper-bound hold, the very-elastic limit.\n")
    parts.append(md_table(piv, "{:,.3g}"))
    parts.append("\n**Attack that sets the refined window** (L = base-fee lockout, D = dynamic-fee lockout, b = burst)\n")
    parts.append(md_table(sett))
    parts.append("\n**Base-fee lockout: model window / formula window**\n")
    parts.append(md_table(ratio, "{:,.3g}"))
    parts.append("\n**Question 3 focus cases: feasible constant fees (grid of 26 fees, 0–0.1 ETH) by variant**\n")
    parts.append(md_table(focus))
    parts.append("\n**Every question 3 result that differs from ε = 0.2** (feasible-fee set or verdict; 'verdict differs' = 'none' changes, or the 0.0005 ETH reference changes from meeting to missing or back)\n")
    parts.append(md_table(changed) if len(changed) else "None.\n")
    parts.append("\nFull lists: results/s4_elasticity.csv, results/s4_elasticity_q3.csv, results/s4_elasticity_q3_intervals.csv. Script: scripts/s4_elasticity.py.\n")
    (tab / "s4_elasticity.md").write_text("\n".join(parts))
    warm.to_csv(res / "s4_elasticity_warmup.csv", index=False)

    if not args.no_figures:
        os.environ.setdefault("MPLCONFIGDIR", str(Path(os.environ.get("TMPDIR", "/tmp")) / "mpl"))
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import seaborn as sns
        sns.set_theme(style="whitegrid", context="notebook")
        sub = head[head.r_min == 0.05]
        f, axes = plt.subplots(2, 2, figsize=(11, 8))
        for i, ch in enumerate((0.002, 0.02)):
            for j, W in enumerate(W_ROWS):
                ax = axes[i, j]
                for k, pol in enumerate(["gas-only", "constant 0.0005 ETH", "EIP-8483"]):
                    s = sub[(sub.C_H_eth == ch) & (sub.W_eth == W) & (sub.policy == pol)].sort_values("epsilon")
                    l, = ax.plot(s.epsilon, s.delta_hours_refined, marker="o", label=pol)
                    ax.axhline(float(s[s.variant == MAIN].delta_lock_base.iloc[0]) / BLOCKS_PER_HOUR, color=l.get_color(), ls="--", lw=1)
                    s01 = head[(head.r_min == 0.01) & (head.C_H_eth == ch) & (head.W_eth == W) & (head.policy == pol)]
                    ax.scatter(s01.epsilon, s01.delta_hours_refined, marker="x", color=l.get_color(), s=50)
                ax.set_xscale("log"); ax.set_xticks([0.1, 0.2, 0.3, 0.5, 1.0]); ax.set_xticklabels(["0.1", "0.2", "0.3", "0.5", "1.0"])
                ax.set_title(f"C_H = {ch} ETH, budget {W:,} ETH"); ax.set_xlabel("price elasticity of ordinary demand ε")
                ax.set_ylabel("exposure window (hours)")
        axes[0, 0].legend(fontsize=8, title="dashed: base-fee formula\nx: demand floor 0.01", title_fontsize=8)
        f.suptitle("Refined exposure window against elasticity (central demand level; ε = 0.1–0.3 calibrated by Glamsterdam, 0.5–1.0 stress)")
        f.tight_layout(); f.savefig(fig / "s4_elasticity.png", dpi=150); plt.close(f)
    print(f"[{time.time()-t0:5.1f}s] done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
