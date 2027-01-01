# SN 2026sqf (JWST Cycle 5 DD 12789, `bundle_p2_v2`): Thermonuclear Iron-Group Core, Real-Opacity Dust Shell & CSM Tomography at Day +123.9

- **Bundle ID:** `w13_2d_jwst_sn2026sqf_iron_group_csm_dust_v2` (`v2.0.0`, immutable upgrade closing all 9 Opus 5.6 R1 blockers)
- **Target & Host:** `SN 2026sqf` (`RA = 159.69983 deg`, `Dec = +53.50946 deg`) in `NGC 3310` (`z = 0.00331`, `d = 18.5 Mpc`)
- **Observing Epoch & Phase:** `2026-11-07` (`MJD 61351.60`), **phase `+123.9` days** after the explosion midpoint `MJD 61227.70` (`Suresh+2026`, `arXiv:2612.35463`)
- **JWST Program Credit:** Cycle 5 Director Discretionary `DD 12789` (PI Wynn Vicente Jacobson-Galan, California Institute of Technology; *Once in a Century: The First Panchromatic Picture of the Closest Type Ia-CSM Supernova*), designed explicitly to test `Fe/Co/Ni` iron-group emission, dust formation, and CSM properties across Epoch 1 (`Obs 1 & 2`, `2026-11-07`) and approved Epoch 2 (`Obs 3 & 4`, `>= 2027-02-15`), paired with contemporaneous `HST 18475` (`STIS`, `2026-11-07`).
- **Assigned Scale v1.0 Grade:** **`S . E2 . [PHYS]`** (resting specifically on the newly quantified 5-line thermonuclear iron-group core measurement, 3D `s3d` PSF verification of `[Co III] 11.888 um`, and real Laor & Draine 1993 dust opacity modeling alongside the verified `He I` / `O I` / `H I` CSM tomography).
- **Gate V0 Status:** CLEARED across `8` live sources (`62,386`-file untruncated `dexes-org/skydex` clone with `0` open PRs on `SN 2026sqf` out of `4` total, `SkyDex_llms_txt`, `arXiv`, `Crossref` returning `Szalai+2026` `doi:10.1051/0004-6361/202662558`, `TNS` with all 8 AstroNotes explicitly crediting `AN 2026-277` Uno+ day 74 hot dust & `AN 2026-275` Margutti+ Chandra `N_H ~ 2e23 cm^-2`, all-cycle `MAST_CAOM_AllCycles_JWST_HST` listing `PID 3295`, `PID 9246`, `DD 12789` Obs 1-4, and `HST 18475`, `STScI_Program_12789`, and `DJA_v4p6_S3`). Also credits `Fermi-LAT ~3.7 sigma` gamma-ray evidence if confirmed (`arXiv:2612.18947`). ZERO prior publications analyze `DD 12789` JWST spectroscopy.

## Headline Quantitative Results (v2)

1. **Five Broad Thermonuclear Iron-Group Lines (`[Ni II] 6.636`, `[Ni III] 7.349`, `[Co II] 10.521`, `[Co III] 11.888`, `[Co III] 16.391 um`):**
   - Joint smooth-continuum + 5-line fit improves `chi2` from `71978` to `16049` (`Delta BIC_scaled = +2028`, common `FWHM = 16,394 km/s`), while 3 clean continuum controls (`8.1`, `9.7`, `14.2 um`) remain flat (`<= 0.14 mJy`).
   - Flagship **`[Co III] 11.888 um`** peaks at `2.79 +/- 0.14 mJy` (`F = 4.09 +/- 0.20 x 10^-14 erg/s/cm^2`), is confirmed as an **unresolved SN point source** in 3D `ch3-short s3d` (`SNR_sp = 28.3`, `FWHM = 0.53" x 0.50"` vs `~0.52"` PSF; spectral leak correction `COMPLETE`), gives **`[Co III] 16.391 / 11.888 = 0.25`** (below the exact NIST `0.3555` optically thin ceiling), and implies an order-of-magnitude thin LTE mass **`M(Co III) ~ 0.084 M_sun`** at `5500 K` (`0.083-0.086 M_sun` across `3500-8000 K`, NIST ASD `A+` `A_10 = 2.01e-2 s^-1`) compared to `0.214 M_sun` surviving `56Co` for `0.6 M_sun` initial `56Ni`. Honest caveat: a free local fit centers the hump at `12.03 um`, indicating red-side blending requiring full radiative-transfer modeling; `[Ni III] 7.349` blends with broad `Pf-alpha 7.460` / `Hu-beta`, `[Co II] 10.521` may include `[S IV] 10.511`, and `[Co III] 16.391` sits near narrow `H I 16.209`.
2. **Real Tabulated Laor & Draine (1993) Dust Opacities (`25` Clean Windows Free of `H I` & Iron-Group Humps):**
   - Optically thin `a = 0.1 um` silicate is rejected overwhelmingly (`1T chi2 = 7343`, `2T chi2 = 6657`; thin `9.7 um` silicate `< 12%` at 2-sigma scaled / `< 16%` at 3-sigma scaled).
   - **Composition is NOT uniquely determined:** opaque silicate (`tau_9.7 >= 200`, `chi2 = 40.2`), opaque amorphous carbon (`tau_9.7 = 5.0`, `chi2 = 32.2`), and 2T thin carbon (`chi2 = 34.6`) all fit acceptably.
   - `R_bb = 4.05 x 10^16 cm` exceeds a `10,000 km/s` shock radius at day `+123.9` (`1.07 x 10^16 cm`), locating the luminous dust (`L_IR = 9.0 x 10^41 erg/s`; optically thin lower limit `M_dust > 1.52 x 10^-3 M_sun`) in pre-existing external CSM (inside the outer shell of `Suresh+2026`).
3. **`He I 1.0833 um` P-Cygni Outflow & Unresolved `O I 1.1290 um` Bowen Line:**
   - `He I` trough at `v_abs = -227.7 +/- 15.1 (stat) +/- 15.7 (G140H zero-point sys) km/s` (`-247.1 km/s` vs local `G140H` narrow lines; blue edge `-530 km/s`; `42.2%` depth; `EW = 3.6 A` direct below continuum vs `8.7 A` RT model; `Delta BIC_scaled = +5091`), reproduced across all 4 Epoch-1 `_cal` exposures (`43.7 +/- 1.1%`, `0/42` trough DNU). Comparable to `SN 2005gj` (`120-295 km/s`, `Trundle+2008`, `arXiv:0804.2392`) and faster than the `< 50 km/s` early wind in `Suresh+2026`.
   - `O I 1.1290 um` (`FWHM_obs = 135 km/s`) is **unresolved** against STScI `G140H` `R = 2158` (`139 km/s`); vacuum control `O I 1.31685 um` (`2/4` `S200A2` exposures; `S200A1` gap `1.299-1.333 um`) gives `F(1.1290)/F(1.31685) > 26:1` (3-sigma), qualitatively supporting Ly-beta Bowen pumping in optically thick `H-alpha` gas.
4. **11-Transition `H I` Ladder (`1.28-16.21 um`) & Reddening Proof:**
   - Clean same-grating NIRSpec broad/total ratios stay `< 1` across 6 window/wing variants and BOTH `n = 10^4` and `n = 10^10 cm^-3` Case B (`Pa-a/Br-g = 0.39x [0.31-0.55]` at `10^4`, `0.51x [0.40-0.71]` at `10^10`; `Br-a/Pf-g = 0.40x / 0.57x`; `Br-a/Pf-b = 0.44x / 0.56x`), whereas narrow cores show NO `Pa-alpha` suppression (`1.03x`). Published `E(B-V) <= 0.04` shifts these ratios by `<= 0.5%` (`x0.995-1.001`). Narrow `H I 10-8` at `16.209 um` is `1.87 +/- 0.33 mJy`. Contaminated `Pf-alpha` and `Hu-alpha` totals are excluded from optical-depth proof.

## Mandatory Isolated Replay & Tamper Verification Commands

**SECURITY REQUIREMENT: Python isolated mode (`-I`) is MANDATORY for safe execution** so planted standard-library shadow modules (e.g., `hashlib.py`, `csv.py`, `gzip.py`) in the working directory or bundle root can NEVER execute before pin verification.

Exact verified software environment:
- `Python 3.12.0`
- `numpy 2.3.5`
- `scipy 1.18.0`
- `astropy 8.0.3`
- `matplotlib 3.10.8`

Run offline verification, full cold replay, or the 14-check tamper suite from the repository root (single-threaded BLAS/OpenMP, peak RAM `<= 0.26 GB`, `0 B` stderr):

```powershell
$env:OPENBLAS_NUM_THREADS='1'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; $env:PYTHONHASHSEED='0'
# 1. Read-only manifest + hygiene + pin check (< 2 s):
.\.venv\Scripts\python.exe -I -O -B -W error::RuntimeWarning results\wave13_overnight_splus\w13_2d_jwst_round4\bundle_p2_v2\trusted_run.py --verify-only
# 2. Full offline cold replay + self-tests + byte-for-byte match (~50 s):
.\.venv\Scripts\python.exe -I -O -B -W error::RuntimeWarning results\wave13_overnight_splus\w13_2d_jwst_round4\bundle_p2_v2\trusted_run.py --run-tests
# 3. 14-check isolated adversarial tamper suite (honors TEMP, zero bundle mutation):
.\.venv\Scripts\python.exe -I -O -B -W error::RuntimeWarning results\wave13_overnight_splus\w13_2d_jwst_round4\bundle_p2_v2\verify_tamper.py
```

## Bundle Inventory (`23` Frozen Inputs, `13` Deterministic Release Outputs)

- **Root (`7` pinned files):** `trusted_run.py`, `reproduce_all.py`, `p2_harness.py`, `INPUT_MANIFEST_SHA256.json`, `MANIFEST_SHA256.json`, `README.md`, `verify_tamper.py`.
- **`data/` (`23` files):** `20` frozen JWST `DD 12789` `.fits.gz` files (`NIRSpec G140H/G235H/G395H` + `G140H _cal`/`_s2d` + `G395H _s2d` + `12` `MIRI MRS x1d` + `ch1-long` & `ch3-short s3d`), `draine_ld93_opacities.json` (Laor & Draine 1993), `gate_v0_receipts.json` (`8` live sources), `provenance.json`.
- **`release/` (`13` files):** `VERDICT.json`, `REPORT.md`, `analysis_master.json`, `RELEASE_COMPLETE.json`, `5` CSV tables (`tables/`), and `4` diagnostic PNG figures (`figures/`).
