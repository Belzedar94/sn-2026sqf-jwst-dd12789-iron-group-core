"""Hardened isolated trusted launcher for SN 2026sqf v2 (JWST Cycle 5 DD 12789).

Run ONLY in Python isolated mode (-I) so planted stdlib shadows cannot load:
  python.exe -I -O -B -W error::RuntimeWarning trusted_run.py [--verify-only | --run-tests | ...]
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

BUNDLE_DIR = Path(__file__).resolve().parent

PINNED_ROOT_SHA256 = {
    "reproduce_all.py": "3f54ceb539e2db9807e0882a695ee97f775d97c8a65dbbb32fd943fd39c3de06",
    "p2_harness.py": "c5a9843527cb45a36e6db062e377c80657461bac2e57701f88fdf3db727e6c76",
    "INPUT_MANIFEST_SHA256.json": "dbc52bef304142e9c18014bc80798c0213e0e83e3c631c30e1db4a9bf32db4ed",
    "MANIFEST_SHA256.json": "d587037a73ff22d39012b4979402fbdf480eb2a14997ff60438c3c851629bbba",
    "README.md": "870a918020c8ecb06b1860475d2861636563acb23857acb02792dbc3e95253aa",
    "verify_tamper.py": "4f1baeaa4bab9ffc4da10c78c688a8e572b525eff74c55663fe23dd955f63b20",
}

ALLOWED_ROOT_ENTRIES = frozenset(
    {
        "trusted_run.py",
        "reproduce_all.py",
        "p2_harness.py",
        "INPUT_MANIFEST_SHA256.json",
        "MANIFEST_SHA256.json",
        "README.md",
        "verify_tamper.py",
        "data",
        "release",
    }
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def main(argv: list[str] | None = None) -> int:
    user_args = list(sys.argv[1:] if argv is None else argv)

    # Reject any unlisted root files, directories, symlinks, or planted stdlib shadows
    for entry in sorted(BUNDLE_DIR.iterdir(), key=lambda p: p.name):
        if entry.is_symlink():
            sys.stdout.write(f"TRUSTED_RUN_ERROR: symlink rejected at root: {entry.name}\n")
            return 2
        if entry.name not in ALLOWED_ROOT_ENTRIES:
            sys.stdout.write(f"TRUSTED_RUN_ERROR: unlisted root entry rejected: {entry.name}\n")
            return 2

    # Verify all 6 pinned root files before spawning runner
    for fname, expected in PINNED_ROOT_SHA256.items():
        fp = BUNDLE_DIR / fname
        if (not fp.is_file()) or fp.is_symlink():
            sys.stdout.write(f"TRUSTED_RUN_ERROR: missing pinned root file: {fname}\n")
            return 2
        actual = _sha256(fp)
        if actual != expected:
            sys.stdout.write(f"TRUSTED_RUN_ERROR: SHA-256 mismatch for {fname}: got {actual[:16]} expected {expected[:16]}\n")
            return 2

    env = os.environ.copy()
    env.update(
        {
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "PYTHONHASHSEED": "0",
        }
    )

    cmd = [
        sys.executable,
        "-I",
        "-O",
        "-B",
        "-W",
        "error::RuntimeWarning",
        str(BUNDLE_DIR / "reproduce_all.py"),
        "--trusted-runner-sha256",
        PINNED_ROOT_SHA256["reproduce_all.py"],
        "--trusted-input-manifest-sha256",
        PINNED_ROOT_SHA256["INPUT_MANIFEST_SHA256.json"],
        "--trusted-manifest-sha256",
        PINNED_ROOT_SHA256["MANIFEST_SHA256.json"],
    ] + user_args

    proc = subprocess.run(cmd, cwd=str(BUNDLE_DIR), env=env, check=False)
    return int(proc.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
