# Simulation settings in Fairbeam

Source of truth: `docs/DESIGNER.md` › "Simulation settings" and "Checks", `docs/RESULTS.md`
("How results are computed"), `docs/MCP.md`, `docs/BUNDLE.md` › `run`.

## Frequency band (`simulation.f_min`, `simulation.f_max`, GHz)

- f_max sets the mesh (λ at f_max); f_min sets the air padding (λ at f_min) and how long low
  frequencies take to ring down.
- Cover the evaluation band with margin, e.g. `"f0*0.6"` to `"f0*1.4"`. Record the solver band and
  the evaluation band separately in a report.
- f_max / f_min > 50 is flagged (`f-ratio`). The excitation is a DC-free Gaussian-derivative pulse,
  so wide bands still converge, but the mesh follows f_max and the run time f_min.
- `run_simulation(points=...)` sets the number of frequency samples (11–4001, default 801). For a
  narrow, high-Q resonance use more points; FDTD gives every sample directly (no interpolated sweep).

## End criterion and timestep limit

| Key | Values | Guidance |
| --- | --- | --- |
| `simulation.end_criteria_db` | −10 … −300 dB (default −60) | −40: quick look (resonance and Dmax already settled); −50/−60: S11 depth, efficiency, numbers you report; high-Q structures may need −70 |
| `run_simulation(end_criteria_db=...)`, `parameter_sweep(end_criteria_db=...)` | ≤ −10 | per-run override without editing the design |
| `simulation.max_timesteps` | empty/`"auto"` or an integer | auto: at least 60,000, the pulse and its decay, or ~1e11 cell-steps (up to 600,000) |

- On the patch example: −40 dB gave |S11| −24 dB and efficiency 0.86, −60 dB gave −37 dB and 0.95:
  the un-radiated ring-down corrupts accepted power. Do not report efficiency from a −40 dB run.
- `excitation-too-long`: the pulse needs more than half the timestep limit because a tiny cell made
  the timestep tiny (error at or above the limit).
- `slow-ringdown`: a thin low-loss substrate (RT5880 at 0.254 mm rings ~50 ns, ~280,000 timesteps)
  needs room; an explicit limit below the estimate warns.
- After a run, `get_results` → `run.converged`, `run.hit_timestep_limit`, `run.final_energy_db` (or
  `final_energy_bound_db`). A run that hit the limit is diagnostic only; do not rank variants on it.

## Far field (NF2FF)

- `far_field.enabled` (default true) and `far_field.frequencies` (GHz expressions; empty: the |S11|
  minimum of each matched band, at most 4). Frequencies must lie in the band (`ff-band` error).
- The NF2FF box is built from mesh lines inside the air padding; keep the automatic λ/4 pad.
- `far_field.theta_step` / `phi_step` (degrees, 0.25–90, default 3° and 5°). Finer steps sample
  narrow beams; they do not improve accuracy.
- Optional: `far_field.phase_center`, `far_field.faces` (six booleans x−…z+, e.g. leave out the face a
  feed waveguide crosses), `far_field.circular: true` (RHCP/LHCP, axial ratio),
  `far_field.complex_fields: true` (Ludwig-3 co/cross-pol, XPD).
- Results: `dmax_dbi`, `rad_efficiency` (Prad / P_acc), `gain_dbi`, `realized_gain_dbi`
  (× (1 − |S11|²)). Efficiency above 100 % is flagged in `qa_warnings`: treat it as a convergence or
  boundary problem, not physics.

## Monitors (must be set before the run)

| Monitor | JSON | Notes |
| --- | --- | --- |
| Surface current | `monitors.currents: ["f0", ...]` | maps on metal sheets |
| Field planes | `monitors.field_planes: [{"quantity": "E", "normal": "z", "position": "h + 1", "frequencies": ["f0"]}]` | ≤ 4 planes, ≤ 4 frequencies each; optional `"component": "x"`; peak phasor for 1 W incident |
| Efficiency over the band | `monitors.efficiency: {"points": 21}` | 3–201 points; needs the far field on |

Pick the working frequency plus one or two band edges or resonances; keep the same monitor
frequencies across a sweep so the maps compare.

## Coarse-first workflow

1. `check_design` (no errors) → `render_design` → `estimate_run` (tell the user the range).
2. Coarse run: classic `cells_per_wavelength` 15 or automatic defaults, `end_criteria_db: -40`.
   Use it to find the resonance and tune dimensions (`set_parameters`, `parameter_sweep` on one or two
   parameters).
3. Final design: `end_criteria_db: -60`, far field and monitors at the reported frequencies.
4. Mesh convergence (see `mesh.md`) before quoting resonance to better than ~1 %, S11 depth, gain or
   efficiency.
5. Runs go one at a time on the user's machine. Prefer coarse runs for smoke tests; never start
   several heavy runs at once.

## Engines

`run_simulation(engine="cpu"|"gpu")` when the server has both (`status` lists them). Coaxial ports
refuse GPU. The bundle records the engine that ran (`run.engine`).

## Not available

Frequency-domain solver and its sample-interval control, AR-filter, adaptive port meshing, energy
balance limits, simultaneous multi-port excitation, hardware-acceleration tuning beyond CPU/GPU and
threads.
