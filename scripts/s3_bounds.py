"""Step 3: bound each attack with its formula (MODEL.md section 4, PLAN.md step 3).

Reads inputs/ (or --inputs-dir), writes tidy CSVs to results/, summary tables to
report/tables/s3_*.md and figures to report/figures/s3_*.png. Deterministic.

    .venv/bin/python scripts/s3_bounds.py [--inputs-dir inputs] [--results-dir results]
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

from eip8483 import attacks as A  # noqa: E402
from eip8483 import window as Wn  # noqa: E402
from eip8483.constants import BLOCKS_PER_DAY, BLOCKS_PER_HOUR, G, M_R, T_G, T_R, WEI_PER_ETH  # noqa: E402
from eip8483.inputs import InputError, eth_to_wei, load_inputs, margin_holds  # noqa: E402

PROTECTED_BUDGETS = [500, 1000, 5000]  # budgets shown in the fee-grid figure (must be in budgets_eth)
POLICY_LABEL = {"gas_only": "gas only", "constant": "constant fee 0.0005 ETH", "eip8483": "EIP-8483"}
ATTACK_LABEL = {"burst": "deadline burst", "lockout_base_fee": "base-fee lockout",
                "lockout_dynamic_fee": "dynamic-fee lockout", "pre_activation": "pre-activation backlog", "none": "none"}


def md_table(df: pd.DataFrame, floatfmt: str = "{:,.3g}") -> str:
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            if np.isnan(v):
                return "–"
            if np.isinf(v):
                return "∞"
            return floatfmt.format(v)
        if isinstance(v, (int, np.integer)) and not isinstance(v, bool):
            return f"{v:,}"
        return str(v)
    lines = ["| " + " | ".join(map(str, df.columns)) + " |", "| " + " | ".join("---" for _ in df.columns) + " |"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(fmt(v) for v in r.values) + " |")
    return "\n".join(lines) + "\n"


def write_table(path: Path, title: str, df: pd.DataFrame, note: str = "", floatfmt: str = "{:,.3g}") -> None:
    text = f"**{title}**\n\n" + md_table(df, floatfmt)
    if note:
        text += "\n" + note + "\n"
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
    if inp.provisional:
        print(f"WARNING: provisional inputs in use: {', '.join(inp.provisional)}", file=sys.stderr)
    if not margin_holds(inp.attacker_reused.e):
        print(f"ERROR: margin condition fails (M_R * e_R = {M_R * inp.attacker_reused.e} <= T_G): a slow burst can grow "
              "the queue without raising the base fee and the burst bound of MODEL 4.2 does not apply.", file=sys.stderr)
        return 3
    missing = [w for w in PROTECTED_BUDGETS if w not in inp.budgets_eth]
    if missing:
        print(f"ERROR: protected budgets {missing} not in scenarios.json budgets_eth", file=sys.stderr)
        return 2

    res = Path(args.results_dir); res.mkdir(parents=True, exist_ok=True)
    tab = Path(args.report_dir) / "tables"; tab.mkdir(parents=True, exist_ok=True)
    fig = Path(args.report_dir) / "figures"; fig.mkdir(parents=True, exist_ok=True)
    ex = inp.first_extra
    dcen = inp.demand_central
    ch_cen = inp.C_H_central or "central"
    tl_cen = next(t.name for t in inp.timelines if t.central)
    prov_note = (f"Provisional inputs: {', '.join(inp.provisional)}." if inp.provisional else "")

    # ---------------------------------------------------------------- gas and capacity
    from eip8483.inputs import GasCase, BATCH_TX_BASE_GAS
    no_extra = GasCase(g=0, s=0, e=0)
    e_inf = inp.attacker_reused.e - BATCH_TX_BASE_GAS / inp.batch_n
    att_inf = GasCase(g=int(e_inf), s=0, e=int(e_inf))
    rows_gc = [("honest new slots, before activation (direct)", inp.honest_new, no_extra),
               ("honest reused slots, EIP-8483 bytecode (direct)", inp.honest_reused_by_policy["eip8483"], ex),
               ("honest reused slots, constant-fee bytecode (direct)", inp.honest_reused_by_policy["constant"], no_extra),
               ("honest reused slots, gas-only (no value, direct)", inp.honest_reused_by_policy["gas_only"], no_extra),
               ("attacker new slots, before activation (direct)", inp.attacker_new_direct, no_extra),
               ("attacker reused slots (direct)", inp.attacker_reused_direct, ex),
               (f"attacker new slots, before activation (batched N={inp.batch_n}) *", inp.attacker_new, no_extra),
               (f"attacker reused slots (batched N={inp.batch_n}) *", inp.attacker_reused, ex),
               ("attacker reused slots (batched, large-N limit)", att_inf, ex)]
    cap_rows = []
    for name, gc, xx in rows_gc:
        cap_rows.append({"case": name, "g_R": gc.g, "e_R": gc.e, "s_R": gc.s,
                         "per block at 200M": A.per_block_capacity(gc, xx, G),
                         "per block at 100M target": A.per_block_capacity(gc, xx, T_G),
                         "net queue growth per full block": A.per_block_capacity(gc, xx, G) - M_R})
    cap = pd.DataFrame(cap_rows)
    for key, gc, xx in (("new_slots", inp.honest_new, ex), ("reused_slots", inp.honest_reused, ex)):
        rep = inp.capacity_reported.get(key)
        mine = A.per_block_capacity(gc, xx, G)
        if rep is not None and int(rep) != mine:
            print(f"WARNING: registration_gas.json per_block_capacity.{key}={rep} differs from computed {mine}; using computed",
                  file=sys.stderr)
    cap.to_csv(res / "s3_capacity.csv", index=False)
    bc = inp.batching_checks
    write_table(tab / "s3_capacity.md", "Gas per registration and registrations per block (* = attacker case used for every attack)",
                cap, f"First-in-block extra after activation: EIP-8483 bytecode adds g = s = {ex.g:,} (count slot; {inp.first_extra_empty.g:,} if the queue was empty, tail too); "
                f"the constant-fee and gas-only bytecodes have no count slot and add {inp.tail_extra_const.s:,} only if the queue was empty (tail). "
                "Post-activation capacities use the EIP-8483 extra for EIP-8483 and attacker rows (exec-bound either way); before activation there is no extra. "
                f"Margin: M_R e_R = {M_R * inp.attacker_reused.e / 1e6:.1f}M > T_G = 100M. Batched junk over honest data: raw execution "
                f"{bc['batched_raw_over_honest']:,.0f} (own junk {bc['batched_raw_over_own_junk']:,.0f} + {bc['extra_write_over_honest']:,} for STORAGE_WRITEs) "
                f"stays under the floor ({bc['floor_large_N']:,.0f} even at large N), so the batched e_R is the floor whatever the old slot holds. {prov_note}", "{:,.0f}")

    # ---------------------------------------------------------------- pre-activation word sensitivity
    ws = Wn.word_sensitivity(inp)
    ws.to_csv(res / "s3_word_sensitivity.csv", index=False)
    wsp = ws.pivot_table(index=["basis", "e_R", "nonzero_words", "s_R", "binding", "per_block_at_target"], columns="timeline",
                         values="shortfall_factor").reset_index()
    wsp.columns = [c if c not in [t.name for t in inp.timelines] else f"shortfall {c}" for c in wsp.columns]
    write_table(tab / "s3_pre_activation_words.md",
                "Pre-activation backlog: registrations per block at the 100M target vs non-zero storage words written by a junk request",
                wsp, "Shortfall = required per block / possible per block; above 1 the backlog cannot reach the deadline. "
                f"Attacker case in inputs: {inp.attacker_new.nonzero_words} non-zero words. {prov_note}", "{:,.2f}")

    # ---------------------------------------------------------------- exposure table
    df = Wn.exposure_table(inp)
    df.to_csv(res / "s3_exposure.csv", index=False)
    pre = df[(df.C_H == ch_cen) & (df.W_eth == max(inp.budgets_eth))].drop_duplicates(["policy", "demand", "timeline"])
    pre = pre[["timeline", "policy", "demand", "pre_r_target", "pre_required_per_block", "pre_space_ratio", "pre_N_needed", "pre_cost_floor_eth", "delta_pre"]]
    pre.to_csv(res / "s3_pre_activation.csv", index=False)
    write_table(tab / "s3_pre_activation.md", "Pre-activation backlog with the attacker gas case in the inputs: block space and a cost floor",
                pre.rename(columns={"pre_r_target": "possible per block", "pre_required_per_block": "required per block",
                                    "pre_space_ratio": "shortfall", "pre_N_needed": "entries needed", "pre_cost_floor_eth": "cost floor if space allowed (ETH)",
                                    "delta_pre": "Δ pre (blocks)"}),
                "Cost floor = entries needed × (g_R (B0 + τ_A) + F) + per-block extra; the true cost is higher because B_eq > B0. " + prov_note, "{:,.4g}")

    # burst closed form vs iteration
    chk = []
    for dn, dc in inp.demand_cases.items():
        for pol in Wn.policies(inp)[:2]:
            for Wt in inp.budgets_eth:
                W = eth_to_wei(Wt)
                exb = A.policy_first_extra(pol["policy"], False, inp.first_extra, inp.first_extra_empty, inp.tail_extra_const)
                it = A.burst_constant_fee(W, dc.B0_wei, inp.tau_A_wei, inp.attacker_reused, exb, pol["F_post"], inp.base_fee_floor_wei)
                a, g = it["a"], inp.attacker_reused.g
                r_eff = 1 + (it["U"] - T_G) / (T_G * 8)
                n_cf = A.burst_closed_form_n(W, a, g, dc.B0_wei, inp.tau_A_wei, pol["F_post"], 1.125)
                n_cf_eff = A.burst_closed_form_n(W, a, g, dc.B0_wei, inp.tau_A_wei, pol["F_post"], r_eff)
                chk.append(dict(demand=dn, policy=pol["policy"], W_eth=Wt, a=a, n_iter=it["n"], n_closed_1125=n_cf,
                                n_closed_reff=n_cf_eff, r_eff=r_eff, delta_iter=it["delta_burst"],
                                delta_closed_1125=n_cf * (a - M_R) / M_R, B_end_gwei=it["B_end"] / 1e9,
                                burn_eth=it["burn_wei"] / WEI_PER_ETH, tips_eth=it["tips_wei"] / WEI_PER_ETH,
                                fees_eth=it["fees_wei"] / WEI_PER_ETH))
    chk = pd.DataFrame(chk)
    chk.to_csv(res / "s3_burst_check.csv", index=False)
    bsel = chk[chk.W_eth.isin(PROTECTED_BUDGETS[:0] + [100, 1000, 5000])]
    bt = bsel[["demand", "policy", "W_eth", "n_iter", "n_closed_1125", "n_closed_reff", "delta_iter", "burn_eth", "tips_eth", "fees_eth"]].copy()
    bt["delta_min"] = bt["delta_iter"] * 12 / 60
    write_table(tab / "s3_burst.md", "Deadline burst under gas only and the constant fee: whole blocks bought (n), closed form vs integer iteration",
                bt.rename(columns={"n_iter": "n (iteration)", "n_closed_1125": "n (closed form, 1.125)",
                                   "n_closed_reff": "n (closed form, r_eff)", "delta_iter": "Δ burst (blocks)",
                                   "delta_min": "Δ burst (min)"}),
                f"Attacker reused slots, a = {chk.a.iloc[0]:,} registrations per block, r_eff = {chk.r_eff.iloc[0]:.6f}. {prov_note}")

    # dynamic-fee burst detail
    dyn = []
    for dn, dc in inp.demand_cases.items():
        for Wt in inp.budgets_eth:
            r = A.burst_dynamic_fee(eth_to_wei(Wt), dc.B0_wei, inp.tau_A_wei, inp.attacker_reused, ex, 0, inp.base_fee_floor_wei)
            dyn.append(dict(demand=dn, W_eth=Wt, best_blocks=r["blocks"], c_one_block=r["counts"][0], backlog_one_block=r["backlog"],
                            delta_blocks=r["delta_burst"], best_two_block_backlog=r["two_block_best_backlog"],
                            two_block_counts=str(r["two_block_counts"]), fees_eth=r["fees_wei"] / WEI_PER_ETH,
                            gas_eth=(r["burn_wei"] + r["tips_wei"]) / WEI_PER_ETH))
    dyn = pd.DataFrame(dyn)
    dyn.to_csv(res / "s3_burst_dynamic.csv", index=False)
    write_table(tab / "s3_burst_eip8483.md", "EIP-8483 deadline burst: best one-block and two-block strategies (exact dynamic fee)",
                dyn[(dyn.demand == dcen) & dyn.W_eth.isin([100, 1000, 5000])].drop(columns=["demand"]),
                f"Demand case {dcen}. {prov_note}", "{:,.4g}")

    # lockout comparison at the same C_H, both under the EIP-8483 bytecode (same honest gas)
    lk = []
    W5 = max(inp.budgets_eth)
    for ch in inp.C_H_eth:
        r = df[(df.policy == "eip8483") & (df.C_H == ch) & (df.demand == dcen) & (df.timeline == tl_cen) & (df.W_eth == W5)].iloc[0]
        lk.append({"C_H (ETH)": r.C_H_eth, "lockout": "base fee, upper-bound hold", "B or X held": f"B* = {r.B_star_gwei:.4g} gwei",
                   "ramp (blocks)": r.lock_base_ramp_blocks, "ramp (ETH)": r.lock_base_ramp_eth,
                   "hold (ETH/block)": r.lock_base_hold_eth_per_block, f"Δ at {W5:g} ETH (h)": r.delta_lock_base / BLOCKS_PER_HOUR})
        lk.append({"C_H (ETH)": r.C_H_eth, "lockout": "base fee, static demand (indicative)", "B or X held": f"B* = {r.B_star_gwei:.4g} gwei",
                   "ramp (blocks)": r.lock_base_ramp_blocks, "ramp (ETH)": r.lock_base_ramp_eth,
                   "hold (ETH/block)": r.lock_base_static_hold_eth_per_block, f"Δ at {W5:g} ETH (h)": r.delta_lock_base_static / BLOCKS_PER_HOUR})
        lk.append({"C_H (ETH)": r.C_H_eth, "lockout": "dynamic fee", "B or X held": f"X* = {int(r.lock_dyn_X_star)}, B = {r.lock_dyn_B_hold_gwei:.3g} gwei",
                   "ramp (blocks)": int(r.lock_dyn_ramp_blocks), "ramp (ETH)": r.lock_dyn_ramp_eth,
                   "hold (ETH/block)": r.lock_dyn_hold_eth_per_block, f"Δ at {W5:g} ETH (h)": r.delta_lock_dyn / BLOCKS_PER_HOUR})
    lk = pd.DataFrame(lk)
    lk["hold (ETH/day)"] = lk["hold (ETH/block)"] * BLOCKS_PER_DAY
    lk["base upper bound / this hold"] = np.nan
    for ch_v in lk["C_H (ETH)"].unique():
        m = lk["C_H (ETH)"] == ch_v
        hb = lk.loc[m & (lk.lockout == "base fee, upper-bound hold"), "hold (ETH/block)"].values[0]
        lk.loc[m & (lk.lockout != "base fee, upper-bound hold"), "base upper bound / this hold"] = hb / lk.loc[m & (lk.lockout != "base fee, upper-bound hold"), "hold (ETH/block)"]
    lk.to_csv(res / "s3_lockout_compare.csv", index=False)
    ramp_ratio = []
    dcc = inp.demand_cases[dcen]
    for ch, v in inp.C_H_eth.items():
        rr = A.lockout_dynamic_fee(eth_to_wei(W5), dcc.B0_wei, inp.tau_A_wei, inp.tau_H_wei, eth_to_wei(v),
                                   inp.honest_reused.g, inp.attacker_reused, inp.first_extra_empty)
        ramp_ratio.append(f"C_H = {v:g}: ramp fees = {rr['ramp_fees_wei'] / eth_to_wei(v):.1f} C_H")
    write_table(tab / "s3_lockout.md", f"Base-fee vs dynamic-fee lockout at the same C_H under the EIP-8483 bytecode (honest g_R = {inp.honest_reused.g:,}; demand {dcen}, B0 = {dcc.B0_wei / 1e9:.3g} gwei)",
                lk, "Dynamic-fee hold priced at the static base fee B that the attacker's 512 registrations force (ordinary demand settled); ramp at B0. "
                "Static demand: ordinary users keep m(P) E0 execution gas at P = B + mean ordinary tip, m = L clamp((P/P0)^-ε). " + "; ".join(ramp_ratio) + f". {prov_note}", "{:,.4g}")

    # batching sensitivity (central case, largest budget)
    from dataclasses import replace as dc_replace
    sens = []
    att_new_inf = GasCase(g=int(inp.attacker_new.s + e_inf), s=inp.attacker_new.s, e=int(e_inf))
    tlc = next(t for t in inp.timelines if t.central)
    for basis, an, ar in (("direct (unbatched)", inp.attacker_new_direct, inp.attacker_reused_direct),
                          (f"batched N={inp.batch_n} (used)", inp.attacker_new, inp.attacker_reused),
                          ("batched, large-N limit", att_new_inf, att_inf)):
        i2 = dc_replace(inp, attacker_new=an, attacker_reused=ar)
        for pol in Wn.policies(inp):
            r = Wn.evaluate(i2, pol, ch_cen, dcen, tlc, W5)
            sens.append({"attacker basis": basis, "e_R reused": ar.e, "a (per full block)": A.per_block_capacity(ar, ex, G),
                         "policy": POLICY_LABEL[pol["policy"]], "Δ burst (blocks)": r["delta_burst"],
                         "Δ dyn-fee lock (blocks)": r["delta_lock_dyn"], "Δ(W) (h)": r["delta_hours"]})
    sens = pd.DataFrame(sens)
    sens.to_csv(res / "s3_batching_sensitivity.csv", index=False)
    write_table(tab / "s3_batching_sensitivity.md", f"Sensitivity to the attacker's batching (W = {W5:g} ETH, C_H = {inp.C_H_eth[ch_cen]:g} ETH, demand {dcen})",
                sens, prov_note, "{:,.4g}")

    # central exposure table
    cen = df[(df.demand == dcen) & (df.C_H == ch_cen) & (df.timeline == tl_cen)]
    et = cen[cen.W_eth.isin([100, 500, 1000, 5000])][["policy", "W_eth", "delta_burst", "delta_lock_base", "delta_lock_base_static", "delta_lock_dyn",
                                                       "delta_blocks", "delta_hours", "setting_attack", "cost_burn_eth",
                                                       "cost_tips_eth", "cost_fees_eth"]].copy()
    et["setting_attack"] = et["setting_attack"].map(ATTACK_LABEL)
    et["policy"] = et["policy"].map(POLICY_LABEL)
    write_table(tab / "s3_exposure.md", f"Exposure window Δ(W), central case (demand {dcen}, C_H = {inp.C_H_eth[ch_cen]:g} ETH, timeline {tl_cen}); Δ columns in blocks",
                et.rename(columns={"delta_burst": "Δ burst", "delta_lock_base": "Δ base-fee lock", "delta_lock_base_static": "Δ base-fee lock, static demand (indicative)", "delta_lock_dyn": "Δ dyn-fee lock",
                                   "delta_blocks": "Δ(W)", "delta_hours": "Δ(W) (h)", "setting_attack": "set by",
                                   "cost_burn_eth": "burn (ETH)", "cost_tips_eth": "tips (ETH)", "cost_fees_eth": "reg. fees (ETH)"}),
                f"Pre-activation backlog is 0 in every case (block space). {prov_note}", "{:,.4g}")

    # all-scenario summary at the largest budget
    allw = df[df.W_eth == W5].copy()
    allw = allw[allw.timeline == tl_cen][["policy", "C_H", "demand", "delta_hours", "setting_attack", "lock_base_status"]]
    allw["setting_attack"] = allw["setting_attack"].map(ATTACK_LABEL)
    write_table(tab / "s3_exposure_all.md", f"Δ(W = {W5:g} ETH) in hours, all C_H and demand cases (timeline {tl_cen})", allw,
                "priced_out_without_attack: the fee plus gas already exceeds C_H, so honest validators do not register even without an attack. "
                + prov_note, "{:,.4g}")

    # ---------------------------------------------------------------- fee grid
    fg = Wn.fee_grid_table(inp)
    fg.to_csv(res / "s3_fee_grid.csv", index=False)
    fsel = fg[(fg.demand == dcen) & (fg.timeline == tl_cen) & (fg.C_H == ch_cen) & fg.W_eth.isin(PROTECTED_BUDGETS)]
    fpiv = fsel.pivot_table(index="F_const_eth", columns="W_eth", values="delta_hours").reset_index()
    fpiv.columns = ["F_const (ETH)"] + [f"Δ (h) at W={int(c)}" for c in fpiv.columns[1:]]
    fpiv["set by (W=5000)"] = fsel[fsel.W_eth == 5000].set_index("F_const_eth").loc[fpiv["F_const (ETH)"], "setting_attack"].map(ATTACK_LABEL).values
    write_table(tab / "s3_fee_grid.md", f"Constant-fee policy: Δ against F_const (demand {dcen}, C_H = {inp.C_H_eth[ch_cen]:g} ETH, timeline {tl_cen})",
                fpiv, f"Lead-time targets: {', '.join(f'{k} = {v / BLOCKS_PER_HOUR:g} h' for k, v in inp.targets_blocks.items())}. "
                "∞: F + honest gas ≥ C_H, honest validators priced out without any attack. " + prov_note, "{:,.4g}")
    # does base-fee lockout alone exceed each target?
    ex_rows = []
    for ch in inp.C_H_eth:
        for Wt in PROTECTED_BUDGETS:
            sub = fg[(fg.demand == dcen) & (fg.timeline == tl_cen) & (fg.C_H == ch) & (fg.W_eth == Wt)]
            row = {"C_H (ETH)": inp.C_H_eth[ch], "W (ETH)": Wt}
            for tname, tb in inp.targets_blocks.items():
                ok = sub[sub.delta_lock_base <= tb]
                row[f"F where base-fee lock ≤ {tname}"] = (f"≤ {ok.F_const_eth.max():g}" if len(ok) and ok.F_const_eth.min() == 0
                                                          else ("none" if not len(ok) else f"{ok.F_const_eth.min():g}–{ok.F_const_eth.max():g}"))
            ex_rows.append(row)
    write_table(tab / "s3_fee_lockout_limit.md", f"Constant fees on the grid at which the base-fee lockout alone stays within each target (demand {dcen})",
                pd.DataFrame(ex_rows), "\"none\": the base-fee lockout alone exceeds the target at every fee on the grid, so no constant fee meets it. "
                "Base-fee lockout grows with F, so the admissible set is always F ≤ some limit. " + prov_note)

    # ---------------------------------------------------------------- close calls
    cc = Wn.close_calls(pd.concat([df, fg[fg.F_const_eth != inp.F_ref_eth]], ignore_index=True), inp)
    cc.to_csv(res / "s3_close_calls.csv", index=False)
    ccs = Wn.summarise_close_calls(cc[cc.policy.isin(["gas_only", "eip8483"]) | (cc.F_const_eth == inp.F_ref_eth)]) if not cc.empty else cc
    ccs.to_csv(res / "s3_close_calls_summary.csv", index=False)
    if not ccs.empty:
        cshow = ccs[ccs.timeline == tl_cen] if (ccs.kind == "lead_time_target").any() else ccs
        pre_cc = ccs[ccs.kind != "lead_time_target"].drop_duplicates(["policy", "demand", "timeline"]).assign(C_H="any")
        cshow = pd.concat([ccs[(ccs.kind == "lead_time_target") & (ccs.timeline == tl_cen)], pre_cc])
        cshow = cshow.drop(columns=["timeline"]) if (cshow.kind == "lead_time_target").all() else cshow
        write_table(tab / "s3_close_calls.md", "Close calls for step 4: formula result within a factor of about 2 (2.1 for pre-activation) of a threshold (three policies; lead-time rows shown for timeline "
                    + tl_cen + ", they are identical for the others)", cshow,
                    "ratio = Δ / Δ* (lead time) or required / possible registrations per block (pre-activation). Full list with the F_const grid in results/s3_close_calls.csv. " + prov_note,
                    "{:,.3g}")

    if not args.no_figures:
        make_figures(inp, df, fg, fig, dcen, ch_cen, tl_cen)

    # ---------------------------------------------------------------- headline print
    print("capacity:\n", cap.to_string(index=False))
    print("\ncentral exposure:\n", et.to_string(index=False))
    print("\nlockout compare:\n", lk.to_string(index=False))
    print("\nclose calls (summary):\n", ccs.to_string(index=False) if not ccs.empty else "none")
    return 0


def make_figures(inp, df, fg, fig, dcen, ch_cen, tl_cen):
    os.environ.setdefault("MPLCONFIGDIR", os.environ.get("TMPDIR", "/tmp"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns

    sns.set_theme(style="whitegrid", context="paper")
    pal = dict(zip(POLICY_LABEL.values(), sns.color_palette("colorblind", 3)))
    markers = {"deadline burst": "s", "base-fee lockout": "o", "dynamic-fee lockout": "^", "none": "x", "pre-activation backlog": "D"}

    def targets(ax, side="left"):
        for name, b in inp.targets_blocks.items():
            h = b / BLOCKS_PER_HOUR
            ax.axhline(h, color="0.4", lw=0.8, ls=":")
            ax.text(0.01 if side == "left" else 0.99, h * 1.08, f"Δ* = {name}", va="bottom", ha=side, fontsize=6.5, color="0.3", zorder=5,
                    transform=ax.get_yaxis_transform(), bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=0.8))

    # 1. Delta(W) per policy, central case
    cen = df[(df.demand == dcen) & (df.C_H == ch_cen) & (df.timeline == tl_cen)].copy()
    cen["policy_l"] = cen.policy.map(POLICY_LABEL)
    cen["set_l"] = cen.setting_attack.map(ATTACK_LABEL)
    f, ax = plt.subplots(figsize=(6.4, 4.2))
    for pol, g in cen.groupby("policy_l", sort=False):
        g = g[np.isfinite(g.delta_hours) & (g.delta_hours > 0)]
        ax.plot(g.W_eth, g.delta_hours, color=pal[pol], lw=1.5, label=pol)
        ax.plot(g.W_eth, g.delta_burst / BLOCKS_PER_HOUR, color=pal[pol], lw=0.8, ls="--")
        for s, gg in g.groupby("set_l"):
            ax.scatter(gg.W_eth, gg.delta_hours, color=pal[pol], marker=markers[s], s=28, zorder=3)
    ax.set(xscale="log", yscale="log", xlabel="attacker budget W (ETH)", ylabel="exposure window Δ(W) (hours)")
    targets(ax)
    from matplotlib.lines import Line2D
    h1 = [Line2D([], [], color=c, lw=1.5, label=p) for p, c in pal.items()]
    h2 = [Line2D([], [], color="k", marker=m, ls="", label=f"set by {s}") for s, m in markers.items() if s in set(cen.set_l)]
    h3 = [Line2D([], [], color="0.3", ls="--", lw=0.8, label="deadline burst alone")]
    ax.legend(handles=h1 + h2 + h3, fontsize=7, loc="lower right", bbox_to_anchor=(1.0, 0.1), ncol=2)
    ax.set_title(f"Δ(W): demand {dcen}, C_H = {inp.C_H_eth[ch_cen]:g} ETH (base-fee lockout at its cost upper bound)", fontsize=8)
    f.tight_layout(); f.savefig(fig / "s3_delta_vs_budget.png", dpi=160); plt.close(f)

    # 2. lockout cost comparison at the same C_H
    W5 = max(inp.budgets_eth)
    rows = []
    for ch, v in inp.C_H_eth.items():
        r = df[(df.policy == "eip8483") & (df.C_H == ch) & (df.demand == dcen) & (df.timeline == tl_cen) & (df.W_eth == W5)].iloc[0]
        for lab, hold, ramp in (("base fee, upper-bound hold", r.lock_base_hold_eth_per_block, r.lock_base_ramp_eth),
                                ("base fee, static demand", r.lock_base_static_hold_eth_per_block, r.lock_base_ramp_eth),
                                ("dynamic fee", r.lock_dyn_hold_eth_per_block, r.lock_dyn_ramp_eth)):
            rows += [dict(C_H=f"{v:g}", lockout=lab, what="hold, per day", eth=hold * BLOCKS_PER_DAY),
                     dict(C_H=f"{v:g}", lockout=lab, what="ramp, once", eth=ramp)]
    lc = pd.DataFrame(rows)
    g = sns.catplot(data=lc, x="C_H", y="eth", hue="lockout", col="what", kind="bar", height=3.2, aspect=1.0,
                    palette=[sns.color_palette("colorblind")[0], sns.color_palette("colorblind")[9], sns.color_palette("colorblind")[2]], sharey=False)
    for ax in g.axes.flat:
        ax.set_yscale("log")
    g.set_axis_labels("honest willingness to pay C_H (ETH)", "attacker cost (ETH)")
    g.set_titles("{col_name}")
    g.figure.suptitle(f"Lockout cost at the same C_H, EIP-8483 bytecode (demand {dcen})", fontsize=9, y=1.03)
    g.savefig(fig / "s3_lockout_cost.png", dpi=160); plt.close(g.figure)

    # 3. Delta against F_const at protected budgets
    sub = fg[(fg.demand == dcen) & (fg.timeline == tl_cen) & fg.W_eth.isin(PROTECTED_BUDGETS) & (fg.F_const_eth > 0)].copy()
    chs = list(inp.C_H_eth)
    f, axes = plt.subplots(1, len(chs), figsize=(3.0 * len(chs), 3.4), sharey=True)
    bpal = dict(zip(PROTECTED_BUDGETS, sns.color_palette("rocket", len(PROTECTED_BUDGETS))))
    fin_all = sub.delta_hours[np.isfinite(sub.delta_hours) & (sub.delta_hours > 0)]
    ymax = max(fin_all.max() * 3, max(inp.targets_blocks.values()) / BLOCKS_PER_HOUR * 2.5)
    ymin = min(fin_all.min(), 1.0) / 3
    for ax, ch in zip(np.atleast_1d(axes), chs):
        s = sub[sub.C_H == ch]
        for Wt, gg in s.groupby("W_eth"):
            fin = gg[np.isfinite(gg.delta_hours)]
            ax.plot(fin.F_const_eth, fin.delta_hours, marker="o", ms=3, color=bpal[Wt], label=f"W = {Wt:g} ETH")
        po = s[~np.isfinite(s.delta_hours)].F_const_eth
        if len(po):
            ax.axvspan(po.min(), s.F_const_eth.max() * 1.5, color="0.85", zorder=0)
            ax.text(po.min() * 1.15, ymin * 1.6, "honest priced\nout by F alone", fontsize=6, va="bottom", ha="left", zorder=5,
                    bbox=dict(facecolor="0.85", edgecolor="none", pad=0.8))
        ax.axvline(inp.F_ref_eth, color="0.5", lw=0.6, ls="-.")
        ax.set(xscale="log", yscale="log", xlabel="constant fee F_const (ETH)", title=f"C_H = {inp.C_H_eth[ch]:g} ETH", ylim=(ymin, ymax))
        targets(ax, side="right")
    np.atleast_1d(axes)[0].set_ylabel("Δ(W) (hours)")
    np.atleast_1d(axes)[min(1, len(chs) - 1)].legend(fontsize=6, loc="lower left")
    f.suptitle(f"Constant-fee policy: Δ against F_const (demand {dcen}; dash-dot = 0.0005 ETH reference; F = 0 is the gas-only policy, not shown)", fontsize=8)
    f.tight_layout(); f.savefig(fig / "s3_delta_vs_fee.png", dpi=160); plt.close(f)

    # 4. sensitivity to C_H and demand case
    s = df[df.timeline == tl_cen].copy()
    s = s[np.isfinite(s.delta_hours) & (s.delta_hours > 0)]
    s["policy"] = s.policy.map(POLICY_LABEL)
    s["C_H"] = s.C_H_eth.map(lambda v: f"C_H = {v:g} ETH")
    g = sns.relplot(data=s, x="W_eth", y="delta_hours", hue="policy", style="demand", col="C_H", kind="line",
                    palette=pal, height=3.0, aspect=1.0, markers=True, ms=4)
    for ax in g.axes.flat:
        ax.set(xscale="log", yscale="log")
        targets(ax)
    g.set_axis_labels("attacker budget W (ETH)", "Δ(W) (hours)")
    g.set_titles("{col_name}")
    g.figure.suptitle(f"Sensitivity of Δ(W) to C_H and demand case (timeline {tl_cen}; a missing line means honest validators are priced out by the fee alone)",
                      fontsize=8, y=1.03)
    g.savefig(fig / "s3_sensitivity.png", dpi=160); plt.close(g.figure)


if __name__ == "__main__":
    raise SystemExit(main())
