"""Step 1a: pin the EIP-8483 revision, contract bytecode and fork rules.

Run with the main venv:  .venv/bin/python scripts/s1a_pin_protocol.py

Reads (read-only) the local clones ~/Documents/ef/EIPs and ~/Documents/ef/execution-specs with
`git show <commit>:<path>`, and fetches the constant-fee variant of PR #12906 at its pinned head
commit from raw.githubusercontent.com (cached in inputs/contracts/ after the first run; pass
--offline to use the cache only). Writes inputs/contracts/*.hex and inputs/eip8483_pin.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import urllib.request
from pathlib import Path

from Crypto.Hash import keccak

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "inputs"
CONTRACTS = OUT / "contracts"
EIPS_REPO = Path.home() / "Documents/ef/EIPs"
ES_REPO = Path.home() / "Documents/ef/execution-specs"

EIPS_COMMIT = "03b1c726e1f3c8a2a3ad3a9793e7253c110bb811"
ES_COMMIT = "a8fb5d463ba3aee0d8df4f7838699997d0a04d60"  # origin/eips/bogota/eip-8483
ES_FORK_BRANCH_COMMIT = "8e378e1ca4ec01ce0fa6fb423bd2c6f843ca51d9"  # origin/forks/bogota
PR_NUMBER = 12906
PR_HEAD = "bf9a57cc6cd3c5615d62867ba5b92b1e9887f05c"  # nerolation/EIPs, 2026-12-11
PR_URL = f"https://raw.githubusercontent.com/nerolation/EIPs/{PR_HEAD}/EIPS/eip-8483.md"
PR12911_HEAD = "a1ab451e2bead0968d81c690f8be4018f65c8e12"  # nerolation/EIPs, PR head on 2026-12-13 (was f83b741 on 2026-12-12)
PR12911_URL = f"https://raw.githubusercontent.com/nerolation/EIPs/{PR12911_HEAD}/EIPS/eip-8483.md"
ES_BIN = "packages/testing/src/execution_testing/forks/forks/eips/bogota/contracts/validator_pq_registration_request.bin"


def fetch(url: str) -> bytes:
    """Download with retries; fall back to curl (urllib reads can be cut short behind proxies)."""
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            pass
    return subprocess.run(["curl", "-sfL", "--retry", "3", url], check=True, capture_output=True).stdout


def git_show(repo: Path, commit: str, path: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{path}"], check=True, capture_output=True).stdout


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def k256(b: bytes) -> str:
    return "0x" + keccak.new(digest_bits=256, data=b).hexdigest()


def code_blocks(md: str) -> list[bytes]:
    return [bytes.fromhex(h[2:]) for h in re.findall(r"```\n(0x[0-9a-fA-F]+)\n```", md)]


def write_code(name: str, code: bytes, source: str) -> dict:
    path = CONTRACTS / f"{name}.hex"
    path.write_text("0x" + code.hex() + "\n")
    return {"file": str(path.relative_to(ROOT)), "bytes": len(code), "keccak256": k256(code), "sha256": "0x" + hashlib.sha256(code).hexdigest(), "source": source}


def const(src: str, name: str) -> int:
    m = re.search(rf"{name}: Final\[\w+\] = \w+\(\s*Uint\((\d[\d_]*)\)\s*\)", src)
    if not m:
        m = re.search(rf"{name}: Final\[\w+\] = \w+\((\d[\d_]*)\)", src)
    assert m, name
    return int(m.group(1).replace("_", ""))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    CONTRACTS.mkdir(parents=True, exist_ok=True)

    # --- 1. EIP revision and bytecode -------------------------------------------------------
    last = git(EIPS_REPO, "log", "-1", "--format=%H %cI", EIPS_COMMIT, "--", "EIPS/eip-8483.md").split()
    assert last[0] == EIPS_COMMIT, f"eip-8483.md last changed in {last[0]}, not {EIPS_COMMIT}"
    md = git_show(EIPS_REPO, EIPS_COMMIT, "EIPS/eip-8483.md").decode()
    v_rt, v_init, b_rt, b_init = code_blocks(md)
    assert v_init.endswith(v_rt) and b_init.endswith(b_rt)
    src_eip = f"ethereum/EIPs {EIPS_COMMIT}:EIPS/eip-8483.md, section Bytecode"
    contracts = {
        "validator_runtime": write_code("validator_runtime_eip8483", v_rt, src_eip),
        "validator_init": write_code("validator_init_eip8483", v_init, src_eip),
        "builder_runtime": write_code("builder_runtime_eip8483", b_rt, src_eip + " (builder)"),
    }
    es_bin = git_show(ES_REPO, ES_COMMIT, ES_BIN)
    contracts["validator_runtime"]["matches_execution_specs_bin"] = es_bin == v_rt

    # constants that the bytecode hard-codes
    assert bytes.fromhex("6601c6bf52634000") in v_rt  # PUSH7 0.0005 ETH
    assert bytes.fromhex("6107de14") in v_rt  # CALLDATASIZE == 2014

    # --- 2. constant-fee variant (PR #12906) ------------------------------------------------
    cf_cache = CONTRACTS / f"pr{PR_NUMBER}_{PR_HEAD[:7]}_eip-8483.md"
    if not cf_cache.exists() and not args.offline:
        cf_cache.write_bytes(fetch(PR_URL))
    cf_md = cf_cache.read_text()
    cf_rt, cf_init, *_ = code_blocks(cf_md)
    assert cf_init.endswith(cf_rt)
    src_cf = f"PR #{PR_NUMBER} head {PR_HEAD} (nerolation/EIPs):EIPS/eip-8483.md, section Bytecode"
    contracts["constant_fee_validator_runtime"] = write_code("validator_runtime_constant_fee_pr12906", cf_rt, src_cf)
    contracts["constant_fee_validator_runtime"]["differs_from_eip"] = cf_rt != v_rt
    contracts["constant_fee_validator_runtime"]["cached_eip_text"] = str(cf_cache.relative_to(ROOT))
    contracts["constant_fee_validator_runtime"]["sha256_of_cached_text"] = "0x" + hashlib.sha256(cf_cache.read_bytes()).hexdigest()

    # --- 2b. PR #12911 (open): target_pubkey + sweep_threshold, sensitivity only -------------
    p11_cache = CONTRACTS / f"pr12911_{PR12911_HEAD[:7]}_eip-8483.md"
    if not p11_cache.exists() and not args.offline:
        p11_cache.write_bytes(fetch(PR12911_URL))
    p11_rt, p11_init, *_ = code_blocks(p11_cache.read_text())
    assert p11_init.endswith(p11_rt)
    assert bytes.fromhex("61081014") in p11_rt  # CALLDATASIZE == 2064
    contracts["pr12911_validator_runtime"] = write_code("validator_runtime_pr12911", p11_rt, f"PR #12911 head {PR12911_HEAD} (nerolation/EIPs):EIPS/eip-8483.md, section Bytecode")
    contracts["pr12911_validator_runtime"]["status"] = "unmerged, sensitivity only"
    contracts["pr12911_validator_runtime"]["cached_eip_text"] = str(p11_cache.relative_to(ROOT))
    contracts["pr12911_validator_runtime"]["sha256_of_cached_text"] = "0x" + hashlib.sha256(p11_cache.read_bytes()).hexdigest()

    # --- 3. fork rules from execution-specs -------------------------------------------------
    gas_src = git_show(ES_REPO, ES_COMMIT, "src/ethereum/forks/bogota/vm/gas.py").decode()
    tx_src = git_show(ES_REPO, ES_COMMIT, "src/ethereum/forks/bogota/transactions/__init__.py").decode()
    sstore_src = git_show(ES_REPO, ES_COMMIT, "src/ethereum/forks/bogota/vm/instructions/storage.py").decode()
    c = {n: const(gas_src, n) for n in ["COST_PER_STATE_BYTE", "STATE_BYTES_PER_STORAGE_SET", "TX_BASE", "TX_VALUE_COST", "COLD_ACCOUNT_ACCESS", "COLD_STORAGE_ACCESS", "WARM_ACCESS", "STORAGE_WRITE", "TX_DATA_TOKEN_STANDARD", "TX_DATA_TOKEN_FLOOR", "TX_MAX_GAS_LIMIT"]}
    floor_tokens_per_byte = int(re.search(r"floor_tokens_in_calldata = ulen\(tx\.data\) \* Uint\((\d+)\)", tx_src).group(1))
    assert "if original_value == 0:\n            state_gas = StateGasCosts.STORAGE_SET" in sstore_src
    assert "gas_used = max(gas_used_after_refund, calldata_floor)" in gas_src
    assert "gas_used_before_refund - settled_state_gas_used,\n            calldata_floor," in gas_src
    storage_set = c["COST_PER_STATE_BYTE"] * c["STATE_BYTES_PER_STORAGE_SET"]
    refund_clear = (c["STORAGE_WRITE"] + c["COLD_STORAGE_ACCESS"]) * 4800 // 5000
    floor_per_byte = floor_tokens_per_byte * c["TX_DATA_TOKEN_FLOOR"]
    base_call = c["TX_BASE"] + c["COLD_ACCOUNT_ACCESS"]
    f_value = base_call + c["TX_VALUE_COST"] + 2014 * floor_per_byte
    f_novalue = base_call + 2014 * floor_per_byte

    fork_rules = {
        "spec": f"ethereum/execution-specs {ES_COMMIT} (branch eips/bogota/eip-8483), fork `bogota` = Amsterdam rules + EIP-8141 + EIP-8483 prototype",
        "spec_note": f"origin/forks/bogota at {ES_FORK_BRANCH_COMMIT} is one commit ahead of the branch's merge base (EIP-8141 frame-transaction floor only); it does not change ordinary transactions.",
        "eips_in_force_relevant": ["EIP-2780 (decomposed intrinsic: TX_BASE 12,000 + recipient 3,000 + value 6,000)", "EIP-7976 calldata floor (64 gas per calldata byte, all bytes)", "EIP-7981 access-list floor", "EIP-8037 state gas (two block budgets)", "EIP-8038 storage repricing (STORAGE_WRITE 10,000, cold SLOAD 2,100)", "EIP-7778 block gas counts pre-refund gas"],
        "eips_not_in_branch": ["EIP-8279 (BAL byte floor) and EIP-8131 (uniform tx-content floor) are not implemented in this branch"],
        "constants": c | {"floor_tokens_per_calldata_byte": floor_tokens_per_byte, "STORAGE_SET_state_gas": storage_set, "REFUND_STORAGE_CLEAR": refund_clear},
        "state_gas": {
            "per_new_slot": storage_set,
            "derivation": f"STATE_BYTES_PER_STORAGE_SET * COST_PER_STATE_BYTE = {c['STATE_BYTES_PER_STORAGE_SET']} * {c['COST_PER_STATE_BYTE']}",
            "when_charged": "SSTORE where the slot's value at the start of the transaction (EIP-2200 'original') is zero, its current value equals the original, and the new value differs: zero to non-zero, once per slot per transaction. Restoring the slot to zero in the same transaction refunds it.",
            "zero_write_to_empty_slot": "no state gas, no STORAGE_WRITE: only the access cost (2,100 cold / 100 warm)",
            "overwrite_nonzero": "no state gas; STORAGE_WRITE 10,000 execution gas if the value changes, nothing if it is the same value",
            "zero_over_nonzero": f"STORAGE_WRITE 10,000 plus a refund of {refund_clear} (refunds capped at 1/5 of pre-refund gas, and ignored by block accounting under EIP-7778)",
            "slot_cleared_earlier_in_block": "pays again: 'original' is per transaction, not per block. A slot zeroed by the previous block's system call (count reset, head/tail reset) pays state gas on its next zero-to-non-zero write.",
            "slot_written_earlier_in_block": "a slot set from zero by an earlier transaction in the same block is non-zero at the next transaction's start, so later writes pay no state gas (e.g. the per-block request count after the first registration).",
        },
        "calldata_floor": {
            "rule": "EIP-7976 (via the EIP-7623 mechanism): floor = TX_BASE + recipient cost (+ value cost) + 16 * 4 * len(calldata); all bytes count, zero or not",
            "f_R_with_value": f_value,
            "f_R_without_value": f_novalue,
            "derivation": f"{c['TX_BASE']} + {c['COLD_ACCOUNT_ACCESS']} (+ {c['TX_VALUE_COST']} if value > 0) + 2014 * {floor_per_byte}",
            "standard_calldata_cost": "4 gas per token; zero byte = 1 token, non-zero byte = 4 tokens (16 gas)",
        },
        "floor_and_state_gas": {
            "sender_pays": "gas_used = max(pre_refund_total - refund, floor), where pre_refund_total includes state gas: state gas counts toward meeting the floor for payment",
            "block_execution_budget": "execution_gas = max(pre_refund_total - state_gas, floor): state gas does not count toward the floor in the execution dimension",
            "block_state_budget": "state_gas = max(0, net state gas)",
            "block_gas_used": "header gas_used = max(sum execution_gas, sum state_gas); the EIP-1559 base fee responds to it; each dimension is capped at the block gas limit",
            "consequence": "e_R = max(g_R - s_R, f_R) when no refunds; g_R can be less than e_R + s_R",
        },
    }

    pin = {
        "provenance": {
            "script": "scripts/s1a_pin_protocol.py",
            "run_date": dt.date.today().isoformat(),
            "eips_repo_commit": EIPS_COMMIT,
            "eips_commit_date": last[1],
            "execution_specs_commit": ES_COMMIT,
            "execution_specs_branch": "origin/eips/bogota/eip-8483",
            "constant_fee_pr": f"https://github.com/ethereum/EIPs/pull/{PR_NUMBER}",
            "constant_fee_pr_head": PR_HEAD,
            "command": ".venv/bin/python scripts/s1a_pin_protocol.py",
        },
        "eip": {"number": 8483, "file": "EIPS/eip-8483.md", "commit": EIPS_COMMIT, "status": "Draft", "calldata_bytes": 2014, "storage_words_per_request": 5, "pre_fork_fee_wei": 500000000000000, "target_per_block": 512, "max_dequeue_per_block": 1024, "min_fee_wei": 1, "fee_update_fraction": 17, "EXCESS_PRE_FORK": 2**256 - 2, "EXCESS_INHIBITOR": 2**256 - 1},
        "constant_fee_variant": {"pr": PR_NUMBER, "head": PR_HEAD, "fee_wei": 500000000000000, "differences": "no per-block count slot and no excess: slot 0 is only the inhibitor flag; fee constant 0.0005 ETH; queue layout, request format and dequeue unchanged"},
        "unmerged_prs_sensitivity_only": [
            {
                "pr": 12911,
                "title": "Update EIP-8483: add consolidation target and sweep threshold fields",
                "head": PR12911_HEAD,
                "earlier_head_seen": "f83b7419a0dcdd86601fd58f5bf52e464e15ca14 (2026-12-12)",
                "state_when_pinned": "open, unmerged (checked 2026-12-13)",
                "status_here": "unmerged, sensitivity only; measured in registration_gas.json under pr12911_sensitivity",
                "record_layout": "w0 = target[40:48] ++ sweep_threshold ++ 0x0000 ++ sender; w1 = pubkey[0:32]; w2 = pubkey[32:48] ++ pq_data[0:16]; w3 = pq_data[16:48]; w4 = pq_data[48:72] ++ target[0:8]; w5 = target[8:40]; calldata = pubkey(48) ++ pq_data(72) ++ target(48) ++ sweep(2) ++ signature(1894)",
                "change": "adds a 48-byte target_pubkey and a 2-byte sweep_threshold, neither checked by the contract: calldata 2014 -> 2064 bytes, record 5 -> 6 storage words (sweep threshold and last 8 bytes of the target share word 0 with the source address)",
                "expected_effect": "floor +64*50 = +3,200 gas; honest request writes one more new slot (+97,920 state gas); attacker can zero the unchecked fields, so its non-zero-word count likely stays 2",
            }
        ],
        "contracts": contracts,
        "fork_rules": fork_rules,
        "notes": [
            "The EIP's validator runtime bytecode is byte-identical to execution-specs' validator_pq_registration_request.bin (sys-asm fa4dbd6); the contracts/README.md in execution-specs saying the EIP lags behind is stale for EIP commit 03b1c72.",
            "Predeploy address is TBD in the EIP; the measurements use execution-specs' provisional 0x0000A087e18201ADFAb5f03b33Cb571F7E158344.",
        ],
    }
    (OUT / "eip8483_pin.json").write_text(json.dumps(pin, indent=2) + "\n")
    print(json.dumps({k: v["keccak256"] for k, v in contracts.items()}, indent=1))
    print("f_R (value>0):", f_value, " f_R (no value):", f_novalue, " state gas/slot:", storage_set)


if __name__ == "__main__":
    main()
