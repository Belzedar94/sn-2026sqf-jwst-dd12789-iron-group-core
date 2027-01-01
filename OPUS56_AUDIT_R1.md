**Independent Scale v1.0 grade: `A . E2 . [PHYS]`, for the measurements only (submitted: `S+ . E2 . [PHYS]`)**

# Opus 5.6 R1 referee report: SN 2026sqf, JWST DD 12789, `bundle_p2_v1`

- Date: 2027-01-01. Auditor: Claude Opus 5.6. Bundle treated as read-only.
- All seven SHA-256 pins match. Hashes of every bundle file before and after the audit are identical.
- The JWST spectra were taken on 2026-11-07, which is +123.9 days after the explosion midpoint of Suresh et al. (MJD 61227.70). The bundle never states this phase.

## 1. Result in short

The main line measurements are real. I recovered them from the raw files with my own code, the replay is bit-exact, and I found no earlier analysis of the DD 12789 spectra.

The bundle cannot be certified, because several headline statements are wrong or go past the data:

1. **The spectrum is not featureless.** It contains broad humps at the wavelengths of [Ni II], [Ni III], [Co II] and [Co III]. The bundle put a "line-free" continuum anchor on top of [Co III] 11.888 um and lists iron-group emission as a future prediction.
2. **"Carbonaceous" is not demonstrated.** No carbon opacity is used anywhere. Very opaque silicate remains possible.
3. **The O I line is not resolved.** The quoted 76 km/s comes from a wrong instrument resolution.
4. **The ladder text contradicts its own table.** It stops at 12.37 um, not 16.21 um, and the "every transition" statements are false.
5. **Key context is missing.** This includes the 50 km/s wind in the cited paper, SN 2005gj, eight TNS AstroNotes, and the second epoch already approved in this same program.

## 2. Raw data audit (20 FITS files, no bundle code imported)

### 2a. He I 1.0833 um: the trough holds, the interpretation does not

| Quantity | Bundle | My measurement |
|---|---:|---:|
| Depth below continuum, combined spectrum | 42.2% | 42.2% |
| Depth in the 4 `_cal` exposures | 43.7 +/- 1.1% | 43.2, 42.6, 44.6, 45.8% |
| Flagged pixels in the trough | 0/42 | 0/42 |
| Exposure 2 bad pixel on the emission peak | +85 km/s | +81 km/s |
| `v_abs` | -225 +/- 15 km/s | -211 to -220 km/s over 12 model variants |
| Blue edge at 10% of peak depth (model value) | -551 km/s | -524 to -544 km/s |
| Equivalent width | 8.5 +/- 0.7 A | 7.4 to 8.0 A in models, 3.6 A measured directly below the continuum |

- **Pa-gamma blending is not a problem.** Pa-gamma lies at +2985 km/s. Including it, changing the wing shape, the instrument width or the covering geometry moves `v_abs` by less than 10 km/s.
- **Velocity frame.** `v_abs` is measured against z = 0.00331, not against the local gas. The narrow H I and O I lines in G140H sit at +13 to +21 km/s, but at about +3 km/s in G235H and -4 km/s in G395H. The G140H offset is therefore mostly a wavelength zero point of about +16 km/s. Local gas and the host redshift agree within about 5 km/s, so host rotation does not threaten the claim. Against the local G140H lines, the bundle value becomes about -241 km/s. The bundle gives no such systematic error.
- **The equivalent width depends on the model** by about a factor of two. The quoted +/- 0.7 A is the bootstrap scatter only.
- **The velocity is not new for this class.** Trundle et al. 2008 (arXiv:0804.2392) measured narrow P-Cygni edges of 120 to 295 km/s in the Type Ia-CSM SN 2005gj and already noted that these exceed AGB winds. This is not cited.
- **The cited progenitor paper points to a slower wind.** Suresh et al. (arXiv:2612.35463) adopt 50 km/s because the narrow He I in early spectra has FWHM below 50 km/s. The bundle compares only with 10 to 25 km/s and omits this number. A trough at -225 km/s by day 124 needs a discussion of acceleration or of a second gas component.
- `VERDICT.json` says the outflow is "supporting common-envelope / binary mass ejection". The README says it "directly tests" the debate. The bundle's own caveat says it could be either. The first wording must go.

### 2b. O I 1.1290 um: line and null hold, width and density do not

- The line is present in all four exposures: 1313 +/- 52, 1343 +/- 36, 1339 +/- 35 and 737 +/- 41 mJy km/s. The fourth value is low because 2 of its 12 core pixels are flagged.
- The line is clean. I found no Pa-gamma or [Fe II] blend, and O I 8446 is outside the spectral range.
- **The control line is covered by only 2 of 4 exposures.** In S200A1, the detector gap runs from 1.299 to 1.333 um (rest). Both S200A2 exposures have clean pixels (0/15 flagged) and give -9 +/- 38 and +7 +/- 32 mJy km/s. The null is real. From the raw exposures alone I get a ratio above about 20:1. The bundle's 31:1 from the combined spectrum is plausible. The gap is not disclosed.
- **The control wavelength is an air value.** O I lies at 1.31685 um in vacuum, and NIRSpec wavelengths are in vacuum. The bundle uses 1.31650 um, an 80 km/s offset. The null survives.
- **The line is unresolved.** The bundle subtracts a 111 km/s instrument width (R = 2700). The STScI G140H curve gives R = 2158 at this wavelength, or 139 km/s. The observed width is 124 km/s in my fit and 135 km/s in the bundle. The line spans 1.95 pixels, like the narrow H I cores in the same grating (1.85 to 2.3 pixels). "Deconvolved ~76 km/s" must be removed.
- **"Proving tau(H-alpha) >> 10^3 and n_H > 10^9 cm^-3" has no calculation behind it** in any bundle file. The ratio supports Ly-beta pumping and optically thick H-alpha in a qualitative way only.

### 2c. H I ladder: broad-line suppression is real, several statements are false

**Case B values.** I checked the bundle numbers against the Storey and Hummer 1995 tables. At T = 10^4 K and n = 10^4 cm^-3 they agree within about 10 per cent.

**Reddening cannot explain the result.** Dust does push Pa-alpha/Br-gamma down, the same direction as self-absorption, so the question was fair. The size is far too small:

| Ratio | Effect of E(B-V) = 0.04 | E(B-V) needed to fake the result |
|---|---:|---:|
| Pa-alpha/Br-gamma = 0.39x | x0.997 | 10.9 |
| Br-alpha/Pf-gamma = 0.40x | x1.001 (wrong direction) | impossible |
| Br-alpha/Pf-beta = 0.44x | x0.999 | 33.9 |
| Hu-alpha/Pa-beta = 0.05x | x1.031 (wrong direction) | impossible |

The published host limit is E(B-V) < 0.017 and the Milky Way value is 0.022. The bundle never mentions reddening and should include this argument.

**Problems:**

- **No uncertainties.** The broad fluxes depend strongly on the fit window and wing shape. Six reasonable choices give these ranges:

| Ratio to Case B | Total, n = 10^4 | Total, n = 10^10 | Narrow core, n = 10^4 |
|---|---:|---:|---:|
| Pa-alpha/Br-gamma | 0.25 to 0.58 | 0.32 to 0.76 | 0.96 to 1.07 |
| Br-alpha/Pf-gamma | 0.16 to 0.50 | 0.24 to 0.71 | 0.68 to 0.78 |
| Br-alpha/Pf-beta | 0.14 to 0.56 | 0.16 to 0.68 | 0.78 to 0.83 |

- **The reference density contradicts the claim.** The bundle argues for n > 10^9 cm^-3 but compares with Case B at 10^4. At 10^10, part of the "suppression" disappears. The broad lines still stay below 1.
- **The narrow cores show no Pa-alpha suppression.** The bundle's own table gives 0.93x for Pa-alpha and 0.90x for Br-gamma. The effect belongs to the broad component only.
- **"EVERY Delta n = 1 transition is suppressed relative to Delta n >= 2" is false.** H I 10-7 has Delta n = 3 and sits at 0.26x, below Pa-alpha, Br-alpha and Pf-alpha.
- **"Every transition" on symmetric Lorentzian wings is false.** The table gives blue/red ratios from 0.55 to 1.23. The Lorentzian is not preferred for Pf-beta (+0.2) or H I 10-7 (-2.9).
- **"1.28 to 16.21 um" is false.** The ten rows end at 12.37 um. The 16.21 um line is drawn in Figure 1 and never measured. My own fit gives a narrow peak of 1.70 +/- 0.35 mJy.
- **Pf-alpha and Hu-alpha totals are contaminated.** The 8760 km/s "Pf-alpha" component carries 94% of its flux and is mostly the [Ni III] hump. Hu-alpha sits on the red side of the [Co III] hump. Neither total can be used for optical depth.

### 2d. Dust: the spectrum is not featureless, and carbon is not shown

**The missed iron-group lines.** I compared the flux with a straight line through clean continuum on both sides:

| Feature | Excess over chord | Significance |
|---|---:|---:|
| [Ni II] 6.636 um | +0.67 mJy (+2.7%) | 20 |
| [Ni III] 7.349 um (blended with Pf-alpha) | +3.31 mJy (+14.2%) | 63 |
| [Co II] 10.521 um (may include [S IV] 10.511) | +1.21 mJy (+7.7%) | 35 |
| **[Co III] 11.888 um** | **+2.35 mJy (+18.0%)** | **57** |
| [Co III] 16.391 um (close to H I 16.21) | +1.17 mJy (+14.4%) | 27 |
| Controls at 8.1, 9.7 and 14.2 um | -0.11, -0.01, -0.03 mJy | 2 or less |

Significance is statistical only, from the bin-to-bin scatter.

- A joint fit with a free smooth continuum improves chi2 from 14484 to 1990 for 604 bins. It gives a common FWHM near 15,000 km/s and a [Co III] 11.888 peak of 3.05 +/- 0.06 mJy.
- The 16.391/11.888 flux ratio is 0.29, below the optically thin maximum of 0.355.
- A simple thin estimate gives about 0.09 Msun of Co III. Total cobalt expected at this phase for 0.6 Msun of 56Ni is 0.21 Msun. The order of magnitude fits a thermonuclear supernova.
- **It is not the known 12.2 um spectral leak.** The pipeline leak correction is marked COMPLETE, and the hump is too strong and centered too far blue.
- **It is not the host galaxy.** In the cube, the hump is a point source on the supernova: spatial SNR 56, FWHM 0.49 x 0.48 arcsec, expected PSF about 0.52 arcsec.
- I rate the cobalt and nickel identification as `E1` until the authors run their own full audit. A free local fit centers the 11.9 um hump at 11.98 um, so blending on its red side still has to be modeled.
- The bundle caveat calls 7.349 um "[Ni II]". It is [Ni III]. The [Ni II] line is at 6.636 um.
- The false anchor at 11.95 um alone supplies 33.6 of the bundle's chi2 of 62.8. Without it, the bundle's silicate test gets stronger, from +43.9 to +77.3.

**Real opacities.** I used Draine astronomical silicate and graphite (Laor and Draine 1993) plus a lambda^-1.2 amorphous carbon law, on 24 windows free of H I and iron-group humps:

| Model | chi2 (24 points) | Note |
|---|---:|---|
| Modified blackbody, beta = 0.2, 925 K | 21.6 | same kind of model as the bundle |
| Optically thin silicate, one temperature | 6210 | rejected overwhelmingly |
| Optically thin silicate, two temperatures | 5953 | rejected overwhelmingly |
| Opaque silicate, tau(9.7) of about 32 to 40 or more | 35.1 | not firmly excluded |
| Optically thin amorphous carbon, one temperature | 311 | **rejected** |
| Optically thin graphite, one temperature | 132 | **rejected** |
| Amorphous carbon, tau(9.7) = 5 | 25.1 | accepted |
| Optically thin carbon, 300 K + 700 K | 30.0 | accepted |

- **What is proven:** there is no optically thin silicate feature. In a thin carbon mix, silicate supplies less than about 10% of the 9.7 um flux. This is stronger than the bundle's test with a hand-made Gaussian.
- **What is not proven:** carbon composition. "D2_CarbonModBB" is a blackbody with a free slope. Its beta of 0.17 is far from thin carbon (about 1 to 1.3) and points to opaque dust or a range of temperatures.
- The optical-depth caveat is honest, but the title, the verdict class, the headline and two figure titles ignore it.
- **The dust mass is not a measurement.** It uses the optically thin formula on a near-blackbody, so it reduces to about pi R_bb^2 / kappa. It is at best a lower limit. An opaque shell would hold several times more.
- **The radius does not "match".** R_bb = 4.1 x 10^16 cm is called a match to the "~10^16 cm inner dust shell". Suresh et al. put the inner edge near 1.3 x 10^15 cm and the outer shell from about 10^16 cm. The value falls inside the outer shell, no more.
- **Wing symmetry does not "prove" external dust.** A better argument exists. A shock at 10,000 km/s reaches about 1.1 x 10^16 cm by day 124, well inside R_bb.

**Stitching.** Steps between neighboring MIRI sub-bands used in the fit are 0.954 to 1.026. They are smaller than the humps and do not create them. Above 20.6 um the steps become large (0.72 and 0.40), and the bundle correctly avoids that range.

**Cubes.** The 7.05 um dust is a point source (FWHM 0.28 x 0.35 arcsec, expected PSF about 0.34). The contrasts "1085x" for Pf-alpha and "448x" for Hu-alpha are not meaningful, because they divide by annulus levels close to zero (0.60 and 0.34 MJy/sr, with pixel scatter of 12.6 and 4.1). The statement "50-130x lower contrast" falls with them. The spatial SNR values may stay.

## 3. Gate V0: no collision, but incomplete

**No earlier analysis of the DD 12789 spectra was found.** I checked:

- arXiv: object name in three spellings, NGC 3310, topic and team searches, plus the HE and SR listings of 24 to 31 December 2026. The full author listing of the PI shows only the Suresh et al. progenitor paper on this object.
- Crossref, DataCite, Zenodo, OpenAlex and TNS.
- MAST mission search and CAOM.
- DJA v4.6: 99,478 rows, zero within about 0.2 degrees.
- A full `dexes-org/skydex` clone at commit `0743b0c6`, 62,204 files. The only hit is one row of the Chandra control table, which lists SN 2026sqf as a vetoed known source. It is not a collision. The recent pull requests I listed show none on this object.

**What is missing or wrong:**

- **TNS was never checked.** It lists eight AstroNotes on this object. Two matter directly. AstroNote 2026-277 (Uno et al., day 74) already reports luminous red infrared emission that "may be indicative of hot dust" and asks for infrared spectroscopy. AstroNote 2026-275 (Margutti et al.) gives a dense column of about 2 x 10^23 cm^-2 from Chandra.
- **The second epoch already exists in the approved program.** Observations 3 and 4 of DD 12789 repeat NIRSpec and MIRI at least 100 days after the first, so from 2027-02-15. The bundle presents a second epoch at "+1 to 2 years" as its own prediction. HST program 18475 (same PI) also observed on 2026-11-07.
- **Goals of the JWST team are not credited.** The public abstract lists Fe, Co and Ni lines, dust formation and the circumstellar environment.
- **The MAST receipt misses PID 9246.** This is the NIRCam imaging taken four months before the explosion and used by Suresh et al. The receipt lists only 12789 and 3295.
- **The Crossref receipt says zero hits.** A plain search for `2026sqf` returns the published Szalai et al. paper (doi:10.1051/0004-6361/202662558).
- **Open pull requests disagree.** The README says 0, the receipt says 3. If 0 means "none on this object", say so.
- **The Fermi result is overstated.** The README calls it a "detection". The paper reports evidence at about 3.7 sigma after trials and says "if confirmed".

## 4. Figures and text consistency

I viewed all four PNG files. They render cleanly and their numbers match the tables.

- Figure 1 shows the missed humps clearly. Its legend "Line-free continuum anchors" and both "carbonaceous" titles are wrong.
- Figure 2 repeats the 76 km/s width and the unsupported density.
- Figure 3 says symmetric wings "prove external dust".
- Figure 4 is correct, apart from calling four exposures of one visit "independent" without saying they are one epoch.

Numbers agree between `REPORT.md`, `VERDICT.json`, `README.md` and the CSV files. The opening comment of `reproduce_all.py` still carries old values: blue edge -450 km/s, O I width 63 km/s, ratio above 50:1, ladder from 1.09 um. There are no `assert` statements and no en or em dashes.

## 5. Integrity and replay

| Test | Result |
|---|---|
| `verify_tamper.py` | 12/12, 0 B stderr |
| Network-blocked replay | bit-exact for all 13 files, 51 s, 245 MB peak, 0 network attempts, 0 B stderr |
| Planted `csv.py`, `gzip.py`, `hashlib.py` | rejected, planted code never ran |
| Stray root file, altered `README.md` or `verify_tamper.py` | rejected |
| Leftover `_staging/`, empty or holding a valid copy | rejected |
| Stray file in `data/` | rejected |
| `TEMP` honored | yes |
| **Empty folder inside `release/`, `release/tables/` or `data/`** | **accepted, should be rejected** |
| **`--rebuild-release` while a terminal is open in `release/figures/`** | **crashes, leaves 8 of 13 release files, and the leftover `_staging/` then blocks the launcher** |
| Launcher started without `-I` with a planted `hashlib.py` | planted code runs before the rejection |

The last row is outside the documented command. The README should state that `-I` is mandatory for safety.

## 6. Grade

- **Not `S+`.** The object, its class, its progenitor and its closeness were established by others. Fast narrow P-Cygni gas is known in SN 2005gj. The bundle does not open a new archetype.
- **`A . E2` fits the verified core:** the He I trough, the O I 1.129 um line with its null, the suppressed broad Delta n = 1 lines, and the absence of an optically thin silicate feature. This is one epoch. Support comes from four exposures, two slits and two instruments.
- **A route to `S . E2` exists.** If v2 measures the iron-group lines properly, it would test the thermonuclear nature of the nearest Type Ia-CSM supernova. That has to be earned by a new audit, with credit to the JWST team, who designed the program for this test.

## 7. Blockers to close in v2

1. **Iron-group lines.** Remove "featureless". Mask or model the humps at 6.64, 7.35, 10.52, 11.89 and 16.39 um, drop the 11.95 um anchor, refit the dust, and report the lines with errors, cube check and rival identifications. Correct [Ni II] 7.349 to [Ni III]. Delete the claim that iron-group emission is still to come.
2. **Dust composition and mass.** Replace "carbonaceous" with "no optically thin silicate feature, composition not determined". Use tabulated opacities with free optical depth. Present the mass as a lower limit or remove it. Remove "matching" for the radius and "proving" for external dust.
3. **O I.** State that the line is unresolved and delete 76 km/s. Use 1.31685 um for the control line. Disclose that only 2 of 4 exposures cover it. Remove `tau >> 10^3` and `n_H > 10^9`, or add the calculation.
4. **H I ladder.** Correct the range to 1.28 to 12.37 um, or measure 16.21 um. Remove the two false "every transition" statements. Say that the narrow cores show no Pa-alpha suppression. Add errors that include window and wing shape, and Case B at high density. Drop Pf-alpha and Hu-alpha totals as optical-depth evidence. Add the reddening argument.
5. **He I.** Cite the 50 km/s wind and FWHM below 50 km/s from Suresh et al., and SN 2005gj from Trundle et al. 2008. Remove "supporting common-envelope" from `VERDICT.json`. Add the zero-point error of about 16 km/s and the model dependence of the equivalent width.
6. **Cube contrasts.** Remove 1085x, 448x and "50-130x lower contrast".
7. **Gate V0 and context.** Add a TNS receipt with the eight AstroNotes and credit 2026-277 and 2026-275. Add PID 9246, DD 12789 observations 3 and 4, and HST 18475. Correct the Crossref receipt. State the phase of +124 days. Credit the program abstract. Change "detection" to "evidence at about 3.7 sigma" for Fermi.
8. **Grade.** Change `S+` to `A . E2 . [PHYS]` everywhere, including figures, marker and manifests.
9. **Integrity.** Reject unlisted empty folders in `release/` and `data/`. Make `--rebuild-release` keep the old release when a file or folder is in use. Update the stale comment in `reproduce_all.py`.

VERDICT: OPUS_NEEDS_FIX
