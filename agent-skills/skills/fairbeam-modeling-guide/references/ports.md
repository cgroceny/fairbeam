# Ports in Fairbeam

Source of truth: `docs/DESIGNER.md` › "Ports and resistors", `docs/PLANAR-PORTS.md`,
`docs/COAXIAL-PORTS.md`, `docs/MULTIPORT.md`. Port JSON lives in `ports[]` of the design.

## Choosing a port

```
Is the feed a small gap between two conductors (dipole gap, probe from ground to patch,
strip end to ground, slot across)?
├── yes → lumped port (the default, fully supported)
└── no → is it a rectangular hollow waveguide?
        ├── yes → waveguide port (TE modes only), guide runs into a PML face behind it
        └── no → microstrip/CPW line or coax?
                ├── native `microstrip` / `cpw` / `coaxial` port (experimental, see below)
                └── or a lumped port at the line end (state this in the report)
```

| Feed in the paper | Fairbeam port | Notes |
| --- | --- | --- |
| Dipole center gap | lumped, `direction` along the gap | `R` 50 or 73 Ω; report the reference used |
| Coax probe under a patch | lumped from the ground face to the patch face, `direction: "z"` | keep it ~0.15 × resonant length off center (`port-at-null`) |
| Microstrip edge feed / inset feed | lumped from the ground to the strip end at the substrate edge | or experimental `microstrip` port |
| CPW-fed monopole | lumped across a gap, or experimental `cpw` port | |
| Aperture/slot coupling | lumped at the microstrip feed line end | |
| Rectangular waveguide | `waveguide`, `mode: "TE10"`, `a`, `b` | the properties show cut-off; `wg-cutoff` blocks a band below it |
| Coax connector (SMA) | lumped probe, or experimental `coaxial` (CPU only) | |
| Differential feed (two gaps, one port) | lumped port with a `group` of feeds (Series, second feed polarity −1) | |

## Lumped port

```json
{"type": "lumped", "number": 1, "R": 50,
 "start": [x0, y0, z0], "stop": [x1, y1, z1], "direction": "z", "excite": true}
```

- `start` and `stop` touch the two conductors: from the face of one to the face of the other.
  A probe feed differs only along `direction`. A strip/sheet port may have width across one
  transverse axis; width in both transverse axes is a volume (`port-volume` warning).
- Metal across the middle of the port shorts it (`port-in-metal` error). An end only reaching into
  metal is a warning with a one-click fix that moves it onto the face.
- An end in the air (`port-floating`) is not connected to anything.
- Thin copper is built as a sheet; port ends inside the drawn copper move onto the sheet.
- `R` is the physical source/termination resistance and the S-parameter reference. Positive real.
- Optional `reference_impedance: {"real": R, "imag": X}` is postprocessing metadata only (a Kurokawa
  power-wave reference); it does not change the physical source.
- `excite: false` leaves the port as a matched termination.

## Waveguide port

```json
{"type": "waveguide", "number": 1, "mode": "TE10", "a": 22.86, "b": 10.16,
 "start": [...], "stop": [...], "direction": "z", "excite": true}
```

- `a` (broad wall) along axis (direction + 1) % 3, `b` along (direction + 2) % 3.
- Excitation in the `start` plane, probes in the `stop` plane; an excited port needs length along
  `direction`.
- openEMS excites **TE modes only**; no TM modes, no multi-mode ports.
- Terminate the guide in a PML face behind the port (pad 0 on that face lets the guide run into the
  boundary); the reference impedance is Z_TE, frequency dependent (`z_ref_f` in the bundle).

## Native microstrip, CPW and coaxial ports (experimental)

`type: "microstrip"`, `"cpw"` (native `AddMSLPort` / `AddCPWPort`) and `"coaxial"`
(`AddCoaxialPort`, CPU only, GPU refused) exist but are marked experimental: construction does not
qualify accuracy. They need exact metal mesh planes, measurement planes inside the port and
outside PML, and a mesh convergence check. Planar ports take `reference_ohm` (default 50) as the
output-wave reference. Use them when a paper's waveguide port on a line matters; otherwise a lumped
port at the line end is the robust choice. Always state which one you used.

## Lumped elements (terminations, loads)

`resistors[]` entries are lumped R, L, C (series or parallel topology) between two points along a
direction, e.g. a 100 Ω Wilkinson resistor or a loading capacitor. Native RLC needs openEMS ≥ 0.37.

## Multiport

- Several ports with `excite: true`: Fairbeam runs once per driven port (others terminated in
  their `R`) and stores the S-matrix in `results.sparams` (`S = B A⁻¹` when complete).
- The full matrix needs every port driven; `export_touchstone` refuses an incomplete matrix.
- Check `sparams.qa.reciprocity_max` (FDTD typically 1e-4..1e-2) and `passive`.
- No simultaneous excitation in one run; array weights are applied to embedded element patterns
  afterwards (`docs/ARRAYS.md`).

## Reference impedance and renormalization

- Lumped port: the reference is `R`. To compare with a paper normalized to 50 Ω while the port is
  73 Ω, export with `export_touchstone(..., z_ref_ohm=50)`.
- `export_touchstone` with `z_ref_ohm: 0` or `null` keeps the ports' own references.
- Complex references (Designer port postprocessing) disable Touchstone export; CSV remains.
