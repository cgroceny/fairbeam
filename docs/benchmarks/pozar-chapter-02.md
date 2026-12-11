# Chapter 2 transmission-line comparisons

The two fixtures use bundled openEMS 0.37.0rc3 through Fairbeam. Each record covers the stated ideal transmission-line model. The drive completed before the native energy stop, and each record passed comparisons across three meshes and one enclosure control.

| Example / page | Measured scope | Finest measurement and reference | Mesh and independent control |
| --- | --- | --- | --- |
| 2.1 / 53 | 2 GHz coaxial TEM propagation and RLGC for a 1 mm inner radius, 3 mm outer radius, homogeneous relative permittivity 2.55, and PEC conductors | Lossless phase constant was 66.964086 rad/m against 66.935922. Impedance was 41.228444 − j0.000007 ohms against 41.250105. With a 0.01 loss tangent, propagation was 0.335567 + j66.964969 /m against 0.334675 + j66.936759 /m. The largest target errors were 0.09464% and 0.26651%. | Successive changes were at most 0.11541% and 0.04068% for the lossless case, and 0.11540% and 0.09906% with dielectric loss. Adding 27 mm at each end changed the tested quantities by at most 0.000052% and 0.01428%. All eight acquisitions reached −72 dB. |
| 2.5 / 73 | 50-to-100-ohm PEC/PMC vacuum TEM transformer at 1 GHz, with independent standards for both line impedances | The 1 GHz input impedance was 50.00322 + j0.02551 ohms against 50.00000 ohms. SWR 1.5 crossings were 0.607931 and 1.391106 GHz against 0.608173 and 1.391827 GHz. The largest absolute complex S target error across all transformer meshes was 0.00193741. | Successive absolute complex S changes were 0.000998 and 0.000401. Adding 30 mm at each end changed the transformer’s complex S by at most 0.00022718. All 24 acquisitions reached −90 dB. |

## References and measurement

- **2.1.** The coaxial expressions use `L = mu*log(b/a)/(2*pi)`, `C = 2*pi*epsilon/log(b/a)`, and `G = omega*C*tan(delta)`. Staggered magnetic samples and the axial voltage difference recover propagation, impedance and the transverse dielectric conductance. The listed scope uses PEC conductors.
- **2.5.** The ideal section has `Zt = sqrt(Z1*Z2)`, `length = c/(4*f0)`, and `theta = 2*pi*f*length/c`. Two excitations in each straight-line standard yield the calibration transfer matrices at both port impedances. Staggered current is aligned to the voltage plane. The fixture compares the full complex S matrix over 0.5–1.5 GHz and the connected SWR band of the terminated section. The sampled outer-boundary control retains axial MUR and extends the enclosure.

## Reproduce

Use the fixture PR revisions below or a main revision that includes them. The source, acceptance criteria and full commands are in the fixture PRs. Run the single-source commands in series and use fresh output directories outside Git.

- [Coaxial TEM RLGC, Example 2.1](https://github.com/ismailakdag/fairbeam/pull/441).
- [Unequal-reference TEM transformer, Example 2.5](https://github.com/ismailakdag/fairbeam/pull/442).
