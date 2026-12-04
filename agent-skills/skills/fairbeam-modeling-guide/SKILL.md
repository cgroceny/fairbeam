---
name: fairbeam-modeling-guide
description: >-
  How to set up a Fairbeam (openEMS FDTD) antenna or RF simulation correctly: frequency band,
  ports and reference impedance, open boundaries (MUR/PML) and air padding, the automatic mesh
  and local mesh regions, thin metal and lossy materials, end criterion and timestep limit, far
  field (NF2FF) and monitors, coarse-first runs and mesh convergence, and how to translate a
  CST/HFSS setup from a paper into Fairbeam. Use it before creating or editing a design, before
  running, when a result looks wrong, or when reproducing a published antenna. Triggers:
  "set up the simulation", "check my model", "which port should I use", "mesh settings",
  "boundary conditions", "reproduce this paper in Fairbeam", "simülasyonu kur", "modeli kontrol et",
  "mesh ayarı", "sınır koşulları", "port seçimi", "makaledeki anteni Fairbeam'de kur".
---

# Fairbeam modeling guide

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

Fairbeam is a designer for antennas and RF circuits that simulates with openEMS, an FDTD
(time-domain, Cartesian Yee grid) solver. There is **one solver**, a hexahedral automatic mesh and
no adaptive frequency-domain refinement. Everything below is written for that solver. Do not
promise CST or HFSS features that Fairbeam lacks (see "Not available" at the end).

Units everywhere: lengths in **mm**, frequencies in **GHz** (7.1 MHz is `0.0071`). Every number in a
design may be an expression over the parameters (`"W/2"`, `"wavelength(f0)/4"`).

## Tools to use

Prefer the Fairbeam MCP tools to reading or writing files by hand:

| Step | MCP tool |
| --- | --- |
| Start from something that works | `list_designs`, `create_design` (`template` or `from_design`) |
| Read the format | `design_format_guide`, `get_design` |
| Change values | `set_parameters` (keeps the design parametric), `update_design` with `base_hash` |
| Check before running | `check_design` (fix every **error**), `render_design` (look at the feed), `estimate_run` |
| Run | `run_simulation` (one run at a time on the user's machine), `parameter_sweep` |
| Read results | `get_results`, `export_touchstone` |

The full reference is `docs/DESIGNER.md` (sections "Materials and parts", "Ports and resistors",
"Simulation settings", "Local mesh regions", "Mesh view", "Mesh convergence") and
`docs/MESHING.md` in the Fairbeam repository.

## The standard workflow

1. **Start from a starter or example close to the target** (patch, inset-patch, dipole, monopole,
   sleeve-dipole, open-waveguide, microstrip). They already have sane boundaries, mesh and ports.
2. **Parameters first.** Put `f0` and every dimension in `params`; derive the rest with expressions.
3. **Materials.** Dielectrics need `eps_r`, `tan_d` and `tan_d_freq` (GHz, the frequency where tan δ
   holds). Set `tan_d_freq` to `"f0"` or leave it empty (band center), never a datasheet 10 GHz value
   for a 2.45 GHz design: openEMS applies tan δ as a constant conductivity, so loss scales as
   f_ref / f (the `tan-d-band` check warns). Metals are PEC unless they have `conductivity` (S/m).
4. **Geometry.** Antenna at the origin. Draw copper with its real thickness; the mesh turns thin
   metal into sheets (see mesh reference).
5. **Port.** A lumped port across a small feed gap between two conductors is the default; see
   `references/ports.md`.
6. **Band.** `simulation.f_min` / `f_max` cover the band of interest with margin (for example
   `f0*0.6` to `f0*1.4`). `f_max` sets the mesh, `f_min` the air padding. f_max / f_min above 50 is
   flagged (`f-ratio`); split very wide bands.
7. **Boundaries.** All six faces open (`"PML_8"` or `"MUR"`), air padding automatic (λ/4 at f_min
   with the far field on). See `references/boundaries.md`.
8. **Mesh.** Automatic (`mesh.mode: "design"`); override only what you must. See
   `references/mesh.md`.
9. **Monitors.** Far field at the frequencies you will report; optional surface currents, field
   planes, efficiency over the band. Monitors must be set **before** the run.
10. **Solver.** `end_criteria_db` −40 for a quick look, −50/−60 for numbers you report; leave
    `max_timesteps` empty (auto). See `references/simulation-settings.md`.
11. **check_design → render_design → estimate_run → run_simulation.** Tell the user the estimated
    time before a long run.
12. **Coarse first, then converge.** Tune geometry on coarse runs; confirm the final design with a
    mesh convergence study and a run at −60 dB before you quote numbers.

## Minimal design skeleton (verified keys)

```json
{
  "schema": "fairbeam.design/1",
  "model": {"id": "my-patch", "name": "My patch"},
  "params": [{"key": "f0", "default": 2.45, "unit": "GHz"}, {"key": "h", "default": 1.524, "unit": "mm"}],
  "simulation": {"f_min": "f0*0.6", "f_max": "f0*1.4", "boundaries": "PML_8", "end_criteria_db": -50},
  "materials": [{"name": "copper", "kind": "metal"},
                {"name": "RO4003C", "kind": "dielectric", "eps_r": 3.38, "tan_d": 0.0027, "tan_d_freq": "f0"}],
  "parts": [],
  "ports": [{"type": "lumped", "number": 1, "R": 50, "start": [0, 0, 0], "stop": [0, 0, "h"],
             "direction": "z", "excite": true}],
  "mesh": {"mode": "design", "overrides": {}, "refine_features": false},
  "far_field": {"enabled": true, "frequencies": ["f0"]},
  "monitors": {"currents": ["f0"]}
}
```

`boundaries` is one string for all faces or six strings in the order x−, x+, y−, y+, z−, z+, each
of `"PML_8"`, `"MUR"`, `"PEC"`, `"PMC"`.

## Pre-run checklist

- [ ] `check_design` shows no errors; every warning is understood (not silenced).
- [ ] `render_design`: the port bridges the intended gap (red marker), the patch sits on the
      substrate, nothing overhangs (`metal-overhang`) or floats (`metal-floating`).
- [ ] Band covers the evaluation band with margin; far-field and monitor frequencies inside it.
- [ ] Open boundaries on every radiating face; padding empty (automatic) or ≥ λ/4 at f_min.
- [ ] A PEC face only where the physics has an infinite ground or an electric symmetry plane.
- [ ] Dielectric `tan_d_freq` at `f0` or empty; metal conductivity set if losses matter.
- [ ] Mesh automatic; smallest cell explained (`smallest-cell` note) and the timestep acceptable.
- [ ] Probe not at the patch center (`port-at-null`); port not shorted by metal (`port-in-metal`).
- [ ] `end_criteria_db` chosen for the purpose; `max_timesteps` auto unless there is a reason.
- [ ] `estimate_run` time told to the user; coarse run first.

## Symptoms and fixes

| Symptom | Likely cause in Fairbeam | Fix |
| --- | --- | --- |
| S11 ≈ 0 dB everywhere | port shorted (`port-in-metal`), port in the wrong place, or all faces PEC | move the port ends onto the conductor faces; open boundaries |
| S11 dips only at band edge | resonance outside the band | widen/shift `f_min`/`f_max`; matched band shows `touches_band_edge` |
| Resonance shifts > 1–2 % between densities | mesh too coarse across the resonant dimension or substrate | raise `cells_per_wavelength`, add a local region, run mesh convergence |
| Run stops at the timestep limit (`hit_timestep_limit`) | tiny cell (thin metal meshed as volume, hairline gap) or high-Q ringing | thin metal as sheets, coarsen the detail, raise or clear `max_timesteps` (`slow-ringdown`, `excitation-too-long`) |
| Very long run | smallest cell sets the timestep | read the `smallest-cell` note; merge near-identical outlines |
| Efficiency > 100 % or odd | not converged energy, PML too close, or coarse NF2FF box | −60 dB end criterion, automatic padding, finer mesh |
| Gain too low vs paper | `tan_d` given at 10 GHz for a low-GHz design | `tan_d_freq: "f0"` |
| Zin unrealistic near 0 Ω at a patch | probe at the TM10/TM01 null | move it ~0.15 × resonant length off center |

## Translating a CST/HFSS setup from a paper

| Paper says | Fairbeam equivalent |
| --- | --- |
| Time-domain solver (CST T-solver) | Fairbeam's only solver: openEMS FDTD, same family (time domain, hexahedral) |
| Frequency-domain / FEM (CST F-solver, HFSS) with adaptive passes | No FEM. Use the automatic mesh plus a **mesh convergence study** as the accuracy argument |
| Discrete port / discrete face port / lumped port, 50 Ω | `ports[]` `type: "lumped"`, `R: 50`, start/stop across the feed gap, `direction` along the gap |
| Waveguide port on a rectangular guide | `type: "waveguide"`, `mode: "TE10"`, `a`, `b`; run the guide into a PML face behind it |
| Waveguide port on a microstrip / CPW edge | experimental native `type: "microstrip"` / `"cpw"` port, or (usually enough) a lumped port at the strip end to ground; say which in the report |
| Coaxial waveguide port | experimental `type: "coaxial"` (CPU only), or a lumped probe from ground to the patch |
| Port impedance renormalized to 50 Ω | `export_touchstone` with `z_ref_ohm: 50`; lumped `R` is the physical reference |
| Open (add space) on all faces | `boundaries: "PML_8"` (or `"MUR"`), `mesh.pad` empty → λ/4 at f_min |
| Open boundary, distance λ/8 | Fairbeam's padding is λ/8 only without far field; keep λ/4 with far field |
| Electric/magnetic boundary or symmetry plane | `"PEC"` / `"PMC"` on that face; Fairbeam corrects Dmax/Prad by 2^m mirror planes. Check the field symmetry first |
| Infinite ground plane | `"PEC"` on z− (bundle `half_space`); a finite ground must be drawn |
| Periodic / unit cell / Floquet port | **not supported** (only a restricted normal-incidence PEC/PMC cell) |
| Mesh: N lines (cells) per wavelength | `mesh.overrides.cells_per_wavelength: N` (λ at f_max, divided by √εr inside dielectrics) |
| Lower mesh limit, mesh line ratio limit | no direct equivalent; `max_ratio` (default 1.4) grades neighbors; features are resolved automatically |
| Local mesh properties on a solid | `mesh.local_regions` box with `cell_size` |
| Steady-state energy criterion −40/−50 dB | `simulation.end_criteria_db` (−10 to −300; default −60) |
| Number of pulse widths | `simulation.max_timesteps` (empty = auto) |
| Farfield monitor at f | `far_field.frequencies: [f]` |
| E/H-field monitors | `monitors.field_planes` (≤ 4 planes × ≤ 4 frequencies) |
| Surface current | `monitors.currents: [f, ...]` |
| Efficiency over the band | `monitors.efficiency: {"points": 21}` |
| Copper 35 µm, tan δ at 10 GHz | draw it 0.035 thick (built as a sheet); set `tan_d_freq` to the design frequency unless the paper's band is near 10 GHz |

Record every translation you made (and anything you could not translate) in the report; a
reproduction is only comparable if the reader knows the differences.

## Not available in Fairbeam (do not carry over)

FEM/frequency-domain solver and adaptive mesh refinement passes; dual-solver cross-validation;
tetrahedral mesh; "expanded open" with automatic λ/8 in CST's sense (Fairbeam uses its own padding);
periodic/unit-cell boundaries and Floquet ports; AR-filter extrapolation; simultaneous
amplitude/phase excitation of all ports in one run (Fairbeam drives one port per run and builds
the S-matrix; array weights are applied in postprocessing); waveguide multi-mode ports and TM modes
(TE only); template-based postprocessing; VBA history. Fields are exported as Fairbeam field planes
and surface currents, not CST ASCII point clouds.

## References

- `references/ports.md` — port types, placement, reference impedance, multiport.
- `references/boundaries.md` — MUR vs PML, padding, PEC/PMC, ground planes, NF2FF box.
- `references/mesh.md` — automatic mesh, overrides, local regions, thin metal, convergence.
- `references/simulation-settings.md` — band, end criterion, timesteps, monitors, coarse-first.
