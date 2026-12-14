"""Step 5: turn exposure windows into answers (PLAN.md step 5, MODEL.md section 6).

Reads the step 4 windows (results/s4_exposure.csv, results/s4_fee_grid.csv) when present and
falls back to step 3 (results/s3_*.csv) with a warning. Writes results/s5_*.csv,
report/tables/s5_*.md and report/figures/s5_*.png. Every output names the source it used. Deterministic.

    MPLCONFIGDIR=$TMPDIR/mpl .venv/bin/python scripts/s5_answers.py [--inputs-dir inputs] [--results-dir results]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from eip8483 import answers as Q  # noqa: E402
from eip8483 import attacks as A  # noqa: E402
from eip8483.constants import BLOCKS_PER_HOUR, T_R, WEI_PER_ETH  # noqa: E402
from eip8483.inputs import InputError, eth_to_wei, load_inputs  # noqa: E402

HEAD_BUDGETS = [100, 500, 1000, 5000]
KEY_BUDGETS = [1000, 5000]
PROTECTED = [500, 1000, 5000]
PL, AL, LET = Q.POLICY_LABEL, Q.ATTACK_LABEL, Q.ATTACK_LETTER


def write_table(path: Path, title: str, df: pd.DataFrame, note: str, source_note: str, floatfmt: str = "{:,.3g}") -> None:
    text = f"**{title}**\n\n" + Q.md_table(df, floatfmt) + "\n" + (note + " " if note else "") + source_note + "\n"
    path.write_text(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inputs-dir", default=str(ROOT / "inputs"))
    ap.add_argument("--results-dir", default=str(ROOT / "results"))
    ap.add_argument("--report-dir", default=str(ROOT / "report"))
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args(argv)
    try:
        inp = load_inputs(args.inputs_dir)
    except InputError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    res = Path(args.results_dir)
    tab = Path(args.report_dir) / "tables"; tab.mkdir(parents=True, exist_ok=True)
    fig = Path(args.report_dir) / "figures"; fig.mkdir(parents=True, exist_ok=True)

    ex, src_e = Q.load_windows(res, "exposure")
    fg, src_f = Q.load_windows(res, "fee_grid")
    if src_e != src_f:
        print(f"WARNING: exposure from {src_e} but fee grid from {src_f}", file=sys.stderr)
    src = src_e if src_e == src_f else f"{src_e} (exposure) / {src_f} (fee grid)"
    src_note = (f"Source: {src} windows" + (" (step 4 refinement: base-fee and dynamic-fee lockouts from the block model with demand response, burst including its own price-out)." if src_e == "s4" else
                " (step 3 closed-form bounds; the step 4 refinement was not available, so base-fee lockout windows are floors)."))

    profiles = Q.load_profiles(args.inputs_dir)
    pnames = [p["name"] for p in profiles]
    n_hs = Q.n_h_values(args.inputs_dir)
    N = n_hs[0]
    tls = {t.name: Q.arrival_timeline(t) for t in inp.timelines}
    dcen = inp.demand_central
    ch_cen = inp.C_H_central or "central"
    tl_cen = next(t.name for t in inp.timelines if t.central)
    p_cen = pnames[0]

    # ---------------------------------------------------------------- Q1/Q2: windows and misses
    exm = Q.add_misses(ex, profiles, tls, n_hs)
    keep = ["source", "policy", "C_H", "C_H_eth", "demand", "timeline", "W_eth", "delta_blocks", "delta_hours", "setting_attack",
            "cost_burn_eth", "cost_tips_eth", "cost_fees_eth", "delta_pre", "delta_burst", "delta_burst_used", "delta_lock_base", "delta_lock_base_used",
            "delta_lock_dyn", "delta_lock_dyn_used", "delta_blocks_formula", "setting_attack_formula", "refined", "close_call"]
    keep += [c for c in exm.columns if c.startswith("share_") or c.startswith("misses_")]
    exm[keep].to_csv(res / "s5_exposure_misses.csv", index=False)
    cen = exm[(exm.demand == dcen) & (exm.timeline == tl_cen)]

    # window pivot
    w = cen[cen.W_eth.isin(HEAD_BUDGETS)].copy()
    w["cell"] = w.apply(lambda r: f"{r.delta_hours:.3g} ({LET[r.setting_attack]})", axis=1)
    wp = w.pivot_table(index=["C_H_eth", "policy"], columns="W_eth", values="cell", aggfunc="first").reset_index()
    wp["policy"] = wp.policy.map(PL)
    wp = wp.sort_values(["C_H_eth", "policy"], key=lambda s: s.map({v: i for i, v in enumerate(PL.values())}) if s.name == "policy" else s)
    wp.columns = ["C_H (ETH)", "policy"] + [f"W = {int(c):,} ETH" for c in wp.columns[2:]]
    write_table(tab / "s5_q1q2_window.md", f"Exposure window Δ(W) in hours and the attack that sets it (demand {dcen}, timeline {tl_cen})", wp,
                "b = deadline burst, L = base-fee lockout, D = dynamic-fee lockout. The pre-activation backlog never sets the window (block space).", src_note)

    # misses pivot
    m = cen[cen.W_eth.isin(KEY_BUDGETS)].copy()
    rows = []
    for _, r in m.iterrows():
        rows.append({"C_H (ETH)": r.C_H_eth, "policy": PL[r.policy], "W (ETH)": int(r.W_eth), "Δ (blocks)": r.delta_blocks,
                     "Δ (h)": r.delta_hours, "set by": AL[r.setting_attack],
                     **{f"misses, {p}": r[f"misses_{p}_{N}"] for p in pnames},
                     **{f"misses, {p}, N_H = {n:,}": r[f"misses_{p}_{n}"] for p in pnames for n in n_hs[1:]}})
    mt = pd.DataFrame(rows).sort_values(["C_H (ETH)", "W (ETH)"], kind="stable")
    write_table(tab / "s5_q1q2_misses.md", f"Extra deadline misses ΔN_miss = N_H × share registering in the last Δ blocks (N_H = {N:,} unless stated; demand {dcen}, timeline {tl_cen})",
                mt, "Misses scale linearly with N_H. Uniform: half register before activation, half evenly after. Late rush: 10% in the last day, 30% in the last week.", src_note, "{:,.3g}")

    # cost split
    cs = cen[cen.W_eth.isin(KEY_BUDGETS)][["C_H_eth", "policy", "W_eth", "setting_attack", "cost_burn_eth", "cost_tips_eth", "cost_fees_eth"]].copy()
    cs["policy"] = cs.policy.map(PL); cs["setting_attack"] = cs.setting_attack.map(AL)
    cs.columns = ["C_H (ETH)", "policy", "W (ETH)", "set by", "base-fee burn (ETH)", "tips (ETH)", "registration fees (ETH)"]
    write_table(tab / "s5_q1q2_cost_split.md", f"Attacker cost split of the attack that sets Δ(W) (demand {dcen}, timeline {tl_cen})", cs,
                "The burst under the constant fee spends at most its last block's worth of budget unspent, so its split sums to slightly less than W.", src_note, "{:,.4g}")

    # sensitivity: demand case and timeline at W = 5000
    W5 = max(inp.budgets_eth)
    sens = exm[(exm.W_eth == W5)].copy()
    srows = []
    for (ch, pol), g in sens.groupby(["C_H_eth", "policy"], sort=False):
        row = {"C_H (ETH)": ch, "policy": PL[pol]}
        for dn in inp.demand_cases:
            r = g[(g.demand == dn) & (g.timeline == tl_cen)].iloc[0]
            row[f"Δ (h), demand {dn}"] = f"{r.delta_hours:.3g} ({LET[r.setting_attack]})"
        for tn in tls:
            r = g[(g.demand == dcen) & (g.timeline == tn)].iloc[0]
            for p in pnames:
                row[f"misses {p}, {tn}"] = r[f"misses_{p}_{N}"]
        srows.append(row)
    write_table(tab / "s5_q1q2_sensitivity.md", f"Sensitivity at W = {W5:,.0f} ETH: Δ by demand case (timeline {tl_cen}) and misses by timeline (demand {dcen}, N_H = {N:,})",
                pd.DataFrame(srows), "The timeline does not change Δ, only how many register inside it.", src_note, "{:,.3g}")

    # ---------------------------------------------------------------- Q2: how each fee changes each attack's cost
    eff = attack_fee_effect(inp, ex, dcen, tl_cen)
    eff["source"] = src_e
    eff.to_csv(res / "s5_attack_fee_effect.csv", index=False)
    e5 = eff[(eff.C_H == ch_cen) & (eff.W_eth == W5)].copy()
    e5 = e5[["attack", "policy", "delta_blocks", "delta_hours", "setup_eth", "per_block_eth", "burn_eth", "tips_eth", "fees_eth", "how_fee_acts"]]
    e5["attack"] = e5.attack.map(AL); e5["policy"] = e5.policy.map(PL)
    e5.columns = ["attack", "policy", "Δ alone (blocks)", "Δ alone (h)", "setup cost (ETH)", "cost per block held (ETH)",
                  "burn (ETH)", "tips (ETH)", "reg. fees (ETH)", "what the fee does"]
    write_table(tab / "s5_attack_fee_effect.md", f"How each fee changes each attack (W = {W5:,.0f} ETH, C_H = {inp.C_H_eth[ch_cen]:g} ETH, demand {dcen}, timeline {tl_cen})", e5,
                "Setup cost: pre-activation = cost floor of a backlog reaching the deadline if block space allowed; burst = whole budget; lockouts = ramp. "
                "Cost per block held: burst = cost of the last burst block; lockouts = hold cost per block (base-fee lockout at its upper bound, ordinary users fully cut back). "
                "Burn, tips and fees: split of the whole budget spent on that attack.", src_note, "{:,.4g}")
    lk = eff[(eff.policy == "eip8483") & eff.attack.isin(["lockout_base_fee", "lockout_dynamic_fee"]) & (eff.W_eth == W5)]
    lrows = []
    for ch, g in lk.groupby("C_H_eth"):
        b = g[g.attack == "lockout_base_fee"].iloc[0]; d = g[g.attack == "lockout_dynamic_fee"].iloc[0]
        lrows.append({"C_H (ETH)": ch, "base-fee ramp (ETH)": b.setup_eth, "dynamic-fee ramp (ETH)": d.setup_eth,
                      "ramp ratio": b.setup_eth / d.setup_eth if d.setup_eth else np.nan,
                      "base-fee hold (ETH/block, upper bound)": b.per_block_eth, "dynamic-fee hold (ETH/block)": d.per_block_eth,
                      "hold ratio": b.per_block_eth / d.per_block_eth, f"Δ base-fee (h) at {W5:,.0f}": b.delta_hours,
                      f"Δ dynamic-fee (h) at {W5:,.0f}": d.delta_hours})
    write_table(tab / "s5_lockout_compare.md", f"Base-fee against dynamic-fee lockout at the same C_H, both under the EIP-8483 contract (demand {dcen})",
                pd.DataFrame(lrows), "Δ columns use the block-model values where step 4 provides them, otherwise the formula (base-fee: a floor).", src_note, "{:,.4g}")

    # ---------------------------------------------------------------- Q2: honest cost
    hc = Q.honest_cost_no_attack(inp, profiles, n_hs)
    hc["source"] = "inputs (no windows used)"
    hc.to_csv(res / "s5_honest_cost.csv", index=False)
    hg = Q.honest_gas(inp).set_index("policy")
    h0 = hc[(hc.demand == dcen) & (hc.timeline == tl_cen)]
    hrows = []
    for pol in PL:
        r = {p: h0[(h0.policy == pol) & (h0.profile == p)].iloc[0] for p in pnames}
        rc = r[p_cen]
        hrows.append({"policy": PL[pol], "gas before / after activation": f"{hg.loc[pol, 'gas_pre']:,} / {hg.loc[pol, 'gas_post']:,}",
                      "fee before activation (ETH)": rc.fee_pre_eth, "fee after activation (ETH)": rc.fee_post_eth,
                      "cost before activation (ETH)": rc.cost_pre_eth, "cost after activation (ETH)": rc.cost_post_eth,
                      **{f"total fees N_H·F, {p} (ETH)": r[p][f"total_fees_eth_{N}"] for p in pnames},
                      **{f"total cost incl. gas, {p} (ETH)": r[p][f"total_cost_eth_{N}"] for p in pnames}})
    write_table(tab / "s5_honest_cost.md", f"Honest cost per registration and in total, no attack (demand {dcen}: B0 = {inp.demand_cases[dcen].B0_wei / 1e9:.3g} gwei, τ_H = {inp.tau_H_wei / 1e9:.3g} gwei; N_H = {N:,})",
                pd.DataFrame(hrows), f"Share registering before activation: {', '.join(f'{p} {h0[h0.profile == p].share_pre.iloc[0]:.0%}' for p in pnames)}. "
                "EIP-8483 after activation charges the dynamic fee at an empty queue, 1 wei. Gas after activation is for reused slots; "
                f"a registration that is first in its block with an empty queue pays one or two extra state-gas slots ({', '.join(f'{PL[p]} {hg.loc[p, 'gas_post_first_empty']:,}' for p in PL)} gas), "
                "which adds under 0.00001 ETH at these prices. Totals scale linearly with N_H.", "Source: inputs only.", "{:,.4g}")
    ha = honest_cost_attack(inp, ex, dcen, tl_cen)
    ha["source"] = src_e
    ha.to_csv(res / "s5_honest_cost_attack.csv", index=False)
    hat = ha[ha.W_eth == W5][["C_H_eth", "policy", "attack", "sets_window", "price_eth", "fee_part_eth", "gas_part_eth", "pays_at_most_eth", "note"]].copy()
    hat["policy"] = hat.policy.map(PL); hat["attack"] = hat.attack.map(AL)
    hat.columns = ["C_H (ETH)", "policy", "attack", "sets Δ", "price held or reached (ETH)", "of which fee (ETH)", "of which gas (ETH)",
                   "an honest registrant who gets in pays at most (ETH)", "note"]
    write_table(tab / "s5_honest_cost_attack.md", f"What an honest registrant pays during each attack (W = {W5:,.0f} ETH, demand {dcen})", hat,
                "Lockouts hold the price just above C_H, so the validators who still register pay about C_H and the rest wait. "
                "Under the base-fee lockout the price is almost all burned gas; under the dynamic-fee lockout it is mostly the registration fee.", src_note, "{:,.3g}")

    bw = ha[(ha.attack == "burst") & ha.W_eth.isin(HEAD_BUDGETS) & (ha.policy != "eip8483")][
        ["C_H_eth", "policy", "W_eth", "delta_burst_blocks", "wait_after_blocks", "priced_out_burst_blocks", "priceout_s4_blocks",
         "delta_burst_used_blocks", "delta_window_blocks"]].copy()
    bw["policy"] = bw.policy.map(PL); bw["W_eth"] = bw.W_eth.astype(int)
    bw.columns = ["C_H (ETH)", "policy", "W (ETH)", "Δ burst, formula (blocks)", "blocks after the burst until affordable",
                  "price-out, step 5 check (blocks)", "price-out, step 4 (blocks)", f"Δ burst used ({src_e})", "Δ(W) used (blocks)"]
    write_table(tab / "s5_burst_price_wait.md", f"Check: the deadline burst's own price-out, step 5 estimate against step 4 (demand {dcen})", bw,
                "Honest validators arriving while the burst's base fee is above B* wait until it falls back (at most 12.5% per block once the burst stops), "
                "then queue behind what is left of the backlog. The wait overlaps the backlog drain, so the window grows by about the number of priced-out burst blocks. "
                + ("Step 4 folds its price-out into delta_burst_refined and delta_blocks_refined, which are used as is; the step 5 estimate is only a check and is never added. " if src_e == "s4" else "On s3 the price-out is not in Δ(W); the step 5 estimate is shown only as a check. ")
                + "EIP-8483 is unaffected (its one-block burst clears within a block).", src_note, "{:,.3g}")

    # ---------------------------------------------------------------- Q3: fee selection
    gas_avg = {}
    for dn in inp.demand_cases:
        for tn in tls:
            gas_avg[(dn, tn)] = float(hc[(hc.policy == "constant") & (hc.demand == dn) & (hc.timeline == tn) & (hc.profile == p_cen)].gas_avg_eth.iloc[0])
    fs = Q.fee_selection(fg, inp, gas_avg, N)
    fs["source"] = src_f
    fs.to_csv(res / "s5_fee_selection.csv", index=False)
    fh = fs[(fs.demand == dcen) & (fs.timeline == tl_cen) & fs.W_eth.isin(PROTECTED)].copy()
    frows = []
    for _, r in fh.iterrows():
        frows.append({"C_H (ETH)": r.C_H_eth, "Δ*": r.target, "W_p (ETH)": int(r.W_eth), "F* (ETH)": r.F_star_eth,
                      "feasible fees (ETH)": r.interval, "upper end set by": {"target": "target", "priced_out": "pricing out", "grid_end": "grid end", "": ""}[r.upper_limit_by], "blocked by": AL.get(r.blocking_attack, "") if r.interval == "none" else "",
                      "Δ at F = 0 (h)": Q.hours(r.delta_at_F0_blocks), "Δ at F* (h)": Q.hours(r.delta_at_F_star_blocks),
                      "0.0005 feasible": r.ref_feasible, "total honest cost at F* (ETH)": r.total_cost_at_F_star_eth,
                      "total honest fees at the upper end (ETH)": N * r.F_max_eth,
                      "vs 0.0005 reference": r.cost_vs_ref})
    ft = pd.DataFrame(frows)
    ft["Δ*"] = pd.Categorical(ft["Δ*"], list(inp.targets_blocks)); ft = ft.sort_values(["C_H (ETH)", "Δ*", "W_p (ETH)"])
    write_table(tab / "s5_q3_fee.md", f"Fee selection: smallest constant fee F* with Δ(W_p; F) ≤ Δ*, and the full feasible set (demand {dcen}, timeline {tl_cen}, N_H = {N:,})", ft,
                f"Fees at or above C_H, or high enough that F plus gas exceeds C_H, price out the C_H population without an attack and are infeasible. "
                f"Grid: 0 and 25 values from 1e-05 to 0.1 ETH. Total honest cost = N_H (F* + gas), gas {gas_avg[(dcen, tl_cen)]:.2g} ETH per registration (uniform profile); "
                f"reference = N_H (0.0005 + gas) = {N * (inp.F_ref_eth + gas_avg[(dcen, tl_cen)]):,.0f} ETH. "
                "A feasible set that is not one interval is listed as several.", src_note, "{:,.3g}")
    # sensitivity of the Q3 answer across demand case and timeline
    srows = []
    for (ch, tname, Wp), g in fs[fs.W_eth.isin(PROTECTED)].groupby(["C_H_eth", "target", "W_eth"], sort=False):
        row = {"C_H (ETH)": ch, "Δ*": tname, "W_p (ETH)": int(Wp)}
        for dn in inp.demand_cases:
            for tn in tls:
                r = g[(g.demand == dn) & (g.timeline == tn)].iloc[0]
                row[f"{dn}, {tn}"] = r.interval
        srows.append(row)
    st = pd.DataFrame(srows); st["Δ*"] = pd.Categorical(st["Δ*"], list(inp.targets_blocks)); st = st.sort_values(["C_H (ETH)", "Δ*", "W_p (ETH)"])
    write_table(tab / "s5_q3_sensitivity.md", "Feasible constant fees (ETH) for each demand case and timeline", st,
                "Columns: demand case, timeline. The timeline changes no window, so its columns repeat; it is kept to show that.", src_note)
    # all budgets, central case, compact
    fa = fs[(fs.demand == dcen) & (fs.timeline == tl_cen)].pivot_table(index=["C_H_eth", "W_eth"], columns="target", values="interval", aggfunc="first")
    fa = fa[list(inp.targets_blocks)].reset_index()
    fa.columns = ["C_H (ETH)", "W_p (ETH)"] + [f"feasible fees, Δ* = {t}" for t in inp.targets_blocks]
    write_table(tab / "s5_q3_all_budgets.md", f"Feasible constant fees (ETH) for every protected budget (demand {dcen}, timeline {tl_cen})", fa, "", src_note)

    if not args.no_figures:
        make_figures(inp, exm, fg, fs, fig, dcen, ch_cen, tl_cen, pnames, N, src)

    # ---------------------------------------------------------------- headline print
    print(f"source: {src}")
    print(wp.to_string(index=False))
    print(mt.to_string(index=False))
    print(pd.DataFrame(hrows).to_string(index=False))
    print(ft[ft["W_p (ETH)"].isin(KEY_BUDGETS) & ft["Δ*"].isin(["1 hour", "1 day"])].to_string(index=False))
    return 0


# ---------------------------------------------------------------- helpers

def _row(ex, pol, ch, dn, tn, W):
    return ex[(ex.policy == pol) & (ex.C_H == ch) & (ex.demand == dn) & (ex.timeline == tn) & (ex.W_eth == W)].iloc[0]


def attack_fee_effect(inp, ex, dn, tn) -> pd.DataFrame:
    """Per attack and policy: window of that attack alone, setup and per-block cost, and the cost split."""
    dc = inp.demand_cases[dn]
    rows = []
    for ch in inp.C_H_eth:
        for W in inp.budgets_eth:
            Ww = eth_to_wei(W)
            for pol in Q.POLICY_LABEL:
                r = _row(ex, pol, ch, dn, tn, W)
                F_pre, F_post = Q.policy_fees_wei(inp, pol)
                base = dict(C_H=ch, C_H_eth=inp.C_H_eth[ch], W_eth=W, policy=pol, demand=dn, timeline=tn)
                rows.append(dict(base, attack="pre_activation", delta_blocks=r.delta_pre, setup_eth=r.pre_cost_floor_eth, per_block_eth=np.nan,
                                 burn_eth=np.nan, tips_eth=np.nan, fees_eth=np.nan,
                                 how_fee_acts=f"adds F_pre × {r.pre_N_needed:,.0f} entries to the cost floor; block space rules it out anyway (shortfall {r.pre_space_ratio:.1f})"))
                exb = A.policy_first_extra(pol, False, inp.first_extra, inp.first_extra_empty, inp.tail_extra_const)
                if pol == "eip8483":
                    b = A.burst_dynamic_fee(Ww, dc.B0_wei, inp.tau_A_wei, inp.attacker_reused, inp.first_extra, 0, inp.base_fee_floor_wei)
                    per_block = (b["burn_wei"] + b["tips_wei"] + b["fees_wei"]) / WEI_PER_ETH
                    how = "one block at most: past 1,024 per block the dynamic fee multiplies by e^30 per block"
                else:
                    b = A.burst_constant_fee(Ww, dc.B0_wei, inp.tau_A_wei, inp.attacker_reused, exb, F_post, inp.base_fee_floor_wei)
                    gb = b["a"] * inp.attacker_reused.g + exb.g
                    Bl = b["B_end"] * 8 // 9 if b["n"] else dc.B0_wei  # base fee of the last burst block, approximately B_end / 1.125
                    per_block = (gb * (Bl + inp.tau_A_wei) + b["a"] * F_post) / WEI_PER_ETH
                    how = ("no fee" if F_post == 0 else f"adds a × F = {b['a'] * F_post / WEI_PER_ETH:.3g} ETH per burst block; barely changes n because the base fee grows 12.5% per block")
                rows.append(dict(base, attack="burst", delta_blocks=r.delta_burst_used, setup_eth=(b["burn_wei"] + b["tips_wei"] + b["fees_wei"]) / WEI_PER_ETH,
                                 per_block_eth=per_block, burn_eth=b["burn_wei"] / WEI_PER_ETH, tips_eth=b["tips_wei"] / WEI_PER_ETH,
                                 fees_eth=b["fees_wei"] / WEI_PER_ETH, how_fee_acts=how))
                # base-fee lockout
                d = r.delta_lock_base_used
                hold, B_h = r.lock_base_hold_eth_per_block, r.B_star_gwei
                if r.lock_base_status == "ok":
                    burn = r.lock_base_ramp_eth + r.delta_lock_base * hold * B_h / (B_h + inp.tau_A_wei / 1e9)
                    split = (burn, W - burn, 0.0)
                else:
                    split = (0.0, 0.0, 0.0)
                rows.append(dict(base, attack="lockout_base_fee", delta_blocks=d, setup_eth=r.lock_base_ramp_eth, per_block_eth=hold,
                                 burn_eth=split[0], tips_eth=split[1], fees_eth=split[2],
                                 how_fee_acts=("none" if F_post == 0 else f"lowers the base fee to lock out, B* = (C_H − F)/g_R − τ_H = {B_h:.3g} gwei, so ramp and hold get cheaper")
                                 + (f" [{r.lock_base_status}]" if r.lock_base_status != "ok" else "")))
                if pol == "eip8483":
                    rows.append(dict(base, attack="lockout_dynamic_fee", delta_blocks=r.delta_lock_dyn_used, setup_eth=r.lock_dyn_ramp_eth,
                                     per_block_eth=r.lock_dyn_hold_eth_per_block,
                                     burn_eth=r.cost_burn_eth_formula if r.setting_attack_formula == "lockout_dynamic_fee" else np.nan,
                                     tips_eth=r.cost_tips_eth_formula if r.setting_attack_formula == "lockout_dynamic_fee" else np.nan,
                                     fees_eth=r.cost_fees_eth_formula if r.setting_attack_formula == "lockout_dynamic_fee" else np.nan,
                                     how_fee_acts=f"the fee itself is the lock: ramp to X* = {r.lock_dyn_X_star:.0f} in one block, then 512 per block each paying about C_H"
                                     + (f" [{r.lock_dyn_status}]" if r.lock_dyn_status != "ok" else "")))
    out = pd.DataFrame(rows)
    out["delta_hours"] = out.delta_blocks / BLOCKS_PER_HOUR
    return out


def honest_cost_attack(inp, ex, dn, tn) -> pd.DataFrame:
    """Price an honest registration faces during each attack, and what one that gets in pays (at most C_H)."""
    dc = inp.demand_cases[dn]
    tH = inp.tau_H_wei
    rows = []
    for ch, C in inp.C_H_eth.items():
        Cw = eth_to_wei(C)
        for W in inp.budgets_eth:
            Ww = eth_to_wei(W)
            for pol in Q.POLICY_LABEL:
                r = _row(ex, pol, ch, dn, tn, W)
                g_h = int(r.g_R_honest)
                F_pre, F_post = Q.policy_fees_wei(inp, pol)
                base = dict(C_H=ch, C_H_eth=C, W_eth=W, policy=pol, demand=dn, timeline=tn)
                # burst: price just after the burst
                if pol == "eip8483":
                    b = A.burst_dynamic_fee(Ww, dc.B0_wei, inp.tau_A_wei, inp.attacker_reused, inp.first_extra, 0, inp.base_fee_floor_wei)
                    c1 = b["counts"][0]
                    X1 = max(0, c1 - T_R)
                    B1 = A.next_base_fee(dc.B0_wei, A.block_usage(c1, inp.attacker_reused, inp.first_extra), inp.base_fee_floor_wei)
                    fee, gas = A.dyn_fee(X1), g_h * (B1 + tH)
                    wait = int(np.ceil(max(0, X1 - r.lock_dyn_X_star) / T_R)) if np.isfinite(r.lock_dyn_X_star) else 0
                    priced_burst = 0
                    note = f"excess {X1} after the burst block falls by 512 per block, so the price is back under C_H within {wait} block(s)"
                else:
                    exb = A.policy_first_extra(pol, False, inp.first_extra, inp.first_extra_empty, inp.tail_extra_const)
                    b = A.burst_constant_fee(Ww, dc.B0_wei, inp.tau_A_wei, inp.attacker_reused, exb, F_post, inp.base_fee_floor_wei)
                    fee, gas = F_post, g_h * (b["B_end"] + tH)
                    Bs = r.B_star_gwei * 1e9
                    wait = priced_burst = 0
                    # Indicative, not part of Delta: the burst's own base fee also prices honest validators out.
                    # Those arriving in the last `priced_burst` burst blocks cannot register until the base fee
                    # has fallen back under B* (`wait` blocks after the burst, concurrent with the backlog drain),
                    # so they join behind the remaining backlog and the miss window grows by about priced_burst.
                    if Bs > 0 and b["B_end"] > Bs:
                        # base fee falls at most 12.5% per block (empty blocks): blocks until B <= B*
                        wait = int(np.ceil(np.log(b["B_end"] / Bs) / np.log(8 / 7)))
                        r_eff = (b["B_end"] / dc.B0_wei) ** (1 / b["n"]) if b["n"] else 1.125
                        k_cross = int(np.ceil(np.log(max(Bs / dc.B0_wei, 1.0)) / np.log(r_eff)))
                        priced_burst = max(0, b["n"] - k_cross)
                    note = (f"base fee {b['B_end'] / 1e9:.3g} gwei after {b['n']} burst blocks, falling at most 12.5% per block afterwards; "
                            f"above B* = {Bs / 1e9:.3g} gwei for the last {priced_burst} burst blocks and {wait} blocks after")
                price = (fee + gas) / WEI_PER_ETH
                rows.append(dict(base, attack="burst", sets_window=r.setting_attack == "burst", price_eth=price, fee_part_eth=fee / WEI_PER_ETH,
                                 gas_part_eth=gas / WEI_PER_ETH, pays_at_most_eth=min(price, C), wait_after_blocks=wait,
                                 priced_out_burst_blocks=priced_burst, delta_burst_blocks=r.delta_burst,
                                 priceout_s4_blocks=getattr(r, "delta_burst_priceout", np.nan),
                                 delta_burst_used_blocks=r.delta_burst_used, delta_window_blocks=r.delta_blocks, note=note))
                # base-fee lockout: price held just above C_H
                if r.lock_base_status == "ok":
                    rows.append(dict(base, attack="lockout_base_fee", sets_window=r.setting_attack == "lockout_base_fee", price_eth=C,
                                     fee_part_eth=F_post / WEI_PER_ETH, gas_part_eth=C - F_post / WEI_PER_ETH, pays_at_most_eth=C,
                                     note=f"base fee held at B* = {r.B_star_gwei:.3g} gwei; all other users priced out too"))
                if pol == "eip8483" and r.lock_dyn_status == "ok":
                    feeX = A.dyn_fee(int(r.lock_dyn_X_star) - 1)  # the last excess at which an honest registration still fits under C_H
                    gas = g_h * (r.lock_dyn_B_hold_gwei * 1e9 + tH)
                    rows.append(dict(base, attack="lockout_dynamic_fee", sets_window=r.setting_attack == "lockout_dynamic_fee", price_eth=C,
                                     fee_part_eth=feeX / WEI_PER_ETH, gas_part_eth=gas / WEI_PER_ETH, pays_at_most_eth=C,
                                     note=f"excess held at X* = {r.lock_dyn_X_star:.0f}, base fee {r.lock_dyn_B_hold_gwei:.3g} gwei from the attacker's 512 per block"))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- figures

def make_figures(inp, exm, fg, fs, fig, dcen, ch_cen, tl_cen, pnames, N, src):
    os.environ.setdefault("MPLCONFIGDIR", os.environ.get("TMPDIR", "/tmp"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FuncFormatter

    sns.set_theme(style="whitegrid", context="paper")
    pal = dict(zip(PL.values(), sns.color_palette("colorblind", 3)))
    markers = {"deadline burst": "s", "base-fee lockout": "o", "dynamic-fee lockout": "^", "none": "x", "pre-activation backlog": "D"}
    tcol = dict(zip(inp.targets_blocks, sns.color_palette("viridis", len(inp.targets_blocks))))
    chs = list(inp.C_H_eth)

    def target_lines(ax, labels=True):
        for name, b in inp.targets_blocks.items():
            h = b / BLOCKS_PER_HOUR
            ax.axhline(h, color="0.4", lw=0.8, ls=":")
            if labels:
                ax.text(0.01, h * 1.08, f"promised lead time {name}", va="bottom", ha="left", fontsize=6, color="0.3",
                        transform=ax.get_yaxis_transform(), bbox=dict(facecolor="white", edgecolor="none", alpha=0.8, pad=0.5))

    cen = exm[(exm.demand == dcen) & (exm.timeline == tl_cen)].copy()
    cen["policy_l"] = cen.policy.map(PL); cen["set_l"] = cen.setting_attack.map(AL)

    # 1. Delta(W) against budget
    f, axes = plt.subplots(1, len(chs), figsize=(3.3 * len(chs), 3.6), sharey=True)
    for ax, ch in zip(axes, chs):
        s = cen[cen.C_H == ch]
        for pol, g in s.groupby("policy_l", sort=False):
            g = g[np.isfinite(g.delta_hours) & (g.delta_hours > 0)]
            ax.plot(g.W_eth, g.delta_hours, color=pal[pol], lw=1.4)
            for st, gg in g.groupby("set_l"):
                ax.scatter(gg.W_eth, gg.delta_hours, color=pal[pol], marker=markers[st], s=22, zorder=3)
        ax.set(yscale="log", xlabel="attacker budget (ETH)", title=f"honest willingness to pay {inp.C_H_eth[ch]:g} ETH")
        ax.set_xlim(left=0)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}"))
        target_lines(ax, labels=True)
    axes[0].set_ylabel("longest delay the attacker can cause (hours)")
    h1 = [Line2D([], [], color=c, lw=1.4, label=p) for p, c in pal.items()]
    h2 = [Line2D([], [], color="k", marker=mk, ls="", label=f"set by {s}") for s, mk in markers.items() if s in set(cen.set_l)]
    axes[-1].legend(handles=h1 + h2, fontsize=6, loc="upper right", bbox_to_anchor=(1, 0.86))
    f.suptitle(f"Exposure window against attacker budget (demand {dcen}, timeline {tl_cen}; source {src})", fontsize=8)
    f.tight_layout(); f.savefig(fig / "s5_delta_vs_budget.png", dpi=160); plt.close(f)

    # 2. misses against budget
    rows = []
    for p in pnames:
        t = cen[["policy_l", "C_H", "W_eth", f"misses_{p}_{N}"]].rename(columns={f"misses_{p}_{N}": "misses", "policy_l": "policy"})
        t["profile"] = p.replace("_", " ")
        rows.append(t)
    mm = pd.concat(rows)
    mm = mm[mm.misses > 0]
    mm["C_H"] = mm.C_H.map(lambda c: f"willingness to pay {inp.C_H_eth[c]:g} ETH")
    g = sns.relplot(data=mm, x="W_eth", y="misses", hue="policy", style="profile", col="C_H", col_order=[f"willingness to pay {inp.C_H_eth[c]:g} ETH" for c in chs],
                    kind="line", palette=pal, markers=True, ms=4, height=3.0, aspect=1.05)
    for ax in g.axes.flat:
        ax.set(xscale="log", yscale="log")
    g.set_axis_labels("attacker budget (ETH)", f"extra validators missing the deadline (of {N:,})")
    g.set_titles("{col_name}")
    g.figure.suptitle(f"Extra deadline misses against budget (demand {dcen}, timeline {tl_cen}; halve for 500,000 validators; source {src})", fontsize=8, y=1.03)
    g.savefig(fig / "s5_misses_vs_budget.png", dpi=160); plt.close(g.figure)

    # 3. Q3: Delta(W_p; F) against fee with the feasible band per target
    sub = fg[(fg.demand == dcen) & (fg.timeline == tl_cen) & fg.W_eth.isin(PROTECTED)].copy()
    fpos = sorted(sub.F_const_eth.unique())
    zero_x = fpos[1] / 2.5
    xof = lambda F: np.where(np.asarray(F) == 0, zero_x, F)
    f, axes = plt.subplots(len(chs), len(PROTECTED), figsize=(3.0 * len(PROTECTED), 2.6 * len(chs)), sharex=True, sharey=True)
    fin = sub.delta_hours[np.isfinite(sub.delta_hours) & (sub.delta_hours > 0)]
    ymin, ymax = min(fin.min(), 0.1) / 2, max(inp.targets_blocks.values()) / BLOCKS_PER_HOUR * 4
    for i, ch in enumerate(chs):
        for j, Wp in enumerate(PROTECTED):
            ax = axes[i, j]
            s = sub[(sub.C_H == ch) & (sub.W_eth == Wp)].sort_values("F_const_eth")
            C = inp.C_H_eth[ch]
            bad = s[(s.F_const_eth >= C) | ~np.isfinite(s.delta_blocks)]
            if len(bad):
                ax.axvspan(xof(bad.F_const_eth.min()) / 1.2, max(fpos) * 1.5, color="0.88", zorder=0)
                ax.text(xof(bad.F_const_eth.min()), ymin * 1.5, "fee prices out\nhonest validators", fontsize=5.5, va="bottom")
            ok = s[(s.F_const_eth < C) & np.isfinite(s.delta_blocks)]
            ax.plot(xof(ok.F_const_eth), ok.delta_hours.clip(lower=ymin), color="k", lw=1.1, marker="o", ms=2.5)
            for tname, tb in inp.targets_blocks.items():
                h = tb / BLOCKS_PER_HOUR
                ax.axhline(h, color=tcol[tname], lw=0.7, ls=":")
                r = fs[(fs.C_H == ch) & (fs.W_eth == Wp) & (fs.demand == dcen) & (fs.timeline == tl_cen) & (fs.target == tname)].iloc[0]
                feas = ok[ok.delta_blocks <= tb].F_const_eth.to_numpy()
                if len(feas):
                    # draw each contiguous run in grid order
                    idx = [fpos.index(v) for v in feas]
                    runs = Q._runs(np.isin(np.arange(len(fpos)), idx))
                    for a, b in runs:
                        ax.plot([xof(fpos[a]) / 1.1, xof(fpos[b]) * 1.1], [h, h], color=tcol[tname], lw=4, alpha=0.8, solid_capstyle="butt")
                else:
                    ax.text(xof(fpos[0]), h / 1.15, f"no fee meets {tname} ({AL.get(r.blocking_attack, '')})", fontsize=5.5, ha="left", va="top", color=tcol[tname])
            ax.set(xscale="log", yscale="log", ylim=(ymin, ymax))
            if i == 0:
                ax.set_title(f"protected budget {Wp:,} ETH", fontsize=8)
            if j == 0:
                ax.set_ylabel(f"willingness {C:g} ETH\ndelay (hours)", fontsize=7)
            if i == len(chs) - 1:
                ax.set_xlabel("constant fee (ETH)")
    ticks = [zero_x, 1e-4, 1e-3, 1e-2, 1e-1]
    for ax in axes[-1]:
        ax.set_xticks(ticks); ax.set_xticklabels(["0", "1e-4", "1e-3", "0.01", "0.1"])
    hs = [Line2D([], [], color=tcol[t], lw=4, label=f"fees meeting {t}") for t in inp.targets_blocks]
    hs.append(Line2D([], [], color="k", marker="o", ms=2.5, label="longest delay at that fee"))
    f.legend(handles=hs, fontsize=7, loc="lower center", ncol=len(hs), frameon=False)
    f.suptitle(f"Fee selection: delay against constant fee, and the fees that meet each promised lead time (demand {dcen}, timeline {tl_cen}; source {src})", fontsize=8)
    f.tight_layout(rect=(0, 0.03, 1, 1)); f.savefig(fig / "s5_fee_band.png", dpi=160); plt.close(f)


if __name__ == "__main__":
    raise SystemExit(main())
