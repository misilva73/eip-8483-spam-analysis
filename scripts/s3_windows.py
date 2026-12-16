"""Step 3: exposure windows for every policy, constant fee, demand case, C_H and budget (MODEL.md section 4).

Runs the block model once per demand case and hold level, then converts each run for every policy.
Writes results/s3_windows.csv (one row per policy, fee, demand case, elasticity, C_H, budget),
results/s3_runs.csv (one row per hold run), results/s3_path_examples.csv (paths for the figures) and
results/s3_consolidations.csv (the scenarios without consolidations and the hybrid fee, w.consolidation_scenarios).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eip8483 import windows as w  # noqa: E402
from eip8483.inputs import load_inputs  # noqa: E402

RES = ROOT / "results"
EPS_SENSITIVITY = (0.1, 0.5, 1.0)  # central demand only, reference policies


def one_case(task: tuple[str, float | None]) -> tuple[list[dict], list[dict], w.Runs, list[dict]]:
    case, eps = task
    inp = load_inputs()
    pols = w.policies(inp, F_grid=eps is None)
    alt = w.consolidation_scenarios(inp) if eps is None else []
    need = [w.b_need(p, int(c * 1e18), inp.tau_H_wei) for p in pols + alt for c in inp.C_H_eth.values()]
    runs = w.hold_runs(inp, case, eps, need)
    rows = w.hold_windows(inp, runs, pols)
    alt_rows = w.hold_windows(inp, runs, alt) if alt else []
    dyn = next(p for p in pols if p.name == "dynamic")
    for C_name, C_eth in inp.C_H_eth.items():  # dynamic fee: the larger of the base-fee hold and the fee attacks
        C = int(C_eth * 1e18)
        for W_eth in inp.budgets_eth:
            W = int(W_eth * 1e18)
            r = next(x for x in rows if x["policy"] == "dynamic" and x["C_H"] == C_name and x["W_eth"] == W_eth)
            for att, d in (("dynamic-fee burst", w.dynamic_burst(W, runs.B0, inp.tau_A_wei, dyn.gas, C, inp.tau_H_wei)),
                           ("dynamic-fee lockout", w.dynamic_lockout(W, runs.B0, inp.tau_A_wei, dyn.gas, C, inp.tau_H_wei, dyn.F_pre_wei))):
                if d > r["delta_blocks"]:
                    r.update(delta_blocks=d, attack=att, B_h_gwei=np.nan, stop_block=-1, run=-1, variant="")
    for r in rows + alt_rows:
        r.update(demand=case, epsilon=inp.demand_cases[case].epsilon if eps is None else eps, B0_gwei=runs.B0 / 1e9)
    info = [dict(demand=case, epsilon=eps, B_h_gwei=b / 1e9, blocks=len(x["B"]), ramp_blocks=int(rp), tail_gas=x["tail_gas"],
                 stationary=x["stationary"]) for b, x, rp in zip(runs.B_h, runs.runs, runs.ramp)]
    return rows, info, runs, alt_rows


def main() -> None:
    inp = load_inputs()
    tasks = [(c, None) for c in inp.demand_cases] + [(inp.demand_central, e) for e in EPS_SENSITIVITY]
    out = [one_case(t) for t in tasks]
    RES.mkdir(exist_ok=True)
    win = pd.DataFrame([r for rows, *_ in out for r in rows])
    win["sensitivity"] = [t[1] is not None for t, (rows, *_) in zip(tasks, out) for _ in rows]
    win.to_csv(RES / "s3_windows.csv", index=False)
    pd.DataFrame([i for _, info, *_ in out for i in info]).to_csv(RES / "s3_runs.csv", index=False)
    pd.DataFrame([r for *_, alt in out for r in alt]).to_csv(RES / "s3_consolidations.csv", index=False)

    # pre-activation backlog: block-space feasibility per timeline (central demand)
    runs = out[list(inp.demand_cases).index(inp.demand_central)][2]
    pre = [dict(policy=p.name, spam=p.spam, timeline=n, W_eth=inp.budgets_eth[-1],
                **w.pre_activation(inp, runs, p, tl, int(inp.budgets_eth[-1] * 1e18)))
           for p in w.policies(inp, F_grid=False) + w.consolidation_scenarios(inp) for n, tl in inp.timelines.items()]
    pd.DataFrame(pre).to_csv(RES / "s3_pre_activation.csv", index=False)

    # example paths for the figures: the best attack at 1,000 ETH, central case, for each reference policy
    c = win[(win.demand == inp.demand_central) & ~win.sensitivity & (win.C_H == inp.C_H_central) & (win.W_eth == 1000)]
    ex_rows = []
    for p in w.policies(inp, F_grid=False):
        r = c[(c.policy == p.name) & np.isclose(c.F_eth, p.F_wei / 1e18, rtol=0, atol=1e-15)].iloc[0]
        if r.run >= 0 and r.stop_block >= 0:
            path = w.example_path(inp, runs, p, int(r.run), r.variant, inp.C_H_eth[inp.C_H_central], int(r.stop_block))
            ex_rows.append(pd.DataFrame(path).assign(policy=p.name, attack=r.attack))
    pd.concat(ex_rows).to_csv(RES / "s3_path_examples.csv", index=False)
    print(f"wrote {len(win)} window rows to {RES}")


if __name__ == "__main__":
    main()
