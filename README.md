# SN 2026sqf (NGC 3310, JWST Cycle 5 DD 12789): Broad Mid-Infrared Iron-Group Emission Consistent with a Thermonuclear Core, Dust Opacity & CSM Tomography at Day +123.9

- **Priority Lock:** `#68` (`2027-01-01`)
- **Author:** David Jimenez Alba (`@noemascope`, ORCID `0009-0007-2264-3540`)
- **Certified Scale v1.0 Grade:** **`S . E2 . [PHYS]`** for the broad iron-group emission at day `+123.9`; dust, `He I`, `O I`, and `H I` components remain **`A . E2 . [PHYS]`** (audited by Claude Opus 5.6 `xhigh` across R1-R2 -> **`VERDICT: OPUS_CERTIFIED_P2_EUREKA`**; `14/14` isolated tamper PASS; `13/13` bit-exact network-blocked cold replay, `259 MB` peak RAM, `0 B` stderr).
- **Important:** Read `ERRATUM_2027-01-01.md` alongside the immutable sealed `bundle_p2_v2/` archive (all 7 Opus R2 Section 6 erratum items are preserved verbatim without editing any sealed file).
- **JWST Program Credit:** Cycle 5 Director's Discretionary program **`DD 12789`** (**PI: Wynn Vicente Jacobson-Galan**, California Institute of Technology; *Once in a Century: The First Panchromatic Picture of the Closest Type Ia-CSM Supernova*), explicitly designed for this iron-group, dust, and CSM test across Epoch 1 (`2026-11-07`) and approved Epoch 2 (`>= 2027-02-15`).
- **Permanent Zenodo DOI:** `[10.5281/zenodo.25857197](https://doi.org/10.5281/zenodo.25857197)`
- **GitHub Release (`v1.0.0`):** `https://github.com/Belzedar94/sn-2026sqf-jwst-dd12789-iron-group-core/releases/tag/v1.0.0`
- **Target & Phase:** `SN 2026sqf` (`RA = 159.69983 deg`, `Dec = +53.50946 deg`) in `NGC 3310` (`z = 0.00331`, `d = 18.5 Mpc`), Epoch 1 `2026-11-07` (`MJD 61351.60`, day `+123.9` after `MJD 61227.70`, `Suresh+2026`).

## Certified Key Results (Incorporating `ERRATUM_2027-01-01.md`)

1. **Broad Mid-Infrared Iron-Group Emission Consistent with a Thermonuclear Core (`S . E2 . [PHYS]`):**
   - Across four MIRI MRS sub-bands and two detectors, broad iron-group emission at `[Co III] 11.888 um` (secure, `3.6-4.0 x 10^-14 erg/s/cm^2` with broad `H I` across continuum choices; `4.09 +/- 0.20` stat in bundle), `[Co II] 10.521 um` (secure, `2.2-3.0`, `[S IV]` may contribute), `[Ni III] 7.349 um` (present, `4.7-5.3` with broad `H I`; `7.60` unblended in bundle), `[Co III] 16.391 um` (present, `0.50-0.74` with broad `H I`; `1.02` in bundle), and tentative `[Ni II] 6.636 um` (`1.8-2.3`) overwhelmingly beats smooth continuum, broad `H I` alone, and even 22 free PAH bands + `H I` (independent Opus R2 333-bin check: `chi2 = 1871` vs `9333` continuum, `6716` broad `H I`, `2690` 22 PAHs + `H I`; only `1/2000` random 5-wavelength sets match). Common width is `13,000-15,000 km/s` with broad `H I` (`16,394 km/s` without).
   - **3D Point-Source Localization:** In 3D `ch3-short s3d`, the `11.75-12.15 um` `[Co III]` hump is an unresolved supernova point source (`FWHM 0.52-0.53" x 0.50"`, spatial `SNR = 27-28`, matching the `11.6` and `13.0-13.35 um` continuum within `6%`; note per Erratum #3 that `S_SPLEAK = COMPLETE` applies to the 1D spectrum, while the 3D cube is uncorrected with `~0.22 mJy` leak, ~10% of the hump).
   - **Thin LTE Mass & Dated Prospective Epoch-2 Prediction:** The `[Co III] 16.391/11.888` ratio (`0.13-0.21` with broad `H I`; `0.25` in bundle, corresponding to `~2470 K` thin LTE per Erratum #5) stays below the NIST optically thin ceiling (`0.3555`). Thin LTE yields **`M(Co III) = 0.065-0.083 M_sun`** (`0.084 M_sun` in bundle, `2.6x` lower than the `0.214 M_sun` total `56Co` expected for `0.6 M_sun` initial `56Ni`, per Erratum #1), requiring **`>= 0.18-0.23 M_sun`** of initial `56Ni` from `Co III` alone, consistent with a thermonuclear core (without standalone proof against energetic stripped-envelope channels). **Dated prediction:** radioactive decay of `56Co` (`tau = 111.4 d`) should reduce `[Co III]` by **at least `2.45x`** by approved Epoch 2 (`DD 12789 Obs 3-4`, `>= 2027-02-15`).
2. **Real-Opacity External Dust Shell & CSM Tomography (`A . E2 . [PHYS]`):**
   - Tabulated Princeton Laor & Draine (1993) opacities across `25` clean windows decisively reject optically thin `a = 0.1 um` silicate (`1T chi2 = 7343`, `2T chi2 = 6657`; thin `9.7 um` silicate `< 12%` at 2-sigma scaled). Composition remains undetermined: opaque silicate (acceptable from `tau_9.7 ~ 50-60` upward per Erratum #2), opaque amorphous carbon (`chi2 = 32.2`), and 2T thin carbon (`chi2 = 34.6`) all fit. `R_bb = 4.05 x 10^16 cm` exceeds a `10,000 km/s` shock radius (`1.07 x 10^16 cm`, requiring `~37,800 km/s`), placing the luminous dust (`L_IR = 9.0 x 10^41 erg/s`, optically thin lower limit `M_dust > 1.52 x 10^-3 M_sun`) in pre-existing external CSM.
   - `He I 1.0833 um` P-Cygni trough at `v_abs = -227.7 +/- 15.1 (stat) +/- 15.7 (sys) km/s` (`42.2%` depth, all 4 `G140H _cal` exposures, `0/42` trough DNU), faster than the early `< 50 km/s` wind (`Suresh+2026`) and comparable to `SN 2005gj` (`Trundle+2008`), with physical origin kept open. Unresolved `O I 1.1290 um` (`135 km/s` vs `139 km/s` LSF) with `F(1.1290)/F(1.31685) > 26:1` (3-sigma, `2/4` `S200A2` exposures). Same-grating `H I` broad ratios stay suppressed across 6 variants and both `n = 10^4` and `10^10 cm^-3` Case B (`E(B-V) <= 0.04` shifts ratios `<= 0.5%`), while narrow cores show no `Pa-alpha` suppression (`1.03x`; per Erratum #7 the `16.209 um` table row holds narrow flux only).

## Sealed `bundle_p2_v2/` SHA-256 Pins (Unmodified)

- `trusted_run.py`: `7a209faab6c3acf218faacd5bb76f464eeac762287364e03fd432135d7ec5703`
- `reproduce_all.py`: `3f54ceb539e2db9807e0882a695ee97f775d97c8a65dbbb32fd943fd39c3de06`
- `verify_tamper.py`: `4f1baeaa4bab9ffc4da10c78c688a8e572b525eff74c55663fe23dd955f63b20`
- `INPUT_MANIFEST_SHA256.json`: `dbc52bef304142e9c18014bc80798c0213e0e83e3c631c30e1db4a9bf32db4ed`
- `MANIFEST_SHA256.json`: `d587037a73ff22d39012b4979402fbdf480eb2a14997ff60438c3c851629bbba`

## Quick Certified Offline Reproduction

```powershell
cd bundle_p2_v2
$env:OPENBLAS_NUM_THREADS='1'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:PYTHONHASHSEED='0'
python -I -O -B -W error::RuntimeWarning trusted_run.py --run-tests
python -I -O -B -W error::RuntimeWarning verify_tamper.py
```
