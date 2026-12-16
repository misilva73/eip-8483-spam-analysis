"""Step 4: answers, tables and figures from the step 3 windows (MODEL.md section 6).

Reads results/s3_*.csv, writes results/s4_*.csv, report/tables/*.md and report/figures/*.png.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import matplotlib.patches
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eip8483 import arrivals  # noqa: E402
from eip8483.answers import fee_interval, fmt_duration, fmt_hours, honest_cost, hours, md_table, misses  # noqa: E402
from eip8483.constants import BLOCKS_PER_DAY, G, M_R, T_G  # noqa: E402
from eip8483.inputs import POLICIES, load_inputs  # noqa: E402

RES, TAB, FIG = ROOT / "results", ROOT / "report" / "tables", ROOT / "report" / "figures"
LABEL = {"constant": "constant fee (EIP)", "gas_only": "gas only", "dynamic": "dynamic fee"}
COLOR = {"constant": "#257de0", "gas_only": "#f47230", "dynamic": "#00b894"}  # categorical slots 1-3
BUDGETS = [100, 500, 1000, 5000]
# the consolidation scenarios (results/s3_consolidations.csv) next to the two policies they vary: label, colour, line style
SCENARIOS = {"constant": ("constant fee", COLOR["constant"], "-"),
             "constant_no_consolidations": ("constant fee, no consolidations", COLOR["constant"], "--"),
             "hybrid": ("fee on consolidations only", "#6a4ce2", "-"),
             "gas_only": ("gas only", COLOR["gas_only"], "-"),
             "gas_only_no_consolidations": ("gas only, no consolidations", COLOR["gas_only"], "--")}
SMALL_FEE = 0.0002  # marked on fee_tradeoff.png: the small fee the report compares with the EIP's


def write(name: str, text: str) -> None:
    (TAB / name).write_text(text)


def reference(win: pd.DataFrame, F: float) -> pd.DataFrame:
    """Rows of the three policies as specified (constant fee at the EIP value), without the elasticity runs."""
    return win[~win.sensitivity & ((win.policy != "constant") | np.isclose(win.F_eth, F, rtol=0, atol=1e-15))]


def plain(v, _=None) -> str:
    """Tick label as a plain number: 0.001, 1, 1,000 (no powers of ten)."""
    return f"{v:,.0f}" if v >= 1 else np.format_float_positional(v, trim="-")


def log_labels(fig) -> None:
    """Mark log axes in their titles: "(ETH)" -> "(ETH, log-scale)"."""
    for ax in fig.axes:
        for get, set_, scale in ((ax.get_xlabel, ax.set_xlabel, ax.get_xscale()), (ax.get_ylabel, ax.set_ylabel, ax.get_yscale())):
            lab = get()
            if lab and scale in ("log", "symlog"):
                set_(lab[:-1] + ", log-scale)" if lab.endswith(")") else lab + " (log-scale)")


def style(ax) -> None:
    for axis, scale in ((ax.xaxis, ax.get_xscale()), (ax.yaxis, ax.get_yscale())):
        if scale in ("log", "symlog"):
            axis.set_major_formatter(matplotlib.ticker.FuncFormatter(plain))
    ax.grid(True, color="#e6e6e6", lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#999999")
    ax.tick_params(colors="#666666")


def main() -> None:
    inp = load_inputs()
    TAB.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    win = pd.read_csv(RES / "s3_windows.csv")
    win["hours"] = hours(win.delta_blocks)
    win["W_eth"] = win.W_eth.astype(int)
    ref = reference(win, inp.F_eth)
    tl_c, prof_c = inp.timelines[inp.timeline_central], next(p for p in inp.profiles if p["name"] == inp.profile_central)
    share_pre = float(arrivals.cdf(prof_c, tl_c, tl_c.t_A))

    # gas and capacity per policy
    rows = []
    for p in POLICIES:
        g = inp.gas[p]
        for case, x in (("honest, before activation", g.honest_new), ("honest, after activation", g.honest_post),
                        ("honest consolidation, after activation", g.consolidation_post), ("spam, new slots", g.attacker_new), ("spam over own records", g.attacker_own),
                        ("spam over honest records", g.attacker_honest)):
            cap = lambda lim: min(lim // x.e if x.e else 10**9, lim // x.s if x.s else 10**9)  # noqa: E731
            rows.append({"policy": LABEL[p], "request": case, "gas paid": x.g, "execution gas": x.e, "state gas": x.s,
                         "per block at target": cap(T_G) if "spam" in case else np.nan,
                         "per full block": cap(G) if "spam" in case else np.nan})
        r = inp.gas_reg_spam[p]
        for case, x in (("spam registration, new slots", r.attacker_new), ("spam registration over own records", r.attacker_own),
                        ("spam registration over honest records", r.attacker_honest)):
            cap = lambda lim: min(lim // x.e, lim // x.s if x.s else 10**9)  # noqa: E731
            rows.append({"policy": LABEL[p], "request": case, "gas paid": x.g, "execution gas": x.e, "state gas": x.s,
                         "per block at target": cap(T_G), "per full block": cap(G)})
    write("gas.md", md_table(pd.DataFrame(rows), "{:,.0f}"))

    # exposure windows of the three policies
    c = ref[ref.C_H == inp.C_H_central]
    t = c.pivot_table(index=["demand", "policy"], columns="W_eth", values="hours")[BUDGETS].reset_index()
    t["policy"] = t.policy.map(LABEL)
    t.columns = ["demand", "policy"] + [f"{w:,} ETH" for w in BUDGETS]
    write("windows.md", md_table(t, fmt_hours))
    t = ref[(ref.demand == inp.demand_central)].pivot_table(index=["C_H", "policy"], columns="W_eth", values="hours")[BUDGETS].reset_index()
    t["policy"] = t.policy.map(LABEL)
    t.columns = ["C_H", "policy"] + [f"{w:,} ETH" for w in BUDGETS]
    write("windows_by_CH.md", md_table(t, fmt_hours))
    a = c[(c.demand == inp.demand_central)][["policy", "W_eth", "hours", "attack", "B_h_gwei"]].copy()
    a["policy"] = a.policy.map(LABEL)
    a["attack"] = a.attack.str.replace("junk", "spam")  # report wording; the model keeps its own labels
    write("attacks.md", md_table(a.rename(columns={"W_eth": "budget (ETH)", "B_h_gwei": "held base fee (gwei)"}), "{:,.3g}"))

    # extra deadline misses
    rows = []
    for _, r in c[c.W_eth.isin(BUDGETS)].iterrows():
        for tn, tl in inp.timelines.items():
            for p in inp.profiles:
                rows.append(dict(demand=r.demand, policy=LABEL[r.policy], W_eth=r.W_eth, timeline=tn, profile=p["name"],
                                 misses=float(misses(r.delta_blocks, p, tl, inp.N_H))))
    m = pd.DataFrame(rows)
    m.to_csv(RES / "s4_misses.csv", index=False)
    t = m[m.demand == inp.demand_central].pivot_table(index=["timeline", "profile", "policy"], columns="W_eth", values="misses")[BUDGETS]
    t.columns = [f"{w:,} ETH" for w in BUDGETS]
    write("misses.md", md_table(t.reset_index(), "{:,.0f}"))

    # honest cost without an attack
    rows = []
    for p in POLICIES:
        for d, dc in inp.demand_cases.items():
            h = honest_cost(inp, p, inp.F_eth, dc.B0_wei, share_pre)
            rows.append({"policy": LABEL[p], "demand": d, "before activation (ETH)": h["cost_pre_eth"],
                         "after activation (ETH)": h["cost_post_eth"], f"all {inp.N_H:,} validators (ETH)": inp.N_H * h["cost_avg_eth"],
                         "of which fees (ETH)": inp.N_H * h["fee_avg_eth"]})
    write("honest_cost.md", md_table(pd.DataFrame(rows), "{:,.3g}"))
    # total paid by all honest registrations at each constant fee, central demand (fee 0 is gas-only); also on fee_tradeoff.png
    B0 = inp.demand_cases[inp.demand_central].B0_wei
    paid = lambda F: inp.N_H * honest_cost(inp, "gas_only" if F == 0 else "constant", F, B0, share_pre)["cost_avg_eth"]  # noqa: E731
    fc = pd.DataFrame({"fee (ETH)": inp.F_grid_eth, f"paid by {inp.N_H:,} honest registrations (ETH)": [paid(F) for F in inp.F_grid_eth]})
    fc.to_csv(RES / "s4_fee_cost.csv", index=False)
    write("fee_cost.md", md_table(fc, lambda v: plain(v) if v < 1 else f"{v:,.1f}"))  # fees below 1 ETH, totals above

    # which constant fee keeps the window under the target
    cf = win[~win.sensitivity & (win.policy == "constant")]
    rows = []
    for (d, C, W), sub in cf.groupby(["demand", "C_H", "W_eth"]):
        s = sub.sort_values("F_eth")
        for tn, tb in inp.targets_blocks.items():
            r = fee_interval(s.F_eth.to_numpy(), s.delta_blocks.to_numpy(), tb, inp.C_H_eth[C])
            rows.append(dict(demand=d, C_H=C, W_eth=W, target=tn, **r,
                             best_F_eth=float(s.F_eth.iloc[np.argmin(s.delta_blocks.to_numpy())]),
                             best_hours=float(s.hours.min()), ref_hours=float(s.hours[np.isclose(s.F_eth, inp.F_eth)].iloc[0])))
    fs = pd.DataFrame(rows)
    fs.to_csv(RES / "s4_fee_choice.csv", index=False)
    t = fs[(fs.demand == inp.demand_central) & (fs.W_eth.isin([1000, 5000]))]
    t = t.pivot_table(index=["C_H", "W_eth"], columns="target", values="interval", aggfunc="first")[list(inp.targets_blocks)]
    write("fee_choice.md", md_table(t.reset_index()))
    t = fs[(fs.target == inp.target_central)][["demand", "C_H", "W_eth", "best_F_eth", "best_hours", "ref_hours"]].drop_duplicates()
    t = t[t.W_eth.isin(BUDGETS)]
    write("fee_best.md", md_table(t.rename(columns={"best_F_eth": "fee with shortest window (ETH)", "best_hours": "its window (h)",
                                                    "ref_hours": "window at 0.0005 ETH (h)"}), "{:,.3g}"))

    # elasticity sensitivity and pre-activation feasibility
    s = win[win.sensitivity & (win.C_H == inp.C_H_central)]
    s = pd.concat([s, ref[(ref.demand == inp.demand_central) & (ref.C_H == inp.C_H_central)]])
    s = s[(s.policy != "constant") | np.isclose(s.F_eth, inp.F_eth)]
    t = s.pivot_table(index=["epsilon", "policy"], columns="W_eth", values="hours")[BUDGETS].reset_index()
    t["policy"] = t.policy.map(LABEL)
    t.columns = ["elasticity", "policy"] + [f"{w:,} ETH" for w in BUDGETS]
    write("elasticity.md", md_table(t, fmt_hours))
    pre = pd.read_csv(RES / "s3_pre_activation.csv")
    pre = pre[pre.policy.isin(POLICIES)].drop(columns="spam")
    pre["policy"] = pre.policy.map(LABEL)
    write("pre_activation.md", md_table(pre.rename(columns={"per_block_max": "spam per block under the state target",
                                                            "per_block_needed": "spam per block needed", "delta_blocks": "window (blocks)"})))

    # figures
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    for ax, C in zip(axes, inp.C_H_eth):
        for p in POLICIES:
            band = ref[(ref.policy == p) & (ref.C_H == C)].pivot_table(index="W_eth", columns="demand", values="hours")
            ax.fill_between(band.index, band.min(axis=1), band.max(axis=1), color=COLOR[p], alpha=0.12, lw=0)
            ax.plot(band.index, band[inp.demand_central], color=COLOR[p], lw=2, label=LABEL[p])
        for tn, tb in inp.targets_blocks.items():
            ax.axhline(hours(tb), color="#999999", lw=0.8, ls="--")
            ax.text(105, hours(tb) * 1.12, tn, color="#666666", fontsize=8)
        ax.set(xscale="log", yscale="log", title=f"C_H = {inp.C_H_eth[C]:g} ETH", xlabel="attacker budget (ETH)")
        style(ax)
    axes[0].set_ylabel("exposure window (hours)")
    axes[0].legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "delta_vs_budget.png", dpi=150)

    ex = pd.read_csv(RES / "s3_path_examples.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for p, e in ex.groupby("policy"):
        axes[0].plot(e.t, e.B_gwei, color=COLOR[p], lw=2, label=f"{LABEL[p]}: {e.attack.iloc[0]}")
        axes[1].plot(e.t, hours(e.queue / M_R * 1.0), color=COLOR[p], lw=2)
    axes[0].set(xscale="symlog", yscale="log", xlabel="block since attack start", ylabel="base fee (gwei)")
    axes[1].set(xscale="symlog", xlabel="block since attack start", ylabel="spam queue (hours to drain)")
    axes[0].legend(frameon=False, fontsize=9)
    for ax in axes:
        style(ax)
    fig.suptitle(f"Best attack with 1,000 ETH, central demand, C_H = {inp.C_H_eth[inp.C_H_central]:g} ETH", fontsize=11)
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "attack_paths.png", dpi=150)

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    for ax, C in zip(axes, inp.C_H_eth):
        for W, col in ((1000, "#257de0"), (5000, "#f47230")):
            band = cf[(cf.C_H == C) & (cf.W_eth == W) & (cf.F_eth > 0)].pivot_table(index="F_eth", columns="demand", values="hours")
            band = band[np.isfinite(band).all(axis=1)]
            ax.fill_between(band.index, band.min(axis=1), band.max(axis=1), color=col, alpha=0.12, lw=0)
            s = cf[(cf.demand == inp.demand_central) & (cf.C_H == C) & (cf.W_eth == W) & (cf.F_eth > 0)].sort_values("F_eth")
            s = s[np.isfinite(s.hours)]
            ax.plot(s.F_eth, s.hours, color=col, lw=2, marker="o", ms=4, label=f"budget {W:,} ETH")
        ax.axvline(inp.F_eth, color="#666666", lw=0.8)
        ax.text(inp.F_eth * 1.1, 0.97, "EIP fee", color="#666666", fontsize=8, transform=ax.get_xaxis_transform(), va="top")
        ax.axhline(hours(inp.targets_blocks[inp.target_central]), color="#999999", lw=0.8, ls="--")
        ax.text(1.1e-5, hours(inp.targets_blocks[inp.target_central]) * 1.12, inp.target_central, color="#666666", fontsize=8)
        ax.set(xscale="log", yscale="log", title=f"C_H = {inp.C_H_eth[C]:g} ETH", xlabel="constant fee (ETH)")
        style(ax)
    axes[0].set_ylabel("exposure window (hours)")
    axes[0].legend(frameon=False, fontsize=9)
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "delta_vs_fee.png", dpi=150)

    # constant versus dynamic fee: windows by spending limit, two budgets
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    cd = ref[(ref.demand == inp.demand_central) & ref.policy.isin(["constant", "dynamic"])]
    x = np.arange(len(inp.C_H_eth))
    for ax, W in zip(axes, (1000, 5000)):
        for k, p in enumerate(("constant", "dynamic")):
            h = [float(cd[(cd.policy == p) & (cd.C_H == C) & (cd.W_eth == W)].hours.iloc[0]) for C in inp.C_H_eth]
            bars = ax.bar(x + (k - 0.5) * 0.38, h, 0.36, color=COLOR[p], label=LABEL[p])
            for b, v in zip(bars, h):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.6, f"{v:.2g} h", ha="center", fontsize=8, color="#191919")
        ax.axhline(hours(inp.targets_blocks[inp.target_central]), color="#999999", lw=0.8, ls="--")
        ax.set(title=f"attacker budget {W:,} ETH", xlabel="validator spending limit C_H (ETH)",
               xticks=x, xticklabels=[f"{v:g}" for v in inp.C_H_eth.values()])
        style(ax)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("exposure window (hours)")
    axes[0].text(-0.45, hours(inp.targets_blocks[inp.target_central]) + 0.6, inp.target_central, color="#666666", fontsize=8)
    axes[0].legend(frameon=False, fontsize=9, loc="upper right")
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "constant_vs_dynamic.png", dpi=150)

    # what honest validators pay for the protection each constant fee buys
    shades = dict(zip(inp.C_H_eth, ("#84b9f3", "#257de0", "#0e3d7e")))  # one hue, light to dark with C_H
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4), sharey=True)
    for ax, W in zip(axes, (1000, 5000)):
        for C, C_eth in inp.C_H_eth.items():
            s = cf[(cf.demand == inp.demand_central) & (cf.C_H == C) & (cf.W_eth == W)].sort_values("F_eth")
            s = s[np.isfinite(s.hours)]
            cost = np.array([paid(F) for F in s.F_eth])
            ax.plot(cost, s.hours, color=shades[C], lw=2, marker="o", ms=4, label=f"C_H = {C_eth:g} ETH")
            ref_pt = np.isclose(s.F_eth, inp.F_eth)
            ax.plot(cost[ref_pt], s.hours[ref_pt], "o", ms=10, mfc="none", mec="#191919", mew=1.5)
            small = np.isclose(s.F_eth, SMALL_FEE)
            ax.plot(cost[small], s.hours[small], "s", ms=9, mfc="none", mec="#191919", mew=1.5)
        ax.axhline(hours(inp.targets_blocks[inp.target_central]), color="#999999", lw=0.8, ls="--")
        ax.set(xscale="log", yscale="log", title=f"attacker budget {W:,} ETH",
               xlabel=f"total paid by {inp.N_H:,} honest validators (ETH)")
        style(ax)
    axes[0].text(axes[0].get_xlim()[0] * 1.2, hours(inp.targets_blocks[inp.target_central]) * 1.12, inp.target_central, color="#666666", fontsize=8)
    axes[0].set_ylabel("exposure window (hours)")
    axes[0].plot([], [], "o", ms=10, mfc="none", mec="#191919", mew=1.5, label="EIP fee (0.0005 ETH)")
    axes[0].plot([], [], "s", ms=9, mfc="none", mec="#191919", mew=1.5, label=f"fee of {SMALL_FEE:g} ETH")
    axes[0].legend(frameon=False, fontsize=9)
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "fee_tradeoff.png", dpi=150)
    consolidations(reference(win, inp.F_cons_eth), inp, share_pre)
    exposure_window_diagram(tl_c)
    attack_map(ref, inp)
    print(f"wrote tables to {TAB} and figures to {FIG}")


def consolidations(ref: pd.DataFrame, inp, share_pre: float) -> None:
    """Windows without consolidations and with a fee on consolidations only, next to the constant fee and gas-only,
    all at the fee of the consolidation scenarios (ref holds the constant fee at that fee), and what honest validators
    pay in each case (central demand, no attack)."""
    B0 = inp.demand_cases[inp.demand_central].B0_wei
    price = (B0 + inp.tau_H_wei) / 1e18
    rows = []
    # scenario: (policy whose registration gas and fee apply, gas and fee of a consolidation; None = not accepted)
    for p, (reg, cons) in {"constant": ("constant", ("constant", inp.F_cons_eth)), "constant_no_consolidations": ("constant", None),
                           "hybrid": ("gas_only", ("constant", inp.F_cons_eth)), "gas_only": ("gas_only", ("gas_only", 0.0))}.items():
        h = honest_cost(inp, reg, inp.F_cons_eth if reg == "constant" else 0.0, B0, share_pre)
        c = np.nan if cons is None else inp.gas[cons[0]].consolidation_post.g * price + cons[1]
        rows.append({"scenario": SCENARIOS[p][0], "registration before activation (ETH)": h["cost_pre_eth"],
                     "registration after activation (ETH)": h["cost_post_eth"],
                     f"all {inp.N_H:,} registrations (ETH)": inp.N_H * h["cost_avg_eth"],
                     "consolidation after activation (ETH)": c})
    write("consolidations_honest_cost.md", md_table(pd.DataFrame(rows), "{:,.3g}"))

    alt = pd.read_csv(RES / "s3_consolidations.csv")
    alt["hours"], alt["W_eth"] = hours(alt.delta_blocks), alt.W_eth.astype(int)
    sc = pd.concat([ref[ref.policy.isin(["constant", "gas_only"])], alt])
    sc = sc[sc.W_eth.isin(BUDGETS)].assign(scenario=lambda d: d.policy.map(lambda p: SCENARIOS[p][0]))
    order = {SCENARIOS[p][0]: i for i, p in enumerate(SCENARIOS)}
    for name, idx in (("consolidations.md", ["demand", "scenario"]), ("consolidations_by_CH.md", ["C_H", "scenario"])):
        d = sc[sc.C_H == inp.C_H_central] if idx[0] == "demand" else sc[sc.demand == inp.demand_central]
        t = d.pivot_table(index=idx, columns="W_eth", values="hours")[BUDGETS].reset_index()
        t = t.sort_values([idx[0], "scenario"], key=lambda c: c.map(order) if c.name == "scenario" else c)
        t.columns = idx + [f"{w:,} ETH" for w in BUDGETS]
        write(name, md_table(t, fmt_duration))
    a = sc[(sc.demand == inp.demand_central) & (sc.C_H == inp.C_H_central)].copy()
    a["attack"] = a.attack.str.replace("junk", "spam")
    a = a.sort_values(["scenario", "W_eth"], key=lambda c: c.map(order) if c.name == "scenario" else c)
    write("consolidations_attacks.md", md_table(a[["scenario", "W_eth", "hours", "attack", "spam", "B_h_gwei"]].rename(
        columns={"W_eth": "budget (ETH)", "spam": "spam request", "B_h_gwei": "held base fee (gwei)"}), "{:,.3g}"))

    all_W = pd.concat([ref[ref.policy.isin(["constant", "gas_only"])], alt])
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4), sharey=True)
    for ax, C in zip(axes, inp.C_H_eth):
        for p, (lab, col, ls) in SCENARIOS.items():
            if p == "gas_only_no_consolidations":  # coincides with the hybrid: free junk registrations set both
                continue
            c = all_W[(all_W.policy == p) & (all_W.C_H == C) & (all_W.demand == inp.demand_central)].sort_values("W_eth")
            ax.plot(c.W_eth, c.hours, color=col, lw=2, ls=ls, label=lab)
        for tn, tb in inp.targets_blocks.items():
            ax.axhline(hours(tb), color="#999999", lw=0.8, ls=":")
            ax.text(105, hours(tb) * 1.12, tn, color="#666666", fontsize=8)
        ax.set(xscale="log", yscale="log", title=f"C_H = {inp.C_H_eth[C]:g} ETH", xlabel="attacker budget (ETH)")
        style(ax)
    axes[0].set_ylabel("exposure window (hours)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    log_labels(fig)
    fig.savefig(FIG / "consolidations.png", dpi=150)


ATTACK = {"burst": ("B", "burst", "#f2a600"), "rebuild": ("R", "rebuild", "#6a4ce2"),
          "lockout": ("L", "lockout", "#ee7fac"), "lockout + junk": ("LS", "lockout with spam", "#008a17")}  # slots 4-7


def attack_kind(name: str) -> str:
    """Collapse the model's attack labels to the four kinds in the report: drop where the spam is written, merge fee lockouts."""
    base = name.split(" (")[0]
    return "lockout" if base == "dynamic-fee lockout" else base


def attack_map(ref: pd.DataFrame, inp) -> None:
    """Which attack sets the window, per policy (panel), spending limit and demand (rows) and budget (columns)."""
    budgets = sorted(ref.W_eth.unique())
    rows = [(C, d) for C in inp.C_H_eth for d in ("low", "central", "high")]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.6), sharey=True)
    for ax, p in zip(axes, POLICIES):
        r = ref[ref.policy == p]
        for i, (C, d) in enumerate(rows):
            y = i + (i // 3) * 0.5  # gap between spending-limit groups
            for j, W in enumerate(budgets):
                kind = attack_kind(r[(r.C_H == C) & (r.demand == d) & (r.W_eth == W)].attack.iloc[0])
                code, _, col = ATTACK[kind]
                ax.add_patch(matplotlib.patches.Rectangle((j + 0.04, y + 0.06), 0.92, 0.88, color=col, lw=0))
                ax.text(j + 0.5, y + 0.5, code, ha="center", va="center", fontsize=7,
                        color="#ffffff" if kind in ("rebuild", "lockout + junk") else "#191919")
        ax.set(xlim=(0, len(budgets)), ylim=(len(rows) + 1.0, 0), title=LABEL[p])
        ax.set_xticks(np.arange(len(budgets)) + 0.5, [f"{W:,.0f}" for W in budgets], rotation=90, fontsize=8)
        ax.set_xlabel("attacker budget (ETH)")
        for s_ in ax.spines.values():
            s_.set_visible(False)
        ax.tick_params(length=0, colors="#666666")
    ys = [i + (i // 3) * 0.5 + 0.5 for i in range(len(rows))]
    axes[0].set_yticks(ys, [f"{d} demand" for _, d in rows], fontsize=8)
    for g, C in enumerate(inp.C_H_eth):
        axes[0].text(-3.6, g * 3.5 + 1.5, f"C_H = {inp.C_H_eth[C]:g} ETH", ha="right", va="center", fontsize=9, color="#191919")
    handles = [matplotlib.patches.Patch(color=col, label=f"{code}  {lab}") for code, lab, col in ATTACK.values()]
    fig.legend(handles=handles, loc="upper center", ncol=4, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0.06, 0, 1, 0.93))
    fig.savefig(FIG / "attack_map.png", dpi=150)


def exposure_window_diagram(tl) -> None:
    """Schematic (not to scale) of the registration timeline and the exposure window before the deadline."""
    ok, miss, grey, dark = "#00b894", "#f47230", "#666666", "#191919"
    x_A, x_M, x_W = 3.0, 10.0, 8.0  # activation, deadline, start of the window
    fig, ax = plt.subplots(figsize=(11, 3.2))
    ax.axvspan(x_W, x_M, ymin=0.12, ymax=0.86, color=COLOR["constant"], alpha=0.12, lw=0)
    ax.annotate("", xy=(x_W, 2.05), xytext=(x_M, 2.05), arrowprops=dict(arrowstyle="<->", color=COLOR["constant"], lw=1.2))
    ax.text((x_W + x_M) / 2, 2.2, r"exposure window $\Delta(W)$", ha="center", color=COLOR["constant"], fontsize=10)

    ax.plot([0, x_M + 1.2], [0, 0], color="#999999", lw=1.5)
    for x, name in ((0, "deployment"), (x_A, "activation"), (x_M, "deadline")):
        ax.plot([x, x], [-0.08, 0.08], color=dark, lw=1.5)
        ax.text(x, -0.35, name, ha="center", va="top", fontsize=10, fontweight="bold", color=dark)
    ax.plot([x_M, x_M], [0, 2.0], color=dark, lw=1, ls="--")
    days_A, days_M = round(tl.t_A / BLOCKS_PER_DAY), round((tl.t_M - tl.t_A) / BLOCKS_PER_DAY)
    ax.text(x_A / 2, 0.15, f"{days_A} days: requests wait in the queue", ha="center", fontsize=9, color=grey)
    ax.text((x_A + x_W) / 2, 0.15, f"{days_M} days: up to {M_R:,} requests processed per block", ha="center", fontsize=9, color=grey)

    ax.plot(5.0, 0.85, "o", color=ok, ms=8)
    ax.annotate("", xy=(5.7, 0.85), xytext=(5.0, 0.85), arrowprops=dict(arrowstyle="-|>", color=ok, lw=2))
    ax.text(5.85, 0.85, "✓", color=ok, fontsize=13, va="center", fontweight="bold")
    ax.text(4.85, 0.85, "A registers before the window:\nprocessed in time, even under attack", ha="right", va="center", fontsize=9, color=dark)

    ax.plot(8.6, 1.5, "o", color=miss, ms=8)
    ax.annotate("", xy=(10.75, 1.5), xytext=(8.6, 1.5), arrowprops=dict(arrowstyle="-|>", color=miss, lw=2))
    ax.text(10.9, 1.5, "✗", color=miss, fontsize=13, va="center", fontweight="bold")
    ax.text(8.45, 1.5, "B registers inside the window:\nthe attack can push it past the deadline", ha="right", va="center", fontsize=9, color=dark)
    ax.text(8.45, 1.12, "delay: spam ahead in the queue, or priced out by the base fee", ha="right", va="center", fontsize=8, color=grey)

    ax.set(xlim=(-0.6, x_M + 1.6), ylim=(-0.75, 2.4))
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(FIG / "exposure_window.png", dpi=150)


if __name__ == "__main__":
    main()
