**Independent Scale v1.0 grade: `S . E2 . [PHYS]`, for the broad iron-group emission at day +123.9 (submitted: `S . E2 . [PHYS]`)**

# Opus 5.6 R2 referee report: SN 2026sqf, JWST DD 12789, `bundle_p2_v2`

- Date: 2027-01-01. Auditor: Claude Opus 5.6. Both bundles were treated as read-only.
- All seven SHA-256 pins match. Hashes, sizes and time stamps of every file in `bundle_p2_v1` and `bundle_p2_v2` are identical before and after the audit.

## 1. Result in short

The bundle is certified. All nine R1 blockers are closed in substance, the tamper suite passes 14/14, and the offline replay is bit-exact.

The new iron-group result survived my own tests against rival explanations, using code that does not import the bundle. This is what lifts the grade from `A` to `S`.

Seven statements are still inaccurate (section 6). None changes the main claim, but a dated erratum must go out beside the bundle before publication. The sealed files should not be edited.

## 2. The new iron-group measurement

### 2a. Are the humps really iron-group lines?

The bundle only compares its five lines with a smooth continuum. It contains no rival line model and no test of the line positions. I ran both on 333 spectral bins, with a free continuum and a free scale for each MIRI sub-band.

| Model (degree 4 continuum) | chi2 |
|---|---:|
| Continuum only | 9333 |
| Continuum + broad H I lines | 6716 |
| Continuum + PAH template + H I | 6715 |
| Continuum + 22 free PAH bands + H I | 2690 |
| Continuum + 5 iron-group lines | 3632 |
| **Continuum + 5 iron-group lines + broad H I** | **1871** |

- **Positions.** I repeated the fit with 2000 random sets of five wavelengths. Only 1 of 2000 did as well as the iron-group set, both with and without H I. That one set lies close to known lines: 7.35, 10.52, 11.98, 14.64 and 15.67 um.
- **Velocity.** Shifting all five lines together gives the best fit between 0 and +2000 km/s. Shifts of 6000 km/s or more are much worse.
- **Hydrogen cannot replace them.** Even with a free width and a free common shift, H I alone stays far behind (chi2 of 4134 or more in every setup).
- **The red shoulder has a likely cause.** Adding [Co I] 12.255 um improves the fit by 222, and [Co II] 15.459 um by 507. The bundle names broad Hu-alpha and [Co II] but not [Co I].
- **Limit of this test.** It was designed after the humps had been seen, so it is a check and not a blind discovery test.

### 2b. Line by line

Fluxes are in 10^-14 erg/s/cm^2. My range covers four continuum and sub-band choices, with broad H I included.

| Line | Bundle flux | My range | Loss of fit if removed (scaled chi2) | Judgment |
|---|---:|---:|---:|---|
| [Co III] 11.888 | 4.09 +/- 0.20 | 3.6 to 4.0 | 613 | secure |
| [Co II] 10.521 | 2.57 +/- 0.17 | 2.2 to 3.0 | 135 | secure, [S IV] may contribute |
| [Ni III] 7.349 | 7.60 +/- 0.50 | 4.7 to 5.3 | 87 | present, bundle flux too high |
| [Co III] 16.391 | 1.02 +/- 0.13 | 0.5 to 0.74 | 27 | present, flux uncertain |
| [Ni II] 6.636 | 2.20 +/- 0.23 | 1.8 to 2.3 | 18 | tentative on its own |

- The common width falls from 16,394 km/s to 13,000 to 15,000 km/s once broad H I is included.
- The [Co III] 16.391/11.888 ratio becomes 0.13 to 0.21, against 0.25 in the bundle. Every value stays below the thin limit of 0.3555.
- The bundle's joint fit has chi2 per degree of freedom of about 27. The scaled BIC allows for this, but the text never states it.

### 2c. Cube check

| Map | FWHM (arcsec) | Spatial SNR |
|---|---|---:|
| [Co III] hump, 11.75 to 12.15 um | 0.52 x 0.50 | 27 |
| Supernova continuum, 11.6 um | 0.52 x 0.51 | - |
| Supernova continuum, 13.0 to 13.35 um | 0.54 x 0.53 | - |

- The hump follows the supernova continuum within 6 per cent at every aperture radius I tried. It comes from the supernova and not from the host.
- **The cube is not corrected for the spectral leak.** `S_SPLEAK = COMPLETE` is in the 1D spectrum header only. The ch3-short cube has no such keyword.
- The leak adds about 0.22 mJy in the map window, roughly a tenth of the hump. The conclusion holds, but the wording does not.

### 2d. Cobalt mass

- I recover 0.083 Msun of Co III at 5500 K from the bundle flux. With fluxes of 3.2 to 4.1 the range is 0.065 to 0.083 Msun.
- The expected 56Co for 0.6 Msun of 56Ni is 0.214 Msun, as stated.
- **This gives a stronger argument than the one in the bundle.** Under the same thin LTE assumption, Co III alone already needs at least 0.18 to 0.23 Msun of initial 56Ni. That is well above ordinary core-collapse supernovae and agrees with a thermonuclear origin.
- It does not prove that origin by itself. Energetic stripped-envelope explosions can reach similar nickel masses.

## 3. Closure of the nine R1 blockers

| Blocker | Status | What I checked |
|---|---|---|
| B1 Iron-group lines | **Closed** | Section 2. "Featureless" is gone, the 11.95 um anchor is dropped, [Ni III] is named correctly |
| B2 Dust | **Closed** | The frozen opacities equal the Princeton files exactly. My own grid rejects thin silicate (chi2 7507 and 6993 for 25 points). Opaque silicate (43.5), opaque carbon (40.5) and two-temperature carbon (45.6) are all accepted |
| B3 O I | **Closed** | Called unresolved, with the vacuum control at 1.31685 um and the 2/4 coverage disclosed. The old width, optical depth and density claims are gone |
| B4 H I ladder | **Closed** | 11 lines, 6 variants and both Case B densities. Narrow cores are described correctly, Pf-alpha and Hu-alpha are excluded, reddening is included |
| B5 He I | **Closed** | Statistical and zero-point errors, both equivalent widths, both comparison papers, neutral origin |
| B6 Cube contrasts | **Closed** | Removed from all release texts. They survive only in a code comment that rejects them |
| B7 Gate V0 | **Closed** | Eight sources. I refreshed the main ones, see section 4. One count is inconsistent (section 6) |
| B8 Grade | **Closed** | Same grade in figures, marker, manifests and texts |
| B9 Integrity | **Closed** | Section 5 |

**External dust.** The argument is sound. A shock would need about 37,800 km/s to reach 4.05 x 10^16 cm by day 123.9.

## 4. Prior art refreshed on 2027-01-01

- **No analysis of the DD 12789 spectra was found.** arXiv still lists the same three papers. Crossref and DataCite return only Szalai et al. 2026.
- TNS still lists the same eight AstroNotes. The SkyDex index has zero hits, and none of its 3 open pull requests concerns this object.
- My abstract searches found mid-infrared [Co III] work with JWST for normal and faint Type Ia supernovae, such as SN 2021aefx and SN 2022xkq. They found none for a Type Ia-CSM supernova. This limits the search and does not prove a first.
- Zenodo and OpenAlex returned no readable result list in this round, so I do not count them. I did not query MAST or DJA again, and rely on the receipts and my R1 check there.

## 5. Integrity and replay

| Test | Result |
|---|---|
| `verify_tamper.py` | 14/14, 0 B stderr |
| Network-blocked cold replay | bit-exact for all 13 files, 259 MB peak, 0 network attempts, 0 B stderr |
| Empty folder in `release/`, `release/tables/`, `release/figures/`, `data/`, `data/jwst_spectra/` and the root | all rejected |
| `--rebuild-release` with a shell open in `release/figures/` | refused, old release intact, nothing left behind |
| `--rebuild-release` with `VERDICT.json` held open | refused, old release intact, nothing left behind |
| `--rebuild-release` with nothing in use, then verify | passes, identical release |
| Planted `csv.py`, `hashlib.py`, `subprocess.py`, `pathlib.py`, `numpy.py` under `-I` | rejected, planted code never ran |
| Temporary folder setting honored | yes, resolved inside my scratch folder, no leftovers in the default one |
| `assert` statements, em or en dashes in text files | none |

- In the lock tests and the free rebuild, I reused the outputs of the cold replay to avoid repeating the analysis. The tamper suite also ran the unmodified rebuild in full.
- The standard Python order applies to temporary folders: `TMPDIR` wins over `TEMP` when both are set.

**Figures.** I viewed all four PNG files. They render cleanly and agree with the tables. In Figure 1, the legend covers the top of the 7.4 um peak and the label `tau9.7>=200` needs the erratum below.

## 6. Required erratum, to publish beside the bundle

1. **Cobalt mass.** `REPORT.md` says 0.084 Msun is "matching" the expected 0.21 Msun. It is 2.6 times lower. Use "compared to", as `README.md` and `VERDICT.json` already do.
2. **Silicate optical depth.** "tau_9.7 >= 200" is the edge of the allowed fit range and not a measured limit. Opaque silicate is acceptable from about 50 to 60 upward. This affects `README.md`, `REPORT.md`, `VERDICT.json` and Figure 1.
3. **Spectral leak.** State that the correction applies to the 1D spectrum. The cube is uncorrected, with about 0.22 mJy of leak in the map window.
4. **Line fluxes.** State that the errors are statistical only. With broad H I included, [Ni III] is about 4.7 to 5.3, [Co III] 16.391 is about 0.5 to 0.74, and the width is 13,000 to 15,000 km/s. Call [Ni II] 6.636 tentative.
5. **Temperature.** The bundle ratio of 0.25 corresponds to about 2470 K in thin LTE and not 5500 K. The mass changes by less than 10 per cent, so this only needs a sentence.
6. **Open pull requests.** `README.md` and `REPORT.md` say 4 in total. The receipt says 3.
7. **H I 16.21 um row.** Its "total" columns hold the narrow flux only. The value of 0.027 must not be read as suppression.

**Wording rules for publication**

- Write "iron-group emission consistent with a thermonuclear core". Do not write that the lines prove or confirm the explosion type.
- Do not write "first" without the limits of the search.
- Keep the credit to the DD 12789 team, who designed the program for this test.
- Keep the He I origin open.

## 7. Grade

- **Why `S`.** The bundle gives a measured mid-infrared iron-group baseline for the closest known Type Ia-CSM supernova. It makes a dated prediction possible: 56Co should drop by at least 2.45 times by the approved second epoch, from 2027-02-15. That meets the `S` requirement of an identifiable effect on a prediction or an extreme case.
- **Why not `S+`.** Others established the object, its class and its progenitor, and the JWST team planned this measurement. No new archetype is shown.
- **Why `E2`.** The lines appear in four MIRI sub-bands, on two detectors and in separate exposures. The cube check, the rival models, the position test and the replay all hold. The rival models and the position test come from this audit, as the scale allows when they are documented.
- **Why not higher.** There is one epoch and one research effort. `E3` needs another team, and the second epoch is the natural physical test.
- **Scope.** `S` covers the iron-group emission only. The dust, He I, O I and H I results remain `A . E2 . [PHYS]`, as in R1.

VERDICT: OPUS_CERTIFIED_P2_EUREKA
