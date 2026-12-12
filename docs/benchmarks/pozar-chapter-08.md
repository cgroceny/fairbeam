# Chapter 8 TEM comparisons

## Example 8.1, page 386

The fixed-support family compares a 50 Ω, 10 mm capacitively loaded TEM cell with a circuit cascade over 2.4–3.2 GHz. The two configurations place the same 2.666 pF incremental capacitance at one location or distribute it over three columns with a 15.625 µm pitch. The source and measurement planes, PEC and PMC planes, 1 mm physical PML extent, and 24.4828604 fs time step are fixed across the interior mesh refinement. The circuit reference uses the corresponding TEM line lengths and the same capacitor locations.

Fairbeam on Windows used four CPU threads and an openEMS 0.37.0-rc3 study build. Twelve excitations completed their source and the exact −100 dB energy stop. Each mesh and load configuration used two independent source columns. A separate replay read the raw probe traces and recovered the complex S matrices.

| Mesh | Native cells | Complex S error, point | Complex S error, three columns | Point-to-three-column S difference |
| --- | ---: | ---: | ---: | ---: |
| 4 | 34,170 | 0.0000280385 | 0.0000209125 | 0.000615395 |
| 6 | 97,400 | 0.0000222261 | 0.0000250869 | 0.000610121 |
| 8 | 210,210 | 0.0000322161 | 0.0000246839 | 0.000623848 |

The largest successive mesh difference was 0.0000427963 in complex S and 0.003651° in transmission phase. The largest point-to-three-column phase difference was 0.037195°. All four mesh comparisons and all three load-distribution comparisons passed their frozen limits. The previous 25.637092 fs clock gave mesh-4 complex differences of 0.0000182462 and 0.0000123737 for the two loads. That clock comparison bounds one perturbation. The original varying-support geometry and the whole textbook example remain outside this scope. [Fixed-support results and replay details](https://github.com/ismailakdag/fairbeam/pull/381)

### Reproduction

Use the fixed-support fixture and a CPU openEMS environment with exact stopping. Run from `python/` at the [recorded source revision](https://github.com/ismailakdag/fairbeam/tree/5c8f1f6b9f05d01f8914766d528be7346b9f835d) or use the current fixture for a fresh source epoch. Use new output directories outside the checkout. Run one command at a time.

```powershell
python -m unittest tests.test_loaded_tem_cell_fixture tests.test_loaded_tem_fixed_support -q
$study = 'D:/study/fixed-tem-ch08'
foreach ($mesh in 4, 6, 8) {
    $pilot = Join-Path $study ('pilot-n' + $mesh)
    python -m tests.test_loaded_tem_fixed_support --pilot --mesh $mesh --control element --out $pilot
    if ($LASTEXITCODE -ne 0) { throw 'The same-mesh timing pilot failed.' }
    $rate = (Get-Content -Raw (Join-Path $pilot 'progress.json') | ConvertFrom-Json).result.conservative_rate_mcps
    foreach ($control in 'ordinary', 'element') {
        $load = if ($control -eq 'ordinary') { 'point' } else { 'spread' }
        $case = Join-Path (Join-Path $study 'full') ('n' + $mesh + '_' + $load)
        python -m tests.test_loaded_tem_fixed_support --fdtd --mesh $mesh --control $control --rate-mcps $rate --out $case
        if ($LASTEXITCODE -ne 0) { throw 'The fixed-support measurement failed.' }
    }
}
python -m tests.test_loaded_tem_fixed_support --study --out (Join-Path $study 'full')
```

Read `fixed_geometry_mesh_passes` for this limited comparison. See the [fixture](../../python/tests/test_loaded_tem_fixed_support.py) and [worker-closing checks](https://github.com/ismailakdag/fairbeam/pull/390) for source and failure handling.

## Example 8.9, page 442

The separate N4 capacitor-coupled design uses an effective 50 Ω TEM line, a 2 GHz center frequency, a 10% fractional bandwidth and a 0.5 dB ripple target. The native lossless circuit dual represents each series capacitor by the shunt inductance `L = C Z₀²`. The reference uses the nominal element values and line lengths in an independent cascade. The port-wave signs transform the native dual back to the original two-port convention.

At mesh 0, reducing only the physical-region axial cell limit from 1.8 to 1.2 mm reduced the worst filter complex S error from 0.02602338 to 0.01128329. Both meshes used the same transverse grid, PML pitch, source and measurement planes, and 0.689892869 ps clock. The refined mesh used 6,900 native cells, up from 4,820. The filter stopped at 176.45045 ns with an exact −110 dB energy limit and a 230 ns cap. The coarse through and single-element controls used a 120 ns cap and an exact −100 dB limit. [Axial mesh control and source-pair replay](https://github.com/ismailakdag/fairbeam/pull/446)

| Mesh | Filter complex S error, 1.5–2.5 GHz | Worst transmission phase error | Filter attenuation at 2.2 GHz |
| --- | ---: | ---: | ---: |
| 0, axial control | 0.01128329 | 0.66627° | 25.64693 dB |
| 1 | 0.01154225 | 0.68235° | 25.64558 dB |
| 2 | 0.00655738 | 0.38708° | 25.62561 dB |
| 3 | 0.00418039 | 0.24800° | 25.61325 dB |
| Circuit | | | 25.59567 dB |

All 36 source columns completed naturally on Windows with one CPU thread, using the openEMS 0.37.0-rc3 study build and [optional excitation initialization patch](https://github.com/ismailakdag/fairbeam/pull/402). The nine successive mesh comparisons included the filter, through and single-element fixtures. Their maxima were 0.00498493 in complex S and 0.295353° in transmission phase, with limits of 0.005 and 0.5°. Six independent checks at mesh 2 covered the energy limit, time step, boundary, reference plane, source and transverse span. Their maxima were 0.00019901 and 0.146689°, with limits of 0.0025 and 0.2°.

The N4 effective-TEM circuit passes these comparisons and the 20 dB attenuation requirement. The original N3 design produced about 15.348 dB at 2.2 GHz against 15.335 dB in its circuit reference, so that design still misses the requirement. Physical microstrip fabrication and conductor loss are outside the recorded scope. [Original circuit fixture and scope](https://github.com/ismailakdag/fairbeam/pull/325)

### Reproduction

Use the Fairbeam test fixture with the CPU source correction linked above. From `python/`, run the coarse-axis source pairs and replay the raw traces as follows. Use fresh output directories and run one command at a time.

```powershell
python -m unittest tests.test_cap_coupled_bandpass_fixture -q
$study = 'D:/study/cap-bandpass-axial-n0'
foreach ($kind in 'through', 'element', 'filter') {
    $case = Join-Path $study $kind
    python -m tests.test_cap_coupled_bandpass_fixture --fdtd --order 4 --mesh 0 --kind $kind --control axial-n0 --rate-mcps 45 --out $case
    if ($LASTEXITCODE -ne 0) { throw 'The source pair failed.' }
    python -m tests.test_cap_coupled_bandpass_fixture --compare --out $case
    if ($LASTEXITCODE -ne 0) { throw 'The raw-trace replay failed.' }
}
```

The through and single-element meshes 1–3 use `ordinary`, 120 ns and −100 dB.

```powershell
foreach ($mesh in 1, 2, 3) {
    foreach ($kind in 'through', 'element') {
        $case = Join-Path $study "n$mesh-$kind"
        python -m tests.test_cap_coupled_bandpass_fixture --fdtd --order 4 --mesh $mesh --kind $kind --rate-mcps 45 --out $case
        if ($LASTEXITCODE -ne 0) { throw 'The source pair failed.' }
    }
}
```

For the extended filter pairs, save the following as `D:/study/reproduce_n4.py`. Meshes 1–3 use `time` and −110 dB. The energy-limit control uses `ordinary` and −100 dB. The other controls use their named fixture geometry and −110 dB. All use a 230 ns cap. In the time-geometry rows the fixture subtracts 10 dB from `END_DB`.

```python
import argparse
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from tests import cap_coupled_bandpass_fixture as fixture
from tests import test_cap_coupled_bandpass_fixture as runner

CAP = 230e-9
PROFILES = {
    'n1': (1, 'time', -100.),
    'n2': (2, 'time', -100.),
    'n3': (3, 'time', -100.),
    'energy': (2, 'ordinary', -100.),
    **{name: (2, name, -110.) for name in ('dt', 'boundary', 'plane', 'source', 'yspan')},
}

parser = argparse.ArgumentParser()
parser.add_argument('profile', choices=PROFILES)
parser.add_argument('out', type=Path)
parser.add_argument('--port', type=int, choices=(1, 2))
args = parser.parse_args()
out = args.out.resolve()
if out.is_relative_to(fixture.ROOT):
    parser.error('Use an output directory outside the checkout')
mesh, control, base_limit = PROFILES[args.profile]
with patch.multiple(fixture, CAP_S=CAP, END_DB=base_limit):
    if args.port is not None:
        fixture.capture(out / f'port{args.port}', mesh, args.port,
                        kind='filter', control=control, cap_s=CAP, order=4)
        sys.exit(0)
    out.mkdir(parents=True, exist_ok=False)
    runner.freeze(out, mesh, 'filter', 'pec', control, CAP, order=4)
    for port in (1, 2):
        log = out / f'port{port}.log'
        command = [sys.executable, str(Path(__file__).resolve()), args.profile,
                   str(out), '--port', str(port)]
        with log.open('x', encoding='utf-8') as stream:
            subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT,
                           check=True, timeout=1800)
        report = out / f'port{port}' / 'report.json'
        record = json.loads(report.read_text(encoding='utf-8'))
        record.update(native_header=fixture.audit_header(log.read_text(encoding='utf-8'), record),
                      native_log_sha256=fixture.sha(log))
        fixture.save(report, record)
        fixture.read(report.parent)
    _, result = fixture.matrix(out)
    print(json.dumps(result, indent=2, allow_nan=False))
```

From `python/`, set `PYTHONPATH` so that the external script and its workers use the checkout's fixtures.

```powershell
$env:PYTHONPATH = (Get-Location).Path
foreach ($profile in 'n1', 'n2', 'n3', 'energy', 'dt', 'boundary', 'plane', 'source', 'yspan') {
    python D:/study/reproduce_n4.py $profile (Join-Path $study $profile)
    if ($LASTEXITCODE -ne 0) { throw 'The source pair failed.' }
}
```

Read `matrix.npz` from each pair. Apply the fixture's `difference` to adjacent meshes for each fixture and to the six mesh-2 filter controls against its nominal matrix. Apply `align_plane` to the `plane` matrix before its comparison. A candidate requires the raw source, probe and stop checks as well as the target and independent comparisons.
