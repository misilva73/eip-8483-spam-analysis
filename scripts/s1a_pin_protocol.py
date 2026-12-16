"""Step 1a: pin the EIP-8483 contract bytecode and fork rules.

    .venv/bin/python scripts/s1a_pin_protocol.py

Reads the current contracts and the fork's gas.py from the pinned execution-specs tarball, and the two
older revisions from EIPS/eip-8483.md at pinned ethereum/EIPs commits (scripts/sources.py). Writes
inputs/contracts/*.hex and inputs/eip8483_pin.json.

- current: the hegota-devnet-1 validator contract (ethereum/sys-asm#62, vendored by
  ethereum/execution-specs#4183), which implements ethereum/EIPs#12927: 2,394-byte registrations with a
  proof of possession checked by a STATICCALL to the standalone leanXMSS verifier (also pinned), and
  128-byte consolidations with no proof, both stored as 5 words, constant 0.0005 ETH fee;
- two older revisions in the 2,014-byte format that differ only in their fee logic, the dynamic-fee one
  and the first constant-fee one. Step 1b measures their difference to model the dynamic-fee
  comparison policy on the current contract.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

from Crypto.Hash import keccak

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import ES_COMMIT, ES_CONTRACTS, SYS_ASM_COMMIT, XMSS_COMMIT, eip_text, execution_specs_bytes  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "inputs" / "contracts"
EIP_PR = ("ethereum/EIPs#12927", "93d91e25ceee9477516b06cf3d06ea48c583279f")  # the interface the current contract implements
VERIFIER = "0x55a0529f56631235589839885be55f8a40f704f8"  # EIP-7997 CREATE2 address hardcoded in the contract (placeholder salt 42)
REVISIONS = {  # name: (EIPs commit, commit date, calldata bytes, storage words, description)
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


def k256(b: bytes) -> str:
    return "0x" + keccak.new(digest_bits=256, data=b).hexdigest()


def main() -> None:
    CONTRACTS.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, src, out in (("current", "validator_pq_registration_request.bin", "validator_runtime_current.hex"),
                           ("verifier", "leanxmss_verifier.bin", "leanxmss_verifier_runtime.hex")):
        b = execution_specs_bytes(f"{ES_CONTRACTS}/{src}")
        path = CONTRACTS / out
        path.write_text("0x" + b.hex() + "\n")
        files[name] = (b, str(path.relative_to(ROOT)))
    cur, ver = files["current"][0], files["verifier"][0]
    assert cur.count(FEE_PUSH) == 1 and (2394).to_bytes(2, "big") in cur and bytes.fromhex(VERIFIER[2:]) in cur
    revisions = {"current": {"source": f"ethereum/sys-asm#62 at {SYS_ASM_COMMIT}, vendored by ethereum/execution-specs at {ES_COMMIT}",
                             "eip": f"{EIP_PR[0]} at {EIP_PR[1]}", "registration_bytes": 2394, "consolidation_bytes": 128,
                             "storage_words": 5, "fees": "constant 0.0005 ETH fee before and after activation",
                             "file": files["current"][1], "keccak256": k256(cur)}}
    verifier = {"address": VERIFIER, "source": f"ethereum/lean-xmss at {XMSS_COMMIT}", "scheme": "leanXMSS n=20, h=32, w=4, v=80, T=160",
                "file": files["verifier"][1], "keccak256": k256(ver)}
    for name, (commit, date, size, words, desc) in REVISIONS.items():
        rt = runtime(commit)
        assert FEE_PUSH in rt and size.to_bytes(2, "big") in rt
        path = CONTRACTS / f"validator_runtime_{name}.hex"
        path.write_text("0x" + rt.hex() + "\n")
        revisions[name] = {"commit": commit, "date": date, "calldata_bytes": size,
                           "storage_words": words, "fees": desc, "file": str(path.relative_to(ROOT)), "keccak256": k256(rt)}

    gas_src = execution_specs_bytes("src/ethereum/forks/bogota/vm/gas.py").decode()
    c = {n: const(gas_src, n) for n in ["COST_PER_STATE_BYTE", "STATE_BYTES_PER_STORAGE_SET", "TX_BASE", "TX_VALUE_COST", "COLD_ACCOUNT_ACCESS",
                                        "STORAGE_WRITE", "ACCOUNT_WRITE", "TX_DATA_TOKEN_FLOOR", "TX_MAX_GAS_LIMIT"]}
    floor = lambda size, value: c["TX_BASE"] + c["COLD_ACCOUNT_ACCESS"] + (c["TX_VALUE_COST"] if value else 0) + size * 4 * c["TX_DATA_TOKEN_FLOOR"]  # noqa: E731
    pin = {
        "provenance": {"script": "scripts/s1a_pin_protocol.py", "run_date": dt.date.today().isoformat(), "execution_specs_commit": ES_COMMIT,
                       "execution_specs_branch": "ethereum/execution-specs#4183, jsign/8483 (Bogota rules + EIP-8483 for hegota-devnet-1)",
                       "sys_asm_commit": SYS_ASM_COMMIT, "lean_xmss_commit": XMSS_COMMIT, "eip": f"{EIP_PR[0]} at {EIP_PR[1]}"},
        "eip": {"number": 8483, "status": "Draft", "fee_wei": 500_000_000_000_000, "max_dequeue_per_block": 1024,
                "storage_slots": {"inhibitor": 0, "head": 2, "tail": 3, "queue_offset": 4},
                "registration_bytes": 2394, "consolidation_bytes": 128, "storage_words": 5,
                "adversarial_analysis": "https://eips.ethereum.org/assets/eip-8483/adversarial-analysis"},
        "revisions": revisions,
        "verifier": verifier,
        "fork_rules": {
            "constants": c,
            "state_gas_per_new_slot": c["COST_PER_STATE_BYTE"] * c["STATE_BYTES_PER_STORAGE_SET"],
            "calldata_floor": {str(n): {"with_value": floor(n, True), "without_value": floor(n, False)} for n in (2394, 128)},
            "rules": ["EIP-8037: execution gas and state gas each capped at the block gas limit; the base fee follows max of the two",
                      "EIP-7976: calldata floor of 64 gas per calldata byte, charged once per transaction on its own calldata",
                      "EIP-7825: TX_MAX_GAS_LIMIT bounds a transaction's execution gas only; state gas comes from a separate reservoir",
                      "EIP-7778: block accounting counts gas before refunds",
                      "state gas is charged when a slot goes from zero to non-zero; overwriting non-zero data creates no state"],
        },
    }
    (ROOT / "inputs" / "eip8483_pin.json").write_text(json.dumps(pin, indent=2) + "\n")
    print(json.dumps({k: v["keccak256"] for k, v in revisions.items()} | {"verifier": verifier["keccak256"]}, indent=1))


if __name__ == "__main__":
    main()
