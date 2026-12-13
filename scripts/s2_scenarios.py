"""Step 2: fix the scenarios and write inputs/scenarios.json, plus the s2_* figures.

    MPLCONFIGDIR=$TMPDIR .venv/bin/python scripts/s2_scenarios.py

Reads inputs/validators.json (N_H, staked balance, churn queues). Uses inputs/demand_cases.csv
for the demand case names and inputs/registration_gas.json / inputs/demand_anchors.json for the
normal registration cost if they exist; otherwise falls back to the documented defaults below.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eip8483 import arrivals  # noqa: E402
from eip8483.constants import BLOCKS_PER_DAY, BLOCKS_PER_HOUR, EIPS_COMMIT, F_PRE_WEI, WEI_PER_ETH  # noqa: E402

INPUTS = ROOT / "inputs"
FIG = ROOT / "report" / "figures"

# --- scenario choices --------------------------------------------------------------------------

BUDGETS_ETH = [100, 150, 200, 300, 500, 700, 1000, 1500, 2000, 3000, 4000, 5000]
C_H_ETH = {"low": 0.002, "central": 0.02, "high": 0.2}
LEAD_TIMES = {"1 hour": BLOCKS_PER_HOUR, "1 day": BLOCKS_PER_DAY, "1 week": 7 * BLOCKS_PER_DAY}
TIMELINES = [
    {"name": "30/90", "deploy_to_activation_days": 30, "activation_to_deadline_days": 90, "central": True},
    {"name": "30/30", "deploy_to_activation_days": 30, "activation_to_deadline_days": 30, "central": False},
]
F_CONST_REF_ETH = F_PRE_WEI / WEI_PER_ETH  # 0.0005
N_H_CENTRAL = 1_000_000  # validators that must register: snapshot rounded up (see inputs/validators.json)
# 0, then a 1-1.5-2-3-5-7 series per decade from 1e-5 to 0.1 ETH (contains 0.0005 exactly)
F_CONST_GRID_ETH = [0.0] + [
    round(m * 10.0**e, 10) for e in range(-5, -1) for m in (1, 1.5, 2, 3, 5, 7)
] + [0.1]

ARRIVAL_PROFILES = [
    {
        "name": "uniform",
        "central": True,
        "description": "Half of N_H registers uniformly between deployment and activation, the other half "
        "uniformly between activation and the deadline.",
        "params": {"segments": [
            {"start": "deployment", "end": "activation", "share": 0.5},
            {"start": "activation", "end": "deadline", "share": 0.5},
        ]},
    },
    {
        "name": "late_rush",
        "central": False,
        "description": "Stress profile: 20% register uniformly before activation, 50% uniformly from "
        "activation to one week before the deadline, 20% uniformly in the last week but one day, and 10% "
        "uniformly in the last day. 30% register in the last week (about 8x uniform at 30/90) and 10% in "
        "the last day (about 18x).",
        "params": {"segments": [
            {"start": "deployment", "end": "activation", "share": 0.2},
            {"start": "activation", "end": "deadline-7d", "share": 0.5},
            {"start": "deadline-7d", "end": "deadline-1d", "share": 0.2},
            {"start": "deadline-1d", "end": "deadline", "share": 0.1},
        ]},
    },
]

# --- inputs for the willingness-to-pay reasoning -----------------------------------------------

EPOCHS_PER_YEAR = 365.25 * 225
BASE_REWARD_FACTOR = 64
EL_APR_ADDON = 0.003  # tips + MEV on top of consensus issuance, rough (assumption)
WITHDRAWABILITY_DELAY_DAYS = 256 / 225  # MIN_VALIDATOR_WITHDRAWABILITY_DELAY, 256 epochs
MAX_WITHDRAWALS_PER_PAYLOAD = 16

# Fallbacks if inputs/registration_gas.json or demand_anchors.json are missing:
# registration workstream report (hackmd.io/hrc20b1QRpiWGMpSlNS3aw), validator rows.
DEFAULT_GAS_POST_EMPTY = 160_175  # after activation, queue empty, not first of block
DEFAULT_GAS_PRE = 649_470  # before activation
DEFAULT_GAS_PRICE_GWEI = 1.1  # 0.1 base + 1 tip, the EIP adversarial analysis's assumption


def load_json(name: str) -> dict | None:
    p = INPUTS / name
    return json.loads(p.read_text()) if p.exists() else None


def demand_case_names() -> tuple[list[str], str, str]:
    p = INPUTS / "demand_cases.csv"
    if p.exists():
        with p.open() as f:
            names = [r["case"] for r in csv.DictReader(f)]
        central = "central" if "central" in names else names[len(names) // 2]
        return names, central, "inputs/demand_cases.csv"
    return ["low", "central", "high"], "central", "placeholder: inputs/demand_cases.csv did not exist yet"


def normal_registration_cost() -> dict:
    gas = load_json("registration_gas.json")
    anchors = load_json("demand_anchors.json")
    src = []
    try:
        g_post = gas["cases"]["reused_slots"]["g_R"]
        g_pre = gas["cases"]["new_slots"]["g_R"]
        src.append("inputs/registration_gas.json")
        if not (g_post and g_pre):
            raise KeyError
    except (TypeError, KeyError):
        g_post, g_pre = DEFAULT_GAS_POST_EMPTY, DEFAULT_GAS_PRE
        src.append("registration workstream report gas table (registration_gas.json not available)")
    price = DEFAULT_GAS_PRICE_GWEI
    if anchors and anchors.get("tau_H_gwei") is not None and anchors.get("base_fee_floor_gwei") is not None:
        price_glam = anchors["tau_H_gwei"] + anchors["base_fee_floor_gwei"]
        src.append(f"Glamsterdam anchors give base floor + median tip = {price_glam:.4g} gwei; "
                   f"the {DEFAULT_GAS_PRICE_GWEI} gwei reference is kept as the conservative (higher) price")
        price = max(price, price_glam)
    else:
        src.append(f"gas price {DEFAULT_GAS_PRICE_GWEI} gwei (EIP adversarial-analysis assumption)")
    rows = {}
    for label, g in (("post_activation_queue_empty", g_post), ("pre_activation", g_pre)):
        for pname, p in (("reference", price), ("10x", 10 * price)):
            rows[f"{label}@{pname}"] = {
                "gas": g, "gas_price_gwei": p,
                "gas_eth": g * p * 1e-9,
                "total_with_0.0005_fee_eth": g * p * 1e-9 + F_CONST_REF_ETH,
            }
    return {"rows": rows, "sources": src}


def miss_cost(val: dict) -> dict:
    """What missing the deadline costs: ejection, then exit, withdrawal and re-entry (lost rewards)."""
    stake = val["total_active_effective_balance_eth"]
    apr_cl = BASE_REWARD_FACTOR * EPOCHS_PER_YEAR / math.sqrt(stake * 1e9)
    apr = apr_cl + EL_APR_ADDON
    n_vals = sum(val["eligible_by_credential"].values())
    sweep_days_mean = 0.5 * n_vals / MAX_WITHDRAWALS_PER_PAYLOAD / BLOCKS_PER_DAY
    dep_q = val["churn"]["pending_deposit_queue_days"]
    churn = val["churn"]["activation_exit_churn_eth_per_epoch"]
    downtime = {
        # withdrawal delay + expected sweep wait + re-deposit processing (~1 day with an empty queue)
        "empty_queues": WITHDRAWABILITY_DELAY_DAYS + sweep_days_mean + 1.0,
        # plus today's pending-deposit queue
        "todays_queues": WITHDRAWABILITY_DELAY_DAYS + sweep_days_mean + 1.0 + dep_q,
        # plus 20,000 ejected 32-ETH validators re-depositing at once (640k ETH through the churn)
        "mass_reentry_20k": WITHDRAWABILITY_DELAY_DAYS + sweep_days_mean + 1.0 + dep_q
        + 20_000 * 32 / churn / 225,
    }
    table = {}
    for bal in (32, 790, 2048):
        table[f"{bal}_eth"] = {k: round(bal * apr * d / 365.25, 4) for k, d in downtime.items()}
    return {
        "apr_consensus": round(apr_cl, 5), "apr_total_assumed": round(apr, 5),
        "downtime_days": {k: round(v, 2) for k, v in downtime.items()},
        "lost_rewards_eth_by_balance": table,
        "note": "Lost rewards only. Ignores operational cost, re-deposit gas, inactivity penalties if ejected "
                "validators wait in the exit queue unable to sign, and the stake itself (which goes to the "
                "withdrawal address on ejection). 790 ETH is the mean 0x02 balance in the snapshot.",
    }


C_H_JUSTIFICATION = (
    "C_H is the most an honest validator pays for one registration before it waits instead. Missing the "
    "deadline means ejection at the migration fork (registration workstream report, Timeline; EIP-8483 itself "
    "leaves this to the migration fork). Ejection does not lose the stake, which goes to the withdrawal address, "
    "but the validator loses rewards while it exits, withdraws and re-enters, and pays operational cost. For a "
    "32 ETH validator at ~2.8% APR that is about 0.013 ETH with empty queues (~5 days out: withdrawal delay, "
    "withdrawal sweep, re-deposit), ~0.03 ETH with today's 7.9-day deposit queue (~13 days), and ~0.06 ETH if "
    "20,000 ejected validators re-enter at once (~24 days); for the mean 0x02 validator (790 ETH) it is 25x more. "
    "A rational validator facing a lockout it believes will last to the deadline should pay up to that miss "
    "cost. In practice validators pay less: a price spike looks temporary, wallets and staking tooling cap fees "
    "near normal levels, and many owners will not watch. Normal registration costs about 0.0007 ETH (160k gas "
    "at 1.1 gwei plus the 0.0005 ETH fee; at Glamsterdam's settled prices, under 0.4 gwei, the gas part is "
    "smaller still), or 0.0023 ETH at 10x that gas price. "
    "LOW 0.002 ETH: about 3x the normal cost; inattentive owners and tooling whose fee cap sits near normal "
    "prices. Pessimistic: makes the lockout cheapest. "
    "CENTRAL 0.02 ETH: about 30x the normal cost, between the empty-queue and today's-queue miss cost of a "
    "32 ETH validator; an informed solo or small operator that recognises the attack but "
    "is not certain it will last. "
    "HIGH 0.2 ETH: an attentive operator paying up to its miss cost: a 32 ETH validator facing mass re-entry "
    "(0.06 ETH) plus operational cost, or a large 0x02 validator (790 ETH loses ~0.8 ETH with today's queues). "
    "Large operators register many validators but each one is ejected separately, so the per-registration "
    "willingness is the per-validator miss cost; they are also the most attentive, so they sit at the high end. "
    "Bias: the lockout window scales roughly as 1/C_H, so low C_H overstates the window. A single C_H for all "
    "validators also overstates misses for validators with higher C_H, and C_H is held fixed although it "
    "should rise as the deadline nears and the lockout looks permanent; both make the lockout result "
    "conservative (pessimistic). The ejection rule itself is TBD: if unregistered validators were instead left "
    "with BLS keys exposed to a quantum attacker, the stake would be at risk and C_H would be far higher."
)


def make_figures(profiles: list[dict], timelines: list[dict]) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    import seaborn as sns

    sns.set_theme(style="whitegrid", context="notebook")
    FIG.mkdir(parents=True, exist_ok=True)
    written = []

    rows = []
    for tl in timelines:
        T = arrivals.Timeline.from_dict(tl)
        t = np.linspace(0, T.t_M, 2001)
        for p in profiles:
            for ti, c in zip(t, arrivals.cdf(p, T, t)):
                rows.append({"timeline": tl["name"], "profile": p["name"], "days": ti / BLOCKS_PER_DAY, "cdf": c})
    df = pd.DataFrame(rows)
    g = sns.relplot(data=df, x="days", y="cdf", hue="profile", col="timeline", kind="line",
                    height=3.6, aspect=1.25, facet_kws={"sharex": False})
    for ax, tl in zip(g.axes.flat, timelines):
        ax.axvline(tl["deploy_to_activation_days"], color="grey", ls="--", lw=1)
        ax.text(tl["deploy_to_activation_days"], 0.02, " activation", color="grey", fontsize=9)
        ax.set_xlabel("days since deployment (deadline at right edge)")
    g.set_ylabels("share of N_H registered")
    g.set_titles("timeline {col_name} days")
    p1 = FIG / "s2_arrival_cdf.png"
    g.savefig(p1, dpi=150)
    plt.close("all")
    written.append(str(p1.relative_to(ROOT)))

    rows = []
    deltas = np.unique(np.round(np.logspace(0, np.log10(7 * BLOCKS_PER_DAY), 400)))
    for tl in timelines:
        T = arrivals.Timeline.from_dict(tl)
        for p in profiles:
            for d, f in zip(deltas, arrivals.fraction_in_last(p, T, deltas)):
                rows.append({"timeline": tl["name"], "profile": p["name"], "delta": d, "share": f})
    df = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    sns.lineplot(data=df, x="delta", y="share", hue="profile", style="timeline", ax=ax)
    ax.set_xscale("log")
    ax.set_yscale("log")
    for lbl, b in (("1 min", 5), ("1 h", BLOCKS_PER_HOUR), ("1 day", BLOCKS_PER_DAY), ("1 week", 7 * BLOCKS_PER_DAY)):
        ax.axvline(b, color="grey", lw=0.8, ls=":")
        ax.text(b, 0.98, f" {lbl}", color="grey", fontsize=9, va="top", transform=ax.get_xaxis_transform())
    ax.legend(loc="lower right", fontsize=9)
    ax.set_title("late_rush is the same for both timelines within the last week", fontsize=10)
    ax.set_xlabel(r"exposure window $\Delta$ (blocks, log)")
    ax.set_ylabel(r"share of $N_H$ registering in the last $\Delta$ blocks")
    fig.tight_layout()
    p2 = FIG / "s2_share_last_delta.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    written.append(str(p2.relative_to(ROOT)))
    return written


def main() -> None:
    val = load_json("validators.json")
    if val is None:
        raise SystemExit("run scripts/s1d_validator_count.py first")
    cases, central_case, case_src = demand_case_names()
    normal = normal_registration_cost()
    mc = miss_cost(val)

    post_ref = normal["rows"]["post_activation_queue_empty@reference"]["total_with_0.0005_fee_eth"]
    assert C_H_ETH["low"] >= 2 * post_ref, "C_H low should clearly exceed the normal registration cost"
    assert math.isclose(C_H_ETH["high"] / C_H_ETH["low"], 100)
    assert all(b in BUDGETS_ETH for b in (100, 500, 1000, 5000))
    assert F_CONST_REF_ETH in F_CONST_GRID_ETH

    # validate profiles and record the shares that matter
    shares = {}
    for p in ARRIVAL_PROFILES:
        for tl in TIMELINES:
            T = arrivals.Timeline.from_dict(tl)
            shares[f"{p['name']}@{tl['name']}"] = {
                k: round(float(arrivals.fraction_in_last(p, T, b)), 6)
                for k, b in {"last_1_block": 1, **{f"last_{k.replace(' ', '_')}": v for k, v in LEAD_TIMES.items()}}.items()
            }

    out = {
        "budgets_eth": BUDGETS_ETH,
        "C_H_eth": C_H_ETH,
        "C_H_central": "central",
        "C_H_justification": C_H_JUSTIFICATION,
        "C_H_evidence": {"normal_registration_cost": normal, "miss_cost": mc},
        "lead_time_targets_blocks": LEAD_TIMES,
        "lead_time_central": "1 day",
        "timelines": TIMELINES,
        "demand_cases": cases,
        "demand_central": central_case,
        "demand_cases_source": case_src,
        "arrival_profiles": ARRIVAL_PROFILES,
        "arrival_central": "uniform",
        "arrival_shares_in_last": shares,
        "F_const_reference_eth": F_CONST_REF_ETH,
        "F_const_grid_eth": F_CONST_GRID_ETH,
        # Central N_H is the snapshot rounded up to 1,000,000 (user decision, 2026-12-13): conservative,
        # and the figure the EIP's adversarial analysis uses. N_H scales misses and total honest fees only.
        "N_H": N_H_CENTRAL,
        "N_H_snapshot": val["N_H_central"],
        "N_H_note": f"Snapshot of {val['N_H_central']:,} eligible validators (inputs/validators.json) rounded up "
                    f"to {N_H_CENTRAL:,}; N_H does not affect any exposure window.",
        "N_H_range": val["N_H_range"],
        "provenance": {
            "script": "scripts/s2_scenarios.py",
            "generated_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "eip_commit": EIPS_COMMIT,
            "validators_snapshot": f"inputs/validators.json, slot {val['snapshot_slot']} ({val['snapshot_date']})",
            "sources": [
                "EIPS/eip-8483.md at EIPs commit 03b1c726 (Rationale, Security Considerations)",
                "Registration workstream report https://hackmd.io/hrc20b1QRpiWGMpSlNS3aw (fetched 2026-12-12): "
                "remaining BLS validators are ejected at the migration fork; gas table",
                "Constant-fee PR https://github.com/ethereum/EIPs/pull/12906 and its adversarial-analysis.md "
                "(fetched 2026-12-12 via api.github.com; no review comments yet, 2 issue comments)",
                "Consensus specs: BASE_REWARD_FACTOR 64, MIN_VALIDATOR_WITHDRAWABILITY_DELAY 256 epochs, "
                "MAX_WITHDRAWALS_PER_PAYLOAD 16, Electra churn limit",
            ],
            "late_rush_basis": "stress assumption; no Ethereum precedent for a hard per-validator deadline was found",
        },
    }
    (INPUTS / "scenarios.json").write_text(json.dumps(out, indent=2) + "\n")
    print("wrote inputs/scenarios.json")
    print(json.dumps({"miss_cost": mc, "shares": shares}, indent=2))
    for f in make_figures(ARRIVAL_PROFILES, TIMELINES):
        print("wrote", f)


if __name__ == "__main__":
    main()
