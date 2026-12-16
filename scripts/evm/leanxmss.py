"""leanXMSS (n=18, h=32, w=4, v=72, T=147) as verified by the two older 2,014-byte EIP-8483 revisions
that the dynamic-fee comparison is measured on. The current contract uses a different scheme
(n=20, v=80, T=160, any leaf), signed with lean-xmss evm/xmss.py (scripts/sources.py).

A line-by-line port of `LeanXmssReference.sol` from ethereum/leanxmss-evm-verifier at b7378cb,
which follows leanVM `bindings-v0.23.0-beta.3`. It adds a signer for leaf 0 that builds a key
from free choices: the parameter P, the 72 chain secrets of leaf 0, and the 32 path siblings.
The verifier only checks that the path from leaf 0 reaches the root in the public key, so the
siblings never need to come from a real tree. That is what an attacker, or anyone who only
ever signs at leaf 0, can do; it is also why the parameter and the last root bytes are free.

Pure Python plus pycryptodome (keccak). Used by pq_requests.py.
"""

from __future__ import annotations

from dataclasses import dataclass

from Crypto.Hash import keccak

N = 18
CHAINS = 72
TARGET_SUM = 147
HEIGHT = 32
SIG_LEN = 4 + N * (1 + CHAINS + HEIGHT)  # 1894
ADRS_CHAIN, ADRS_WOTS_PK, ADRS_TREE = 0, 1, 2
FRAME = bytes.fromhex("001a6c65616e584d53533a6e31383a6833323a773476373254313437")


def k256(data: bytes) -> bytes:
    return keccak.new(digest_bits=256, data=data).digest()


POP_DOMAIN = k256(b"leanXMSS registration proof of possession v1")


def adrs(typ: int, keypair: int, w2: int, w3: int) -> bytes:
    return b"\x00" + b"\x00" * 8 + bytes([typ]) + keypair.to_bytes(4, "big") + w2.to_bytes(4, "big") + w3.to_bytes(4, "big")


def th(param: bytes, a: bytes, payload: bytes) -> bytes:
    return k256(param + a + payload)[:N]


def digits(digest: bytes) -> list[int]:
    return [(digest[i // 4] >> (6 - 2 * (i % 4))) & 3 for i in range(CHAINS)]


def message_digest(r: bytes, param: bytes, root: bytes, e: int, msg: bytes) -> bytes:
    return k256(r + param + root + FRAME + msg + e.to_bytes(4, "big"))[:N]


def pop_message(chain_id: int, bls_pubkey: bytes, xmss_pubkey: bytes) -> bytes:
    """The 36-byte message a proof of possession signs (EIP-8483)."""
    return k256(POP_DOMAIN + chain_id.to_bytes(32, "big") + bls_pubkey + xmss_pubkey) + b"\x00" * 4


def _chain(param: bytes, e: int, i: int, value: bytes, start: int, stop: int) -> bytes:
    for mu in range(start, stop):
        value = th(param, adrs(ADRS_CHAIN, e, i, mu), value)
    return value


def _parent(param: bytes, e: int, level: int, node: bytes, sibling: bytes) -> bytes:
    swapped = (e >> level) & 1
    payload = sibling + node if swapped else node + sibling
    return th(param, adrs(ADRS_TREE, 0, level + 1, e >> (level + 1)), payload)


def verify(pubkey: bytes, msg: bytes, sig: bytes) -> bool:
    if len(pubkey) != 36 or len(msg) != 36 or len(sig) != SIG_LEN:
        return False
    root, param = pubkey[:N], pubkey[N:]
    e = int.from_bytes(sig[:4], "little")
    r = sig[4 : 4 + N]
    x = digits(message_digest(r, param, root, e, msg))
    ends = b"".join(_chain(param, e, i, sig[22 + N * i : 22 + N * i + N], x[i], 3) for i in range(CHAINS))
    node = th(param, adrs(ADRS_WOTS_PK, e, 0, 0), ends)
    path = sig[22 + N * CHAINS :]
    for level in range(HEIGHT):
        node = _parent(param, e, level, node, path[N * level : N * level + N])
    return sum(x) == TARGET_SUM and node == root


@dataclass
class Leaf0Key:
    """A leanXMSS key that can sign at leaf 0 only."""

    param: bytes  # 18 bytes, free
    secrets: list[bytes]  # 72 chain starts, 18 bytes each
    siblings: list[bytes]  # 32 path siblings, 18 bytes each, free

    @property
    def root(self) -> bytes:
        ends = b"".join(_chain(self.param, 0, i, s, 0, 3) for i, s in enumerate(self.secrets))
        node = th(self.param, adrs(ADRS_WOTS_PK, 0, 0, 0), ends)
        for level, sib in enumerate(self.siblings):
            node = _parent(self.param, 0, level, node, sib)
        return node

    @property
    def pubkey(self) -> bytes:
        return self.root + self.param

    def sign(self, msg: bytes, r_seed: bytes = b"", skip: int = 0) -> bytes:
        """Grind the randomizer R until the digest is a codeword; return the `skip`-th hit."""
        root, ctr = self.root, 0
        while True:
            r = k256(b"R" + r_seed + ctr.to_bytes(8, "big"))[:N]
            ctr += 1
            x = digits(message_digest(r, self.param, root, 0, msg))
            if sum(x) != TARGET_SUM:
                continue
            if skip:
                skip -= 1
                continue
            ys = b"".join(_chain(self.param, 0, i, s, 0, x[i]) for i, s in enumerate(self.secrets))
            return (0).to_bytes(4, "little") + r + ys + b"".join(self.siblings)


def key_from_seed(seed: bytes, param: bytes | None = None, zero_root_suffix: int = 0) -> Leaf0Key:
    """Derive a leaf-0 key. If `param` is None it is derived from the seed (as an honest key).

    `zero_root_suffix` > 0 grinds the last sibling until the last that-many bytes of the root are
    zero (about 256**k tries; k=2 is ~65k hashes).
    """
    p = param if param is not None else k256(b"P" + seed)[:N]
    secrets = [k256(b"S" + seed + i.to_bytes(2, "big"))[:N] for i in range(CHAINS)]
    siblings = [k256(b"B" + seed + i.to_bytes(2, "big"))[:N] for i in range(HEIGHT)]
    key = Leaf0Key(p, secrets, siblings)
    if zero_root_suffix:
        # node below the last level is fixed; only the last sibling varies
        ends = b"".join(_chain(p, 0, i, s, 0, 3) for i, s in enumerate(secrets))
        node = th(p, adrs(ADRS_WOTS_PK, 0, 0, 0), ends)
        for level in range(HEIGHT - 1):
            node = _parent(p, 0, level, node, siblings[level])
        target = b"\x00" * zero_root_suffix
        a = adrs(ADRS_TREE, 0, HEIGHT, 0)
        ctr = 0
        while True:
            sib = k256(b"G" + seed + ctr.to_bytes(8, "big"))[:N]
            if k256(p + a + node + sib)[N - zero_root_suffix : N] == target:
                key.siblings[HEIGHT - 1] = sib
                break
            ctr += 1
    return key
