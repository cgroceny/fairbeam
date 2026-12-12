# Chapter 1 electromagnetic field comparisons

The three field fixtures use the bundled openEMS 0.37.0rc3 runtime through Fairbeam. Each listed scope completed its excitation and reached the declared native energy threshold on three meshes and an independent enclosure or depth control. The comparisons use the fixture's own geometry, equations and measured fields.

| Example / page | Measured scope | Finest measurement and reference | Mesh and independent control |
| --- | --- | --- | --- |
| 1.3 / 23 | Outward vacuum plane waves from an electric current sheet at 4, 5 and 6 GHz | At 5 GHz, wave impedance was 376.73027 − j0.00003 ohms and phase constant was 104.89367 rad/m. Maximum target errors were 0.13953% in phase and 0.44766% in sheet transfer. | The largest successive changes were 1.64209% and 0.81090%. The wider enclosure changed the three quantities by at most 0.000043%. All four acquisitions reached −70 dB. |
| 1.4 / 34 | Bulk copper interface under normal incidence at 1 GHz | Skin depth was 2.083240 µm against 2.087469 µm. Complex propagation, impedance and transmission errors were 0.23434%, 0.13260% and 0.52999%. The absolute complex reflection error was 0.00031500. | The largest successive relative changes were 0.83081% and 0.27403%. Increasing the backing depth from 12 to 18 skin depths changed skin depth by 0.00945% and absolute complex reflection by 0.00010501. All four acquisitions reached −74 dB. |
| 1.5 / 38 | Complex tangential TE and TM reflection from a planar 2.55-permittivity dielectric at 3 GHz and 45° | The absolute Fresnel differences were 0.002878 (TE) and 0.002404 (TM). Relative air phase errors were 0.10343% and 0.12598%. | Across three meshes, the largest successive complex reflection changes were 0.006524 (TE) and 0.005477 (TM). The larger enclosure changed them by 0.000585 and 0.000260. All 16 interface and through acquisitions reached −70 dB. |

## References and measurement

- **1.3.** Vacuum gives `beta = omega / c` and `eta = sqrt(mu / epsilon)`. The magnetic-field jump at the sheet gives the two equal electric-wave amplitudes. Opposite-side probes check symmetry, and staggered magnetic fields are aligned to the electric measurement planes.
- **1.4.** The conductor uses 58.13 MS/m. The reference `gamma = sqrt(j*omega*mu*(sigma + j*omega*epsilon))` gives skin depth `1 / real(gamma)` and surface impedance `j*omega*mu/gamma`. The air probes separate incident and reflected waves. The conductor probes measure the decaying wave at one, two and three analytical skin depths.
- **1.5.** The homogeneous controls supply the longitudinal propagation constant used for the interface fit. The reference uses tangential wave admittance, with `Y_TE = beta/(omega*mu)`, `Y_TM = omega*epsilon/beta` and `r = (Y_air - Y_dielectric)/(Y_air + Y_dielectric)`. The TE and TM symmetry cells represent the same transverse wavenumber.

## Reproduce

The fixture PRs contain complete commands and acceptance criteria. Check out each fixture's PR revision before running from `python/`, or use a main revision that includes it. Use fresh output directories outside Git. The three studies run their native cases in series with one thread.

- [Current sheet, Example 1.3](https://github.com/ismailakdag/fairbeam/pull/435).
- [Copper interface, Example 1.4](https://github.com/ismailakdag/fairbeam/pull/439).
- [Oblique dielectric interface, Example 1.5](https://github.com/ismailakdag/fairbeam/pull/437).
