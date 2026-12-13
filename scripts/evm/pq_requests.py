"""Build EIP-8483 validator registration calldata (2014 bytes) for honest and junk requests."""

from __future__ import annotations

import leanxmss as L

# A real-looking compressed BLS G1 public key (from the execution-specs PoP fixtures).
HONEST_BLS = bytes.fromhex(
    "96bcdc968f691e021764652be1115b0f48ad0e32ccf586f116916245cd209c119b4067bfe56d61748f709fd61939adf8"
)


def honest_request(seed: bytes, chain_id: int = 1, bls: bytes | None = None, r_seed: bytes | None = None) -> bytes:
    """BLS key ++ (leanXMSS key ++ 36 bytes of VRF data) ++ PoP. All five queue words non-zero.

    The BLS key defaults to the fixture key for seed b"1" and to 48 pseudo-random bytes otherwise
    (the contract never checks it), so two requests never share a queue word by accident."""
    if bls is None:
        bls = HONEST_BLS if seed == b"1" else (L.k256(b"bls" + seed) + L.k256(b"bls2" + seed))[:48]
    key = L.key_from_seed(b"honest" + seed)
    vrf = L.k256(b"vrf" + seed)[:32] + L.k256(b"vrf2" + seed)[:4]
    sig = key.sign(L.pop_message(chain_id, bls, key.pubkey), r_seed=seed if r_seed is None else r_seed)
    data = bls + key.pubkey + vrf + sig
    assert len(data) == 2014
    return data


def junk_request(seed: bytes, chain_id: int = 1, zero_root_suffix: int = 2) -> bytes:
    """Cheapest accepted request: zero BLS key, zero leanXMSS parameter P, root ground so its
    last `zero_root_suffix` bytes are zero, zero unsigned pq_data[36:72]. With suffix 2 only
    queue words w0 (sender) and w2 (root[0:16]) are non-zero."""
    key = L.key_from_seed(b"junk" + seed, param=b"\x00" * 18, zero_root_suffix=zero_root_suffix)
    bls = b"\x00" * 48
    sig = key.sign(L.pop_message(chain_id, bls, key.pubkey), r_seed=seed)
    data = bls + key.pubkey + b"\x00" * 36 + sig
    assert len(data) == 2014
    return data


def queue_words(sender: int, data: bytes) -> list[int]:
    """The five words the contract stores for a request (EIP-8483 add_pq_registration_request)."""
    pk, pq = data[:48], data[48:120]
    w = [sender.to_bytes(32, "big"), pk[:32], pk[32:48] + pq[:16], pq[16:48], pq[48:72] + b"\x00" * 8]
    return [int.from_bytes(x, "big") for x in w]


# --- PR #12911 layout (open, unmerged): + target_pubkey (48) + sweep_threshold (2) before the PoP ---
PR12911_CALLDATA = 2064


def to_pr12911(data: bytes, target: bytes, sweep: bytes) -> bytes:
    """Turn a 2014-byte request into the PR #12911 2064-byte layout (the PoP does not sign the new fields)."""
    assert len(data) == 2014 and len(target) == 48 and len(sweep) == 2
    return data[:120] + target + sweep + data[120:]


def honest_request_pr12911(seed: bytes, **kw) -> bytes:
    target = (L.k256(b"target" + seed) + L.k256(b"target2" + seed))[:48]
    return to_pr12911(honest_request(seed, **kw), target, (2048).to_bytes(2, "little"))


def junk_request_pr12911(seed: bytes, **kw) -> bytes:
    return to_pr12911(junk_request(seed, **kw), b"\x00" * 48, b"\x00\x00")


def queue_words_pr12911(sender: int, data: bytes) -> list[int]:
    """The six words of PR #12911: target[40:48] ++ sweep ++ 0x0000 ++ sender, then as before, w4 gains target[0:8], w5 = target[8:40]."""
    pk, pq, tgt, sw = data[:48], data[48:120], data[120:168], data[168:170]
    w = [tgt[40:48] + sw + b"\x00\x00" + sender.to_bytes(20, "big"), pk[:32], pk[32:48] + pq[:16], pq[16:48], pq[48:72] + tgt[:8], tgt[8:40]]
    return [int.from_bytes(x, "big") for x in w]
