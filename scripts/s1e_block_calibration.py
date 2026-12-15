"""Block-model calibration from the Glamsterdam simulator (read-only), for step 4.

Writes inputs/references/glamsterdam_tip_curve.csv and glamsterdam_block_calibration.json.
Run only to regenerate them; eip8483/block_model.py reads the committed files.

    .venv/bin/python scripts/s1e_block_calibration.py [--repo ~/Documents/ef/Pricing/glamsterdam-gas-limit-sim]

Reads (never writes) the simulator repo at its pinned commit: the cached trace slice (same
files as scripts/s1c_glamsterdam_inputs.py) and output/<run>/per_step for the settled window.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from s1c_glamsterdam_inputs import (ANALYSIS_CONFIG_HASH, PINNED_COMMIT, RUN, STEADY_FIRST, STEADY_LAST,  # noqa: E402
                                    TIP_SLICE_HEADERS, TIP_SLICE_TX, adapted_tip, weighted_quantiles)

OUT = ROOT / "inputs" / "references"
NEAR_TARGET_CELLS = ["e0.2_d1.5_p16", "e0.2_d2.5_p16"]
ALL_CELLS = {"low": "e0.2_d1.0_p16", "central": "e0.2_d1.5_p16", "high": "e0.2_d2.5_p16"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=str(Path.home() / "Documents/ef/Pricing/glamsterdam-gas-limit-sim"))
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head != PINNED_COMMIT:
        print(f"ERROR: simulator HEAD {head} != pinned {PINNED_COMMIT}; output files are not in git, so check them out "
              "at the pinned commit yourself (this script never changes the repo)", file=sys.stderr)
        return 2
    anc = json.loads((ROOT / "inputs" / "demand_anchors.json").read_text())
    cases = pd.read_csv(ROOT / "inputs" / "demand_cases.csv").set_index("case")
    tau_A = anc["tau_A_gwei"] * 1e9

    # ---- tip curve: the simulator's adapted tip (sim.workload.adapt_bids + effective tip) at base fee B
    tx = pd.read_parquet(repo / TIP_SLICE_TX, columns=["block_number", "tx_type", "max_fee_per_gas",
                                                       "max_priority_fee_per_gas", "schedule_gas_used"])
    hdr = pd.read_parquet(repo / TIP_SLICE_HEADERS).drop_duplicates("block_number").set_index("block_number")
    b_hist = hdr["base_fee_per_gas"].reindex(tx["block_number"]).to_numpy()
    legacy = tx["tx_type"].isin([0, 1]).to_numpy()
    mf, pr = tx["max_fee_per_gas"].to_numpy(), tx["max_priority_fee_per_gas"].to_numpy()
    w = tx["schedule_gas_used"].to_numpy().astype(float)
    grid = np.unique(np.concatenate([10 ** np.arange(0, 13.01, 0.1), [cases.loc[c, "B0_gwei"] * 1e9 for c in cases.index]]))
    rows = []
    for B in grid:
        t = adapted_tip(legacy, mf, pr, b_hist, float(B))
        rows.append(dict(B_wei=float(B), mean_tip_slice_wei=float((t * w).sum() / w.sum()),
                         share_tip_le_tauA=float(w[t <= tau_A].sum() / w.sum())))
    tc = pd.DataFrame(rows)
    # rescale to the simulator's realised mean tip at each settled case (log-linear in B, flat outside)
    pts = sorted((cases.loc[c, "B0_gwei"] * 1e9, cases.loc[c, "mean_tip_sim_gwei"] * 1e9) for c in cases.index)
    corr_x = np.log([p[0] for p in pts])
    corr_y = [p[1] / np.interp(np.log(p[0]), np.log(tc.B_wei), tc.mean_tip_slice_wei) for p in pts]
    tc["correction"] = np.interp(np.log(tc.B_wei), corr_x, corr_y)
    tc["mean_tip_wei"] = tc.mean_tip_slice_wei * tc.correction
    OUT.mkdir(parents=True, exist_ok=True)
    tc.to_csv(OUT / "glamsterdam_tip_curve.csv", index=False)

    # fee-cap headroom classes: adapted cap = max_fee * B_arrival / B_anchor for dynamic-fee transactions
    dyn = ~legacy
    h = mf[dyn] / b_hist[dyn]
    hq = weighted_quantiles(h, w[dyn], [0.1, 0.3, 0.5, 0.7, 0.9])
    headroom = [[float(x), 0.2] for x in hq]

    # ---- settled per-step statistics: arrivals per unit multiplier and kappa = mean max(E,S) / mean E
    stats = {}
    for name, cell in ALL_CELLS.items():
        d = pd.read_parquet(repo / f"output/{RUN}/per_step/{cell}.parquet")
        s = d[(d.simulation_position >= STEADY_FIRST) & (d.simulation_position <= STEADY_LAST)]
        E, S = s.block_execution_gas_used.astype(float), s.block_state_gas_used.astype(float)
        stats[name] = dict(cell=cell, E_per_multiplier=float(s.arrived_execution_gas.sum() / s.realized_demand_multiplier.sum()),
                           S_per_multiplier=float(s.arrived_state_gas.sum() / s.realized_demand_multiplier.sum()),
                           mean_exec=float(E.mean()), mean_state=float(S.mean()), mean_binding=float(np.maximum(E, S).mean()),
                           kappa=float(np.maximum(E, S).mean() / E.mean()), mean_multiplier=float(s.realized_demand_multiplier.mean()))
    near = [stats[n] for n in ("central", "high")]
    cal = dict(
        E_per_multiplier=float(np.mean([x["E_per_multiplier"] for x in near])),
        S_per_multiplier=float(np.mean([x["S_per_multiplier"] for x in near])),
        kappa=float(np.mean([x["kappa"] for x in near])),
        H_blocks=int(anc["H_blocks"]), headroom_classes=headroom, reference_tip_wei=float(anc["P0_tip_gwei"] * 1e9),
        starting_base_fee_wei=int(round(anc["starting_base_fee_gwei"] * 1e9)), gas_limit_start=60_000_000,
        per_case=stats,
        definitions={
            "E_per_multiplier, S_per_multiplier": "settled-window (positions 3000-7199, 50 runs) sum of arrived execution / state gas over sum of the realised demand multiplier, mean of the central and high cells. The trace anchors E0, S0 in demand_anchors.json are 36.0M / 25.3M; the simulator's sampler delivers about 3.7% more execution gas per unit multiplier.",
            "kappa": "settled-window mean of max(block exec, block state) over mean block exec, mean of the near-target cells. A deterministic mix with fixed exec/state ratio has kappa = 1; the stochastic per-block mix makes the binding budget larger on average, which is what sets the simulator's base fee.",
            "headroom_classes": "gas-weighted quintile midpoints (q10..q90) of max_fee / block base fee for dynamic-fee transactions in the cached slice; a queued transaction arriving at base fee B_a stays includable while B <= h B_a (sim.workload.adapt_bids scales the cap with the arrival base fee). Legacy transactions (8% of gas) are lumped in.",
            "tip curve": "glamsterdam_tip_curve.csv: mean_tip_slice_wei = gas-weighted mean of the simulator's adapted tip at base fee B over the cached slice; mean_tip_wei rescales it log-linearly in B to the simulator's realised mean tip at the three settled cases (demand_cases.csv mean_tip_sim_gwei); share_tip_le_tauA = gas share with adapted tip <= tau_A.",
        },
        provenance=dict(repo=str(repo), commit=PINNED_COMMIT, run=RUN, analysis_config_hash=ANALYSIS_CONFIG_HASH,
                        inputs={"tip_slice_tx": TIP_SLICE_TX, "tip_slice_headers": TIP_SLICE_HEADERS,
                                **{f"per_step_{k}": f"output/{RUN}/per_step/{v}.parquet" for k, v in ALL_CELLS.items()}},
                        input_sha256={"tip_slice_tx": sha(repo / TIP_SLICE_TX)},
                        script="scripts/s1e_block_calibration.py", generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
    )
    (OUT / "glamsterdam_block_calibration.json").write_text(json.dumps(cal, indent=2) + "\n")
    print(json.dumps({k: cal[k] for k in ("E_per_multiplier", "S_per_multiplier", "kappa", "headroom_classes")}, indent=1))
    print(tc.iloc[::10].to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
