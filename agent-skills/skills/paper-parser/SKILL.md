---
name: paper-parser
description: Reads an antenna or RF paper and extracts the design logic, every dimension, the materials, the feed, the simulation setup and the reported results into a structured model_spec.yaml and paper_notes.md, ready to be turned into a Fairbeam design. Reads figures (structure drawings, dimension drawings, photos, result curves) directly. Use before modeling a published design, or when the user asks what a paper's parameters are. Triggers: "extract the parameters from this paper", "what are the dimensions in this paper", "break down this paper", "how would I model this antenna"; Turkish: "makaledeki parametreleri çıkar", "bu makalenin boyutları ne", "makaleyi parçala", "bu anteni nasıl modellerim".
---

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

# Paper parser: from a paper to a model spec

## Why this step

Papers leave things out: a substrate's loss tangent, the copper thickness, the connector, the
ground size, the solver's port model. This step finds every gap before modeling, so the design is
not rebuilt by trial and error.

## Inputs and outputs

Input: the paper (PDF, or page images for scans), plus any supplementary material.

Outputs, in the paper's working folder:
- `model_spec.yaml`: structured parameters, following `references/model-spec-template.yaml`.
- `paper_notes.md`: the design logic in your own words, the load-bearing formulas and their
  validity range, conflicts found between text and figures, and open questions.

## Reading figures

Read figures directly; no external vision service is needed. When a figure is small or
low-resolution, ask the user for a higher-resolution page image or crop rather than guessing.

| Figure | What to extract |
|--------|-----------------|
| Structure / exploded view | Antenna type, layer stack and order, which side the feed is on |
| Dimension drawing | Every labeled symbol and value; which edge each dimension runs between |
| Fabrication photo | Details the text omits: SMA connector, solder, screws, spacers, board outline |
| Equivalent circuit / feed network | Topology and component values |
| S11, gain, pattern plots | Resonances, depth, −10 dB band edges, peak gain, beam direction: benchmark ranges |
| Tables | Read row by row; check units in the header |

Rules for figure-derived information:
1. **Precedence:** text > table > figure label > value scaled from a figure. Record every conflict.
2. **Scaled values:** when a dimension is only drawn, scale it from a labeled dimension in the same
   figure, record the reference dimension, and mark the value `confidence: low`.
3. **Geometry from figures:** use figures for spatial relations (layer order, feed side, slot
   orientation); take the numbers from the text and tables.
4. **Hidden details:** anything visible in a figure but not described in the text (connector,
   spacer, tuning stub) goes into `assumptions` with its source figure.
5. **Curves:** keep the benchmark values read from plots with their figure number and an honest
   reading uncertainty (for example ±0.05 GHz on a 1 GHz/div axis).

## What to extract

1. **Geometry**: every metal and dielectric part with its shape, dimensions (as named variables
   using the paper's symbols), position and layer. Ground: finite (size) or infinite. Substrate size.
   Metal thickness if given.
2. **Materials**: for each dielectric εr, tan δ **and the frequency they are specified at**
   (datasheet values are often at 10 GHz), the product name and whether εr is a "design" or a
   "process" value. For metals: conductor (copper, aluminum, PEC in the paper's simulation),
   conductivity if lossy, thickness.
3. **Feed and ports**: feed type (coax probe, SMA edge launch, microstrip line, CPW, aperture
   coupling, waveguide), reference impedance, port location, de-embedding if mentioned.
4. **Boundaries and environment**: open/radiation, symmetry planes, periodic/unit cell, infinite
   ground, housing or fixtures.
5. **Simulation setup in the paper**: solver and software (CST, HFSS, FEKO, openEMS), frequency
   range, mesh settings, convergence criteria, if given.
6. **Design formulas**: the formulas the design depends on, what each symbol means, the validity
   range. Mark the two to four load-bearing ones for the `paper-formula-falsify` skill.
7. **Benchmarks**: resonance(s), S11 minimum, −10 dB band edges and fractional bandwidth, input
   impedance, peak gain (gain, realized gain or directivity: note which), efficiency, beamwidth,
   side lobes, front-to-back ratio, axial ratio. For each: simulated or measured, and source.
8. **Implicit assumptions and missing data**: what the authors did not say but affects the
   result (conductor loss, connector, finite ground, tan δ frequency, copper thickness, glue layers,
   air gaps, fabrication tolerances).

## Completeness grade

- **Green**: all dimensions and materials present, text and figures agree. Model directly.
- **Yellow**: a few values missing or read from figures only. Model with stated assumptions and
  plan a sweep of the uncertain values.
- **Red**: key geometry or the feed is missing or unreadable. Tell the user; suggest contacting the
  authors, supplementary files or another paper.

## Mapping the spec to a Fairbeam design

The spec becomes a `fairbeam.design/1` JSON (call `design_format_guide` for the short reference;
`docs/DESIGNER.md` is the full one). Units are mm and GHz throughout; any value may be an
expression over the parameters.

**Parameters** (`params`): one entry per paper symbol, `{"key": "Wp", "default": 38.0, "unit":
"mm", "label": "Patch width (Fig. 2)"}`. Keys are ASCII identifiers (letters, digits, underscore,
not starting with a digit); avoid the reserved names `pi`, `c0`, `eps0`, `mu0` and function names
(`wavelength`, `sqrt`, ...). Frequencies in GHz (`f0`, 7.1 MHz = 0.0071). Derived values use
`expr` (`"expr": "Wp/2 - wf/2"`). Unitless values (εr, ratios) get `"unit": ""`. Put the source
figure or equation in `label` or `description`.

**Materials**:
- Metal: `{"name": "copper", "kind": "metal", "library": "pec"}` is a perfect conductor. For
  conductor loss use `{"name": "copper", "kind": "metal", "conductivity": 5.8e7, "thickness":
  0.035}` (S/m and mm; without a conductivity the metal is PEC). Wires stay perfect conductors.
- Dielectric: `{"name": "RO4003C", "kind": "dielectric", "eps_r": 3.55, "tan_d": 0.0027,
  "tan_d_freq": "f0"}`. openEMS applies tan δ as a constant conductivity, exact only at
  `tan_d_freq` and scaling as f_ref / f elsewhere: `tan_d_freq: 10` on a 2.45 GHz design gives
  about four times the loss. Keep the datasheet tan δ and set `tan_d_freq` to the working frequency
  (`"f0"`), recording the datasheet frequency in the spec. A wideband
  Djordjevic–Sarkar model can be chosen in the app's material Properties when the band is wide.

**Parts and primitives** (`parts`: one material and one or more `primitives` each):
- `box` `{start, stop}`: substrates, ground planes, rectangular patches and strips. Zero thickness
  along one axis makes a sheet; drawn 35 µm copper is built as a sheet automatically.
- `polygon` `{normal, elevation, points}`: flat irregular outlines (tapered feeds, fractal or
  bowtie shapes); `linpoly` adds a `length` for an extruded solid.
- `cylinder` `{axis, center, radius, range}` (optionally `inner_radius`): vias, coax probes,
  posts, round patches (`range` min = max makes a flat disc).
- `wire` `{points, radius}`: wire antennas and thin wires.
- `cone`, `sphere`, `torus`, `polyhedron` for the rest.
- `cuts` on a part: slots, U-slots, E-shapes, inset notches and holes in flat sheets.
- `transforms`: `mirror` and `rotate`/`translate` with `copies` for symmetric or repeated elements.
Put the antenna at the origin; a common convention is ground at z = 0 and the top metal at z = h.

**Ports**:
- Coax probe: a `lumped` port from the ground plane to the patch along z (start and stop differ
  only in z), `"R": 50`.
- Microstrip or strip feed: a `lumped` port across a small gap between the line end and the ground,
  `direction` along the gap.
- Waveguide feed: a `waveguide` port with `mode` (TE10), `a`, `b`, and a PML behind it.
- `microstrip`, `cpw` and `coaxial` port types exist but are experimental (docs/PLANAR-PORTS.md,
  docs/COAXIAL-PORTS.md); start with a lumped port and note the difference from the paper's feed.

**Simulation block**: `"simulation": {"f_min": ..., "f_max": ..., "boundaries": "PML_8",
"end_criteria_db": -50}`. Choose the band to cover the paper's band with margin (and the analytic
estimate). Boundaries are one of `MUR`, `PML_8`, `PEC`, `PMC`, or a list of six (x− x+ y− y+ z−
z+): `PEC` for an infinite ground or an electric symmetry plane, `PMC` for a magnetic one.

**Mesh**: `"mesh": {"mode": "design", "overrides": {}}` is the automatic mesh. Paper mesh hints
map to overrides such as `cells_per_wavelength` and `pad` (air to the boundary, mm). Local mesh
regions are set in the app.

**Far field**: `"far_field": {"enabled": true, "frequencies": ["f0"]}` at the paper's pattern
frequencies.

Record in the spec what cannot be mapped (periodic Floquet boundaries, a connector model, a
frequency-domain solver setting) and what replaced it.

## Example spec excerpt

```yaml
geometry:
  substrate: {material: RO4003C, thickness_mm: {var: h, value: 1.524, source: "Table I"}}
  patch: {shape: rectangle, width_mm: {var: Wp, value: 38.0, source: "Table I"},
          length_mm: {var: Lp, value: 31.2, source: "Table I"}}
  ground: {finite: true, size_mm: [60, 60], source: "Fig. 1 (scaled from Lg)", confidence: low}
materials:
  RO4003C: {eps_r: 3.55, tan_d: 0.0027, tan_d_freq_ghz: 10, note: "datasheet design Dk"}
feed: {type: coax_probe, z_ref_ohm: 50, position_mm: {var: yf, value: 7.5, source: "Fig. 2"}}
benchmarks:
  - {quantity: s11_min_db, value: -28, at_ghz: 2.45, kind: measured, source: "Fig. 5"}
assumptions:
  - "Copper thickness not given; assumed 35 um."
```

The full field list is in `references/model-spec-template.yaml`.
