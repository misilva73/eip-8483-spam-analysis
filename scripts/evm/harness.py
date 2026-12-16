"""Run transactions against an EIP-8483 contract with the execution-specs Bogota fork.

Runs only in .venv-evm (see scripts/evm/setup_evm_venv.sh). Calls the fork's own
`process_transaction` and `process_checked_system_transaction`, so intrinsic gas, the
EIP-7976 calldata floor, EIP-8037 state gas and the settlement are the spec's.

Two harness shortcuts, neither of which touches gas:
- sender recovery is replaced by a lookup (transactions are unsigned), because the
  execution-specs package has no secp256k1 signer; signature recovery costs no gas;
- the settlement function is wrapped to record what each transaction contributes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ethereum_types.bytes import Bytes, Bytes32
from ethereum_types.numeric import U64, U256, Uint

import ethereum.forks.bogota.fork as fork
from ethereum.crypto.hash import keccak256
from ethereum.forks.bogota import vm
from ethereum.forks.bogota.block_access_lists import BlockAccessListBuilder
from ethereum.forks.bogota.state_tracker import BlockState, extract_block_diff
from ethereum.forks.bogota.transactions import FeeMarketTransaction
from ethereum.forks.bogota.utils.hexadecimal import hex_to_address
from ethereum.state import Account
from ethereum.state_mpt import State, apply_changes_to_state, set_account, set_storage, store_code

PREDEPLOY = fork.VALIDATOR_PQ_REGISTRATION_REQUEST_PREDEPLOY_ADDRESS
VERIFIER = hex_to_address("0x55a0529f56631235589839885be55f8a40f704f8")  # standalone leanXMSS verifier the contract STATICCALLs
CHAIN_ID = 1
GAS_LIMIT_BLOCK = 200_000_000
BASE_FEE = 7  # wei; irrelevant to gas amounts


@dataclass
class TxResult:
    ok: bool
    error: str | None
    gas_used: int  # what the sender pays (post refund, post floor)
    execution_gas: int  # contributed to the block's execution-gas budget
    state_gas: int  # contributed to the block's state-gas budget
    exec_raw: int  # pre-refund execution gas, before the floor
    floor: int
    refund: int
    return_data: bytes


@dataclass
class Chain:
    code: bytes
    storage: dict[int, int] = field(default_factory=dict)
    senders: dict[bytes, int] = field(default_factory=dict)  # tx data marker -> sender
    verifier: bytes | None = None  # runtime code placed at VERIFIER (the current contract needs it)
    number: int = 1

    def __post_init__(self) -> None:
        self.state = State()
        h = store_code(self.state, Bytes(self.code))
        set_account(self.state, PREDEPLOY, Account(nonce=Uint(1), balance=U256(0), code_hash=h))
        for k, v in self.storage.items():
            set_storage(self.state, PREDEPLOY, Bytes32(k.to_bytes(32, "big")), U256(v))
        if self.verifier is not None:
            set_account(self.state, VERIFIER, Account(nonce=Uint(1), balance=U256(0), code_hash=store_code(self.state, Bytes(self.verifier))))
        self.nonces: dict = {}
        self._new_block()

    # --- state helpers -----------------------------------------------------------------
    def fund(self, addr_int: int, wei: int = 10**24) -> bytes:
        a = hex_to_address("0x" + addr_int.to_bytes(20, "big").hex())
        set_account(self.state, a, Account(nonce=Uint(0), balance=U256(wei), code_hash=keccak256(b"")))
        self.nonces[a] = 0
        return a

    def deploy(self, addr_int: int, code: bytes, wei: int = 10**24) -> bytes:
        a = hex_to_address("0x" + addr_int.to_bytes(20, "big").hex())
        h = store_code(self.state, Bytes(code))
        set_account(self.state, a, Account(nonce=Uint(1), balance=U256(wei), code_hash=h))
        return a

    def sload(self, slot: int) -> int:
        from ethereum.forks.bogota.state_tracker import TransactionState, get_storage

        return int(get_storage(TransactionState(parent=self.block_env.state), PREDEPLOY, Bytes32(slot.to_bytes(32, "big"))))

    # --- blocks ------------------------------------------------------------------------
    def _new_block(self) -> None:
        self.block_env = vm.BlockEnvironment(
            chain_id=U64(CHAIN_ID),
            state=BlockState(pre_state=self.state),
            block_gas_limit=Uint(GAS_LIMIT_BLOCK),
            block_hashes=[keccak256(b"parent")],
            coinbase=hex_to_address("0x" + "c0" * 20),
            number=Uint(self.number),
            base_fee_per_gas=Uint(BASE_FEE),
            time=U256(12 * self.number),
            prev_randao=Bytes32(b"\x00" * 32),
            excess_blob_gas=U64(0),
            parent_beacon_block_root=Bytes32(b"\x00" * 32),
            block_access_list_builder=BlockAccessListBuilder(),
            slot_number=U64(self.number),
        )
        self.block_output = vm.BlockOutput()
        self.tx_index = 0

    def end_block(self, system_call: bool) -> bytes | None:
        """Optionally run the EIP-8483 system call, then commit the block's state."""
        out = None
        if system_call:
            r = fork.process_checked_system_transaction(self.block_env, PREDEPLOY, Bytes(b""))
            out = bytes(r.return_data)
        apply_changes_to_state(self.state, extract_block_diff(self.block_env.state))
        self.number += 1
        self._new_block()
        return out

    # --- transactions ------------------------------------------------------------------
    def send(self, sender, to, data: bytes, value: int, gas: int = 16_000_000) -> TxResult:
        tx = FeeMarketTransaction(
            chain_id=U64(CHAIN_ID),
            nonce=U256(self.nonces[sender]),
            max_priority_fee_per_gas=Uint(0),
            max_fee_per_gas=Uint(BASE_FEE),
            gas=Uint(gas),
            to=to,
            value=U256(value),
            data=Bytes(data),
            access_list=(),
            y_parity=U256(0),
            r=U256(1),
            s=U256(1),
        )
        rec: dict = {}
        orig_settle, orig_top, orig_recover = fork.settle_transaction_gas, fork.process_top_level, fork.recover_sender

        def settle(tx_gas, floor, gas_left, state_gas_left, refund_counter, state_gas_used):
            s = orig_settle(tx_gas, floor, gas_left, state_gas_left, refund_counter, state_gas_used)
            before = int(tx_gas) - int(gas_left) - int(state_gas_left)
            rec.update(
                floor=int(floor),
                exec_raw=before - max(0, int(state_gas_used)),
                refund=min(before // 5, int(refund_counter)),
                s=s,
            )
            return s

        def top(block_env, tx_env):
            o = orig_top(block_env, tx_env)
            rec["out"] = o
            return o

        fork.settle_transaction_gas, fork.process_top_level = settle, top
        fork.recover_sender = lambda _tx: sender
        try:
            fork.process_transaction(self.block_env, self.block_output, tx, Uint(self.tx_index))
        finally:
            fork.settle_transaction_gas, fork.process_top_level, fork.recover_sender = orig_settle, orig_top, orig_recover
        self.tx_index += 1
        self.nonces[sender] += 1
        s, o = rec["s"], rec["out"]
        return TxResult(
            ok=o.error is None,
            error=None if o.error is None else type(o.error).__name__,
            gas_used=int(s.gas_used),
            execution_gas=int(s.execution_gas_used),
            state_gas=int(s.state_gas_used),
            exec_raw=rec["exec_raw"],
            floor=rec["floor"],
            refund=rec["refund"],
            return_data=bytes(o.return_data),
        )
