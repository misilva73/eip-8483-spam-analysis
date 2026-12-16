"""Pinned public sources for step 1, downloaded once into data/ (gitignored) and checked by SHA-256.

    python3 scripts/sources.py   # download the execution-specs tarball and print its path

- EIP-8483 text: raw.githubusercontent.com at a pinned ethereum/EIPs commit (the two older revisions
  whose bytecode the dynamic-fee comparison uses).
- execution-specs at commit ES_COMMIT (ethereum/execution-specs#4183, hegota-devnet-1): a source tarball
  kept as a release asset of this repo, because execution-specs feature branches are deleted or rebased
  once their EIP ships. It vendors the current contract bytecode from ethereum/sys-asm#62 (SYS_ASM_COMMIT)
  and the standalone leanXMSS verifier it calls.
- leanXMSS reference signer: evm/xmss.py of ethereum/lean-xmss at XMSS_COMMIT, the commit whose verifier
  execution-specs vendors.
- Glamsterdam simulator output, run SIM_RUN: a release asset of misilva73/glamsterdam-gas-limit-sim
  (tag run-<SIM_RUN>, at the simulator commit that produced it); the files are not in git there.
"""

from __future__ import annotations

import hashlib
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data"

EIPS_RAW = "https://raw.githubusercontent.com/ethereum/EIPs/{commit}/EIPS/eip-8483.md"

ES_COMMIT = "9f2d1177cff72bd3ca6a82e2950bf7179889c688"  # ethereum/execution-specs#4183 (jsign/execution-specs, branch jsign/8483)
ES_URL = (f"https://github.com/misilva73/eip-8483-spam-analysis/releases/download/execution-specs-{ES_COMMIT[:8]}/"
          f"execution-specs-{ES_COMMIT}.tar.gz")
ES_SHA256 = "0ff4d17a919c543a7d54f7e3d569238a531dbf33cfdb29edf488908ba0e0f3cd"
ES_CONTRACTS = "packages/testing/src/execution_testing/forks/forks/eips/bogota/contracts"
SYS_ASM_COMMIT = "bc5fa024efe8aa08387923604ddd988ad457782d"  # ethereum/sys-asm#62, the source of the vendored bytecode

XMSS_COMMIT = "681639474482cf4128fc6699243ff5d56a82d11b"  # ethereum/lean-xmss
XMSS_URL = f"https://raw.githubusercontent.com/ethereum/lean-xmss/{XMSS_COMMIT}/evm/xmss.py"
XMSS_SHA256 = "e03b8bf36502f939e6466050e8c4cdcd877da84129f6adacaaf6060395bb4642"

SIM_RUN = "20260907T122124Z"
SIM_URL = (f"https://github.com/misilva73/glamsterdam-gas-limit-sim/releases/download/run-{SIM_RUN}/"
           f"glamsterdam-sim-{SIM_RUN}.tar")
SIM_SHA256 = "d49a920ac575fb60f5fc129a0897ae1545fc4916492bb62dea21fe7af7657e69"


def curl(url: str, out: Path | None = None) -> str:
    cmd = ["curl", "-fsSL", "--retry", "3", url] + (["-o", str(out)] if out else [])
    return subprocess.run(cmd, check=True, capture_output=True, text=out is None).stdout


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, digest: str) -> Path:
    """Download url into data/ unless already there, and check its SHA-256."""
    dest = CACHE / url.rsplit("/", 1)[1]
    if not dest.exists():
        CACHE.mkdir(exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        print(f"downloading {url}")
        curl(url, part)
        part.rename(dest)
    if sha256(dest) != digest:
        raise SystemExit(f"{dest}: SHA-256 is not the pinned {digest}; delete the file and rerun")
    return dest


def eip_text(commit: str) -> str:
    return curl(EIPS_RAW.format(commit=commit))


def execution_specs_bytes(path: str) -> bytes:
    """A file of execution-specs at ES_COMMIT, e.g. src/ethereum/forks/bogota/vm/gas.py."""
    with tarfile.open(download(ES_URL, ES_SHA256)) as tar:
        return tar.extractfile(f"execution-specs-{ES_COMMIT}/{path}").read()


def xmss_module():
    """lean-xmss evm/xmss.py at XMSS_COMMIT, with its pure-Python Keccak swapped for pycryptodome (same output)."""
    import importlib.util

    from Crypto.Hash import SHAKE256, keccak

    spec = importlib.util.spec_from_file_location("xmss", download(XMSS_URL, XMSS_SHA256))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    slow = m.keccak256(b"abc"), m.shake256(b"abc", 40)
    m.keccak256 = lambda d: keccak.new(digest_bits=256, data=d).digest()
    m.shake256 = lambda d, n: SHAKE256.new(d).read(n)
    assert (m.keccak256(b"abc"), m.shake256(b"abc", 40)) == slow
    return m


def sim_dir() -> Path:
    """Directory laid out like the simulator repo, holding the files of run SIM_RUN."""
    out = CACHE / f"glamsterdam-sim-{SIM_RUN}"
    if not (out / ".complete").exists():
        with tarfile.open(download(SIM_URL, SIM_SHA256)) as tar:
            tar.extractall(out, filter="data")
        (out / ".complete").touch()
    return out


if __name__ == "__main__":
    print(download(ES_URL, ES_SHA256))
