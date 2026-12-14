"""Step 7: the one extra figure for the final report, a deadline-burst path in the block model.

Central demand, gas-only, 1,000 ETH. The attacker fills each block with batched junk until the
budget runs out, (a) at the formula's attacker tip tau_A, behind higher-tipping ordinary work, and
(b) at the 99th-percentile ordinary tip, ahead of 99% of ordinary work. The burst loop is the same
as s4_refine.formula_checks; afterwards the attacker stops and the model runs on for 150 blocks.
Deterministic.

    MPLCONFIGDIR=$TMPDIR/mpl .venv/bin/python scripts/s7_final_figures.py

Writes report/figures/s7_burst_path.png and prints the peak delay of each run, which must match
report/tables/s4_formula_checks.md (7.51 and 47.8 blocks).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

from eip8483 import block_model as BM  # noqa: E402
from eip8483.constants import M_R  # noqa: E402
from eip8483.inputs import eth_to_wei, load_inputs  # noqa: E402

CASE, W_ETH, POST = "central", 1000, 150


def burst_run(inp, wu, act, tip_wei, W):
    bm = BM.fork(wu, inp.attacker_reused, BM.NO_GAS)
    n = 0
    while n <= 2000:
        pv = bm.preview(act)
        cost = pv["att_regs"] * inp.attacker_reused.g * (pv["base_fee_wei"] + tip_wei)
        if bm.s.cum_spend + cost > W:
            break
        bm.step(act)
        n += 1
    for _ in range(POST):
        bm.step()
    p = pd.DataFrame(bm.records)
    out = pd.DataFrame({"block": range(len(p)), "base fee (gwei)": p.base_fee_wei.astype(float) / 1e9,
                        "queue delay (blocks)": p.queue.astype(float) / M_R})
    return out, n


def main():
    inp = load_inputs(ROOT / "inputs")
    cal, _ = BM.load_calibration()
    dp = BM.demand_params(inp, CASE)
    wu, _ = BM.warm_up(dp, cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"],
                       floor=inp.base_fee_floor_wei, tau_A=inp.tau_A_wei)
    q99 = pd.read_csv(ROOT / "inputs" / "tip_distribution.csv").set_index("quantile").loc[0.99, "tip_gwei"]
    W = eth_to_wei(W_ETH)
    runs = {
        f"attacker tip τ_A ({inp.tau_A_wei / 1e9:.6f} gwei), behind higher-tipping work":
            (BM.Action(n_reg=10**9), inp.tau_A_wei),
        f"99th-percentile tip ({q99:.2f} gwei), ahead of 99% of work":
            (BM.Action(n_reg=10**9, tip=int(q99 * 1e9), phi=0.99), int(q99 * 1e9)),
    }
    frames = []
    for label, (act, tip) in runs.items():
        df, n = burst_run(inp, wu, act, tip, W)
        print(f"{label}: {n} burst blocks, peak delay {df['queue delay (blocks)'].max():.2f} blocks, "
              f"peak base fee {df['base fee (gwei)'].max():.4g} gwei")
        df["run"] = label
        frames.append(df)
    d = pd.concat(frames)

    sns.set_theme(style="whitegrid", context="paper")
    fig, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    sns.lineplot(data=d, x="block", y="base fee (gwei)", hue="run", ax=axes[0], palette="colorblind")
    axes[0].set_yscale("log")
    axes[0].legend(title=None, fontsize=7)
    sns.lineplot(data=d, x="block", y="queue delay (blocks)", hue="run", ax=axes[1], palette="colorblind", legend=False)
    axes[1].set_ylabel("queue ahead of a new request\n(blocks of delay)")
    axes[1].set_xlabel("block after the burst starts (the attacker stops when the budget runs out)")
    fig.suptitle(f"Deadline burst in the block model: {CASE} demand, gas-only, {W_ETH:,} ETH", fontsize=10)
    fig.tight_layout()
    out = ROOT / "report" / "figures" / "s7_burst_path.png"
    fig.savefig(out, dpi=150)
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
