"""Build EIP-8483 validator request calldata.

Current contract (ethereum/EIPs#12927, sys-asm#62):
- registration: 2,394 bytes = BLS key (48) ++ pq_data (80: leanXMSS key 40 ++ VRF data 40) ++ sweep_threshold (2, LE)
  ++ proof of possession (2,264), signed at any leaf with lean-xmss evm/xmss.py;
- consolidation: 128 bytes = BLS key (48) ++ 32 zero bytes ++ target BLS key (48), no proof of possession;
- JUNK: the cheapest accepted request, a consolidation of 128 zero bytes. The contract checks neither key,
  so its stored record has one non-zero word (the sender).

The 2,014-byte requests of the two older reference revisions (dynamic-fee comparison) use leanxmss.py.
"""

from __future__ import annotations

import sys
from functools import cache
from pathlib import Path

import leanxmss as L

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sources import xmss_module  # noqa: E402

# A real-looking compressed BLS G1 public key (from the execution-specs PoP fixtures).
HONEST_BLS = bytes.fromhex(
    "96bcdc968f691e021764652be1115b0f48ad0e32ccf586f116916245cd209c119b4067bfe56d61748f709fd61939adf8"
)
JUNK = bytes(128)


def _bls(seed: bytes) -> bytes:
    """The fixture key for seed b"1", 48 pseudo-random bytes otherwise (the contract never checks it)."""
    return HONEST_BLS if seed == b"1" else (L.k256(b"bls" + seed) + L.k256(b"bls2" + seed))[:48]


@cache
def registration(seed: bytes, chain_id: int = 1, sweep_threshold: int = 2048) -> bytes:
    """A registration signed at a pseudo-random leaf; all five stored words non-zero."""
    X = xmss_module()
    bls, leaf = _bls(seed), int.from_bytes(L.k256(b"leaf" + seed)[:4], "big")
    pk, sk = X.keygen_range(L.k256(b"xmss" + seed), leaf, leaf)
    msg = L.k256(L.POP_DOMAIN + chain_id.to_bytes(32, "big") + bls + pk) + bytes(8)
    sig = X.sign(sk, leaf, msg)
    data = bls + pk + L.k256(b"vrf" + seed)[:32] + L.k256(b"vrf2" + seed)[:8] + sweep_threshold.to_bytes(2, "little") + sig
    assert len(data) == 2394 and X.verify(pk, msg, sig)
    return data


def consolidation(seed: bytes) -> bytes:
    """An honest consolidation of validator seed into another validator."""
    data = _bls(seed) + bytes(32) + _bls(b"target" + seed)
    assert len(data) == 128
    return data


# ------------------------------------------------------------------ 2,014-byte reference revisions
def honest_request(seed: bytes, chain_id: int = 1, bls: bytes | None = None, r_seed: bytes | None = None) -> bytes:
    """BLS key ++ (leanXMSS key ++ 36 bytes of VRF data) ++ PoP at leaf 0. All five queue words non-zero."""
    bls = _bls(seed) if bls is None else bls
    key = L.key_from_seed(b"honest" + seed)
    vrf = L.k256(b"vrf" + seed)[:32] + L.k256(b"vrf2" + seed)[:4]
    sig = key.sign(L.pop_message(chain_id, bls, key.pubkey), r_seed=seed if r_seed is None else r_seed)
    data = bls + key.pubkey + vrf + sig
    assert len(data) == 2014
    return data


def junk_request(seed: bytes, chain_id: int = 1, zero_root_suffix: int = 2) -> bytes:
    """Cheapest accepted 2,014-byte request: zero BLS key, zero leanXMSS parameter P, root ground so its
    last `zero_root_suffix` bytes are zero, zero unsigned pq_data[36:72]."""
    key = L.key_from_seed(b"junk" + seed, param=b"\x00" * 18, zero_root_suffix=zero_root_suffix)
    bls = b"\x00" * 48
    sig = key.sign(L.pop_message(chain_id, bls, key.pubkey), r_seed=seed)
    data = bls + key.pubkey + b"\x00" * 36 + sig
    assert len(data) == 2014
    return data
