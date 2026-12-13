"""Exposure window Delta(W) = max(pre-activation, burst, lockout) over the step 3 scenario grid."""

from __future__ import annotations

from dataclasses import replace

import pandas as pd

from eip8483 import attacks as A
from eip8483.constants import BLOCKS_PER_DAY, BLOCKS_PER_HOUR, F_PRE_WEI, M_R, STORAGE_WORDS_PER_REQUEST, T_G, WEI_PER_ETH
from eip8483.inputs import GasCase, Inputs, eth_to_wei

INF = float("inf")


def policies(inp: Inputs) -> list[dict]:
    """The three policies of PLAN.md. F_post = None means the EIP-8483 dynamic fee."""
    f_ref = eth_to_wei(inp.F_ref_eth)
    return [
        dict(policy="gas_only", F_const_eth=0.0, F_pre=0, F_post=0),
        dict(policy="constant", F_const_eth=inp.F_ref_eth, F_pre=f_ref, F_post=f_ref),
        dict(policy="eip8483", F_const_eth=None, F_pre=F_PRE_WEI, F_post=None),
    ]


def _eth(x) -> float:
    return x / WEI_PER_ETH


def evaluate(inp: Inputs, pol: dict, C_H_name: str, demand_name: str, timeline, W_eth: float) -> dict:
    """All three attacks for one scenario; returns one tidy row."""
    W = eth_to_wei(W_eth)
    dc = inp.demand_cases[demand_name]
    B0, tA, tH, fl = dc.B0_wei, inp.tau_A_wei, inp.tau_H_wei, inp.base_fee_floor_wei
    C_H = eth_to_wei(inp.C_H_eth[C_H_name])
    pre_b = round(timeline.pre_days * BLOCKS_PER_DAY)
    post_b = round(timeline.post_days * BLOCKS_PER_DAY)
    bytecode = pol.get("bytecode", pol["policy"])
    fx = lambda empty: A.policy_first_extra(bytecode, empty, inp.first_extra, inp.first_extra_empty, inp.tail_extra_const)
    ex = fx(False)  # burst blocks: queue non-empty at block start
    ex_empty = fx(True)  # lockout blocks: the queue drains fully every block
    no_extra = GasCase(g=0, s=0, e=0)  # before activation count and tail never reset
    g_h = inp.honest_reused_by_policy[bytecode].g
    dm = dict(tip_ord=dc.tip_ord_wei, L=dc.L, eps=dc.epsilon, E0=inp.E0, S0=inp.S0, P0_wei=inp.P0_wei,
              r_min=inp.r_min, r_max=inp.r_max)

    pre = A.pre_activation(W, inp.attacker_new, no_extra, pre_b, post_b, pol["F_pre"], B0, tA)
    if pol["F_post"] is None:
        bu = A.burst_dynamic_fee(W, B0, tA, inp.attacker_reused, ex, 0, fl)
        F_honest_post = A.dyn_fee(0)
    else:
        bu = A.burst_constant_fee(W, B0, tA, inp.attacker_reused, ex, pol["F_post"], fl)
        F_honest_post = pol["F_post"]
    lb = A.lockout_base_fee(W, B0, tA, tH, C_H, F_honest_post, g_h, fl)
    # indicative: same lockout with settled ordinary demand still using gas at the hold price
    if lb["status"] == "ok":
        h_s = A.base_lock_static_hold(lb["B_hold"], tA, **dm)
        d_static = (W - lb["ramp_wei"]) / h_s if h_s > 0 else INF
    else:
        h_s, d_static = float("nan"), lb["delta_lock"]
    ld = ld0 = None
    if pol["F_post"] is None:
        att = inp.attacker_reused
        B_hold = A.static_hold_base_fee(B0, A.T_R * att.e + ex_empty.e, A.T_R * att.s + ex_empty.s, **dm)
        ld = A.lockout_dynamic_fee(W, B0, tA, tH, C_H, g_h, att, ex_empty, B_hold=B_hold)
        ld0 = A.lockout_dynamic_fee(W, B0, tA, tH, C_H, g_h, att, ex_empty)

    comps = {"pre_activation": pre["delta_pre"], "burst": bu["delta_burst"], "lockout_base_fee": lb["delta_lock"]}
    if ld is not None:
        comps["lockout_dynamic_fee"] = ld["delta_lock"]
    setting = max(comps, key=lambda k: comps[k])
    delta = comps[setting]
    if delta == 0:
        setting = "none"

    # cost split of the setting attack
    if setting == "burst":
        split = (bu["burn_wei"], bu["tips_wei"], bu["fees_wei"])
    elif setting == "lockout_base_fee":
        split = (lb["burn_wei"], lb["tips_wei"], 0)
    elif setting == "lockout_dynamic_fee":
        split = (ld["burn_wei"], ld["tips_wei"], ld["fees_wei"])
    elif setting == "pre_activation":
        split = (float("nan"),) * 3
    else:
        split = (0, 0, 0)

    row = dict(
        policy=pol["policy"], F_const_eth=pol["F_const_eth"], C_H=C_H_name, C_H_eth=inp.C_H_eth[C_H_name],
        demand=demand_name, regime=dc.regime, B0_gwei=B0 / 1e9, timeline=timeline.name, W_eth=W_eth,
        delta_pre=pre["delta_pre"], pre_space_ratio=pre["space_ratio"], pre_r_target=pre["r_target"],
        pre_required_per_block=pre["required_per_block"], pre_N_needed=pre["N_needed"],
        pre_cost_floor_eth=_eth(pre["cost_needed_floor_wei"]),
        delta_burst=bu["delta_burst"], burst_blocks=bu.get("n", len(bu.get("counts", ()))),
        burst_backlog=bu["backlog"],
        delta_lock_base=lb["delta_lock"], lock_base_status=lb["status"], B_star_gwei=lb["B_star_wei"] / 1e9,
        lock_base_ramp_blocks=lb["ramp_blocks"], lock_base_ramp_eth=_eth(lb["ramp_wei"]),
        lock_base_hold_eth_per_block=_eth(lb["hold_per_block_wei"]),
        lock_base_static_hold_eth_per_block=_eth(h_s), delta_lock_base_static=d_static, g_R_honest=g_h,
        lock_dyn_B_hold_gwei=ld["B_hold"] / 1e9 if ld else float("nan"),
        lock_dyn_X_star=ld["X_star"] if ld else float("nan"),
        delta_lock_dyn_at_B0=ld0["delta_lock"] if ld0 else float("nan"),
        delta_lock_dyn=ld["delta_lock"] if ld else float("nan"),
        lock_dyn_status=ld["status"] if ld else "n/a",
        lock_dyn_ramp_eth=_eth(ld["ramp_wei"]) if ld else float("nan"),
        lock_dyn_ramp_blocks=ld["ramp_blocks"] if ld else float("nan"),
        lock_dyn_hold_eth_per_block=_eth(ld["hold_per_block_wei"]) if ld else float("nan"),
        delta_blocks=delta, delta_hours=delta / BLOCKS_PER_HOUR, setting_attack=setting,
        cost_burn_eth=_eth(split[0]), cost_tips_eth=_eth(split[1]), cost_fees_eth=_eth(split[2]),
        window_post_blocks=post_b,
    )
    return row


def exposure_table(inp: Inputs, pols: list[dict] | None = None) -> pd.DataFrame:
    pols = pols or policies(inp)
    rows = []
    for pol in pols:
        for ch in inp.C_H_eth:
            for dn in inp.demand_cases:
                for tl in inp.timelines:
                    for W in inp.budgets_eth:
                        rows.append(evaluate(inp, pol, ch, dn, tl, W))
    return pd.DataFrame(rows)


def fee_grid_table(inp: Inputs) -> pd.DataFrame:
    pols = [dict(policy="constant", bytecode="constant", F_const_eth=f, F_pre=eth_to_wei(f), F_post=eth_to_wei(f)) for f in inp.F_grid_eth]
    df = exposure_table(inp, pols)
    for name, blocks in inp.targets_blocks.items():
        df[f"meets_{name}"] = df["delta_blocks"] <= blocks
        df[f"lock_base_exceeds_{name}"] = df["delta_lock_base"] > blocks
    return df


def close_calls(df: pd.DataFrame, inp: Inputs, factor: float = 2.0, pre_factor: float = 2.1) -> pd.DataFrame:
    """Rows where a formula result is within `factor` of a threshold (PLAN step 4).

    pre_factor is slightly wider ("about 2") so the 30/30 pre-activation case with the provisional
    2-word attacker (shortfall 2.008) is listed: the attacker's word count is still being measured.
    """
    out = []
    for _, r in df.iterrows():
        for comp, col in (("burst", "delta_burst"), ("lockout_base_fee", "delta_lock_base"),
                          ("lockout_dynamic_fee", "delta_lock_dyn")):
            v = r[col]
            if not (v == v) or v in (0, INF):
                continue
            # only relevant if this attack sets or nearly sets Delta(W)
            if v * factor < r["delta_blocks"]:
                continue
            for tname, tb in inp.targets_blocks.items():
                if tb / factor <= v <= tb * factor:
                    out.append(dict(kind="lead_time_target", threshold=tname, threshold_blocks=tb, attack=comp,
                                    value_blocks=v, ratio=v / tb, **{k: r[k] for k in
                                    ("policy", "F_const_eth", "C_H", "demand", "timeline", "W_eth", "setting_attack")}))
        s = r["pre_space_ratio"]
        if 1 / pre_factor <= s <= pre_factor:
            out.append(dict(kind="pre_activation_space", threshold="activation-to-deadline drain",
                            threshold_blocks=r["window_post_blocks"], attack="pre_activation", value_blocks=float("nan"),
                            ratio=s, **{k: r[k] for k in ("policy", "F_const_eth", "C_H", "demand", "timeline", "W_eth", "setting_attack")}))
    return pd.DataFrame(out)


def summarise_close_calls(cc: pd.DataFrame) -> pd.DataFrame:
    if cc.empty:
        return cc
    keys = ["kind", "policy", "F_const_eth", "attack", "threshold", "C_H", "demand", "timeline"]
    cc = cc.copy()
    cc["F_const_eth"] = cc["F_const_eth"].astype(object).where(cc["F_const_eth"].notna(), "dynamic")
    g = cc.groupby(keys, dropna=False)
    return g.agg(W_min=("W_eth", "min"), W_max=("W_eth", "max"), ratio_min=("ratio", "min"),
                 ratio_max=("ratio", "max"), n=("W_eth", "size")).reset_index()


def word_sensitivity(inp: Inputs) -> pd.DataFrame:
    """Pre-activation block-space feasibility against the attacker's number of non-zero storage words."""
    per_word = inp.honest_new.s // STORAGE_WORDS_PER_REQUEST
    no_extra = GasCase(g=0, s=0, e=0)  # no first-in-block extra before activation
    rows = []
    for basis, e in (("batched", inp.attacker_new.e), ("direct", inp.attacker_new_direct.e)):
        for w in range(0, STORAGE_WORDS_PER_REQUEST + 1):
            gc = GasCase(g=e + w * per_word, s=w * per_word, e=e, nonzero_words=w)
            r_t = A.per_block_capacity(gc, no_extra, T_G)
            r_f = A.per_block_capacity(gc, no_extra, 2 * T_G)
            for tl in inp.timelines:
                req = M_R * tl.post_days / tl.pre_days
                rows.append(dict(basis=basis, e_R=e, nonzero_words=w, s_R=gc.s, binding="state" if gc.s > e else "exec",
                                 per_block_at_target=r_t, per_block_full=r_f, timeline=tl.name,
                                 required_per_block=req, shortfall_factor=req / r_t,
                                 feasible=r_t > req))
    return pd.DataFrame(rows)
