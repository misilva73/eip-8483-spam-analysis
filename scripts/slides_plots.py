"""Slide figures for the EIP-8483 spam deck (Marp, 16:9).

Reads results/s3_*.csv and results/s4_fee_cost.csv (written by run_all.sh) and the gas table from the inputs, and writes
report/figures/slides/*.png. Run with `.venv/bin/python scripts/slides_plots.py`.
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

from eip8483.answers import days  # noqa: E402
from eip8483.constants import BLOCKS_PER_DAY, M_R, T_G  # noqa: E402
from eip8483.inputs import load_inputs  # noqa: E402

RES, OUT = ROOT / "results", ROOT / "report" / "figures" / "slides"
COLOR = {"constant": "#257de0", "gas_only": "#f47230", "dynamic": "#00b894", "proposed": "#6c5ce7"}
GREY, DARK, LIGHT = "#666666", "#191919", "#999999"
BUDGETS = [10_000, 100_000, 500_000, 1_000_000]
PROPOSED_F, PROPOSED_DAYS = 0.003, 14.0  # the suggested policy (ethresearch_post.md, "Which constant fee?")
DPI = 200

plt.rcParams.update({
    "font.size": 16, "axes.labelsize": 17, "xtick.labelsize": 15, "ytick.labelsize": 15,
    "axes.labelcolor": DARK, "xtick.color": GREY, "ytick.color": GREY, "axes.edgecolor": LIGHT,
    "axes.spines.top": False, "axes.spines.right": False, "savefig.bbox": "tight", "savefig.pad_inches": 0.15,
})


def human(d: float) -> str:
    """Days as the post writes lead times: 8min, 18h14min, 7d12h (rounded to the minute below a day, to the hour above)."""
    if d < 1:
        m = int(round(d * 24 * 60))
        h, m = divmod(m, 60)
        if h == 24:
            return "1d0h"
        return f"{m}min" if h == 0 else f"{h}h{m}min"
    h = int(round(d * 24))
    return f"{h // 24}d{h % 24}h"


def plain(v, _=None) -> str:
    """Tick label as a plain number: 0.001, 1, 1,000 (no powers of ten)."""
    return f"{v:,.0f}" if v >= 1 else np.format_float_positional(v, trim="-")


def eth(v: float) -> str:
    return f"{v / 1e6:g}M" if v >= 1e6 else f"{v / 1e3:g}k"


def grid(ax, axis="both") -> None:
    ax.grid(True, axis=axis, color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)


def ref_lines(ax, lines: dict, x: float = 0.005, size: int = 13) -> None:
    """Dashed horizontal reference lines (days), labelled just above at the left edge (x in axes coordinates)."""
    log = ax.get_yscale() == "log"
    for name, v in lines.items():
        ax.axhline(v, color=LIGHT, lw=1, ls="--", zorder=0)
        ax.text(x, v * 1.08 if log else v, name, color=GREY, fontsize=size, transform=ax.get_yaxis_transform(),
                va="bottom")


def load():
    inp = load_inputs()
    win = pd.read_csv(RES / "s3_windows.csv")
    win = win[~win.sensitivity].assign(days=lambda d: days(d.delta_blocks), W_eth=lambda d: d.W_eth.astype(int))
    fr = pd.read_csv(RES / "s3_fee_pre_registration.csv").assign(days=lambda d: days(d.delta_blocks), W_eth=lambda d: d.W_eth.astype(int))
    pr = pd.read_csv(RES / "s3_pre_registration.csv").assign(days=lambda d: days(d.delta_blocks))
    return inp, win, fr, pr


def pick(df: pd.DataFrame, **kw) -> pd.DataFrame:
    m = np.ones(len(df), bool)
    for k, v in kw.items():
        m &= np.isclose(df[k], v, rtol=0, atol=1e-15) if isinstance(v, float) else (df[k] == v).to_numpy()
    return df[m]


def lead_times(inp, win, fr) -> dict:
    """Windows (days) at the four budgets, central demand: {C_H key: {series: [days per budget]}}."""
    d = inp.demand_central
    out = {}
    for C in inp.C_H_eth:
        cur = pick(win, policy="constant", F_eth=inp.F_eth, C_H=C, demand=d).set_index("W_eth").days
        pro = pick(fr, F_eth=PROPOSED_F, C_H=C, demand=d, pre_registration_days=PROPOSED_DAYS).set_index("W_eth").days
        dyn = pick(win, policy="dynamic", C_H=C, demand=d).set_index("W_eth").days
        out[C] = {k: [float(s[W]) for W in BUDGETS] for k, s in (("current", cur), ("proposed", pro), ("dynamic", dyn))}
    return out


# 1 -------------------------------------------------------------------------------------------------------------------
def spam_gas(inp) -> list:
    """Spam requests per block at the gas target, by what the zero consolidation overwrites (constant fee).
    Same capacity rule as the gas table in s4_report.py: the binding one of execution and state gas, each against T_G."""
    g = inp.gas["constant"]
    cap = lambda x: min(T_G // x.e if x.e else 10**9, T_G // x.s if x.s else 10**9)  # noqa: E731
    rows = [("an empty slot", cap(g.attacker_new), False),
            ("an honest validator's old record", cap(g.attacker_honest), False),
            ("the attacker's own identical record", cap(g.attacker_own), True)]
    fig, ax = plt.subplots(figsize=(12, 4.6))
    y = np.arange(len(rows))[::-1]
    for yi, (name, n, hi) in zip(y, rows):
        ax.barh(yi, n, 0.62, color=COLOR["constant"] if hi else "#b9cde6")
        ax.text(n + 60, yi, f"{n:,}", va="center", fontsize=20, fontweight="bold" if hi else "normal", color=DARK)
    ax.axvline(M_R, color=DARK, lw=2, ls="--")
    ax.text(M_R + 60, y[0] + 0.55, f"queue drains {M_R:,} / block", fontsize=15, color=DARK, va="center")
    ax.set_yticks(y, [r[0] for r in rows], fontsize=17)
    ax.set(xlim=(0, 5300), ylim=(-0.5, len(rows) - 0.2))
    ax.set_xlabel(f"spam requests per block at the {T_G / 1e6:g}M gas target")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.tick_params(axis="y", length=0, colors=DARK)
    grid(ax, "x")
    fig.savefig(OUT / "spam_gas.png", dpi=DPI)
    plt.close(fig)
    return [(r[0], r[1]) for r in rows]


# 2 -------------------------------------------------------------------------------------------------------------------
def pre_reg_effect(inp, pr) -> dict:
    """Window against the largest budget by pre-registration time, central C_H, three policies (band: low-high demand)."""
    C, grid_days = inp.C_H_central, inp.pre_registration_days
    current = inp.timelines[inp.timeline_central].t_A / BLOCKS_PER_DAY  # 30 days
    fig, ax = plt.subplots(figsize=(12, 5.6))
    vals = {}
    labels = {"constant": f"constant fee {inp.F_eth:g} ETH (EIP)", "gas_only": "gas only", "dynamic": "dynamic fee"}
    for p in ("gas_only", "dynamic", "constant"):
        band = pr[(pr.policy == p) & (pr.C_H == C)].pivot_table(index="pre_registration_days", columns="demand", values="days")
        ax.fill_between(band.index, band.min(axis=1), band.max(axis=1), color=COLOR[p], alpha=0.10, lw=0)
        s = band[inp.demand_central]
        ax.plot(s.index, s, color=COLOR[p], lw=3.5 if p == "constant" else 2.5, marker="o", ms=7 if p == "constant" else 5,
                zorder=3)
        vals[p] = s
    # direct labels at the right end
    ax.text(61, vals["gas_only"].iloc[-1], labels["gas_only"], color=COLOR["gas_only"], va="center", fontsize=16)
    ax.text(61, vals["constant"].iloc[-1], labels["constant"], color=COLOR["constant"], va="center", fontsize=16, fontweight="bold")
    ax.text(61, vals["dynamic"].iloc[-1], labels["dynamic"], color=COLOR["dynamic"], va="center", fontsize=16)
    for x, name, col in ((current, "current\n30 days", COLOR["constant"]), (PROPOSED_DAYS, "14 days,\nsame fee", COLOR["constant"])):
        ax.axvline(x, color=col, lw=1.5, ls=":", zorder=1)
        v = float(vals["constant"][x])
        ax.plot(x, v, "o", ms=14, mfc="none", mec=col, mew=2.5, zorder=4)
        ax.annotate(f"{name}\n{human(v)}", (x, v), xytext=(-14, 26), textcoords="offset points", ha="right", va="bottom",
                    fontsize=16, color=col, fontweight="bold")
    ref_lines(ax, {"1 month": 30}, x=0.005)  # left: clear of the rising lines
    ref_lines(ax, {"1 week": 7}, x=0.995)  # right: clear of the 7-day points
    ax.texts[-1].set_ha("right")
    ax.set(xlim=(4, 60.5), ylim=(0, 48), xticks=grid_days)
    ax.set_xlabel("pre-registration time: deployment to activation (days)")
    ax.set_ylabel("lead time needed (days)")
    grid(ax)
    fig.savefig(OUT / "pre_reg_effect.png", dpi=DPI)
    plt.close(fig)
    return {p: dict(zip(s.index, s.values)) for p, s in vals.items()}


# 3 -------------------------------------------------------------------------------------------------------------------
def fee_choice(inp, fr) -> dict:
    """Window against the constant fee at 14 days of pre-registration, C_H = 0.03 ETH, one line per budget (central demand)."""
    C = min(inp.C_H_eth, key=inp.C_H_eth.get)  # the validators who will pay least
    shades = dict(zip(BUDGETS, ("#b9cde6", "#7ba7dc", "#3f73b8", "#0e3d7e")))
    d = fr[(fr.pre_registration_days == PROPOSED_DAYS) & (fr.demand == inp.demand_central) & (fr.C_H == C) & (fr.F_eth > 0)]
    fig, ax = plt.subplots(figsize=(12, 5.8))
    best = {}
    for W in BUDGETS:
        s = d[d.W_eth == W].sort_values("F_eth")
        s = s[np.isfinite(s.days)]
        ax.plot(s.F_eth, s.days, color=shades[W], lw=3, marker="o", ms=4.5, zorder=3)
        ax.text(s.F_eth.iloc[-1] * 1.15, s.days.iloc[-1], f"{eth(W)} ETH", color=shades[W], va="center", fontsize=16,
                fontweight="bold")
        full = d[d.W_eth == W]
        i = full.days.idxmin()
        best[W] = (float(full.F_eth[i]), float(full.days[i]))
    ax.set(xscale="log", yscale="log", xlim=(8e-6, 0.12), ylim=(0.07, 150))
    ax.axvline(inp.F_eth, color=COLOR["constant"], lw=2, ls="--", zorder=2)
    ax.text(inp.F_eth / 1.12, 100, f"EIP {inp.F_eth:g}", color=COLOR["constant"], ha="right", va="center", fontsize=16,
            fontweight="bold")
    ax.axvline(PROPOSED_F, color=COLOR["proposed"], lw=2.5, zorder=2)
    ax.text(PROPOSED_F * 1.12, 100, f"proposed {PROPOSED_F:g}", color=COLOR["proposed"], ha="left", va="center", fontsize=16,
            fontweight="bold")
    ax.text(1.1e-5, 0.085, "higher fee →\nspam costs more ↓", fontsize=16, color=DARK, va="bottom")
    ax.text(0.115, 0.085, "higher fee →\nlockout cheaper ↑", fontsize=16, color=DARK, va="bottom", ha="right")
    ax.set_yticks([1 / 24 * 4, 1, 7, 30], ["4 hours", "1 day", "1 week", "1 month"])
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_xlabel("constant fee (ETH, log scale)")
    ax.set_ylabel("lead time needed (log scale)")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(plain))
    grid(ax)
    fig.savefig(OUT / "fee_choice.png", dpi=DPI)
    plt.close(fig)
    return best


# 4 -------------------------------------------------------------------------------------------------------------------
TIME_TICKS = {"10 min": 1 / 144, "1 hour": 1 / 24, "1 day": 1, "1 week": 7, "1 month": 30}


def series(inp) -> dict:
    t_A = inp.timelines[inp.timeline_central].t_A / BLOCKS_PER_DAY
    return {"current": (f"current EIP: {inp.F_eth:g} ETH, {t_A:g} days", "constant", 1.0),
            "proposed": (f"proposed: {PROPOSED_F:g} ETH, {PROPOSED_DAYS:g} days", "proposed", 1.0),
            "dynamic": ("dynamic fee (reference)", "dynamic", 0.55)}


def bars(ax, lt: dict, ser: dict, width: float, label_size: int) -> None:
    x = np.arange(len(BUDGETS))
    for k, (key, (_, c, a)) in enumerate(ser.items()):
        v = lt[key]
        b = ax.bar(x + (k - 1) * width, v, width * 0.92, color=COLOR[c], alpha=a, zorder=3)
        for r, val in zip(b, v):
            ax.text(r.get_x() + r.get_width() / 2, val * 1.12, human(val), ha="center", va="bottom", rotation=90,
                    fontsize=label_size, color=DARK, fontweight="bold" if key == "proposed" else "normal")
    ax.set_yscale("log")
    ax.set_yticks(list(TIME_TICKS.values()), list(TIME_TICKS))
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.grid(True, axis="y", color=LIGHT, lw=0.8, ls="--")
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", length=0)
    ax.tick_params(axis="y", length=0, colors=DARK)
    ax.spines["left"].set_visible(False)


def legend(fig, ser: dict, y: float) -> None:
    handles = [matplotlib.patches.Patch(color=COLOR[c], alpha=a, label=lab) for lab, c, a in ser.values()]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=15, bbox_to_anchor=(0.5, y),
               handlelength=1.2, columnspacing=1.5)


def lead_time_figs(inp, lt: dict) -> None:
    C, ser = inp.C_H_central, series(inp)
    fig, ax = plt.subplots(figsize=(12, 6))
    bars(ax, lt[C], ser, 0.27, 15)
    ax.set_ylim(1 / 48, 75)
    ax.set_xticks(np.arange(len(BUDGETS)), [f"{W:,}" for W in BUDGETS])
    ax.set_xlabel("attacker budget (ETH)")
    legend(fig, ser, 0.98)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT / "lead_times.png", dpi=DPI)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(15, 5.8), sharey=True)
    for ax, (Ck, Cv) in zip(axes, inp.C_H_eth.items()):
        bars(ax, lt[Ck], ser, 0.28, 12)
        ax.set_ylim(1 / 288, 160)
        ax.set_title(f"$C_H$ = {Cv:g} ETH", fontsize=18, color=DARK, fontweight="bold" if Ck == C else "normal")
        ax.set_xticks(np.arange(len(BUDGETS)), [eth(W) for W in BUDGETS])
    axes[1].set_xlabel("attacker budget (ETH)")
    legend(fig, ser, 0.97)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / "lead_times_all.png", dpi=DPI)
    plt.close(fig)


# 5 -------------------------------------------------------------------------------------------------------------------
def honest_cost(inp, lt: dict) -> dict:
    """Fees and gas paid by all honest registrations at the EIP's fee and the proposed one, with the lead time against 100k ETH."""
    fc = pd.read_csv(RES / "s4_fee_cost.csv")
    fc = fc.set_index(fc.columns[0])[fc.columns[1]]
    vals = {k: float(fc[np.isclose(fc.index, F)].iloc[0]) for k, F in (("current", inp.F_eth), ("proposed", PROPOSED_F))}
    i100 = BUDGETS.index(100_000)
    lead = {k: lt[inp.C_H_central][k][i100] for k in vals}
    ser = series(inp)
    fig, ax = plt.subplots(figsize=(11, 4.2))
    y = [1, 0]
    for yi, k in zip(y, vals):
        col = COLOR[ser[k][1]]
        ax.barh(yi, vals[k], 0.6, color=col)
        ax.text(vals[k] + 70, yi + 0.06, f"≈{vals[k]:,.0f} ETH", va="bottom", fontsize=20, fontweight="bold", color=col)
        ax.text(vals[k] + 70, yi - 0.02, f"lead time vs 100k ETH: {human(lead[k])}", va="top", fontsize=15, color=GREY)
    ax.set_yticks(y, [ser[k][0].replace(": ", "\n") for k in vals], fontsize=16)
    ax.tick_params(axis="y", length=0, colors=DARK)
    ax.set(xlim=(0, 5600), ylim=(-0.5, 1.5))
    ax.set_xlabel(f"paid by {inp.N_H:,} honest registrations (ETH)")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    grid(ax, "x")
    fig.savefig(OUT / "honest_cost.png", dpi=DPI)
    plt.close(fig)
    return {k: (vals[k], lead[k]) for k in vals}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    inp, win, fr, pr = load()
    lt = lead_times(inp, win, fr)

    print("1 spam_gas:", spam_gas(inp))
    pr_vals = pre_reg_effect(inp, pr)
    print("2 pre_reg_effect (central C_H, central demand, 1M ETH):")
    for p, v in pr_vals.items():
        print("  ", p, {k: human(x) for k, x in v.items()})
    best = fee_choice(inp, fr)
    print("3 fee_choice: shortest window per budget (C_H 0.03, 14 days, central demand):",
          {W: (F, human(dd)) for W, (F, dd) in best.items()})
    lead_time_figs(inp, lt)
    print("4 lead_times (central demand):")
    for C, s in lt.items():
        for k, v in s.items():
            print(f"   C_H={inp.C_H_eth[C]:g} {k:9s}", [human(x) for x in v])
    print("5 honest_cost:", {k: (round(v, 1), human(t)) for k, (v, t) in honest_cost(inp, lt).items()})
    print(f"wrote figures to {OUT}")


if __name__ == "__main__":
    main()
