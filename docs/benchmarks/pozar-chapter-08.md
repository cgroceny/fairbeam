# Chapter 8 fixed-support TEM comparison

## Example 8.1, page 386

The fixed-support family compares a 50 Ω, 10 mm capacitively loaded TEM cell with a circuit cascade over 2.4–3.2 GHz. The two configurations place the same 2.666 pF incremental capacitance at one location or distribute it over three columns with a 15.625 µm pitch. The source and measurement planes, PEC and PMC planes, 1 mm physical PML extent, and 24.4828604 fs time step are fixed across the interior mesh refinement. The circuit reference uses the corresponding TEM line lengths and the same capacitor locations.

Fairbeam on Windows used four CPU threads and an openEMS 0.37.0-rc3 study build. Twelve excitations completed their source and the exact −100 dB energy stop. Each mesh and load configuration used two independent source columns. A separate replay read the raw probe traces and recovered the complex S matrices.

| Mesh | Native cells | Complex S error, point | Complex S error, three columns | Point-to-three-column S difference |
| --- | ---: | ---: | ---: | ---: |
| 4 | 34,170 | 0.0000280385 | 0.0000209125 | 0.000615395 |
| 6 | 97,400 | 0.0000222261 | 0.0000250869 | 0.000610121 |
| 8 | 210,210 | 0.0000322161 | 0.0000246839 | 0.000623848 |

The largest successive mesh difference was 0.0000427963 in complex S and 0.003651° in transmission phase. The largest point-to-three-column phase difference was 0.037195°. All four mesh comparisons and all three load-distribution comparisons passed their frozen limits. The previous 25.637092 fs clock gave mesh-4 complex differences of 0.0000182462 and 0.0000123737 for the two loads. That clock comparison bounds one perturbation. The original varying-support geometry and the whole textbook example remain outside this scope. [Fixed-support results and replay details](https://github.com/ismailakdag/fairbeam/pull/381)

## Reproduction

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
