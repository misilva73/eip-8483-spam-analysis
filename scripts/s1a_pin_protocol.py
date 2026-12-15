"""Step 1a: pin the EIP-8483 revision, contract bytecode and fork rules.

    .venv/bin/python scripts/s1a_pin_protocol.py

Reads EIPS/eip-8483.md from GitHub at pinned ethereum/EIPs commits and the fork's gas.py from the
pinned execution-specs tarball (scripts/sources.py). Writes inputs/contracts/*.hex and inputs/eip8483_pin.json.

Three EIP revisions are pinned:
- the current EIP (constant fee, 2,064-byte request, 6 storage words): the policy analysed;
- two earlier revisions in the 2,014-byte format that differ only in their fee logic, the
  dynamic-fee one and the first constant-fee one. Step 1b measures their difference to model
  the dynamic-fee comparison policy on the current request format.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

from Crypto.Hash import keccak

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import ES_COMMIT, eip_text, execution_specs_file  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "inputs" / "contracts"
REVISIONS = {  # name: (EIPs commit, commit date, calldata bytes, storage words, description)
    "current": ("b65a019600003b4dd7e8a4b39bc7961f7edecd95", "2026-12-14T17:10:40Z", 2064, 6,
                "constant 0.0005 ETH fee before and after activation"),
    "dynamic_reference": ("c589aaac4f1efe01237401e7e0be517eda256ce3", "2026-12-12T07:02:44-07:00", 2014, 5,
                          "0.0005 ETH before activation, dynamic fee after (target 512, update fraction 17, minimum 1 wei)"),
    "constant_reference": ("690092176c2329012c61a376280017e7900f2f82", "2026-12-13T05:01:31-07:00", 2014, 5,
                           "constant 0.0005 ETH fee, otherwise as dynamic_reference"),
}
FEE_PUSH = bytes.fromhex("6601c6bf52634000")  # PUSH7 0.0005 ETH


def runtime(commit: str) -> bytes:
    md = eip_text(commit)
    rt, init, *_ = [bytes.fromhex(h[2:]) for h in re.findall(r"```\n(0x[0-9a-fA-F]+)\n```", md)]
    assert init.endswith(rt)
    return rt


def const(src: str, name: str) -> int:
    m = re.search(rf"{name}: Final\[\w+\] = \w+\(\s*Uint\((\d[\d_]*)\)\s*\)", src) or re.search(rf"{name}: Final\[\w+\] = \w+\((\d[\d_]*)\)", src)
    return int(m.group(1).replace("_", ""))


def main() -> None:
    CONTRACTS.mkdir(parents=True, exist_ok=True)
    revisions = {}
    for name, (commit, date, size, words, desc) in REVISIONS.items():
        rt = runtime(commit)
        assert FEE_PUSH in rt and size.to_bytes(2, "big") in rt
        path = CONTRACTS / f"validator_runtime_{name}.hex"
        path.write_text("0x" + rt.hex() + "\n")
        revisions[name] = {"commit": commit, "date": date, "calldata_bytes": size,
                           "storage_words": words, "fees": desc, "file": str(path.relative_to(ROOT)),
                           "keccak256": "0x" + keccak.new(digest_bits=256, data=rt).hexdigest()}

    gas_src = execution_specs_file("src/ethereum/forks/bogota/vm/gas.py")
    c = {n: const(gas_src, n) for n in ["COST_PER_STATE_BYTE", "STATE_BYTES_PER_STORAGE_SET", "TX_BASE", "TX_VALUE_COST", "COLD_ACCOUNT_ACCESS",
                                        "STORAGE_WRITE", "ACCOUNT_WRITE", "TX_DATA_TOKEN_FLOOR", "TX_MAX_GAS_LIMIT"]}
    floor = lambda size, value: c["TX_BASE"] + c["COLD_ACCOUNT_ACCESS"] + (c["TX_VALUE_COST"] if value else 0) + size * 4 * c["TX_DATA_TOKEN_FLOOR"]  # noqa: E731
    pin = {
        "provenance": {"script": "scripts/s1a_pin_protocol.py", "run_date": dt.date.today().isoformat(), "execution_specs_commit": ES_COMMIT,
                       "execution_specs_branch": "origin/eips/bogota/eip-8483 (Amsterdam rules + EIP-8141 + EIP-8483 prototype)"},
        "eip": {"number": 8483, "status": "Draft", "fee_wei": 500_000_000_000_000, "max_dequeue_per_block": 1024,
                "storage_slots": {"inhibitor": 0, "head": 2, "tail": 3, "queue_offset": 4},
                "adversarial_analysis": "https://eips.ethereum.org/assets/eip-8483/adversarial-analysis"},
        "revisions": revisions,
        "fork_rules": {
            "constants": c,
            "state_gas_per_new_slot": c["COST_PER_STATE_BYTE"] * c["STATE_BYTES_PER_STORAGE_SET"],
            "calldata_floor_2064": {"with_value": floor(2064, True), "without_value": floor(2064, False)},
            "rules": ["EIP-8037: execution gas and state gas each capped at the block gas limit; the base fee follows max of the two",
                      "EIP-7976: calldata floor of 64 gas per calldata byte, charged once per transaction on its own calldata",
                      "EIP-7825: TX_MAX_GAS_LIMIT bounds a transaction's execution gas only; state gas comes from a separate reservoir",
                      "EIP-7778: block accounting counts gas before refunds",
                      "state gas is charged when a slot goes from zero to non-zero; overwriting non-zero data creates no state"],
        },
    }
    (ROOT / "inputs" / "eip8483_pin.json").write_text(json.dumps(pin, indent=2) + "\n")
    print(json.dumps({k: v["keccak256"] for k, v in revisions.items()}, indent=1))


if __name__ == "__main__":
    main()
