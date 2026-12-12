# openEMS root-cause checklist for paper reproductions

Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

Work in this order: the early items are cheap to check and invalidate everything after them.
For each item: what to look at, how to check it with Fairbeam, and the typical effect.

## 1. Did the run end properly?

- `get_results` → `run.converged`, `run.final_energy_db`, `run.hit_timestep_limit`.
- A run that stopped at the timestep limit before the energy decayed gives unreliable S11 depth,
  impedance and efficiency (resonance is usually still close). Thin low-loss substrates ring for a
  long time; `check_design` warns `slow-ringdown` when an explicit `simulation.max_timesteps` is
  below the estimated ring-down. Leave `max_timesteps` empty ("auto") or raise it.
- End criterion: −40 dB settles resonance and Dmax, not S11 depth or efficiency of high-Q
  structures. On the patch example, −40 dB gave |S11| −24 dB and η 0.86; −60 dB gave −37 dB and
  0.95. Use −50 to −60 dB before comparing depth or efficiency.
- A very wide band (f_min/f_max small) is handled by Fairbeam's DC-free excitation; if a Python
  model switched back to `excitation="gauss"`, the run may never decay.

## 2. Geometry matches the paper

- `render_design` (all four views) next to the paper's structure and dimension figures. Check
  feed side, slot orientation, layer order, stub positions, symmetry, ground and substrate size.
- Units: everything in mm; paper values in mils (1 mil = 0.0254 mm) or in wavelengths converted.
- Values scaled from figures (`confidence: low` in the spec) are the first candidates for a
  `parameter_sweep`.
- Overlapping parts: the higher priority wins (metal 10, dielectric 0 by default).

## 3. Materials

- εr: Rogers and other vendors publish a "design Dk" for circuit design and a "process Dk"; papers
  often quote one without saying which. A 3 % εr change shifts a patch resonance by about 1.5 %.
- tan δ and `tan_d_freq`: in the default constant model openEMS applies tan δ as a conductivity,
  exact at `tan_d_freq` and scaling as f_ref / f elsewhere. A 10 GHz datasheet frequency on a
  2.45 GHz design gives about four times the loss: wider band, lower efficiency and gain. Set
  `tan_d_freq` to the working frequency; `check_design` warns when it lies outside the band. Over a
  wide band, the Djordjevic–Sarkar wideband model (material Properties in the app) is an option.
- FR-4 εr varies between 4.0 and 4.6 by vendor and frequency; papers rarely say which.

## 4. Mesh resolution

- Automatic mesh (`"mesh": {"mode": "design"}`); overrides such as `cells_per_wavelength` in
  `mesh.overrides`. `render_design` with `show_mesh: true` shows whether a narrow gap, slot or
  feed strip has cells across it.
- Mesh convergence study: in the app, Simulation › Mesh › Mesh convergence… (densities 15, 20, 30,
  40 cells/λ; stops when resonance moves < 0.5 %, |S11| < 1 dB and Dmax < 0.2 dB), or
  `fairbeam converge <design>.design.json` in a terminal. It is not an MCP tool; ask the engineer
  to run it, or run a few densities by setting `mesh.overrides.cells_per_wavelength` and comparing
  `get_results`, after telling the user the total run time.
- A resonance that still moves between densities means no number from this design is final.

## 5. Boundary distance and type

- Air to the open boundary: `mesh.pad` (mm). Empty means a quarter wavelength at f_min. Too close a
  boundary shifts resonance, adds ripple and corrupts the far field. Check by increasing `pad`
  (for example to λ/2) and seeing whether the result moves.
- `MUR` is cheaper, `PML_8` absorbs better (8 extra cells). Use PML for a final comparison of
  patterns and for low-reflection structures.
- `PEC` on a face is an infinite ground (or an electric symmetry plane); `PMC` a magnetic symmetry
  plane. With PEC or PMC boundaries Fairbeam corrects Dmax and radiated power for the mirrored
  half space. A paper with a finite ground compared against a PEC boundary will differ in gain and
  back radiation.

## 6. Port model vs the paper's feed

- A lumped port is an ideal source across a small gap. A real SMA or coax probe adds the connector
  and pin inductance; a longer port gap adds series inductance, which shifts the resonance and the
  impedance of probe-fed patches.
- Probe feed: the port runs from the ground plane to the patch along z; compare the probe position
  with the paper. Edge or microstrip feed: the port sits across a gap at the line end; the
  reference plane is there, not at a connector.
- Waveguide feed: a `waveguide` port with the right `mode`, `a`, `b`; the guide must run into a PML
  behind the port.
- `microstrip`, `cpw` and `coaxial` ports exist but are experimental (docs/PLANAR-PORTS.md,
  docs/COAXIAL-PORTS.md). If one is used, say so in the report.
- Reference impedance: `ports[].z_ref_ohm`; `export_touchstone` can renormalize to 50 Ω.
- If the paper used CST discrete or waveguide ports or an HFSS wave port with de-embedding, the
  reference plane differs; compare impedance with that in mind.

## 7. Conductors

- PEC (no `conductivity`) vs lossy metal (`conductivity` in S/m and sheet `thickness` in mm).
  Copper instead of PEC lowered the patch starter's efficiency from 88.2 % to 86.5 % and gain from
  6.21 to 6.12 dBi: small for patches, larger for small or high-Q antennas.
- Thin copper (17–70 µm) is built as a zero-thickness sheet on the substrate side; this is
  intended and changes the fields very little. Thick lossy volumes behave almost like PEC because
  the mesh never resolves the skin depth.
- Wires stay perfect conductors; their radius matters for the resonance.

## 8. Finite ground and substrate

- Papers often simulate with an infinite substrate or ground and measure a finite board. Model the
  board the paper measured when comparing with measurement; model what the paper simulated when
  comparing with its simulation.
- Ground size moves the resonance slightly and changes back radiation, front-to-back ratio and
  gain; for monopoles and small antennas the ground is part of the radiator.

## 9. Frequency band and far field

- The band must cover the resonance with margin; a band edge inside the matched region gives a
  band with `touches_band_edge` and a lower-bound width.
- Far-field values exist only at the design's `far_field.frequencies`; compare gain at the
  paper's frequency, not at whatever frequency was computed.
- Gain types: Dmax (directivity), gain = efficiency × Dmax, realized gain = gain × (1 − |S11|²).

## 10. The paper itself

- Missing or inconsistent dimensions (record them in `paper_notes.md`).
- Figures that are idealized drawings rather than to scale.
- Simulated curves made with another solver's defaults (mesh, ports, an added connector model).
- Measured results include fabrication tolerance, connector, cable and chamber effects.
- Results that look better than the physics allows (bandwidth for the given Q, efficiency for the
  given size) are worth a note, not an accusation.

## 11. Formulas

- If a design formula from the paper set a dimension, check the `paper-formula-falsify` audit
  (`formula_audit_report.md`). If it was skipped, run it now.

## Recording

For each item checked, record in `verification_report.md`: what was checked, the evidence (run
name, value before and after), and whether it explains the deviation. Unchecked items stay listed
as open.
