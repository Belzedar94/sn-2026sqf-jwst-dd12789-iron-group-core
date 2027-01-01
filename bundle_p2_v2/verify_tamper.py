"""Isolated 14-check adversarial tamper verifier for SN 2026sqf v2 (JWST DD 12789).

Pure Python stdlib; strictly honors TEMP/TMP; never mutates the live bundle.
Closes Opus 5.6 R1 Blocker B9 by explicitly verifying empty-subdirectory
rejection in release/ AND data/, planted stdlib shadow rejection under -I,
stray root entry rejection, and crash-safe --rebuild-release replay in copy.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BUNDLE_DIR = Path(__file__).resolve().parent


def _run_py(bundle_copy: Path, script_name: str, extra_args: list[str], env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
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
    if env_extra:
        env.update(env_extra)
    cmd = [sys.executable, "-I", "-O", "-B", "-W", "error::RuntimeWarning", str(bundle_copy / script_name)] + extra_args
    return subprocess.run(cmd, cwd=str(bundle_copy), env=env, capture_output=True, text=True, check=False)


def _copy_bundle(dst: Path) -> Path:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(BUNDLE_DIR, dst, symlinks=False)
    return dst


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def rec(name: str, ok: bool, detail: str) -> None:
        results.append((name, ok, detail))
        tag = "PASS" if ok else "FAIL"
        sys.stdout.write(f"[{tag}] {name}: {detail}\n")
        sys.stdout.flush()

    # 1. Live bundle verify-only via trusted_run.py
    r1 = _run_py(BUNDLE_DIR, "trusted_run.py", ["--verify-only"])
    rec("C01_LIVE_VERIFY_ONLY", r1.returncode == 0 and r1.stderr == "", f"rc={r1.returncode} stderr={len(r1.stderr)}B")

    # 2. Live bundle full cold replay + self-tests + bit-exact check
    r2 = _run_py(BUNDLE_DIR, "trusted_run.py", ["--run-tests"])
    rec("C02_LIVE_COLD_REPLAY_BIT_EXACT", r2.returncode == 0 and r2.stderr == "", f"rc={r2.returncode} stderr={len(r2.stderr)}B")

    with tempfile.TemporaryDirectory(prefix="sn2026sqf_v2_tamper_") as td:
        troot = Path(td)

        # 3. Tampered data file rejected
        c3 = _copy_bundle(troot / "c3")
        pv = c3 / "data" / "provenance.json"
        pv.write_text(pv.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        r3 = _run_py(c3, "trusted_run.py", ["--verify-only"])
        rec("C03_TAMPER_DATA_REJECTED", r3.returncode != 0, f"rc={r3.returncode}")

        # 4. Tampered release VERDICT.json rejected
        c4 = _copy_bundle(troot / "c4")
        vd = c4 / "release" / "VERDICT.json"
        vd.write_text(vd.read_text(encoding="utf-8").replace("S . E2 . [PHYS]", "S+ . E2 . [PHYS]"), encoding="utf-8")
        r4 = _run_py(c4, "trusted_run.py", ["--verify-only"])
        rec("C04_TAMPER_RELEASE_REJECTED", r4.returncode != 0, f"rc={r4.returncode}")

        # 5. Tampered Gate V0 receipt (truncated=true) rejected
        c5 = _copy_bundle(troot / "c5")
        g5 = c5 / "data" / "gate_v0_receipts.json"
        obj5 = json.loads(g5.read_text(encoding="utf-8"))
        for item in obj5["receipts"]:
            if item.get("source") == "SkyDex":
                item["truncated"] = True
        g5.write_text(json.dumps(obj5, indent=2), encoding="utf-8")
        r5 = _run_py(c5, "trusted_run.py", ["--verify-only"])
        rec("C05_TAMPER_GATE_V0_REJECTED", r5.returncode != 0, f"rc={r5.returncode}")

        # 6. Tampered README.md rejected (root pin check)
        c6 = _copy_bundle(troot / "c6")
        rm6 = c6 / "README.md"
        rm6.write_text(rm6.read_text(encoding="utf-8") + "\ntampered\n", encoding="utf-8")
        r6 = _run_py(c6, "trusted_run.py", ["--verify-only"])
        rec("C06_TAMPER_README_PIN_REJECTED", r6.returncode != 0, f"rc={r6.returncode}")

        # 7. Tampered verify_tamper.py rejected (root pin check)
        c7 = _copy_bundle(troot / "c7")
        vt7 = c7 / "verify_tamper.py"
        vt7.write_text(vt7.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")
        r7 = _run_py(c7, "trusted_run.py", ["--verify-only"])
        rec("C07_TAMPER_VERIFIER_PIN_REJECTED", r7.returncode != 0, f"rc={r7.returncode}")

        # 8. Unlisted stray root file rejected
        c8 = _copy_bundle(troot / "c8")
        (c8 / "stray_root.txt").write_text("stray", encoding="utf-8")
        r8 = _run_py(c8, "trusted_run.py", ["--verify-only"])
        rec("C08_STRAY_ROOT_FILE_REJECTED", r8.returncode != 0, f"rc={r8.returncode}")

        # 9. Planted stdlib shadow modules (csv.py, gzip.py, hashlib.py) rejected without executing!
        c9 = _copy_bundle(troot / "c9")
        marker9 = troot / "pwned_marker.txt"
        payload9 = f"from pathlib import Path\nPath({str(marker9)!r}).write_text('PWNED')\n"
        for mod in ("csv.py", "gzip.py", "hashlib.py"):
            (c9 / mod).write_text(payload9, encoding="utf-8")
        r9 = _run_py(c9, "trusted_run.py", ["--verify-only"])
        rec("C09_PLANTED_STDLIB_SHADOW_REJECTED", r9.returncode != 0 and (not marker9.exists()), f"rc={r9.returncode} executed={marker9.exists()}")

        # 10. Unlisted stray file inside data/ AND inside release/ rejected
        c10 = _copy_bundle(troot / "c10")
        (c10 / "data" / "stray_data.txt").write_text("stray", encoding="utf-8")
        r10a = _run_py(c10, "trusted_run.py", ["--verify-only"])
        (c10 / "data" / "stray_data.txt").unlink()
        (c10 / "release" / "stray_rel.txt").write_text("stray", encoding="utf-8")
        r10b = _run_py(c10, "trusted_run.py", ["--verify-only"])
        rec("C10_STRAY_DATA_AND_RELEASE_FILE_REJECTED", r10a.returncode != 0 and r10b.returncode != 0, f"rc_data={r10a.returncode} rc_rel={r10b.returncode}")

        # 11. B9 NEW: Unlisted EMPTY directory inside release/ AND release/tables/ rejected!
        c11 = _copy_bundle(troot / "c11")
        (c11 / "release" / "empty_junk").mkdir()
        r11a = _run_py(c11, "trusted_run.py", ["--verify-only"])
        (c11 / "release" / "empty_junk").rmdir()
        (c11 / "release" / "tables" / "empty_sub").mkdir()
        r11b = _run_py(c11, "trusted_run.py", ["--verify-only"])
        rec("C11_EMPTY_SUBDIR_IN_RELEASE_REJECTED", r11a.returncode != 0 and r11b.returncode != 0, f"rc_rel={r11a.returncode} rc_tab={r11b.returncode}")

        # 12. B9 NEW: Unlisted EMPTY directory inside data/ rejected!
        c12 = _copy_bundle(troot / "c12")
        (c12 / "data" / "empty_data_dir").mkdir()
        r12 = _run_py(c12, "trusted_run.py", ["--verify-only"])
        rec("C12_EMPTY_SUBDIR_IN_DATA_REJECTED", r12.returncode != 0, f"rc={r12.returncode}")

        # 13. Unpinned direct runner invocation AND diagnostic flags refused
        r13a = _run_py(BUNDLE_DIR, "reproduce_all.py", ["--verify-only"])
        r13b = _run_py(BUNDLE_DIR, "reproduce_all.py", ["--diagnostic-unpinned"])
        rec("C13_UNPINNED_AND_DIAGNOSTIC_REFUSED", r13a.returncode != 0 and r13b.returncode != 0, f"rc_unpin={r13a.returncode} rc_diag={r13b.returncode}")

        # 14. Crash-safe --rebuild-release in copy + verify-only PASS (zero _staging left!)
        c14 = _copy_bundle(troot / "c14")
        r14a = _run_py(c14, "trusted_run.py", ["--rebuild-release", "--run-tests"])
        r14b = _run_py(c14, "trusted_run.py", ["--verify-only"])
        no_staging = not (c14 / "_staging").exists()
        rec(
            "C14_REBUILD_THEN_VERIFY_IN_COPY",
            r14a.returncode == 0 and r14b.returncode == 0 and r14a.stderr == "" and r14b.stderr == "" and no_staging,
            f"rc_reb={r14a.returncode} rc_ver={r14b.returncode} no_staging={no_staging} stderr={len(r14a.stderr)+len(r14b.stderr)}B",
        )

    n_pass = sum(1 for _, ok, _ in results if ok)
    n_tot = len(results)
    sys.stdout.write(f"TAMPER_SUITE_SUMMARY: {n_pass}/{n_tot} PASS\n")
    return 0 if n_pass == n_tot else 1


if __name__ == "__main__":
    raise SystemExit(main())
