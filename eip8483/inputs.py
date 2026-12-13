"""Load and validate the pinned inputs in inputs/ (schemas in inputs/README.md).

Only what step 3 needs is required. A missing file or key raises InputError with the
file and key named; nothing is filled in silently.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from eip8483.constants import G, T_G, M_R, WEI_PER_ETH, WEI_PER_GWEI


# registration_gas.json "batching" note: per-registration floor = 128,896 + 15,000 / N
# (64 * 2014 calldata tokens, plus the 15,000 per-transaction base of a value-0 transaction).
BATCH_TX_BASE_GAS = 15_000
TX_VALUE_COST = 6_000  # gas_only_policy note: dropped from intrinsic gas and floor when no value is sent


class InputError(RuntimeError):
    pass


@dataclass(frozen=True)
class GasCase:
    """Gas of one registration: g = paid by sender, s = state gas, e = execution-budget gas."""

    g: int
    s: int
    e: int
    f: int = 0
    nonzero_words: int | None = None
    raw: int | None = None  # execution gas before the calldata floor


@dataclass(frozen=True)
class DemandCase:
    name: str
    regime: str  # near_target or floor
    B0_wei: int
    L: float = float("nan")
    epsilon: float = float("nan")
    tip_ord_wei: int = 0  # mean ordinary tip in the settled Glamsterdam run (enters the users' price signal)
    demand_multiplier: float = float("nan")  # settled m_t, for a consistency check of the demand curve


@dataclass(frozen=True)
class Timeline:
    name: str
    pre_days: float  # deployment to activation
    post_days: float  # activation to deadline
    central: bool


@dataclass
class Inputs:
    honest_new: GasCase
    honest_reused: GasCase
    first_extra: GasCase  # post-activation first registration of a block, queue non-empty (count slot)
    first_extra_empty: GasCase  # same, queue empty at block start (count and tail slots)
    tail_extra_const: GasCase  # constant-fee bytecode: first registration when the queue was empty (tail only)
    attacker_new: GasCase  # attacker's best case: batched junk (registration_gas.json "batching")
    attacker_reused: GasCase
    honest_reused_by_policy: dict  # policy -> honest reused-slot GasCase for that policy's bytecode
    batching_checks: dict
    attacker_new_direct: GasCase  # unbatched junk, sensitivity
    attacker_reused_direct: GasCase
    batch_n: int
    E0: float
    S0: float
    P0_wei: float
    r_min: float
    r_max: float
    capacity_reported: dict
    demand_cases: dict[str, DemandCase]
    demand_central: str
    tau_A_wei: int
    tau_H_wei: int
    base_fee_floor_wei: int
    budgets_eth: list[float]
    C_H_eth: dict[str, float]
    targets_blocks: dict[str, int]
    target_central: str
    timelines: list[Timeline]
    F_ref_eth: float
    F_grid_eth: list[float]
    N_H: int
    C_H_central: str | None = None
    provisional: list[str] = field(default_factory=list)
    source_dir: str = ""


def eth_to_wei(x: float) -> int:
    return int(round(x * WEI_PER_ETH))


def gwei_to_wei(x: float) -> int:
    return int(round(x * WEI_PER_GWEI))


def _read_json(path: Path) -> dict:
    if not path.exists():
        raise InputError(f"required input missing: {path} (see inputs/README.md for the producing script)")
    with path.open() as fh:
        return json.load(fh)


def _req(d: dict, key: str, where: str):
    if key not in d or d[key] is None:
        raise InputError(f"{where}: required key '{key}' missing or null")
    return d[key]


def _gas_case(cases: dict, name: str, where: str) -> GasCase:
    c = _req(cases, name, where)
    out = GasCase(
        g=int(_req(c, "g_R", f"{where}.{name}")),
        s=int(_req(c, "s_R", f"{where}.{name}")),
        e=int(_req(c, "e_R", f"{where}.{name}")),
        f=int(c.get("f_R") or 0),
        nonzero_words=c.get("nonzero_words"),
        raw=int(c["exec_gas_raw"]) if c.get("exec_gas_raw") is not None else None,
    )
    if name != "first_in_block_extra":
        if out.g <= 0 or out.e <= 0 or out.s < 0:
            raise InputError(f"{where}.{name}: implausible gas values {out}")
        if out.e < out.f:
            raise InputError(f"{where}.{name}: e_R={out.e} below its calldata floor f_R={out.f}")
    return out


def _is_provisional(d: dict) -> bool:
    prov = d.get("provenance") or {}
    return bool(prov.get("provisional")) or "PROVISIONAL" in json.dumps(prov).upper()


def load_inputs(inputs_dir: str | Path) -> Inputs:
    d = Path(inputs_dir)
    if not d.is_dir():
        raise InputError(f"inputs directory not found: {d}")
    provisional = []

    gas = _read_json(d / "registration_gas.json")
    cases = _req(gas, "cases", "registration_gas.json")
    w = "registration_gas.json:cases"
    honest_new = _gas_case(cases, "new_slots", w)
    honest_reused = _gas_case(cases, "reused_slots", w)
    extra = _gas_case(cases, "first_in_block_extra", w)
    att_new_d = _gas_case(cases, "attacker_new_slots", w)
    att_reused_d = _gas_case(cases, "attacker_reused_slots", w)
    if att_new_d.s > honest_new.s or att_reused_d.g > honest_reused.g:
        raise InputError("registration_gas.json: attacker case costs more than the honest case; check the measurement")
    xe = _req(cases["first_in_block_extra"], "second_variant_queue_was_empty", f"{w}.first_in_block_extra")
    extra_empty = GasCase(g=int(_req(xe, "g_R", "second_variant")), s=int(_req(xe, "s_R", "second_variant")),
                          e=int(xe.get("e_R") or 0))
    bat = _req(gas, "batching", "registration_gas.json")
    batch_n = int(_req(bat, "n_per_tx", "registration_gas.json:batching"))
    def _batched(name, words):
        c = _req(bat, name, "registration_gas.json:batching")
        return GasCase(g=int(round(float(_req(c, "g_R", name)))), s=int(round(float(_req(c, "s_R", name)))),
                       e=int(round(float(_req(c, "e_R", name)))), f=int(round(float(c.get("f_R") or 0))), nonzero_words=words)
    att_new = _batched("attacker_new_slots", att_new_d.nonzero_words)
    att_reused = _batched("attacker_reused_slots", att_reused_d.nonzero_words)
    if att_reused.e > att_reused_d.e:
        raise InputError("registration_gas.json: batched attacker case costs more than the direct one")
    # Junk over honest data (the usual old content near the deadline) costs extra STORAGE_WRITEs.
    # Check whether the batched raw execution still sits under the batch calldata floor.
    var = _req(gas, "variants", "registration_gas.json")
    over_h = _req(var, "attacker_reused_over_honest_data", "registration_gas.json:variants")
    extra_write = int(_req(over_h, "exec_gas_raw", "attacker_reused_over_honest_data")) - int(att_reused_d.raw)
    bat_raw = float(_req(bat["attacker_reused_slots"], "exec_gas_raw", "batching.attacker_reused_slots"))
    batching_checks = dict(extra_write_over_honest=extra_write, batched_raw_over_own_junk=bat_raw,
                           batched_raw_over_honest=bat_raw + extra_write, batched_floor=att_reused.e,
                           floor_large_N=att_reused.e - BATCH_TX_BASE_GAS / batch_n,
                           over_honest_under_floor=bat_raw + extra_write <= att_reused.e - BATCH_TX_BASE_GAS / batch_n)
    if not batching_checks["over_honest_under_floor"]:
        raise InputError("batched junk over honest data exceeds the batch floor: the attacker's reused-slot e_R "
                         "is no longer the floor; extend eip8483/inputs.py before using these numbers")
    # Honest reused-slot gas per policy: each policy has its own bytecode.
    cfc = _req(gas, "constant_fee_contract", "registration_gas.json")
    honest_const = _gas_case(cfc, "reused_slots", "registration_gas.json:constant_fee_contract")
    tq = _req(cfc, "first_in_block_queue_was_empty", "registration_gas.json:constant_fee_contract")
    s_tail = int(_req(tq, "s_R", "constant_fee_contract.first_in_block_queue_was_empty"))
    tail_extra_const = GasCase(g=s_tail, s=s_tail, e=0)  # the extra over a reused-slot registration is pure state gas
    f_go = int(_req(_req(gas, "gas_only_policy", "registration_gas.json"), "f_R", "registration_gas.json:gas_only_policy"))
    g_go = max(int(honest_const.raw) - TX_VALUE_COST, f_go)  # no value: TX_VALUE_COST leaves intrinsic gas and floor
    honest_by_policy = {"eip8483": honest_reused, "constant": honest_const,
                        "gas_only": GasCase(g=g_go, s=0, e=g_go, f=f_go)}
    if _is_provisional(gas):
        provisional.append("registration_gas.json")

    dc_path = d / "demand_cases.csv"
    if not dc_path.exists():
        raise InputError(f"required input missing: {dc_path}")
    dc = pd.read_csv(dc_path)
    for col in ("case", "regime", "B0_gwei", "L", "epsilon", "mean_tip_sim_gwei"):
        if col not in dc.columns:
            raise InputError(f"demand_cases.csv: required column '{col}' missing")
    demand = {}
    for _, row in dc.iterrows():
        if row["regime"] not in ("near_target", "floor"):
            raise InputError(f"demand_cases.csv: case {row['case']}: regime must be near_target or floor, got {row['regime']}")
        if not (isinstance(row["B0_gwei"], (int, float)) and math.isfinite(row["B0_gwei"]) and row["B0_gwei"] > 0):
            raise InputError(f"demand_cases.csv: case {row['case']}: B0_gwei must be a positive number")
        demand[str(row["case"])] = DemandCase(
            str(row["case"]), str(row["regime"]), max(1, gwei_to_wei(float(row["B0_gwei"]))),
            L=float(row["L"]), epsilon=float(row["epsilon"]), tip_ord_wei=gwei_to_wei(float(row["mean_tip_sim_gwei"])),
            demand_multiplier=float(row["demand_multiplier"]) if "demand_multiplier" in dc.columns else float("nan"))
    if dc["source"].astype(str).str.upper().str.contains("PROVISIONAL").any() if "source" in dc.columns else False:
        provisional.append("demand_cases.csv")

    anc = _read_json(d / "demand_anchors.json")
    tau_A = gwei_to_wei(float(_req(anc, "tau_A_gwei", "demand_anchors.json")))
    tau_H = gwei_to_wei(float(_req(anc, "tau_H_gwei", "demand_anchors.json")))
    floor = gwei_to_wei(float(_req(anc, "base_fee_floor_gwei", "demand_anchors.json")))
    E0 = float(_req(anc, "E0", "demand_anchors.json")); S0 = float(_req(anc, "S0", "demand_anchors.json"))
    P0_wei = float(_req(anc, "P0_gwei", "demand_anchors.json")) * WEI_PER_GWEI
    r_min = float(_req(anc, "r_min", "demand_anchors.json")); r_max = float(_req(anc, "r_max", "demand_anchors.json"))
    if _is_provisional(anc):
        provisional.append("demand_anchors.json")

    sc = _read_json(d / "scenarios.json")
    w = "scenarios.json"
    budgets = [float(x) for x in _req(sc, "budgets_eth", w)]
    C_H = {k: float(v) for k, v in _req(sc, "C_H_eth", w).items()}
    targets = {k: int(v) for k, v in _req(sc, "lead_time_targets_blocks", w).items()}
    tl = []
    for t in _req(sc, "timelines", w):
        tl.append(Timeline(t["name"], float(t["deploy_to_activation_days"]), float(t["activation_to_deadline_days"]), bool(t.get("central", False))))
    dnames = _req(sc, "demand_cases", w)
    for n in dnames:
        if n not in demand:
            raise InputError(f"scenarios.json lists demand case '{n}' not present in demand_cases.csv")
    demand = {n: demand[n] for n in dnames}
    dcentral = _req(sc, "demand_central", w)
    C_H_central = sc.get("C_H_central")
    if dcentral not in demand:
        raise InputError(f"scenarios.json: demand_central '{dcentral}' not in demand_cases")
    tcentral = _req(sc, "lead_time_central", w)
    if tcentral not in targets:
        raise InputError(f"scenarios.json: lead_time_central '{tcentral}' not in lead_time_targets_blocks")
    if _is_provisional(sc):
        provisional.append("scenarios.json")

    return Inputs(
        honest_new=honest_new, honest_reused=honest_reused, first_extra=extra, first_extra_empty=extra_empty, tail_extra_const=tail_extra_const,
        honest_reused_by_policy=honest_by_policy, batching_checks=batching_checks,
        attacker_new=att_new, attacker_reused=att_reused, attacker_new_direct=att_new_d, attacker_reused_direct=att_reused_d,
        batch_n=batch_n, E0=E0, S0=S0, P0_wei=P0_wei, r_min=r_min, r_max=r_max, C_H_central=C_H_central,
        capacity_reported=gas.get("per_block_capacity", {}),
        demand_cases=demand, demand_central=dcentral,
        tau_A_wei=tau_A, tau_H_wei=tau_H, base_fee_floor_wei=floor,
        budgets_eth=budgets, C_H_eth=C_H, targets_blocks=targets, target_central=tcentral,
        timelines=tl, F_ref_eth=float(_req(sc, "F_const_reference_eth", w)),
        F_grid_eth=[float(x) for x in _req(sc, "F_const_grid_eth", w)],
        N_H=int(_req(sc, "N_H", w)), provisional=provisional, source_dir=str(d),
    )


def margin_holds(e_reused: int) -> bool:
    """MODEL 4.2: the queue can grow only above the gas target iff M_R * e_R > T_G."""
    return M_R * e_reused > T_G


__all__ = ["InputError", "GasCase", "DemandCase", "Timeline", "Inputs", "load_inputs", "eth_to_wei", "gwei_to_wei", "margin_holds", "G"]
