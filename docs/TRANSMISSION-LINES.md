# Transmission-line starting dimensions

The transmission-line calculator analyzes a straight uniform cross-section or finds a
width and length for a target impedance and phase. Inputs and JSON records use mm,
GHz, degrees and ohms. Relative permittivity is dimensionless. It does not run an EM
solver or create a routed PCB trace.

All models assume zero conductor thickness, perfect conductors and a lossless,
nonmagnetic, isotropic dielectric. There is no solder mask, roughness, finite-ground
edge, via-fence, bend, transition, coupling or manufacturing-tolerance model. These
estimates are starting dimensions, not qualification of a fabricated feed network.

## Geometry and supported models

| Line | Width | Height | Gap | Model |
| --- | --- | --- | --- | --- |
| Microstrip | Signal strip width | Strip-to-ground substrate thickness | Unused | Hammerstad–Jensen, quasi-static |
| Stripline | Center strip width | **Total** separation of the two ground planes | Unused | Centered thin-strip conformal solution, homogeneous dielectric |
| CPW | Center strip width | Substrate thickness, air below | Each of two equal slots to infinite coplanar grounds | Finite-substrate conformal model |
| Grounded CPW | Center strip width | Substrate thickness to an infinite backside ground | Each equal coplanar gap | Conductor-backed conformal model; grounds share the reference potential |
| Slotline | Width of the slot in one infinite metal plane | Dielectric thickness, bare back face | Unused | Garg–Gupta dispersive empirical fit |

Width, height, frequency and length must be finite and positive. CPW gaps must also
be positive. The unused gap is normalized to zero in output records.

### Quasi-static models

Microstrip, stripline and both CPW models admit `1 ≤ epsilon_r ≤ 128` and
`0.01 ≤ width/height ≤ 10`. CPW also requires `0.01 ≤ gap/height ≤ 10`.
The application conservatively limits
`max(height, width + 2*gap) ≤ lambda_dielectric/20`, with gap zero outside CPW.
This is an application admission rule, not a published error bound or proof that
higher-order modes cannot exist. Dispersion is not computed for these four models;
frequency controls wavelength, phase and the admission check.

Hammerstad–Jensen's equations give the microstrip effective permittivity and
impedance. The centered stripline uses `K(sech(pi*w/(2*b))) / K(tanh(pi*w/(2*b)))`,
where **b is the full plane separation**. CPW uses finite-substrate partial
capacitances; grounded CPW includes the backside ground contribution. Complete
elliptic-integral ratios are evaluated by the arithmetic–geometric mean, with
explicit complementary moduli.

### Slotline

Slotline is not treated as CPW or as a TEM line. Its impedance follows the
power/voltage convention of the source model. Both impedance and effective
permittivity depend on frequency through the published dispersive fit.

The supported scope is `9.7 ≤ epsilon_r ≤ 20`, `0.02 ≤ width/height ≤ 1`, and
`0.01 ≤ height/lambda_0 ≤ 0.05`. The last upper bound is a conservative subrange
below the source's surface-wave cutoff throughout the admitted permittivity range.
FR-4-like permittivity is therefore **not** supported by this slotline model.
A valid example is epsilon_r=10, height=1.6 mm, slot width=0.16 mm and frequency=3 GHz.

The original equations use **base-ten logarithms** and two width/height branches.
Their small discontinuity at 0.2 is preserved, not smoothed into an invented model.
A target lying in the gap is refused; a target with two admitted widths is also
refused as ambiguous. No claim of independent full-wave or measured slotline
accuracy is made by implementing this fit.

## Analysis and synthesis

Analysis returns impedance, effective permittivity, guided wavelength, phase and
**phase delay**. The displayed delay is `length / phase_velocity`; it is not group
delay, especially for dispersive slotline. Phase is not wrapped at 360 degrees.

Synthesis holds frequency, dielectric, height and CPW gap fixed. It solves width
against the analysis model, then obtains length from the target phase and guided
wavelength. The requested phase must be positive and at most 36,000 degrees.
Unreachable or ambiguous impedances return a validation message instead of an
extrapolated answer. The initial width/length are not hidden synthesis constraints.

## References and verification

The equations were independently transcribed; no external calculator's program
code is included.

- Microstrip: E. Hammerstad and Ø. Jensen, *Accurate Models for Microstrip
  Computer-Aided Design*, 1980, pp. 407–409. Equations and their stated domains
  are documented in the [Qucs technical manual, 11.4–11.6 and 11.15–11.18](https://qucs.sourceforge.net/tech/node75.html).
- Stripline: the centered zero-thickness conformal result is reproduced as
  equations 4–5 in Burkhardt, Gregg and Staniforth,
  [*Calculation of PCB Track Impedance*](https://www.polarinstruments.com/support/cits/IPC1999.pdf).
- CPW and grounded CPW: finite-substrate and conductor-backed formulas,
  [Qucs technical manual, 12.7–12.13](https://qucs.sourceforge.net/tech/node86.html).
  The model assumes infinitely wide side grounds; it does not calculate parasitic modes.
- Slotline: R. Garg and K. C. Gupta, [*Expressions for Wavelength and Impedance
  of a Slotline*, IEEE T-MTT 24(8), 532 (1976)](https://doi.org/10.1109/TMTT.1976.1128905),
  equations 2–5; [author-hosted paper text](https://www.academia.edu/9123620/Expressions_for_Wavelength_and_Impedance_of_a_Slotline_Letters).

`node --experimental-strip-types scripts/check-transmission-line.mjs` checks:

- elliptic ratios against independent numerical quadrature of Legendre's integral;
- exact stripline/air-CPW symmetry cases and phase/delay units;
- microstrip against the independent Schneider approximation with a declared 2.5%
  cross-model tolerance (not a physical accuracy claim);
- hand-evaluated slotline values from each published branch, the branch gap and ambiguity;
- all-five-model width/phase synthesis round trips, scaling, invalid inputs and domain refusal.

The hand-evaluated slotline controls use epsilon_r=10 and height/lambda_0=0.02:
width/height=0.1 gives 57.0180171 ohms, and width/height=1 gives 112.388966 ohms.
These are formula-transcription controls, not measurements or newly simulated data.