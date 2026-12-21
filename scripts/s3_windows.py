"""Step 3: exposure windows for every policy, constant fee, demand case, C_H and budget (MODEL.md section 4).

Runs the block model once per demand case and hold level, then converts each run for every policy.
Writes results/s3_windows.csv (one row per policy, fee, demand case, elasticity, C_H, budget),
results/s3_runs.csv (one row per hold run), results/s3_path_examples.csv (paths for the figures) and
results/s3_pre_registration.csv (the reference policies with the contract deployed 7 to 60 days before activation,
w.with_pre_registration), results/s3_fee_pre_registration.csv (the constant-fee grid, every C_H and budget, with the
contract deployed fee_sweep_pre_registration_days before activation), results/s3_pre_spam.csv (one row per demand case, elasticity and pre-spam level B_pre:
records per block, records over the central deployment-to-activation period, their mean gas cost and drain time) and
results/s3_pre_activation.csv (the pre-activation backlog, w.pre_activation).

The window rows carry the pre-spam level of the own variant (B_pre_gwei, NaN otherwise) and the cost of an honest
pre-activation registration at that base fee (honest_pre_cost_eth; at B0 when the attacker does not pre-spam).
The demand cases run in parallel processes.
"""

from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eip8483 import windows as w  # noqa: E402
from eip8483.inputs import load_inputs  # noqa: E402

RES = ROOT / "results"
EPS_SENSITIVITY = (0.1, 0.5, 1.0)  # central demand only, reference policies


def add_dynamic_attacks(inp, runs: w.Runs, rows: list[dict]) -> None:
    """Dynamic fee: the window is the larger of the base-fee hold and the closed-form fee burst."""
    dyn = next(p for p in w.policies(inp, F_grid=False) if p.name == "dynamic")
    for r in rows:
        if r["policy"] != "dynamic":
            continue
        C, W = int(inp.C_H_eth[r["C_H"]] * 1e18), int(r["W_eth"] * 1e18)
        d = w.dynamic_burst(W, runs.B0, inp.tau_A_wei, dyn.gas, C, inp.tau_H_wei, runs.horizon)
        if d > r["delta_blocks"]:
            r.update(delta_blocks=d, attack="dynamic-fee burst", B_h_gwei=np.nan, stop_block=-1, run=-1, variant="", B_pre_gwei=np.nan)


def pre_spam_rows(inp, runs: w.Runs) -> list[dict]:
    """Pre-spam at each level over the central deployment-to-activation period (the constant fee's new-slot junk)."""
    p = next(x for x in w.policies(inp, F_grid=False) if x.name == "constant")
    B, N, c = w.pre_spam(inp, runs, p, inp.timelines[inp.timeline_central].t_A)
    return [dict(B_pre_gwei=b / 1e9, records_per_block=rate, records=n, gas_cost_per_record_eth=(ck - p.F_pre_wei) / 1e18,
                 drain_days=n / w.M_R / w.BLOCKS_PER_DAY) for b, rate, n, ck in zip(B, runs.pre.rate(), N, c)]


def one_case(task: tuple[str, float | None]) -> tuple[list[dict], list[dict], w.Runs, list[dict], list[dict], list[dict]]:
    case, eps = task
    inp = load_inputs()
    pols = w.policies(inp, F_grid=eps is None)
    need = [w.b_need(p, int(c * 1e18), inp.tau_H_wei) for p in pols for c in inp.C_H_eth.values()]
    runs = w.hold_runs(inp, case, eps, need)
    rows = w.hold_windows(inp, runs, pols)
    add_dynamic_attacks(inp, runs, rows)
    pre_reg, fee_reg = [], []  # the deployment-to-activation sweep (reference policies, largest budget) and the fee grid
    if eps is None:
        ref_pols = w.policies(inp, F_grid=False)
        for days in inp.pre_registration_days:
            r = [x for x in w.hold_windows(w.with_pre_registration(inp, days), runs, ref_pols) if x["W_eth"] == inp.budgets_eth[-1]]
            add_dynamic_attacks(inp, runs, r)
            pre_reg += [x | {"pre_registration_days": days} for x in r]
        grid = [p for p in pols if p.name == "constant"]
        for days in inp.fee_sweep_pre_registration_days:
            fee_reg += [x | {"pre_registration_days": days} for x in w.hold_windows(w.with_pre_registration(inp, days), runs, grid)]
    pre_spam = pre_spam_rows(inp, runs)
    for r in rows + pre_reg + fee_reg + pre_spam:
        r.update(demand=case, epsilon=inp.demand_cases[case].epsilon if eps is None else eps, B0_gwei=runs.B0 / 1e9)
    info = [dict(demand=case, epsilon=eps, B_h_gwei=b / 1e9, blocks=len(x["B"]), ramp_blocks=int(rp), tail_gas=x["tail_gas"],
                 stationary=x["stationary"]) for b, x, rp in zip(runs.B_h, runs.runs, runs.ramp)]
    return rows, info, runs, pre_reg, pre_spam, fee_reg


def main() -> None:
    inp = load_inputs()
    tasks = [(c, None) for c in inp.demand_cases] + [(inp.demand_central, e) for e in EPS_SENSITIVITY]
    with ProcessPoolExecutor() as ex:
        out = list(ex.map(one_case, tasks))
    RES.mkdir(exist_ok=True)
    win = pd.DataFrame([r for rows, *_ in out for r in rows])
    win["sensitivity"] = [t[1] is not None for t, (rows, *_) in zip(tasks, out) for _ in rows]
    win.to_csv(RES / "s3_windows.csv", index=False)
    pd.DataFrame([i for _, info, *_ in out for i in info]).to_csv(RES / "s3_runs.csv", index=False)
    pd.DataFrame([r for *_, pre_reg, _, _ in out for r in pre_reg]).to_csv(RES / "s3_pre_registration.csv", index=False)
    pd.DataFrame([r for *_, pre_spam, _ in out for r in pre_spam]).to_csv(RES / "s3_pre_spam.csv", index=False)
    pd.DataFrame([r for *_, fee_reg in out for r in fee_reg]).to_csv(RES / "s3_fee_pre_registration.csv", index=False)

    # pre-activation backlog: block-space feasibility per timeline (central demand)
    runs = out[list(inp.demand_cases).index(inp.demand_central)][2]
    pre = [dict(policy=p.name, timeline=n, W_eth=inp.budgets_eth[-1], **w.pre_activation(inp, runs, p, tl, int(inp.budgets_eth[-1] * 1e18)))
           for p in w.policies(inp, F_grid=False) for n, tl in inp.timelines.items()]
    pd.DataFrame(pre).to_csv(RES / "s3_pre_activation.csv", index=False)

    # example paths for the figures: the best attack at 100,000 ETH, central case, for each reference policy
    c = win[(win.demand == inp.demand_central) & ~win.sensitivity & (win.C_H == inp.C_H_central) & (win.W_eth == 100_000)]
    ex_rows = []
    for p in w.policies(inp, F_grid=False):
        r = c[(c.policy == p.name) & np.isclose(c.F_eth, p.F_wei / 1e18, rtol=0, atol=1e-15)].iloc[0]
        if r.run >= 0 and r.stop_block >= 0:
            path = w.example_path(inp, runs, p, int(r.run), r.variant, inp.C_H_eth[inp.C_H_central], int(r.stop_block),
                                  r.B_pre_gwei * 1e9)
            ex_rows.append(pd.DataFrame(path).assign(policy=p.name, attack=r.attack))
    pd.concat(ex_rows).to_csv(RES / "s3_path_examples.csv", index=False)
    print(f"wrote {len(win)} window rows to {RES}")


if __name__ == "__main__":
    main()
