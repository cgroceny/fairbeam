# Mesh in Fairbeam

Source of truth: `docs/MESHING.md`, `docs/DESIGNER.md` › "Simulation settings" (Mesh), "Local mesh
regions", "Mesh view", "Mesh convergence". FDTD uses a Cartesian (hexahedral) grid; there is no
tetrahedral mesh and no adaptive refinement passes. Accuracy comes from the cell density and a
convergence study.

## Mesh modes (`mesh.mode`)

| Mode | JSON | When |
| --- | --- | --- |
| Automatic (recommended) | `"mesh": {"mode": "design", "overrides": {}}` | new designs; values chosen per design, each with a reason in the report |
| Classic (legacy auto) | `"mesh": {"mode": "auto", "cells_per_wavelength": 20}` or no `mode` | older designs |
| Manual lines | `"mode": "manual", "lines": {"x": [...], "y": [...], "z": [...]}` | only designs that came with lines; prefer switching to automatic |

In the automatic mode, overrides are limited to: `cells_per_wavelength`, `air_cells_per_wavelength`,
`edge_rule` (`"thirds"` or `"edge"`), `max_ratio`, `pad`, `dielectric_cells`. Anything else is an
error. The automatic mode chooses about 30 cells/λ with exact sheet edges for thin patterned metal,
otherwise 24 cells/λ with the thirds rule; graded fill ratio 1.4; ≥ 5 cells across dielectric
layers.

## What the numbers mean

- `cells_per_wavelength`: λ at **f_max** divided by this number is the maximum cell; inside a
  dielectric it is further divided by √εr. Classic default 20.
- Below 10 cells/λ the `cells-per-wavelength` check warns; about 15 is the floor for usable accuracy.
- Rough guide (to be confirmed by convergence, not a substitute for it):

| Structure | Start (coarse) | Report (after convergence) |
| --- | --- | --- |
| Wire dipole/monopole, horn | 15 | 20–30 |
| Microstrip patch, slot, PIFA | 20 | 30–40 |
| Meander, fractal, narrow gaps | 20 + `refine_features` or local regions | converged value |

- Cost scales roughly with cells × timesteps: doubling the density gives ~8× cells and ~2× the
  timesteps (the timestep follows the smallest cell), so ~16× time. Coarse first.

## Thin metal vs thick conductors

- `mesh.thin_metal` (`"sheet"` default): a metal brick thinner than a tenth of the finest target
  cell is built as a zero-thickness sheet on the substrate side; port ends move onto it. Draw copper
  with its real thickness: display and exports keep it.
- `"volume"` keeps plates at least 0.6 of the finest cell thick; thinner plates stay sheets
  (`thin-metal-volume`), because cells across 35 µm copper would make the timestep 30–60× smaller.
- Lossy metal (`conductivity`): sheets become openEMS conducting sheets of the material `thickness`
  (0.035 mm default). A thick lossy volume only has accurate loss where the mesh resolves the skin
  depth (never in an antenna mesh), so it behaves almost like PEC.
- Wires (`wire` primitive) are perfect conductors; `wire-thin` warns when the cell is wider than the
  wire, so the grid, not the radius, sets the simulated thickness.

## Fine features and local regions

- `mesh.refine_features: true` refines across narrow gaps, notches, feed gaps and slanted strips
  covered by fewer than three cells (one for a slanted strip). Off by default; `mesh-fine-feature`
  info lists such features. It can add up to ~2× cells and shifts wire-antenna Zin (one helix moved
  +27.7 %), so compare with and without it.
- `mesh.local_regions` (≤ 32): `{"id", "name", "start": [x,y,z], "stop": [x,y,z], "cell_size"}`,
  global coordinates, expressions allowed. Caps the cell width inside the box. Lines run across the
  whole domain, so even a small box adds cells everywhere along those planes; check the count.
  A box outside the domain or an impossible size fails the preview instead of being dropped.

## Reading the mesh

- `check_design` / `estimate_run` give cells, smallest and largest cell, timestep and time range.
- `smallest-cell` (info) names the shape that sets the timestep: merge outlines that differ by a
  hair, coarsen needless detail, keep thin copper as sheets.
- `mesh-feature` warns a feature falls between lines and may vanish.
- `mesh-cells` warns/errors on a mesh too large for memory or the server limit.
- Designer › Mesh view shows lines, the smallest interval per axis and the worst grading ratio.

## Mesh convergence

- Designer: Simulation › Mesh › **Mesh convergence…**; CLI: `fairbeam converge <design>.design.json`.
  Without those, run the same design at increasing `cells_per_wavelength` yourself (one run at a
  time) and compare.
- Defaults: densities 15, 20, 30, 40 cells/λ; stop when the resonance moves < 0.5 %, |S11| at
  resonance < 1 dB and Dmax < 0.2 dB between successive densities. Optional network criteria for
  multiport circuits (coupling, phase, balance).
- Report "converged at N cells/λ" only when the finer step confirms it; otherwise say which quantity
  was still moving. Geometric refinement alone is not electromagnetic convergence.
- Runs of a study are ordinary bundles named `<design>--mesh-<density>`; feed them to the
  result-report skill's `plot_report.py`.

## Not available

Tetrahedral/FEM mesh, adaptive mesh passes with ΔS convergence, per-solid automesh step widths,
"lower mesh limit", PBA/TST partial filling, curved-boundary conformal cells. Curved shapes are
staircased on the grid; refine locally where curvature matters.
