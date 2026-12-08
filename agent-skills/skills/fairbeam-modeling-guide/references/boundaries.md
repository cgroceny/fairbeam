# Boundaries and air padding in Fairbeam

Source of truth: `docs/DESIGNER.md` › "Simulation settings" (Boundaries) and "Checks" (`air-pad`),
`docs/MESHING.md` (`pad`), `docs/BUNDLE.md` › "Half space and mirror planes".

## Boundary types

`simulation.boundaries` is one string for all faces or six, in the order x−, x+, y−, y+, z−, z+.

| Value | Meaning | Use |
| --- | --- | --- |
| `"PML_8"` | open, perfectly matched layer of 8 cells (added outside the padding) | radiating antennas when accuracy matters; most starters |
| `"MUR"` | open, first-order Mur absorbing boundary (cheap) | quick runs; the patch starter and empty project use it |
| `"PEC"` | electric wall (tangential E = 0) | infinite ground plane, electric symmetry plane, closed cavities |
| `"PMC"` | magnetic wall (tangential H = 0) | magnetic symmetry plane |

There is no background material setting: the domain is vacuum outside the parts. The CST mistake
"background = PEC" has no equivalent; the Fairbeam equivalent mistake is setting faces to `"PEC"`
around a radiating antenna, which traps the energy (S11 near 0 dB, long runs, no radiation).

## Air padding (distance to the open boundary)

- `mesh.pad` (legacy/classic mode) or `mesh.overrides.pad` (automatic `design` mode), in mm.
- **Leave it empty.** The automatic padding is **λ/4 at f_min** with the far field on and λ/8 without
  it (automatic `design` mode); the classic mode uses λ/4. PML cells are added on top.
- The `air-pad` check warns when an explicit pad is under **half** of that target (λ/8 at f_min with
  far field), with a one-click fix "Set the air padding to λ/4". Zero is allowed on purpose (a feed
  waveguide that runs into the PML) and all-PEC/PMC designs are not checked.
- The near-to-far-field (NF2FF) box sits in this padding, so a small pad brings both the absorber
  reflections and the far-field surface close to the antenna.
- Low frequencies make λ/4 large (≈10.6 m at 7.1 MHz). That is fine in FDTD because the outer air
  is graded coarsely; do not shrink it to save cells without checking the result.

## Symmetry and ground planes

- A `"PEC"` z− face models an **infinite** ground plane (image theory). The bundle records
  `half_space`; patterns show only θ ≤ 90°. A finite ground (most patches) must be drawn as a part.
- With PEC/PMC faces openEMS mirrors the NF2FF surface; Fairbeam divides Prad and multiplies Dmax by
  2^m (`mirror_planes` per far-field entry), so gain refers to the physical half/quarter space.
- Use a symmetry plane only when both geometry **and** fields are symmetric. For a center-fed
  dipole along z: the plane z = 0 through the feed (perpendicular to the current) is an electric
  wall (PEC; that is the monopole-over-ground image), and planes containing the dipole axis are
  magnetic walls (PMC). If unsure, model the whole structure; a wrong wall silently gives wrong
  results.
- A far-field box face that lies on a PEC/PMC wall is skipped; switching it on in
  `far_field.faces` triggers `nf2ff-pec`.

## Antenna above a finite metal platform

Draw the platform as a part inside the domain and keep all six faces open. Do not replace a finite
plate with a PEC boundary unless the paper's plate is effectively infinite.

## Common errors

| Setting | Consequence | Fix |
| --- | --- | --- |
| PEC on all faces of a radiator | no radiation, S11 ≈ 0 dB, run to the timestep limit | open faces |
| `pad` a few mm at 2.4 GHz | absorber reflections, wrong efficiency/gain | empty pad (λ/4) |
| Metal touching an open face | truncated currents, distorted pattern | pad > 0 on that face, unless it is a feed guide into PML |
| Wrong symmetry wall (PEC vs PMC) | wrong mode, wrong resonance | model the full structure |
| `"MUR"` for final efficiency numbers | slightly more reflection than PML | compare with `"PML_8"` for the final run |

## Not available

General periodic, unit-cell and Floquet boundaries (only a restricted normal-incidence PEC/PMC cell),
automatic λ/8 padding for open boundaries, conformal/curved absorbers, adjustable PML thickness beyond
the 8-cell choice.
