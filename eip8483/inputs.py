"""Load the pinned inputs in inputs/ (schemas in inputs/README.md). A missing file or key raises."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

from eip8483.arrivals import Timeline
from eip8483.constants import WEI_PER_ETH, WEI_PER_GWEI

INPUTS_DIR = Path(__file__).resolve().parents[1] / "inputs"
POLICIES = ("constant", "gas_only", "dynamic")


@dataclass(frozen=True)
class Gas:
    """Gas of one registration: g paid by the sender, s state gas, e counted against the execution budget."""

    g: int
    s: int
    e: int


@dataclass(frozen=True)
class PolicyGas:
    honest_new: Gas  # before activation: all five queue words new
    honest_post: Gas  # after activation, first in its block with the queue empty (the usual case)
    attacker_new: Gas  # cheapest junk (a zero consolidation) into empty slots, replayed through a relay contract
    attacker_own: Gas  # junk over the attacker's own identical records
    attacker_honest: Gas  # junk over honest registration records
    consolidation_post: Gas  # honest consolidation, as honest_post (reported only)


@dataclass(frozen=True)
class DemandCase:
    L: float
    epsilon: float
    B0_wei: int


@dataclass
class Inputs:
    gas: dict[str, PolicyGas]
    gas_reg_spam: dict[str, PolicyGas]  # as gas, with junk registrations as spam (scenario without consolidations)
    demand_cases: dict[str, DemandCase]
    demand_central: str
    P0_wei: float
    r_min: float
    r_max: float
    tau_A_wei: int
    tau_H_wei: int
    budgets_eth: list[float]
    C_H_eth: dict[str, float]
    C_H_central: str
    targets_blocks: dict[str, int]
    target_central: str
    timelines: dict[str, Timeline]
    timeline_central: str
    profiles: list[dict]
    profile_central: str
    F_eth: float
    F_grid_eth: list[float]
    F_cons_eth: float  # fee of the consolidation scenarios
    N_H: int

    @property
    def F_wei(self) -> int:
        return eth_to_wei(self.F_eth)

    @property
    def F_cons_wei(self) -> int:
        return eth_to_wei(self.F_cons_eth)


def eth_to_wei(x: float) -> int:
    return int(round(x * WEI_PER_ETH))


def _gas(d: dict) -> Gas:
    return Gas(int(round(d["g"])), int(round(d["s"])), int(round(d["e"])))


def load_inputs(d: str | Path = INPUTS_DIR) -> Inputs:
    d = Path(d)
    pol = json.loads((d / "registration_gas.json").read_text())["policies"]
    gas = {p: PolicyGas(_gas(pol[p]["honest_new"]), _gas(pol[p]["honest_first_queue_empty"]), _gas(pol[p]["attacker_new"]),
                        _gas(pol[p]["attacker_own"]), _gas(pol[p]["attacker_honest"]),
                        _gas(pol[p]["consolidation_first_queue_empty"])) for p in POLICIES}
    gas_reg = {p: replace(gas[p], attacker_new=_gas(pol[p]["attacker_reg_new"]), attacker_own=_gas(pol[p]["attacker_reg_own"]),
                          attacker_honest=_gas(pol[p]["attacker_reg_honest"])) for p in POLICIES}
    anc = json.loads((d / "demand_anchors.json").read_text())
    sc = json.loads((d / "scenarios.json").read_text())
    dc = pd.read_csv(d / "demand_cases.csv").set_index("case")
    demand = {n: DemandCase(float(dc.at[n, "L"]), float(dc.at[n, "epsilon"]), max(1, round(dc.at[n, "B0_gwei"] * WEI_PER_GWEI)))
              for n in sc["demand_cases"]}
    tls = {t["name"]: Timeline.from_dict(t) for t in sc["timelines"]}
    return Inputs(
        gas=gas, gas_reg_spam=gas_reg, demand_cases=demand, demand_central=sc["demand_central"], P0_wei=anc["P0_gwei"] * WEI_PER_GWEI,
        r_min=anc["r_min"], r_max=anc["r_max"], tau_A_wei=round(anc["tau_A_gwei"] * WEI_PER_GWEI),
        tau_H_wei=round(anc["tau_H_gwei"] * WEI_PER_GWEI), budgets_eth=[float(x) for x in sc["budgets_eth"]],
        C_H_eth={k: float(v) for k, v in sc["C_H_eth"].items()}, C_H_central=sc["C_H_central"],
        targets_blocks={k: int(v) for k, v in sc["lead_time_targets_blocks"].items()}, target_central=sc["lead_time_central"],
        timelines=tls, timeline_central=next(t["name"] for t in sc["timelines"] if t.get("central")),
        profiles=sc["arrival_profiles"], profile_central=sc["arrival_central"], F_eth=float(sc["F_const_reference_eth"]),
        F_grid_eth=[float(x) for x in sc["F_const_grid_eth"]],
        F_cons_eth=float(sc["F_consolidation_scenarios_eth"]), N_H=int(sc["N_H"]))
