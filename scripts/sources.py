"""Pinned public sources for step 1, downloaded once into data/ (gitignored) and checked by SHA-256.

    python3 scripts/sources.py   # download the execution-specs tarball and print its path

- EIP-8483 text: raw.githubusercontent.com at a pinned ethereum/EIPs commit.
- execution-specs at commit ES_COMMIT: a `git archive` tarball kept as a release asset of this repo,
  because execution-specs feature branches are deleted or rebased once their EIP ships.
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

ES_COMMIT = "a8fb5d463ba3aee0d8df4f7838699997d0a04d60"  # ethereum/execution-specs, branch eips/bogota/eip-8483
ES_URL = (f"https://github.com/misilva73/eip-8483-spam-analysis/releases/download/execution-specs-{ES_COMMIT[:8]}/"
          f"execution-specs-{ES_COMMIT}.tar.gz")
ES_SHA256 = "35bee149ef00d538be8fe67a8d8d845ea9f57921a8e0e7c78c2fb6d6dba1d2f0"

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


def execution_specs_file(path: str) -> str:
    """A file of execution-specs at ES_COMMIT, e.g. src/ethereum/forks/bogota/vm/gas.py."""
    with tarfile.open(download(ES_URL, ES_SHA256)) as tar:
        return tar.extractfile(f"execution-specs-{ES_COMMIT}/{path}").read().decode()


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
