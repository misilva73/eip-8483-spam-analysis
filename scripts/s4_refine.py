"""Step 4: refine the formula windows with the aggregate block model (MODEL.md section 5, PLAN.md
steps 4 and 6), plus the step 6 validation checks.

Reads inputs/ and inputs/references/ (block-model calibration, scripts/s4_calibration.py);
writes results/s4_*.csv, report/tables/s4_*.md and report/figures/s4_*.png. Deterministic.

    .venv/bin/python scripts/s4_refine.py [--inputs-dir inputs] [--results-dir results] [--no-figures]
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from eip8483 import attacks as A  # noqa: E402
from eip8483 import block_model as BM  # noqa: E402
from eip8483 import window as Wn  # noqa: E402
from eip8483.constants import BLOCKS_PER_DAY, BLOCKS_PER_HOUR, G, M_R, T_G, WEI_PER_ETH  # noqa: E402
from eip8483.inputs import GasCase, eth_to_wei, load_inputs  # noqa: E402
from s3_bounds import write_table  # noqa: E402

INF = float("inf")
NAN = float("nan")
POLICY_LABEL = {"gas_only": "gas-only", "constant": "constant 0.0005 ETH", "eip8483": "EIP-8483"}
NEW_COLUMNS = ["delta_lock_base_model", "delta_lock_dyn_model", "delta_burst_priceout", "delta_burst_refined",
               "delta_blocks_refined", "delta_hours_refined", "setting_attack_refined", "cost_burn_eth_refined",
               "cost_tips_eth_refined", "cost_fees_eth_refined", "close_call", "refined"]
KEYS = ["policy", "F_const_eth", "C_H", "demand", "timeline", "W_eth"]


def eth(x):
    return x / WEI_PER_ETH


# ---------------------------------------------------------------- per-row helpers

def honest_fee_and_gas(inp, row) -> tuple[int, int]:
    """Registration fee an honest validator pays after activation, and its gas, as in window.evaluate."""
    pol = row["policy"]
    g_h = inp.honest_reused_by_policy[pol].g
    if pol == "eip8483":
        return A.dyn_fee(0), g_h
    return eth_to_wei(float(row["F_const_eth"])), g_h


def b_need(inp, row) -> int | None:
    F, g_h = honest_fee_and_gas(inp, row)
    C = eth_to_wei(float(row["C_H_eth"]))
    if C - F - g_h * inp.tau_H_wei <= 0:
        return None
    return (C - F - g_h * inp.tau_H_wei) // g_h + 1


def priceout_from_path(B: np.ndarray, n: int, B_goal: int, delta_burst: float) -> float:
    """Extra exposure (blocks) when the burst's own base fee prices honest validators out.

    B[t] is the base fee of block t; burst blocks are t = 0..n-1. t_star is the first block with
    B >= B_goal (honest priced out), t_p the first block at or after the burst's end with B < B_goal.
    Arrivals from t_star wait until t_p to submit and then join the queue, so they miss a deadline set at
    max(t_p, n + delta_burst). Exposure = that deadline - t_star; the extra is exposure - delta_burst.
    """
    above = np.flatnonzero(B[: n + 1] >= B_goal)
    if n == 0 or above.size == 0:
        return 0.0
    t_star = int(above[0])
    after = np.flatnonzero(B[n:] < B_goal)
    t_p = n + int(after[0]) if after.size else len(B)
    return max(0.0, max(t_p, n + delta_burst) - t_star - delta_burst)


# ---------------------------------------------------------------- runs

def base_lock_run(wu, B_goal, H=None, kappa=None, inp=None, case=None, keep=False):
    bm = BM.fork(wu)
    if H is not None or kappa is not None:
        bm.dp = BM.demand_params(inp, case, H=H, kappa=kappa)
    run = BM.run_until_stationary(bm, BM.base_fee_floor_filler(B_goal), lambda m: m.s.B >= B_goal)
    run["model"] = bm
    if not keep:
        run["records"] = None; bm.records = []
    return run


def priority_tip_wei(inp) -> int:
    """99th-percentile ordinary tip: the attacker's bid when it must go ahead of ordinary work (ramp blocks)."""
    q = pd.read_csv(Path(inp.source_dir) / "tip_distribution.csv").set_index("quantile")
    return int(round(q.loc[0.99, "tip_gwei"] * 1e9))


def dyn_lock_run(inp, wu, C, g_h, keep=False):
    bm = BM.fork(wu, inp.attacker_reused, inp.first_extra_empty, BM.FeePolicy(dynamic=True))
    tH = inp.tau_H_wei
    run = BM.run_until_stationary(bm, BM.dynamic_fee_lockout(C, g_h, tH, priority_tip=priority_tip_wei(inp)),
                                  lambda m: A.dyn_fee(m.s.X) + g_h * (m.s.B + tH) > C)
    run["model"] = bm
    if not keep:
        run["records"] = None; bm.records = []
    return run


def burst_path(inp, wu, n, post=3000, keep=False):
    """Ceiling burst (attacker packed ahead of all ordinary work, whole blocks of junk), then no attacker."""
    bm = BM.fork(wu, inp.attacker_reused, BM.NO_GAS)
    for _ in range(n):
        bm.step(BM.Action(n_reg=10**9, phi=1.0))
    for _ in range(post):
        bm.step()
        if bm.s.B <= wu.s.B and len(bm.records) > n + 50:
            break
    p = pd.DataFrame(bm.records)
    return p if keep else p.base_fee_wei.to_numpy(dtype=object).astype(float)


def path_frame(records) -> pd.DataFrame:
    p = pd.DataFrame(records)
    out = pd.DataFrame(dict(
        block=p.t, base_fee_gwei=p.base_fee_wei / 1e9, ordinary_exec_gas=p.ord_exec, ordinary_state_gas=p.ord_state,
        attacker_exec_gas=p.att_exec, attacker_state_gas=p.att_state, attacker_registrations=p.att_regs,
        attacker_filler_gas=p.att_filler, binding_usage=p.U, demand_multiplier=p.multiplier,
        price_signal_gwei=p.price_signal_wei / 1e9, spend_eth=p.cum_spend_wei / WEI_PER_ETH,
        burn_eth=p.cum_burn_wei / WEI_PER_ETH, tips_eth=p.cum_tips_wei / WEI_PER_ETH, fees_eth=p.cum_fees_wei / WEI_PER_ETH,
        queue=p.queue, excess=p.excess, ordinary_backlog_exec=p.backlog_exec, ordinary_backlog_state=p.backlog_state))
    return out


def conservation(bm, backlog0=(0.0, 0.0)) -> dict:
    """Ordinary gas: arrived = included + change in backlog; registration queue: in - out = queue; spend = sum of blocks."""
    s = bm.s
    rec = pd.DataFrame(bm.records) if bm.records else None
    dE = s.arrived_E - s.included_E - (s.backlog_E - backlog0[0])
    dS = s.arrived_S - s.included_S - (s.backlog_S - backlog0[1])
    q_ok = (s.q_in - s.q_out == s.q)
    spend_ok = True if rec is None else int(rec.att_burn_wei.astype(object).sum() + rec.att_tips_wei.astype(object).sum()
                                          + rec.att_fees_wei.astype(object).sum()) == s.cum_spend
    return dict(ordinary_exec_residual=dE, ordinary_state_residual=dS, rel_exec=abs(dE) / max(s.arrived_E, 1),
                rel_state=abs(dS) / max(s.arrived_S, 1), queue_conserved=q_ok, spend_conserved=spend_ok)


# ---------------------------------------------------------------- refinement of a whole table

def refine_table(inp, df, wu, base_runs, dyn_runs, burst_paths, cc_keys, tl_post):
    out = df.copy()
    cols = {c: [] for c in NEW_COLUMNS if c not in ("close_call",)}
    for _, r in df.iterrows():
        case = r["demand"]
        W = eth_to_wei(float(r["W_eth"]))
        # base-fee lockout
        if r["lock_base_status"] == "priced_out_without_attack":
            lb, lb_split = INF, (0.0, 0.0)
        else:
            bn = b_need(inp, r)
            run = base_runs[(case, bn)]
            iv = BM.invert_spend(run, W)
            lb, lb_split = iv["delta"], (iv["burn"], iv["tips"])
        # dynamic-fee lockout
        ld, ld_split = NAN, (NAN, NAN, NAN)
        if r["policy"] == "eip8483":
            if r["lock_dyn_status"] == "priced_out_without_attack":
                ld, ld_split = INF, (0.0, 0.0, 0.0)
            else:
                iv = BM.invert_spend(dyn_runs[(case, r["C_H"])], W)
                ld, ld_split = iv["delta"], (iv["burn"], iv["tips"], iv["fees"])
        # burst price-out (gas-only and constant fee; the EIP-8483 burst is at most one block)
        po = 0.0
        n = int(r["burst_blocks"])
        if r["policy"] != "eip8483" and n > 0 and r["lock_base_status"] != "priced_out_without_attack":
            bn = b_need(inp, r)
            po = priceout_from_path(burst_paths[(case, n)], n, bn, float(r["delta_burst"]))
        burst_ref = float(r["delta_burst"]) + po
        comps = {"pre_activation": float(r["delta_pre"]), "burst": burst_ref, "lockout_base_fee": lb}
        if r["policy"] == "eip8483":
            comps["lockout_dynamic_fee"] = ld
        setting = max(comps, key=lambda k: comps[k])
        delta = comps[setting]
        if delta == 0:
            setting = "none"
        if setting == "burst":
            if r["setting_attack"] == "burst":
                split = (r["cost_burn_eth"], r["cost_tips_eth"], r["cost_fees_eth"])
            else:
                F = eth_to_wei(float(r["F_const_eth"])) if r["policy"] != "eip8483" else None
                ex = A.policy_first_extra(r["policy"] if r["policy"] != "eip8483" else "eip8483", False, inp.first_extra,
                                          inp.first_extra_empty, inp.tail_extra_const)
                B0 = inp.demand_cases[case].B0_wei
                bu = (A.burst_constant_fee(W, B0, inp.tau_A_wei, inp.attacker_reused, ex, F, inp.base_fee_floor_wei)
                      if F is not None else A.burst_dynamic_fee(W, B0, inp.tau_A_wei, inp.attacker_reused, ex, 0, inp.base_fee_floor_wei))
                split = (eth(bu["burn_wei"]), eth(bu["tips_wei"]), eth(bu["fees_wei"]))
        elif setting == "lockout_base_fee":
            split = (eth(lb_split[0]), eth(lb_split[1]), 0.0)
        elif setting == "lockout_dynamic_fee":
            split = tuple(eth(x) for x in ld_split)
        elif setting == "pre_activation":
            split = (NAN,) * 3
        else:
            split = (0.0, 0.0, 0.0)
        cols["delta_lock_base_model"].append(lb)
        cols["delta_lock_dyn_model"].append(ld)
        cols["delta_burst_priceout"].append(po)
        cols["delta_burst_refined"].append(burst_ref)
        cols["delta_blocks_refined"].append(delta)
        cols["delta_hours_refined"].append(delta / BLOCKS_PER_HOUR)
        cols["setting_attack_refined"].append(setting)
        cols["cost_burn_eth_refined"].append(split[0])
        cols["cost_tips_eth_refined"].append(split[1])
        cols["cost_fees_eth_refined"].append(split[2])
        cols["refined"].append(True)
    for c, v in cols.items():
        out[c] = v
    out["close_call"] = [k in cc_keys for k in row_keys(out)]
    out = out[list(df.columns) + NEW_COLUMNS]
    return out


def row_keys(df: pd.DataFrame) -> list:
    return ["|".join(str(v) for v in t) for t in df[KEYS].itertuples(index=False, name=None)]


def cc_key_set(cc: pd.DataFrame) -> set:
    if cc.empty:
        return set()
    return set(row_keys(cc))


# ---------------------------------------------------------------- main

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inputs-dir", default=str(ROOT / "inputs"))
    ap.add_argument("--results-dir", default=str(ROOT / "results"))
    ap.add_argument("--report-dir", default=str(ROOT / "report"))
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.time()
    inp = load_inputs(args.inputs_dir)
    cal, _ = BM.load_calibration()
    res = Path(args.results_dir); res.mkdir(parents=True, exist_ok=True)
    tab = Path(args.report_dir) / "tables"; tab.mkdir(parents=True, exist_ok=True)
    fig = Path(args.report_dir) / "figures"; fig.mkdir(parents=True, exist_ok=True)
    cases = list(inp.demand_cases)
    tl_cen = next(t.name for t in inp.timelines if t.central)
    floor, tA, tH = inp.base_fee_floor_wei, inp.tau_A_wei, inp.tau_H_wei

    # ------------------------------------------------------------ 1. warm-up
    wu, wu_path, wrows = {}, {}, []
    dcs = pd.read_csv(Path(args.inputs_dir) / "demand_cases.csv").set_index("case")
    for c in cases:
        dp = BM.demand_params(inp, c)
        bm, p = BM.warm_up(dp, cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"], floor=floor, tau_A=tA)
        wu[c], wu_path[c] = bm, p
        st = BM.settled_stats(p)
        d = dcs.loc[c]
        wrows.append({"case": c, "regime": d["regime"], "B0 Glamsterdam (gwei)": d["B0_gwei"], "B0 model (gwei)": st["B0_gwei"],
                      "model / Glamsterdam": st["B0_gwei"] / d["B0_gwei"],
                      "Glamsterdam B0 p10–p90 (gwei)": f"{d['B0_p10_gwei']:.3g}–{d['B0_p90_gwei']:.3g}",
                      "binding usage / G, Glamsterdam (median max(E,S))": d["util_max"],
                      "binding usage / G, model (κ-adjusted)": st["util_binding"],
                      "mean exec / G, Glamsterdam": cal["per_case"][c]["mean_exec"] / G, "exec / G, model": st["util_exec"],
                      "demand multiplier, Glamsterdam": d["demand_multiplier"], "demand multiplier, model": st["demand_multiplier"],
                      "price signal, Glamsterdam (gwei)": d["price_signal_gwei"], "price signal, model (gwei)": st["price_signal_gwei"]})
    warm = pd.DataFrame(wrows)
    warm.to_csv(res / "s4_warmup.csv", index=False)
    for c in cases:
        path_frame(wu[c].records).to_csv(res / f"s4_paths_warmup_{c}.csv", index=False)
    write_table(tab / "s4_warmup.md", "Warm-up without the attacker against Glamsterdam's settled values (blocks 3,000–7,199 of a 7,200-block run from the simulator's start: base fee 0.0847 gwei, gas limit ramping from 60M, price signal at P0)",
                warm.T.reset_index().rename(columns={"index": "quantity", 0: cases[0], 1: cases[1], 2: cases[2]}),
                "Glamsterdam values are medians over 50 stochastic runs (demand_cases.csv; mean exec from the per-step files). The model is deterministic, so its median is its settled value. "
                "Binding usage: the model adds (κ − 1) × ordinary exec gas with κ = %.3f, the simulator's mean max(E,S)/mean E (inputs/references/glamsterdam_block_calibration.json). "
                "Low case: the integer EIP-1559 decrement is zero below 8T/(T − U) ≈ 34 wei, so the floor-regime base fee sticks where it first lands; the simulator's noise lands it lower." % cal["kappa"], "{:,.4g}")
    print(f"[{time.time()-t0:5.1f}s] warm-up done")

    # ------------------------------------------------------------ 2. formula tables
    ex = Wn.exposure_table(inp)
    fg = Wn.fee_grid_table(inp)
    cc_ex = Wn.close_calls(ex, inp); cc_fg = Wn.close_calls(fg, inp)
    print(f"[{time.time()-t0:5.1f}s] formula tables: {len(ex)} + {len(fg)} rows")

    # ------------------------------------------------------------ 3a. base-fee lockout runs, one per (demand, B_need)
    keys = set()
    for df in (ex, fg):
        for _, r in df.iterrows():
            if r["lock_base_status"] != "priced_out_without_attack":
                keys.add((r["demand"], b_need(inp, r)))
    base_runs = {}
    for k in sorted(keys, key=lambda x: (x[0], x[1])):
        base_runs[k] = base_lock_run(wu[k[0]], k[1])
    bad = [k for k, v in base_runs.items() if v["status"] != "ok" or v["unlocked_during_hold"]]
    if bad:
        print(f"WARNING: base-fee lockout runs not ok: {bad[:5]}", file=sys.stderr)
    nonstat = sum(1 for v in base_runs.values() if v["status"] == "ok" and not v["stationary"])
    print(f"[{time.time()-t0:5.1f}s] base-fee lockout: {len(base_runs)} runs ({nonstat} hit max_blocks)")
    rr = []
    for (c, bn), v in base_runs.items():
        if v["status"] != "ok":
            continue
        h = v["hold"].sum(axis=1)
        rr.append(dict(demand=c, B_need_gwei=bn / 1e9, ramp_blocks=v["ramp_blocks"], ramp_eth=eth(v["ramp_split"].sum()),
                       hold_first_eth=eth(h[0]) if len(h) else NAN, hold_stationary_eth=eth(v["tail"].sum()),
                       hold_upper_bound_eth=eth(T_G * (bn + tA)), hold_blocks_simulated=len(h), stationary=v["stationary"]))
    pd.DataFrame(rr).to_csv(res / "s4_lockout_base_runs.csv", index=False)

    # ------------------------------------------------------------ 3b. dynamic-fee lockout runs, one per (demand, C_H)
    dyn_runs = {}
    g8 = inp.honest_reused_by_policy["eip8483"].g
    for c in cases:
        for ch, chv in inp.C_H_eth.items():
            dyn_runs[(c, ch)] = dyn_lock_run(inp, wu[c], eth_to_wei(chv), g8)
    print(f"[{time.time()-t0:5.1f}s] dynamic-fee lockout: {len(dyn_runs)} runs")

    # ------------------------------------------------------------ 3c'. burst price-out paths, one per (demand, n)
    bkeys = set()
    for df in (ex, fg):
        sub = df[(df.policy != "eip8483") & (df.burst_blocks > 0)]
        bkeys |= set(zip(sub.demand, sub.burst_blocks.astype(int)))
    burst_paths = {k: burst_path(inp, wu[k[0]], k[1]) for k in sorted(bkeys)}
    print(f"[{time.time()-t0:5.1f}s] burst price-out: {len(burst_paths)} paths")

    # ------------------------------------------------------------ 4. refined tables (output contract)
    post = {t.name: round(t.post_days * BLOCKS_PER_DAY) for t in inp.timelines}
    s4e = refine_table(inp, ex, wu, base_runs, dyn_runs, burst_paths, cc_key_set(cc_ex), post)
    s4f = refine_table(inp, fg, wu, base_runs, dyn_runs, burst_paths, cc_key_set(cc_fg), post)
    for name, blocks in inp.targets_blocks.items():
        s4f[f"meets_{name}_refined"] = s4f["delta_blocks_refined"] <= blocks
    s4e.to_csv(res / "s4_exposure.csv", index=False)
    s4f.to_csv(res / "s4_fee_grid.csv", index=False)
    print(f"[{time.time()-t0:5.1f}s] wrote results/s4_exposure.csv and s4_fee_grid.csv")

    # ------------------------------------------------------------ tables: headline and close calls
    cen = s4e[(s4e.demand == inp.demand_central) & (s4e.timeline == tl_cen)]
    hl = []
    for ch in ("low", "central", "high"):
        for pol in ("gas_only", "constant", "eip8483"):
            for W in (1000, 5000):
                r = cen[(cen.C_H == ch) & (cen.policy == pol) & (cen.W_eth == W)].iloc[0]
                hl.append({"C_H (ETH)": r["C_H_eth"], "policy": POLICY_LABEL[pol], "W (ETH)": W,
                           "base-fee lockout, formula (h)": r["delta_lock_base"] / 300, "base-fee lockout, model (h)": r["delta_lock_base_model"] / 300,
                           "dynamic-fee lockout, formula (h)": r["delta_lock_dyn"] / 300, "dynamic-fee lockout, model (h)": r["delta_lock_dyn_model"] / 300,
                           "burst, formula (h)": r["delta_burst"] / 300, "burst + price-out (h)": r["delta_burst_refined"] / 300,
                           "Δ formula (h)": r["delta_hours"], "Δ refined (h)": r["delta_hours_refined"],
                           "set by (refined)": r["setting_attack_refined"]})
    hl = pd.DataFrame(hl)
    hl.to_csv(res / "s4_headline.csv", index=False)
    write_table(tab / "s4_headline.md", f"Formula against block model, central demand, timeline {tl_cen}: exposure window in hours",
                hl, "Base-fee lockout formula = hold cost at its upper bound T_G (B* + τ_A); model = ramp and hold with ordinary demand responding through the 200-block price signal. "
                "Dynamic-fee formula = static-equilibrium B_hold; model = fewest registrations per block that keep the next block locked. Burst + price-out adds the blocks in which the burst's own base fee is above B*. – = not applicable.", "{:,.3g}")

    ccr = s4e[s4e.close_call & (s4e.timeline == tl_cen)]
    ccr = ccr[["policy", "C_H", "demand", "W_eth", "delta_lock_base", "delta_lock_base_model", "delta_lock_dyn", "delta_lock_dyn_model",
               "delta_blocks", "delta_blocks_refined", "setting_attack", "setting_attack_refined"]].copy()
    ccr["base ratio model/formula"] = ccr.delta_lock_base_model / ccr.delta_lock_base
    ccr["dyn ratio model/formula"] = ccr.delta_lock_dyn_model / ccr.delta_lock_dyn
    for tname, tb in inp.targets_blocks.items():
        if tname == "1 week":
            continue
        ccr[f"meets {tname}: formula → refined"] = [f"{'yes' if a <= tb else 'no'} → {'yes' if b <= tb else 'no'}"
                                                    for a, b in zip(ccr.delta_blocks, ccr.delta_blocks_refined)]
    ccr.to_csv(res / "s4_close_calls_refined.csv", index=False)
    show = ccr.rename(columns={"W_eth": "W", "delta_lock_base": "base formula", "delta_lock_base_model": "base model",
                               "delta_lock_dyn": "dyn formula", "delta_lock_dyn_model": "dyn model", "delta_blocks": "Δ formula",
                               "delta_blocks_refined": "Δ refined", "setting_attack": "set by (formula)", "setting_attack_refined": "set by (refined)"})
    show["policy"] = show["policy"].map(POLICY_LABEL)
    write_table(tab / "s4_close_calls.md", f"Step 3 close calls (lead-time rows, timeline {tl_cen}), formula against block model; windows in blocks (300 = 1 hour, 7,200 = 1 day)",
                show, "Close calls are the rows window.close_calls lists for the three policies. Every base-fee lockout row is longer in the model than in the formula (ratio column). "
                "'meets' compares Δ with the 1-hour and 1-day targets before and after refinement.", "{:,.3g}")
    flips = ccr[[c for c in ccr.columns if c.startswith("meets")]].apply(lambda s: s.str.contains("yes → no|no → yes")).any(axis=1)
    print(f"close-call rows (30/90): {len(ccr)}; target verdict flips: {int(flips.sum())}")

    # ------------------------------------------------------------ 3b. dynamic-fee hold table
    drows = []
    for (c, ch), v in dyn_runs.items():
        r0 = ex[(ex.policy == "eip8483") & (ex.demand == c) & (ex.C_H == ch) & (ex.timeline == tl_cen) & (ex.W_eth == 5000)].iloc[0]
        p = None
        bm = v["model"]
        hold = v["hold"]
        m5 = s4e[(s4e.policy == "eip8483") & (s4e.demand == c) & (s4e.C_H == ch) & (s4e.timeline == tl_cen) & (s4e.W_eth == 5000)].iloc[0]
        drows.append({"demand": c, "C_H (ETH)": inp.C_H_eth[ch], "B_hold static (gwei)": r0["lock_dyn_B_hold_gwei"],
                      "B_hold model, settled (gwei)": bm.s.B / 1e9, "X* static": r0["lock_dyn_X_star"], "X model, settled": bm.s.X,
                      "registrations per block, settled": None, "hold static (ETH/block)": r0["lock_dyn_hold_eth_per_block"],
                      "hold model, settled (ETH/block)": eth(v["tail"].sum()), "ramp model (ETH)": eth(v["ramp_split"].sum()),
                      "Δ at 5,000 ETH, formula (blocks)": r0["delta_lock_dyn"], "Δ at 5,000 ETH, model (blocks)": m5["delta_lock_dyn_model"]})
    dyn_tab = pd.DataFrame(drows)
    # settled registrations per block: rerun the central ones with records is costly; take from the tail fees/gas
    for i, ((c, ch), v) in enumerate(dyn_runs.items()):
        gas_tail = v["tail"][0] / max(v["model"].s.B, 1)  # burn / B = gas paid per block
        n = (gas_tail - inp.first_extra_empty.g) / inp.attacker_reused.g
        dyn_tab.loc[i, "registrations per block, settled"] = round(n, 1)
    dyn_tab.to_csv(res / "s4_dynamic_hold.csv", index=False)
    write_table(tab / "s4_dynamic_hold.md", "Dynamic-fee lockout (EIP-8483): static equilibrium of step 3 against the block model",
                dyn_tab, "Static: 512 attacker registrations per block and B_hold where settled demand plus 66.8M fills the target. Model: each block the attacker submits the fewest registrations "
                "that keep an honest registration in the next block above C_H; where the attacker's own gas lifts the base fee enough, it lets the excess X fall (to 0 at C_H = 0.002 ETH and in the high case), "
                "so the lockout runs on the base fee with fewer than 512 registrations. Settled registrations per block are inferred from the settled burn.", "{:,.4g}")

    # ------------------------------------------------------------ key paths for figures
    c0 = inp.demand_central
    g_go = inp.honest_reused_by_policy["gas_only"].g
    bn_cen = (eth_to_wei(inp.C_H_eth["central"]) - g_go * tH) // g_go + 1
    rb = base_lock_run(wu[c0], bn_cen, keep=True)
    pb = path_frame(rb["records"]); pb.to_csv(res / "s4_paths_base_lockout_central_CH0.02_gas_only.csv", index=False)
    cons = {"base-fee lockout (central, C_H 0.02, gas-only)": conservation(rb["model"], rb["model"].backlog0)}
    rd = dyn_lock_run(inp, wu[c0], eth_to_wei(inp.C_H_eth["central"]), g8, keep=True)
    pdn = path_frame(rd["records"]); pdn.to_csv(res / "s4_paths_dyn_lockout_central_CH0.02.csv", index=False)
    cons["dynamic-fee lockout (central, C_H 0.02)"] = conservation(rd["model"], rd["model"].backlog0)
    rd2 = dyn_lock_run(inp, wu["low"], eth_to_wei(inp.C_H_eth["central"]), g8, keep=True)
    path_frame(rd2["records"]).to_csv(res / "s4_paths_dyn_lockout_low_CH0.02.csv", index=False)

    # ------------------------------------------------------------ 3c. combined: lockout that ends in a burst
    comb_rows, comb_best = combined_case(inp, wu[c0], bn_cen, ex, tl_cen, cons)
    comb = pd.DataFrame(comb_rows)
    comb.to_csv(res / "s4_combined.csv", index=False)
    write_table(tab / "s4_combined.md", "Combined attack: base-fee lockout ending in a deadline burst (central demand, C_H = 0.02 ETH, gas-only); windows in blocks",
                comb, "For each burst length n the attacker spends the rest of the budget on ramp and hold (k hold blocks), then fills n whole blocks with junk at τ_A from the held state. "
                "Exposure = k + n + max(backlog clearing, price-out after the burst): honest validators are priced out from the start of the hold to the end of the burst, and after it until the backlog clears or the base fee falls back below B*. "
                "n = 0 is the plain lockout.", "{:,.4g}")

    # ------------------------------------------------------------ 3d. formula-vs-model checks
    chk = formula_checks(inp, wu, ex, tl_cen, base_runs, dyn_runs, cons)
    chk.to_csv(res / "s4_formula_checks.csv", index=False)
    write_table(tab / "s4_formula_checks.md", "Formula against block model on selected cases", chk,
                "Burst with demand: the attacker fills each block after ordinary work that tips more than it (τ_A: all but the lowest-tipping ~5–9%; 99th-percentile tip: all but 1%). "
                "No-demand rows set L = 0 and must reproduce the formula iteration. Burst rows give the queue delay only.", "{:,.4g}")

    # ------------------------------------------------------------ sensitivity of the base-fee lockout to the demand response
    sens = sensitivity(inp, wu, ex, tl_cen)
    sens.to_csv(res / "s4_sensitivity.csv", index=False)
    write_table(tab / "s4_sensitivity.md", "Base-fee lockout window (blocks) under other demand-response settings, gas-only, central demand",
                sens, "H = price-signal span in blocks (Glamsterdam 200). H = 1 means users respond within a block, which is the static-demand case; κ = 1 drops the stochastic-mix adjustment. "
                "Upper bound = step 3 formula (no ordinary gas at all).", "{:,.4g}")

    # ------------------------------------------------------------ step 6: 80% cross-check
    x80, x80_paths = cross_check_80(inp, wu, cons)
    x80.to_csv(res / "s4_cross_check_80pct.csv", index=False)
    write_table(tab / "s4_cross_check_80pct.md", "Cross-check: the adversarial analysis's attacker at 80% of the gas target", x80,
                "Rows 'their setup' reproduce the pinned analysis (inputs/references/adversarial-analysis_f7bab75.md) at its 1.1 gwei gas price; 'our gas' swaps in our measurements; "
                "'block model' runs the attacker at 80% of the 100M target in its binding budget against Glamsterdam demand and reports the settled base fee it causes. "
                "1 day of delay = 7,200 × 1,024 requests.", "{:,.4g}")

    # ------------------------------------------------------------ step 6: conservation
    val = pd.DataFrame([{"run": k, **v} for k, v in cons.items()])
    val.to_csv(res / "s4_validation.csv", index=False)
    write_table(tab / "s4_validation.md", "Conservation checks in the block model", val,
                "Ordinary gas: arrived − included − change in backlog (gas; relative to arrivals). Queue: entries in − entries out = queue. Spend: cumulative spend = sum of per-block burn, tips and fees (exact integers).", "{:,.3g}")

    if not args.no_figures:
        figures(fig, inp, warm, wu_path, cal, s4e, ccr, pb, pdn, rb, rd, comb, x80_paths, bn_cen, tl_cen)
    print(f"[{time.time()-t0:5.1f}s] done")
    return 0


# ---------------------------------------------------------------- combined case

def combined_case(inp, wu, bn, ex, tl, cons, W_list=(2000, 5000)):
    rows = []
    best = {}
    a_gas = inp.attacker_reused
    for W_eth in W_list:
        W = eth_to_wei(W_eth)
        f = ex[(ex.policy == "gas_only") & (ex.demand == inp.demand_central) & (ex.C_H == "central") & (ex.timeline == tl) & (ex.W_eth == W_eth)].iloc[0]
        # hold curve of the plain lockout
        base = base_lock_run(wu, bn)
        k_plain = BM.invert_spend(base, W)["delta"]

        def simulate(k, n):
            bm = BM.fork(wu, a_gas, BM.NO_GAS)
            strat = BM.base_fee_floor_filler(bn)
            held = 0
            ramp_done = False
            while held < k:
                if not ramp_done and bm.s.B >= bn:
                    ramp_done = True
                bm.step(strat(bm))
                if ramp_done:
                    held += 1
            spend_hold = bm.s.cum_spend
            for _ in range(n):
                bm.step(BM.Action(n_reg=10**9, phi=1.0))
            n_end = bm.s.t
            q_end = bm.s.q
            spend = bm.s.cum_spend
            # after the burst: base fee decays; honest priced out until B < bn
            t_p = None
            for i in range(4000):
                if bm.s.B < bn:
                    t_p = bm.s.t
                    break
                bm.step()
            return spend_hold, spend, n_end, q_end, (t_p if t_p is not None else bm.s.t)

        for n in (0, 1, 2, 3, 5, 10, 15, 20, 25):
            lo, hi = 0, int(k_plain) + 2
            while hi - lo > 1:  # largest k with total spend <= W
                mid = (lo + hi) // 2
                if simulate(mid, n)[1] <= W:
                    lo = mid
                else:
                    hi = mid
            k = lo
            if n > 0 and k == 0:
                rows.append({"W (ETH)": W_eth, "burst blocks n": n, "hold blocks k": 0, "burst backlog (entries)": NAN,
                             "after burst: backlog clears (blocks)": NAN, "after burst: price-out (blocks)": NAN,
                             "exposure (blocks)": NAN, "spend (ETH)": NAN, "burst spend (ETH)": NAN})
                continue  # the burst from the held price alone exceeds the budget
            sh, sp, n_end, q_end, t_p = simulate(k, n)
            clear = q_end / M_R
            post = max(clear, t_p - n_end) if n > 0 else 0.0
            # k hold blocks after the ramp; the n burst blocks are priced out too
            exposure = k + n + post
            rows.append({"W (ETH)": W_eth, "burst blocks n": n, "hold blocks k": k, "burst backlog (entries)": q_end,
                         "after burst: backlog clears (blocks)": clear, "after burst: price-out (blocks)": (t_p - n_end) if n else 0,
                         "exposure (blocks)": exposure, "spend (ETH)": eth(sp), "burst spend (ETH)": eth(sp - sh)})
        sub = [r for r in rows if r["W (ETH)"] == W_eth]
        b = max(sub, key=lambda r: -1 if r["exposure (blocks)"] != r["exposure (blocks)"] else r["exposure (blocks)"])
        best[W_eth] = b
        rows.append({"W (ETH)": W_eth, "burst blocks n": "best single (formula Δ_burst, model lockout)", "hold blocks k": NAN,
                     "burst backlog (entries)": NAN, "after burst: backlog clears (blocks)": NAN, "after burst: price-out (blocks)": NAN,
                     "exposure (blocks)": max(f["delta_burst"], k_plain), "spend (ETH)": W_eth, "burst spend (ETH)": NAN})
    return rows, best


# ---------------------------------------------------------------- formula checks

def formula_checks(inp, wu, ex, tl, base_runs, dyn_runs, cons):
    rows = []
    tA = inp.tau_A_wei
    q99 = pd.read_csv(Path(inp.source_dir) / "tip_distribution.csv").set_index("quantile").loc[0.99, "tip_gwei"]
    for case in ("central", "low"):
        for W_eth in (1000, 5000):
            W = eth_to_wei(W_eth)
            f = ex[(ex.policy == "gas_only") & (ex.demand == case) & (ex.C_H == "central") & (ex.timeline == tl) & (ex.W_eth == W_eth)].iloc[0]
            for label, act in (("τ_A, behind higher-tipping ordinary work", BM.Action(n_reg=10**9)),
                               ("99th-percentile tip (%.2f gwei), ahead of 99%% of ordinary work" % q99,
                                BM.Action(n_reg=10**9, tip=int(q99 * 1e9), phi=0.99))):
                bm = BM.fork(wu[case], inp.attacker_reused, BM.NO_GAS)
                best_q, blocks = 0, 0
                while True:
                    pv = bm.preview(act)
                    n = pv["att_regs"]
                    tip = tA if act.tip is None else act.tip
                    cost = (n * inp.attacker_reused.g) * (pv["base_fee_wei"] + tip)
                    if bm.s.cum_spend + cost > W or blocks > 2000:
                        break
                    bm.step(act)
                    blocks += 1
                    best_q = max(best_q, bm.s.q)
                cons[f"burst with demand ({case}, {W_eth} ETH, {label.split(',')[0]})"] = conservation(bm, bm.backlog0)
                rows.append({"check": f"burst with demand, {label}", "demand": case, "W (ETH)": W_eth,
                             "formula (blocks)": f["delta_burst"], "model (blocks)": best_q / M_R,
                             "model / formula": (best_q / M_R) / f["delta_burst"], "note": f"{blocks} blocks; regs in first block {int(pd.DataFrame(bm.records).att_regs.iloc[0])}"})
    # no-demand reproductions
    for case in ("central",):
        dp0 = BM.demand_params(inp, case)
        dp0 = BM.DemandParams(**{**dp0.__dict__, "L": 0.0})
        st = BM.initial_state(dp0, inp.demand_cases[case].B0_wei)
        bm = BM.BlockModel(dp0, st, inp.attacker_reused, BM.NO_GAS, BM.FeePolicy(), tA, inp.base_fee_floor_wei)
        W = eth_to_wei(1000)
        n = 0
        while True:
            pv = bm.preview(BM.Action(n_reg=10**9))
            cost = pv["att_regs"] * inp.attacker_reused.g * (pv["base_fee_wei"] + tA)
            if bm.s.cum_spend + cost > W:
                break
            bm.step(BM.Action(n_reg=10**9)); n += 1
        fb = A.burst_constant_fee(W, inp.demand_cases[case].B0_wei, tA, inp.attacker_reused, BM.NO_GAS, 0, inp.base_fee_floor_wei)
        rows.append({"check": "burst, no ordinary demand (L = 0)", "demand": case, "W (ETH)": 1000, "formula (blocks)": fb["delta_burst"],
                     "model (blocks)": bm.s.q / M_R if False else n * (fb["a"] - M_R) / M_R, "model / formula": (n * (fb["a"] - M_R) / M_R) / fb["delta_burst"],
                     "note": f"burst blocks: model {n}, formula {fb['n']}"})
        g_h = inp.honest_reused_by_policy["gas_only"].g
        C = eth_to_wei(inp.C_H_eth["central"])
        bn = (C - g_h * inp.tau_H_wei) // g_h + 1
        bm = BM.BlockModel(dp0, BM.initial_state(dp0, inp.demand_cases[case].B0_wei), tau_A=tA, floor=inp.base_fee_floor_wei)
        run = BM.run_until_stationary(bm, BM.base_fee_floor_filler(bn), lambda m: m.s.B >= bn, min_blocks=50, window=20)
        lb = A.lockout_base_fee(eth_to_wei(5000), inp.demand_cases[case].B0_wei, tA, inp.tau_H_wei, C, 0, g_h, inp.base_fee_floor_wei)
        d = BM.invert_spend(run, eth_to_wei(5000))["delta"]
        rows.append({"check": "base-fee lockout, no ordinary demand (L = 0)", "demand": case, "W (ETH)": 5000, "formula (blocks)": lb["delta_lock"],
                     "model (blocks)": d, "model / formula": d / lb["delta_lock"], "note": f"ramp {run['ramp_blocks']} vs {lb['ramp_blocks']} blocks, hold {eth(run['tail'].sum()):.3f} vs {eth(lb['hold_per_block_wei']):.3f} ETH/block"})
    # lockouts with demand (central, C_H central, 5,000 ETH)
    r = ex[(ex.demand == "central") & (ex.C_H == "central") & (ex.timeline == tl) & (ex.W_eth == 5000)]
    for pol in ("gas_only", "eip8483"):
        rr = r[r.policy == pol].iloc[0]
        bn = b_need(inp, rr)
        d = BM.invert_spend(base_runs[("central", bn)], eth_to_wei(5000))["delta"]
        rows.append({"check": f"base-fee lockout with demand ({POLICY_LABEL[pol]})", "demand": "central", "W (ETH)": 5000,
                     "formula (blocks)": rr["delta_lock_base"], "model (blocks)": d, "model / formula": d / rr["delta_lock_base"],
                     "note": f"static-demand indicative {rr['delta_lock_base_static']:.0f} blocks"})
    rr = r[r.policy == "eip8483"].iloc[0]
    d = BM.invert_spend(dyn_runs[("central", "central")], eth_to_wei(5000))["delta"]
    rows.append({"check": "dynamic-fee lockout with demand", "demand": "central", "W (ETH)": 5000, "formula (blocks)": rr["delta_lock_dyn"],
                 "model (blocks)": d, "model / formula": d / rr["delta_lock_dyn"], "note": ""})
    return pd.DataFrame(rows)


def sensitivity(inp, wu, ex, tl):
    rows = []
    g_h = inp.honest_reused_by_policy["gas_only"].g
    for ch in ("low", "central"):
        C = eth_to_wei(inp.C_H_eth[ch])
        bn = (C - g_h * inp.tau_H_wei) // g_h + 1
        runs = {"H = 200, κ fitted (main)": base_lock_run(wu["central"], bn),
                "H = 1 (instant response)": base_lock_run(wu["central"], bn, H=1, inp=inp, case="central"),
                "H = 1,000 (slow response)": base_lock_run(wu["central"], bn, H=1000, inp=inp, case="central"),
                "κ = 1": base_lock_run(wu["central"], bn, kappa=1.0, inp=inp, case="central")}
        for W_eth in (1000, 5000):
            f = ex[(ex.policy == "gas_only") & (ex.demand == "central") & (ex.C_H == ch) & (ex.timeline == tl) & (ex.W_eth == W_eth)].iloc[0]
            row = {"C_H (ETH)": inp.C_H_eth[ch], "W (ETH)": W_eth, "upper bound (formula)": f["delta_lock_base"],
                   "static demand (step 3 indicative)": f["delta_lock_base_static"]}
            for k, v in runs.items():
                row[k] = BM.invert_spend(v, eth_to_wei(W_eth))["delta"]
            rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 80% cross-check

def cross_check_80(inp, wu, cons):
    """Reproduce the pinned adversarial analysis (80% of the gas target, 1.1 gwei), then with our gas and the block model."""
    price = 1.1e9
    day = BLOCKS_PER_DAY * M_R
    hour = BLOCKS_PER_HOUR * M_R
    rows = []
    their = {"new": (637_229, 489_600), "post": (149_896, 0)}
    published = {"cost_per_request": 0.000701, "1h": 215, "24h": 5168, "per_block_100M": 163, "days_per_day_100M": 6.3,
                 "post_per_block_100M": 534}
    cf = __import__("json").loads((Path(inp.source_dir) / "registration_gas.json").read_text())["constant_fee_contract"]

    def arith(label, g, s, e, publ=None):
        per_block = int(0.8 * T_G // max(s, e))
        r = {"case": label, "gas per request": g, "binding gas per request": max(s, e), "price (gwei)": 1.1,
             "cost per request (ETH)": g * price / 1e18, "1 h delay (ETH)": hour * g * price / 1e18,
             "24 h delay (ETH)": day * g * price / 1e18, "requests per block at 80% of 100M": per_block,
             "days of spam per day of delay": M_R / per_block if per_block else INF}
        if publ:
            r["published"] = publ
        return r

    rows.append(arith("their setup, before activation (5 new slots)", *their["new"], their["new"][0] - their["new"][1],
                      "0.000701 ETH; 215 / 5,168 ETH; 163 per block; 6.3 days"))
    rows.append(arith("their setup, after activation", their["post"][0], 0, their["post"][0], "534 per block (they round 533.7)"))
    rows.append(arith("our gas, honest constant-fee bytecode, 5 new slots", cf["new_slots"]["g_R"], cf["new_slots"]["s_R"], cf["new_slots"]["e_R"]))
    rows.append(arith("our gas, batched junk, 2 new slots", inp.attacker_new.g, inp.attacker_new.s, inp.attacker_new.e))
    rows.append(arith("our gas, batched junk, reused slots (after activation)", inp.attacker_reused.g, 0, inp.attacker_reused.e))
    paths = {}
    for case in inp.demand_cases:
        for label, gas in (("5 new slots (their request)", GasCase(g=cf["new_slots"]["g_R"], s=cf["new_slots"]["s_R"], e=cf["new_slots"]["e_R"])),
                           ("batched junk, 2 new slots", inp.attacker_new),
                           ("batched junk, reused slots", inp.attacker_reused)):
            k = int(0.8 * T_G // max(gas.s, gas.e))
            bm = BM.fork(wu[case], gas, BM.NO_GAS)
            for _ in range(6000):
                bm.step(BM.Action(n_reg=k))
            p = pd.DataFrame(bm.records)
            cons[f"80% attacker ({case}, {label})"] = conservation(bm, bm.backlog0)
            if case == "central":
                paths[label] = p
            tail = p.iloc[-1000:]
            B = float(tail.base_fee_wei.mean())
            cost_req = gas.g * (B + inp.tau_A_wei) / 1e18
            rows.append({"case": f"block model, {case} demand, {label}", "gas per request": gas.g, "binding gas per request": max(gas.s, gas.e),
                         "price (gwei)": (B + inp.tau_A_wei) / 1e9, "cost per request (ETH)": cost_req,
                         "1 h delay (ETH)": hour * cost_req, "24 h delay (ETH)": day * cost_req,
                         "requests per block at 80% of 100M": k, "days of spam per day of delay": M_R / k,
                         "published": f"settled base fee {B/1e9:.3g} gwei; ordinary demand multiplier {tail.multiplier.mean():.2f} (from {wu[case].dp.multiplier(wu[case].s.Pbar):.2f}); queue {int(p.queue.iloc[-1])}"})
    return pd.DataFrame(rows), paths


# ---------------------------------------------------------------- figures

def figures(fig, inp, warm, wu_path, cal, s4e, ccr, pb, pdn, rb, rd, comb, x80_paths, bn_cen, tl):
    os.environ.setdefault("MPLCONFIGDIR", str(Path(os.environ.get("TMPDIR", "/tmp")) / "mpl"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    sns.set_theme(style="whitegrid", context="notebook")
    dcs = pd.read_csv(Path(inp.source_dir) / "demand_cases.csv").set_index("case")

    # warm-up
    f, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    for c, p in wu_path.items():
        l, = ax[0].plot(p.t, p.base_fee_wei / 1e9, label=f"{c} (model)")
        ax[0].axhline(dcs.loc[c, "B0_gwei"], color=l.get_color(), ls="--", lw=1)
        ax[1].plot(p.t, p.U / G, color=l.get_color(), label=c)
    ax[0].set_yscale("log"); ax[0].set_xlabel("block"); ax[0].set_ylabel("base fee (gwei)")
    ax[0].set_title("Base fee without the attacker\n(dashed: Glamsterdam settled median)")
    ax[1].axhline(0.5, color="grey", ls="--", lw=1); ax[1].set_xlabel("block"); ax[1].set_ylabel("binding gas used / gas limit")
    ax[1].set_title("Block usage (dashed: the gas target)")
    for a in ax:
        a.axvspan(3000, 7199, color="grey", alpha=0.08)
    ax[0].legend(fontsize=9)
    f.tight_layout(); f.savefig(fig / "s4_warmup.png", dpi=150); plt.close(f)

    # formula vs model lockout windows on close calls
    d = ccr.copy()
    f, ax = plt.subplots(figsize=(6.5, 6))
    for col_f, col_m, lab, mk in (("delta_lock_base", "delta_lock_base_model", "base-fee lockout", "o"),
                                  ("delta_lock_dyn", "delta_lock_dyn_model", "dynamic-fee lockout", "s")):
        x = d[col_f] / 300; y = d[col_m] / 300
        ok = np.isfinite(x) & np.isfinite(y) & (x > 0)
        ax.scatter(x[ok], y[ok], marker=mk, alpha=0.7, label=lab)
    lim = [0.1, 100]
    ax.plot(lim, lim, color="grey", lw=1, ls="--", label="model = formula")
    ax.axhline(1, color="C3", lw=0.8, ls=":"); ax.axvline(1, color="C3", lw=0.8, ls=":")
    ax.axhline(24, color="C3", lw=0.8, ls=":"); ax.axvline(24, color="C3", lw=0.8, ls=":")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("formula window (hours)"); ax.set_ylabel("block-model window (hours)")
    ax.set_title("Step 3 close calls: lockout windows\n(dotted: 1-hour and 1-day targets)")
    ax.legend(fontsize=9)
    f.tight_layout(); f.savefig(fig / "s4_close_calls_formula_vs_model.png", dpi=150); plt.close(f)

    # base-fee lockout path
    def lockout_fig(p, name, title, regs=False):
        f, ax = plt.subplots(3, 1, figsize=(9, 9), sharex=True)
        ax[0].plot(p.block, p.base_fee_gwei); ax[0].set_yscale("log"); ax[0].set_ylabel("base fee (gwei)")
        ax[1].stackplot(p.block, p.ordinary_exec_gas / 1e6, p.attacker_exec_gas / 1e6, labels=["ordinary users", "attacker"], alpha=0.8)
        ax[1].axhline(100, color="k", lw=0.8, ls="--"); ax[1].set_ylabel("execution gas per block (M)"); ax[1].legend(loc="upper right", fontsize=9)
        ax[2].plot(p.block, p.spend_eth); ax[2].set_ylabel("attacker spend (ETH)"); ax[2].set_xlabel("block after the attack starts (300 = 1 hour)")
        if regs:
            a2 = ax[2].twinx(); a2.plot(p.block, p.attacker_registrations, color="C2", lw=0.8); a2.set_ylabel("registrations per block", color="C2"); a2.grid(False)
        ax[0].set_title(title)
        f.tight_layout(); f.savefig(fig / name, dpi=150); plt.close(f)

    n = min(len(pb), 2400)
    lockout_fig(pb.iloc[:n], "s4_paths_base_lockout.png",
                f"Base-fee lockout, central demand, C_H = 0.02 ETH, gas-only (B* = {bn_cen/1e9:.0f} gwei)\nordinary users cut back over hours, so the attacker's share of the target grows")
    n = min(len(pdn), 2400)
    lockout_fig(pdn.iloc[:n], "s4_paths_dyn_lockout.png", "Dynamic-fee lockout (EIP-8483), central demand, C_H = 0.02 ETH\none ramp block of about 1,150 registrations, then 512 per block lift the base fee until ordinary users make room")

    # combined
    cb = comb[comb["burst blocks n"].apply(lambda v: isinstance(v, (int, np.integer)))].copy()
    f, ax = plt.subplots(figsize=(7, 4.2))
    for W, g in cb.groupby("W (ETH)"):
        ax.plot(g["burst blocks n"], g["exposure (blocks)"], marker="o", label=f"budget {W:,} ETH")
    ax.set_xlabel("burst blocks at the end of the lockout"); ax.set_ylabel("exposure window (blocks)")
    ax.set_title("Lockout ending in a burst: longer bursts shorten the window\n(central demand, C_H = 0.02 ETH, gas-only)")
    ax.legend(); f.tight_layout(); f.savefig(fig / "s4_combined.png", dpi=150); plt.close(f)

    # 80% cross-check
    f, ax = plt.subplots(figsize=(8, 4.2))
    for lab, p in x80_paths.items():
        ax.plot(p.t, p.base_fee_wei / 1e9, label=lab)
    ax.axhline(0.1, color="grey", ls="--", lw=1, label="their base fee (0.1 gwei)")
    ax.set_yscale("log"); ax.set_xlabel("block after the attacker starts"); ax.set_ylabel("base fee (gwei)")
    ax.set_title("Attacker at 80% of the gas target, central Glamsterdam demand")
    ax.legend(fontsize=8); f.tight_layout(); f.savefig(fig / "s4_cross_check_80pct.png", dpi=150); plt.close(f)


if __name__ == "__main__":
    raise SystemExit(main())
