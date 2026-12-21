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

from eip8483.answers import days, fee_elbow, fee_interval, fmt_days, honest_cost, md_table  # noqa: E402
from eip8483.constants import BLOCKS_PER_DAY, G, M_R, T_G  # noqa: E402
from eip8483.inputs import POLICIES, load_inputs  # noqa: E402

RES, TAB, FIG = ROOT / "results", ROOT / "report" / "tables", ROOT / "report" / "figures"
LABEL = {"constant": "constant fee (EIP)", "gas_only": "gas only", "dynamic": "dynamic fee"}
COLOR = {"constant": "#257de0", "gas_only": "#f47230", "dynamic": "#00b894"}  # categorical slots 1-3
BUDGETS = [10_000, 100_000, 500_000, 1_000_000]
PAIR = (100_000, 1_000_000)  # budgets compared side by side
PERIOD = "deployment to activation (days)"


def write(name: str, text: str) -> None:
    (TAB / name).write_text(text)


def reference(win: pd.DataFrame, F: float) -> pd.DataFrame:
    """Rows of the three policies as specified (constant fee at the EIP value), without the elasticity runs."""
    return win[~win.sensitivity & ((win.policy != "constant") | np.isclose(win.F_eth, F, rtol=0, atol=1e-15))]


def fmt_window(inp):
    """fmt_days at the horizon of these inputs, for md_table."""
    return lambda v: fmt_days(v, float(days(inp.horizon_blocks)))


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


def lead_lines(ax, inp) -> None:
    """Dashed reference lines at the lead-time targets plus one month, labelled at the left edge."""
    for name, b in {**inp.targets_blocks, "1 month": 30 * BLOCKS_PER_DAY}.items():
        ax.axhline(days(b), color="#999999", lw=0.8, ls="--")
        ax.text(0.01, days(b) * 1.12, name, color="#666666", fontsize=8, transform=ax.get_yaxis_transform())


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
    win["days"] = days(win.delta_blocks)
    fd = fmt_window(inp)
    win["W_eth"] = win.W_eth.astype(int)
    ref = reference(win, inp.F_eth)
    tl_c, share_pre = inp.timelines[inp.timeline_central], inp.pre_activation_share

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
    write("gas.md", md_table(pd.DataFrame(rows), "{:,.0f}"))

    # exposure windows of the three policies
    c = ref[ref.C_H == inp.C_H_central]
    t = c.pivot_table(index=["demand", "policy"], columns="W_eth", values="days")[BUDGETS].reset_index()
    t["policy"] = t.policy.map(LABEL)
    t.columns = ["demand", "policy"] + [f"{w:,} ETH" for w in BUDGETS]
    write("windows.md", md_table(t, fd))
    t = ref[(ref.demand == inp.demand_central)].pivot_table(index=["C_H", "policy"], columns="W_eth", values="days")[BUDGETS].reset_index()
    t["policy"] = t.policy.map(LABEL)
    t.columns = ["C_H", "policy"] + [f"{w:,} ETH" for w in BUDGETS]
    write("windows_by_CH.md", md_table(t, fd))
    a = c[(c.demand == inp.demand_central)][["policy", "W_eth", "days", "attack", "B_h_gwei", "B_pre_gwei", "honest_pre_cost_eth"]].copy()
    a["policy"], a["days"] = a.policy.map(LABEL), a.days.map(fd)
    a["attack"] = a.attack.str.replace("junk", "spam")  # report wording; the model keeps its own labels
    write("attacks.md", md_table(a.rename(columns={"W_eth": "budget (ETH)", "days": "window (days)", "B_h_gwei": "held base fee (gwei)",
                                                   "B_pre_gwei": "pre-spam base fee (gwei)",
                                                   "honest_pre_cost_eth": "honest registration before activation (ETH)"}), "{:,.3g}"))

    # honest cost without an attack
    rows = []
    for p in POLICIES:
        for d, dc in inp.demand_cases.items():
            h = honest_cost(inp, p, inp.F_eth, dc.B0_wei, share_pre)
            rows.append({"policy": LABEL[p], "demand": d, "before activation (ETH)": h["cost_pre_eth"],
                         "after activation (ETH)": h["cost_post_eth"], f"all {inp.N_H:,} validators (ETH)": inp.N_H * h["cost_avg_eth"],
                         "of which fees (ETH)": inp.N_H * h["fee_avg_eth"]})
    write("honest_cost.md", md_table(pd.DataFrame(rows), "{:,.3g}"))
    # total paid by all honest registrations at each constant fee, central demand (fee 0 is gas-only)
    B0 = inp.demand_cases[inp.demand_central].B0_wei
    paid = lambda F: inp.N_H * honest_cost(inp, "gas_only" if F == 0 else "constant", F, B0, share_pre)["cost_avg_eth"]  # noqa: E731
    fc = pd.DataFrame({"fee (ETH)": inp.F_grid_eth, f"paid by {inp.N_H:,} honest registrations (ETH)": [paid(F) for F in inp.F_grid_eth]})
    fc.to_csv(RES / "s4_fee_cost.csv", index=False)
    write("fee_cost.md", md_table(fc, lambda v: plain(v) if v < 1 else f"{v:,.1f}"))  # fees below 1 ETH, totals above

    # which constant fee keeps the window under the target, with the contract deployed 30 (central timeline) or fewer days
    # before activation
    periods = [tl_c.t_A / BLOCKS_PER_DAY, *inp.fee_sweep_pre_registration_days]
    fr = pd.read_csv(RES / "s3_fee_pre_registration.csv").assign(W_eth=lambda d: d.W_eth.astype(int), days=lambda d: days(d.delta_blocks))
    cf = pd.concat([win[~win.sensitivity & (win.policy == "constant")].assign(pre_registration_days=periods[0]), fr])
    rows = []
    for (per, d, C, W), sub in cf.groupby(["pre_registration_days", "demand", "C_H", "W_eth"]):
        s = sub.sort_values("F_eth")
        for tn, tb in inp.targets_blocks.items():
            r = fee_interval(s.F_eth.to_numpy(), s.delta_blocks.to_numpy(), tb, inp.C_H_eth[C])
            rows.append(dict(pre_registration_days=per, demand=d, C_H=C, W_eth=W, target=tn, **r,
                             best_F_eth=float(s.F_eth.iloc[np.argmin(s.delta_blocks.to_numpy())]),
                             best_days=float(s.days.min()), ref_days=float(s.days[np.isclose(s.F_eth, inp.F_eth)].iloc[0])))
    fs = pd.DataFrame(rows).sort_values("pre_registration_days", ascending=False, kind="stable")  # central timeline first
    fs.to_csv(RES / "s4_fee_choice.csv", index=False)
    t = fs[(fs.demand == inp.demand_central) & (fs.W_eth.isin(PAIR))]
    t = t.pivot_table(index=["pre_registration_days", "C_H", "W_eth"], columns="target", values="interval", aggfunc="first")[list(inp.targets_blocks)]
    t = t.reset_index().sort_values("pre_registration_days", ascending=False, kind="stable")
    write("fee_choice.md", md_table(t.rename(columns={"pre_registration_days": PERIOD})))
    t = fs[(fs.target == inp.target_central)][["pre_registration_days", "demand", "C_H", "W_eth", "best_F_eth", "best_days", "ref_days"]].drop_duplicates()
    t = t[t.W_eth.isin(BUDGETS)].assign(best_days=lambda d: d.best_days.map(fd), ref_days=lambda d: d.ref_days.map(fd))
    write("fee_best.md", md_table(t.rename(columns={"pre_registration_days": PERIOD, "best_F_eth": "fee with shortest window (ETH)",
                                                    "best_days": "its window (days)", "ref_days": "window at 0.0005 ETH (days)"}), "{:,.3g}"))
    fee_elbows(inp, cf, periods, paid, fd)

    # elasticity sensitivity and pre-activation feasibility
    s = win[win.sensitivity & (win.C_H == inp.C_H_central)]
    s = pd.concat([s, ref[(ref.demand == inp.demand_central) & (ref.C_H == inp.C_H_central)]])
    s = s[(s.policy != "constant") | np.isclose(s.F_eth, inp.F_eth)]
    t = s.pivot_table(index=["epsilon", "policy"], columns="W_eth", values="days")[BUDGETS].reset_index()
    t["policy"] = t.policy.map(LABEL)
    t.columns = ["elasticity", "policy"] + [f"{w:,} ETH" for w in BUDGETS]
    write("elasticity.md", md_table(t, fd))
    pre = pd.read_csv(RES / "s3_pre_activation.csv")
    pre["policy"] = pre.policy.map(LABEL)
    write("pre_activation.md", md_table(pre.rename(columns={
        "per_block_max": "most spam per block (stationary)", "per_block_needed": "spam per block needed",
        "B_pre_gwei": "base fee held (gwei)", "records": "spam written", "cost_eth": "its cost (ETH)", "delta_blocks": "window (blocks)"})))
    pre_spam_table(inp)

    # figures
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    for ax, C in zip(axes, inp.C_H_eth):
        for p in POLICIES:
            band = ref[(ref.policy == p) & (ref.C_H == C)].pivot_table(index="W_eth", columns="demand", values="days")
            ax.fill_between(band.index, band.min(axis=1), band.max(axis=1), color=COLOR[p], alpha=0.12, lw=0)
            ax.plot(band.index, band[inp.demand_central], color=COLOR[p], lw=2, label=LABEL[p])
        lead_lines(ax, inp)
        ax.set(xscale="log", yscale="log", title=f"C_H = {inp.C_H_eth[C]:g} ETH", xlabel="attacker budget (ETH)")
        style(ax)
    axes[0].set_ylabel("exposure window (days)")
    axes[0].legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "delta_vs_budget.png", dpi=150)

    ex = pd.read_csv(RES / "s3_path_examples.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for p, e in ex.groupby("policy"):
        axes[0].plot(e.t, e.B_gwei, color=COLOR[p], lw=2, label=f"{LABEL[p]}: {e.attack.iloc[0]}")
        axes[1].plot(e.t, days(e.queue / M_R), color=COLOR[p], lw=2)
    axes[0].set(xscale="symlog", yscale="log", xlabel="block since attack start", ylabel="base fee (gwei)")
    axes[1].set(xscale="symlog", xlabel="block since attack start", ylabel="spam queue (days to drain)")
    axes[0].legend(frameon=False, fontsize=9)
    for ax in axes:
        style(ax)
    fig.suptitle(f"Best attack with 100,000 ETH, central demand, C_H = {inp.C_H_eth[inp.C_H_central]:g} ETH", fontsize=11)
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "attack_paths.png", dpi=150)

    shades = dict(zip(inp.C_H_eth, ("#84b9f3", "#257de0", "#0e3d7e")))  # one hue, light to dark with C_H
    W_ends = (int(inp.budgets_eth[0]), int(inp.budgets_eth[-1]))  # smallest and largest budget
    fig, axes = plt.subplots(len(periods), 2, figsize=(12, 3.2 * len(periods)), sharex=True, sharey=True, squeeze=False)
    for row, per in zip(axes, periods):
        c_ = cf[(cf.pre_registration_days == per) & (cf.F_eth > 0)]
        for ax, W in zip(row, W_ends):
            for C, C_eth in inp.C_H_eth.items():
                band = c_[(c_.C_H == C) & (c_.W_eth == W)].pivot_table(index="F_eth", columns="demand", values="days")
                band = band[np.isfinite(band).all(axis=1)]
                ax.fill_between(band.index, band.min(axis=1), band.max(axis=1), color=shades[C], alpha=0.12, lw=0)
                s = c_[(c_.demand == inp.demand_central) & (c_.C_H == C) & (c_.W_eth == W)].sort_values("F_eth")
                s = s[np.isfinite(s.days)]
                ax.plot(s.F_eth, s.days, color=shades[C], lw=2, marker="o", ms=4, label=f"C_H = {C_eth:g} ETH")
            ax.axvline(inp.F_eth, color="#666666", lw=0.8)
            ax.text(inp.F_eth * 1.1, 0.97, "EIP fee", color="#666666", fontsize=8, transform=ax.get_xaxis_transform(), va="top")
            lead_lines(ax, inp)
            ax.set(xscale="log", yscale="log", title=f"pre-registration time {per:g} days, attacker budget {W:,} ETH")
            ax.title.set_fontsize(10)
            style(ax)
        row[0].set_ylabel("exposure window (days)")
    for ax in axes[-1]:
        ax.set_xlabel("constant fee (ETH)")
    axes[0, 0].legend(frameon=False, fontsize=9, loc="lower left")
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "delta_vs_fee.png", dpi=150)

    # constant versus dynamic fee: windows by spending limit, two budgets
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    cd = ref[(ref.demand == inp.demand_central) & ref.policy.isin(["constant", "dynamic"])]
    x = np.arange(len(inp.C_H_eth))
    for ax, W in zip(axes, PAIR):
        for k, p in enumerate(("constant", "dynamic")):
            h = [float(cd[(cd.policy == p) & (cd.C_H == C) & (cd.W_eth == W)].days.iloc[0]) for C in inp.C_H_eth]
            bars = ax.bar(x + (k - 0.5) * 0.38, h, 0.36, color=COLOR[p], label=LABEL[p])
            for b, v in zip(bars, h):
                ax.annotate(f"{fd(v)} d", (b.get_x() + b.get_width() / 2, v), xytext=(0, 2), textcoords="offset points",
                            ha="center", fontsize=8, color="#191919")
        ax.axhline(days(inp.targets_blocks[inp.target_central]), color="#999999", lw=0.8, ls="--")
        ax.set(title=f"attacker budget {W:,} ETH", xlabel="validator spending limit C_H (ETH)",
               xticks=x, xticklabels=[f"{v:g}" for v in inp.C_H_eth.values()])
        style(ax)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("exposure window (days)")
    axes[0].annotate(inp.target_central, (-0.45, days(inp.targets_blocks[inp.target_central])), xytext=(0, 2),
                     textcoords="offset points", color="#666666", fontsize=8)
    axes[0].legend(frameon=False, fontsize=9, loc="upper right")
    fig.tight_layout()
    log_labels(fig)
    fig.savefig(FIG / "constant_vs_dynamic.png", dpi=150)

    pre_registration(inp)
    exposure_window_diagram(tl_c)
    attack_map(ref, inp)
    print(f"wrote tables to {TAB} and figures to {FIG}")


def fee_elbows(inp, cf: pd.DataFrame, periods: list, paid, fd) -> dict:
    """Elbow of the window-versus-total-paid curve over the constant-fee grid (answers.fee_elbow) per period, C_H and
    budget, central demand: fee_elbow.md, and the grid up to the shortest window at the central C_H in fee_marginal.md.
    Returns {(period, C_H, budget): elbow fee}."""
    rows, out, marg = [], {}, {}
    for per in periods:
        for C in inp.C_H_eth:
            for W in BUDGETS:
                s = cf[(cf.pre_registration_days == per) & (cf.demand == inp.demand_central) & (cf.C_H == C) & (cf.W_eth == W)].sort_values("F_eth")
                F, d, cost = s.F_eth.to_numpy(), s.days.to_numpy(), np.array([paid(f) for f in s.F_eth])
                e, b = fee_elbow(cost, d)
                r = np.flatnonzero(np.isclose(F, inp.F_eth))[0]
                out[(per, C, W)] = F[e]
                rows.append({PERIOD: per, "C_H": C, "budget (ETH)": W, "elbow fee (ETH)": F[e], "its window (days)": d[e],
                             "paid at the elbow (ETH)": cost[e], "window at 0.0005 ETH (days)": d[r], "paid at 0.0005 ETH (ETH)": cost[r],
                             "shortest window (days)": d[b], "its fee (ETH)": F[b]})
                if C == inp.C_H_central and W in PAIR:
                    marg[f"{per:g} days, {W:,} ETH"] = {f: (f"**{fd(x)}**" if i == e else fd(x)) for i, (f, x) in enumerate(zip(F[: b + 1], d[: b + 1]))}
    t = pd.DataFrame(rows)
    t.to_csv(RES / "s4_fee_elbow.csv", index=False)
    for c in ("its window (days)", "window at 0.0005 ETH (days)", "shortest window (days)"):
        t[c] = t[c].map(fd)
    write("fee_elbow.md", md_table(t, lambda v: plain(v) if v < 1 else f"{v:,.0f}"))
    m = pd.DataFrame(marg).sort_index().fillna("")
    m.insert(0, f"paid by {inp.N_H:,} honest registrations (ETH)", [f"{paid(f):,.0f}" for f in m.index])
    write("fee_marginal.md", md_table(m.rename_axis("fee (ETH)").reset_index(), lambda v: plain(v))
          + "\nWindows in days; the bold cell is the elbow (fee_elbow.md).\n")
    return out


PRE_SPAM_GWEI = (0.0159, 0.1, 1.585, 10, 63.1, 1000)  # pre-spam levels shown besides B0 (nearest run level)


def pre_spam_table(inp) -> None:
    """Pre-spam before activation (results/s3_pre_spam.csv) at the base fee it holds, B0 and a few levels, per demand case."""
    ps = pd.read_csv(RES / "s3_pre_spam.csv")
    ps = ps[ps.epsilon == ps.demand.map({d: c.epsilon for d, c in inp.demand_cases.items()})]  # without the elasticity runs
    rows = []
    for d in inp.demand_cases:
        s = ps[ps.demand == d].reset_index(drop=True)
        near = {int(np.argmin(abs(np.log(s.B_pre_gwei / b)))) for b in PRE_SPAM_GWEI if b > s.B_pre_gwei.iloc[0]}
        rows.append(s.loc[sorted({0} | near)])
    t = pd.concat(rows)[["demand", "B_pre_gwei", "records_per_block", "records", "gas_cost_per_record_eth", "drain_days"]]
    t["records"] = t.records / 1e6
    write("pre_spam.md", md_table(t.rename(columns={
        "B_pre_gwei": "B_pre (gwei)", "records_per_block": "records per block",
        "records": f"records over {inp.timelines[inp.timeline_central].t_A / BLOCKS_PER_DAY:g} days (M)",
        "gas_cost_per_record_eth": "gas per record (ETH)", "drain_days": "drain (days)"}),
        lambda v: np.format_float_positional(v, precision=3, unique=False, fractional=False, trim="-")))


def pre_registration(inp) -> None:
    """Windows of the three policies against the largest budget as the time from deployment to activation varies
    (results/s3_pre_registration.csv): tables at central demand and at the central C_H, and one panel per C_H."""
    pr = pd.read_csv(RES / "s3_pre_registration.csv")
    pr["days"] = days(pr.delta_blocks)
    fd, grid, W = fmt_window(inp), inp.pre_registration_days, inp.budgets_eth[-1]
    for name, idx, d in (("pre_registration.md", "C_H", pr[pr.demand == inp.demand_central]),
                         ("pre_registration_by_demand.md", "demand", pr[pr.C_H == inp.C_H_central])):
        t = d.pivot_table(index=[idx, "policy"], columns="pre_registration_days", values="days")[grid].reset_index()
        t["policy"] = t.policy.map(LABEL)
        t.columns = [idx, "policy"] + [f"{x:g} days" for x in grid]
        write(name, md_table(t, fd))
    a = pr[(pr.demand == inp.demand_central)][["C_H", "policy", "pre_registration_days", "days", "attack", "B_h_gwei"]].copy()
    a["policy"], a["days"], a["attack"] = a.policy.map(LABEL), a.days.map(fd), a.attack.str.replace("junk", "spam")
    write("pre_registration_attacks.md", md_table(a.rename(columns={"pre_registration_days": "deployment to activation (days)",
                                                                    "days": "window (days)", "B_h_gwei": "held base fee (gwei)"}), "{:,.3g}"))

    tl = inp.timelines[inp.timeline_central]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    for ax, C in zip(axes, inp.C_H_eth):
        for p in POLICIES:
            band = pr[(pr.policy == p) & (pr.C_H == C)].pivot_table(index="pre_registration_days", columns="demand", values="days")
            ax.fill_between(band.index, band.min(axis=1), band.max(axis=1), color=COLOR[p], alpha=0.12, lw=0)
            ax.plot(band.index, band[inp.demand_central], color=COLOR[p], lw=2, marker="o", ms=4, label=LABEL[p])
        ax.axvline(tl.t_A / BLOCKS_PER_DAY, color="#666666", lw=0.8)
        ax.text(tl.t_A / BLOCKS_PER_DAY + 0.8, 0.97, "central timeline", color="#666666", fontsize=8,
                transform=ax.get_xaxis_transform(), va="top")
        week = days(inp.targets_blocks["1 week"])
        ax.axhline(week, color="#999999", lw=0.8, ls="--")
        ax.text(grid[-1], week - 0.6, "1 week", color="#666666", fontsize=8, ha="right", va="top")
        ax.axhline(30, color="#999999", lw=0.8, ls="--")
        ax.text(grid[0], 30.6, "1 month", color="#666666", fontsize=8, va="bottom")  # left, clear of the rising lines
        ax.set(title=f"C_H = {inp.C_H_eth[C]:g} ETH", xlabel="pre-registration time (days)", xticks=grid, ylim=(0, None))
        style(ax)
    axes[0].set_ylabel("exposure window (days)")
    axes[0].legend(frameon=False, fontsize=9, loc="upper left")
    fig.suptitle(f"Attacker budget {W:,.0f} ETH", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "pre_registration.png", dpi=150)


ATTACK = {"burst": ("B", "burst", "#f2a600"), "rebuild": ("R", "rebuild", "#6a4ce2"),
          "lockout": ("L", "lockout", "#ee7fac"), "lockout + junk": ("LS", "lockout with spam", "#008a17")}  # slots 4-7


def attack_kind(name: str) -> str:
    """Collapse the model's attack labels to the four kinds in the report: drop where the spam is written."""
    return name.split(" (")[0]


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
