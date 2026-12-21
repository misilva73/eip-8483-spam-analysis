"""Step 1d: snapshot the number of validators that must register under EIP-8483.

Queries a public beacon node (standard Beacon API) at the latest finalized slot and writes
inputs/validators.json. Rerun to refresh the snapshot:

    .venv/bin/python scripts/s1d_validator_count.py [--beacon-url URL] [--slot SLOT]

Definition (EIP-8483 at EIPs commit 03b1c726, Rationale "Validators without compounding
withdrawal credentials"; registration workstream report, Timeline): every validator still in
the set at the migration fork needs registered PQ material, otherwise it is ejected. Only
validators with 0x02 credentials can register; 0x00 and 0x01 validators must convert first,
but they still have to register before the deadline. So the count that must register is all
validators that are not already leaving:

    active_ongoing + pending_initialized + pending_queued + new validators in pending_deposits

active_exiting and active_slashed validators are excluded: they leave the set anyway.

The bulk validator list is about 350 MB of JSON. It is downloaded to a temporary file, parsed
with a regular expression (much lighter than json.load) and deleted.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "inputs" / "validators.json"

DEFAULT_BEACON_URL = "https://lodestar-mainnet.chainsafe.io"
MAINNET_GENESIS_TIME = 1606824023  # 2020-12-01T12:00:23Z
SECONDS_PER_SLOT = 12
SLOTS_PER_EPOCH = 32

VALIDATOR_RE = re.compile(
    rb'"status":"([a-z_]+)","validator":\{"pubkey":"0x([0-9a-f]{96})",'
    rb'"withdrawal_credentials":"0x([0-9a-f]{2})[0-9a-f]{62}","effective_balance":"(\d+)"'
)
MUST_REGISTER_STATUSES = {"active_ongoing", "pending_initialized", "pending_queued"}
CRED_NAMES = {"00": "0x00_bls", "01": "0x01_execution", "02": "0x02_compounding"}


def fetch(url: str, out: Path | None = None, retries: int = 8) -> bytes | None:
    """GET with curl, retrying on 429/5xx with exponential backoff. Writes to `out` if given."""
    for attempt in range(retries):
        cmd = ["curl", "-s", "--compressed", "-m", "900", "-w", "%{http_code}"]
        if out is not None:
            cmd += ["-o", str(out)]
        res = subprocess.run(cmd + [url], capture_output=True, check=False)
        body, code = res.stdout[:-3], res.stdout[-3:].decode()
        if code == "200":
            return None if out is not None else body
        wait = min(15 * 2**attempt, 300)
        print(f"  HTTP {code} for {url}; retry in {wait}s")
        time.sleep(wait)
    raise RuntimeError(f"failed after {retries} attempts: {url}")


def slot_to_utc(slot: int) -> str:
    t = MAINNET_GENESIS_TIME + slot * SECONDS_PER_SLOT
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--beacon-url", default=DEFAULT_BEACON_URL)
    ap.add_argument("--slot", type=int, help="state slot (default: latest finalized)")
    args = ap.parse_args()
    base = args.beacon_url.rstrip("/")

    if args.slot is None:
        hdr = json.loads(fetch(f"{base}/eth/v1/beacon/headers/finalized"))["data"]
        slot = int(hdr["header"]["message"]["slot"])
        state_root = hdr["header"]["message"]["state_root"]
    else:
        slot = args.slot
        hdr = json.loads(fetch(f"{base}/eth/v1/beacon/headers/{slot}"))["data"]
        state_root = hdr["header"]["message"]["state_root"]
    print(f"state at slot {slot} ({slot_to_utc(slot)}), state_root {state_root}")

    with tempfile.TemporaryDirectory() as tmp:
        vfile = Path(tmp) / "validators.json"
        url = f"{base}/eth/v1/beacon/states/{slot}/validators?status=active,pending"
        print(f"downloading {url}")
        fetch(url, out=vfile)
        raw = vfile.read_bytes()

    n_records = raw.count(b'"index"')
    counts: collections.Counter = collections.Counter()
    eff_gwei: collections.Counter = collections.Counter()
    pubkeys = set()
    for m in VALIDATOR_RE.finditer(raw):
        status, pk, cred, eff = m.group(1).decode(), m.group(2), m.group(3).decode(), int(m.group(4))
        counts[(status, cred)] += 1
        eff_gwei[(status, cred)] += eff
        pubkeys.add(pk)
    n_parsed = sum(counts.values())
    if n_parsed != n_records:
        raise RuntimeError(f"parsed {n_parsed} of {n_records} validator records; check the regex")
    del raw

    deps = json.loads(fetch(f"{base}/eth/v1/beacon/states/{slot}/pending_deposits"))["data"]
    new_dep: dict[str, dict] = {}
    for d in deps:
        pk = d["pubkey"][2:]
        if pk.encode() in pubkeys:
            continue  # top-up of an existing active or pending validator
        e = new_dep.setdefault(pk, {"amount_gwei": 0, "cred": d["withdrawal_credentials"][2:4]})
        e["amount_gwei"] += int(d["amount"])
    new_validators = {pk: e for pk, e in new_dep.items() if e["amount_gwei"] >= 32 * 10**9}

    by_status: dict[str, dict] = {}
    for (status, cred), n in sorted(counts.items()):
        by_status.setdefault(status, {})[CRED_NAMES.get(cred, cred)] = {
            "count": n,
            "mean_effective_balance_eth": round(eff_gwei[(status, cred)] / n / 1e9, 3),
        }
    must = {c: 0 for c in CRED_NAMES.values()}
    for (status, cred), n in counts.items():
        if status in MUST_REGISTER_STATUSES:
            must[CRED_NAMES.get(cred, cred)] += n
    for e in new_validators.values():
        must[CRED_NAMES.get(e["cred"], e["cred"])] += 1
    eligible = sum(must.values())
    exiting = sum(n for (s, _), n in counts.items() if s in ("active_exiting", "active_slashed"))
    active_eff_eth = sum(v for (s, _), v in eff_gwei.items() if s.startswith("active")) / 1e9
    # Electra get_activation_exit_churn_limit: min(256 ETH, max(128 ETH, total_active_balance / 65536))
    churn_eth_per_epoch = min(256.0, max(128.0, active_eff_eth / 65536))
    pending_deposit_eth = sum(int(d["amount"]) for d in deps) / 1e9
    exit_queue_eth = sum(v for (s, _), v in eff_gwei.items() if s == "active_exiting") / 1e9

    out = {
        "snapshot_date": slot_to_utc(slot)[:10],
        "snapshot_slot": slot,
        "epoch": slot // SLOTS_PER_EPOCH,
        "state_root": state_root,
        "eligible_validators": eligible,
        "eligible_by_credential": must,
        "registrable_now_0x02": must["0x02_compounding"],
        "definition": (
            "Validators that must have PQ material registered before the migration fork, which ejects "
            "the rest: active_ongoing + pending_initialized + pending_queued validators, plus new "
            "validators waiting in pending_deposits (pubkey not in the active/pending set, >= 32 ETH "
            "deposited). active_exiting and active_slashed are excluded. All credential types are "
            "counted: only 0x02 can register today (EIP-8483 Rationale), but 0x00/0x01 validators must "
            "convert and then register, or be ejected."
        ),
        "by_status_and_credential": by_status,
        "pending_deposits": {
            "entries": len(deps),
            "new_pubkeys": len(new_dep),
            "new_validators_ge_32eth": len(new_validators),
        },
        "excluded_exiting_or_slashed": exiting,
        "total_active_effective_balance_eth": round(active_eff_eth),
        "churn": {
            "activation_exit_churn_eth_per_epoch": churn_eth_per_epoch,
            "pending_deposits_eth": round(pending_deposit_eth),
            "pending_deposit_queue_days": round(pending_deposit_eth / churn_eth_per_epoch / 225, 2),
            "exiting_effective_balance_eth": round(exit_queue_eth),
            "exit_queue_days_upper": round(exit_queue_eth / churn_eth_per_epoch / 225, 2),
            "note": "225 epochs per day. Queue days assume the whole churn goes to this queue; the exit "
                    "figure is an upper bound because some exiting validators already passed the queue.",
        },
        "N_H_central": eligible,
        "N_H_range": {"low": 500_000, "high": 1_000_000},
        "N_H_projection_note": (
            "Central N_H is the snapshot count, unrounded. The count is not expected to grow much before a "
            "plausible deadline 1-2 years out: since EIP-7251 the activation churn is balance-based (at most "
            "256 ETH per epoch), so new stake can arrive as few large 0x02 validators, and the existing set "
            "is shrinking through consolidation (snapshot: 0x02 validators average ~790 ETH). Converting the "
            "remaining ~650k 0x00/0x01 validators to 0x02, which registration requires, is the obvious "
            "moment for operators to consolidate, which pushes N_H down. Low 500k assumes substantial "
            "consolidation; high 1,000,000 is the round figure the EIP's adversarial analysis uses and "
            "covers net growth. N_H scales total honest fees linearly and sets the honest pre-activation records that junk can "
            "overwrite (N_H times the share registering before activation)."
        ),
        "provenance": {
            "source": f"{base} (standard Beacon API, public Lodestar node run by ChainSafe)",
            "endpoints": [
                f"/eth/v1/beacon/headers/finalized (or /headers/{{slot}})",
                f"/eth/v1/beacon/states/{slot}/validators?status=active,pending",
                f"/eth/v1/beacon/states/{slot}/pending_deposits",
            ],
            "queried_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "eip_commit": "03b1c726e1f3c8a2a3ad3a9793e7253c110bb811",
            "script": "scripts/s1d_validator_count.py",
            "cross_check": (
                "Not done: ethpandaops ClickHouse and Dora returned HTTP 401/403 and publicnode.com "
                "refuses bulk validator queries (403). The parse is checked internally: every "
                "returned record matched the regex."
            ),
        },
    }
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: out[k] for k in ("snapshot_date", "snapshot_slot", "eligible_validators", "eligible_by_credential")}, indent=2))
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
