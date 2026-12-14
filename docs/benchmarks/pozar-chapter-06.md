# Chapter 6: qualified resonator comparison scopes

This record identifies examples by number and page and reports our own models, equations and measured results. No textbook text, figures, tables, solution steps or PDF excerpts are included. The dielectric and TEM circuit cohorts used the bundled openEMS 0.37.0rc3 on Windows and ran serially with four threads for 6.3 and one thread for 6.1, 6.4 and 6.6. The conducting-sheet, open cylindrical and radial-PMC sections identify their study runtimes. Frozen inputs, source snapshots and raw records remain outside Git.

Qualification is limited to the quantities and physical assumptions below. Each accepted cohort passes its independent target, both successive mesh-change limits, independent controls, excitation completion, confirmed native stopping criterion, probe quality and source/runtime/input/data identities. These are finite sampled agreement scopes; no asymptotic order, complete practical design or unmeasured loss partition is asserted.

## Accepted scopes

For a separate opt-in Windows experiment on conductor loss in the air-filled
coax, see [Periodic conducting sheets and PMC ends](coax-periodic-sheets.md).
Its results do not change the qualification of any bundled runtime below.

| Example / page | Declared model and accepted quantity | Final result | Reproduction source |
|---|---|---|---|
| 6.1 / 280 | Ideal axisymmetric half-wave PTFE-filled TEM, opaque PEC backing, PMC open ends; dielectric-loss frequency and unloaded Q | 4.999940440 GHz / Q=2506.838519 | [PR #76](https://github.com/ismailakdag/fairbeam/pull/76), [PR #77](https://github.com/ismailakdag/fairbeam/pull/77) |
| 6.2 / 283 | Boxed microstrip dielectric Q at the measured frequency | 4.949102662 GHz / Q=2837.276121 | [Boxed dielectric-Q reproduction](#boxed-dielectric-q-reproduction) |
| 6.2 / 283 | Open microstrip dielectric Q from matched pole-rate subtraction | 4.577298097 GHz / Q=2784.211721 | [Open dielectric-Q reproduction](#open-dielectric-q-reproduction) |
| 6.2 / 283 | Open PEC microstrip resonance with an independently calculated end extension | 4.971713085 GHz against 5 GHz | [Calculated resonance reproduction](#calculated-open-strip-resonance-reproduction) |
| 6.3 / 287 | Closed homogeneous PEC rectangular cavity, TE101 and TE102; dielectric-loss frequency and unloaded Q | 4.997516601 / 4.997517431 GHz; Q=2502.413526 / 2505.063655 | [PR #82](https://github.com/ismailakdag/fairbeam/pull/82) |
| 6.3 / 287 | Closed rectangular TE101 and TE102 cavities with a conducting-sheet wall model, frequency and unloaded Q | 4.997372318 / 4.997415713 GHz, Q=8401.281230 / 11883.770548 | [Rectangular fixture](https://github.com/ismailakdag/fairbeam/pull/82) |
| 6.3 / 287 | Bulk-copper half-space at the 5 GHz cavity frequency | `Z_s = (18.450544279 + j18.438168687) mΩ` | [Copper surface reproduction](#copper-surface-reproduction) |
| 6.4 / 292 | Closed axisymmetric PEC cylindrical TE011 cavity; dielectric-loss frequency and unloaded Q | 4.997385661 GHz / Q=2481.651487 | [PR #83](https://github.com/ismailakdag/fairbeam/pull/83) |
| 6.4 / 292 | Frequency and unloaded Q of the closed TE011 cavity with dielectric loss and conducting-sheet walls | 4.997388749 GHz / Q=2307.258923 | [Combined-loss reproduction](#combined-loss-reproduction) |
| 6.4 / 292 | Common-time frequency and unloaded Q of the closed TE011 conducting-sheet cavity | 4.997566633 GHz / Q=29320.294211 | [Conductor-only reproduction](#conductor-only-reproduction) |
| 6.5 / 297 | Open radiating cylinder on fixed-profile Cartesian meshes, with separate radiation-only and total pole Q and dielectric damping | Lossless 3.311187606 GHz / Q=151.653596, with dielectric loss 3.311173496 GHz / Q=132.856609 | [Cartesian open-cylinder comparison](#cartesian-open-cylinder-comparison) |
| 6.6 / 302 | Our homogeneous PEC/PMC conductive-TEM circuit dual, mapped shunt L; complex reflection, loaded resonance and Q | Critical coupling: 4.920224440 GHz / Qloaded=310.525508 | [PR #87](https://github.com/ismailakdag/fairbeam/pull/87) |

## Dielectric-loss resonators

For 6.1 our inner and outer radii are 1 mm and 4 mm, epsilon_r=2.08, nominal loss tangent 0.0004 and f0=5 GHz. Length is c/(2*f0*sqrt(epsilon_r)); the independent frequency reference is c/(2*l*sqrt(epsilon_r)). The nominal dielectric Q target is 2500. Constant electric conductivity is used rather than a frequency-independent loss tangent.

For 6.3 our a=47.55 mm, b=22.15 mm, epsilon_r=2.25 and nominal loss tangent 0.0004. Mode lengths are d=m*pi/sqrt(k0^2-(pi/a)^2), m=1,2, with k0=2*pi*f0*sqrt(epsilon_r)/c and f0=5 GHz. The reference is f=c/(2*sqrt(epsilon_r))*sqrt((1/a)^2+(m/d)^2).

For 6.4 our epsilon_r=2.08, nominal loss tangent 0.0004, radius 27.400801720 mm and length 54.801603439 mm. With xprime01=3.8317059702 (the first nonzero J1 root), f=c/(2*pi*sqrt(epsilon_r))*sqrt((xprime01/R)^2+(pi/l)^2). The mesh includes r=0 and a closed full azimuth; multigrid is not used.

The 6.3/6.4 Q reference accounts for the constant conductivity at measured frequency: Qd=2*pi*f*epsilon/kappa=f/(5 GHz*0.0004). All three fixtures extract a free signed field pole from two probes and three post-source windows. An independently fitted native FAST ENERGY envelope checks damping; it supplies no analytic Q to the field fit. Growing or zero-damping controls do not produce a physical finite loss Q.

| Example / mode | Mesh | f (GHz) | Q |
|---|---|---:|---:|
| 6.1 TEM | radial 8, azimuth 4 | 4.999708286 | 2503.488881 |
| 6.1 TEM | radial 12, azimuth 4 | 4.999886803 | 2503.618972 |
| 6.1 TEM | radial 16, azimuth 4 | 4.999940440 | 2506.838519 |
| 6.3 TE101 | 18 | 4.994812893 | 2497.638081 |
| 6.3 TE101 | 22 | 4.996529975 | 2496.623516 |
| 6.3 TE101 | 26 | 4.997516601 | 2502.413526 |
| 6.3 TE102 | 18 | 4.994823275 | 2493.176906 |
| 6.3 TE102 | 22 | 4.996535408 | 2497.082921 |
| 6.3 TE102 | 26 | 4.997517431 | 2505.063655 |
| 6.4 TE011 | radial 24, azimuth 8 | 4.995352741 | 2514.092625 |
| 6.4 TE011 | radial 28, azimuth 8 | 4.996585414 | 2486.892960 |
| 6.4 TE011 | radial 32, azimuth 8 | 4.997385661 | 2481.651487 |

| Scope | Successive frequency changes / % | Successive Q changes / % | Independent control changes |
|---|---|---|---|
| 6.1 TEM | 0.003570 / 0.001073 | 0.005196 / 0.128596 | Doubled azimuth and increased PEC backing: field pole unchanged within stored precision |
| 6.3 TE101 | 0.034342 / 0.019733 | 0.040621 / 0.231914 | Doubled backing: 0 / 0% |
| 6.3 TE102 | 0.034243 / 0.019640 | 0.156668 / 0.319602 | Doubled backing: 0 / 0% |
| 6.4 TE011 | 0.024653 / 0.016005 | 1.081888 / 0.210764 | Doubled backing and azimuth: 0 / 0% |

Frozen target frequency/Q limits are 0.2%/3%, both successive mesh limits 0.05%/2%, and independent-control limits 0.02%/1%. The 6.1 Q mesh change grows at the final refinement; qualification uses both declared finite limits, not a claimed convergence order. Native requested stops are -80 dB for 6.1 and -70 dB for 6.3/6.4. The native FAST ENERGY proxy is EPS0*sum(V^2)+MU0*sum(I^2), not a physical stored-energy volume integral. All source, sampling, pole-window, proxy residual/uncertainty/span/agreement and native-header checks must pass.

## Boxed dielectric Q for 6.2

Our 22.418017399 mm by 5.117111454 mm microstrip sits on a 1.59 mm substrate with relative permittivity 2.08 and constant conductivity 0.000231431211659 S/m. The transverse symmetry plane and prescribed open-end plane use PMC. The other faces, including the longitudinal symmetry plane, use PEC. The two probes measure a free decay pole. The distributed uniform-line Q is evaluated at the measured resonance, using the same loss formula and frozen thresholds as the original fixture.

| Mesh and transverse air clearance | Native cells | Time step / ps | Natural −70 dB stop / µs | Measured Q | Distributed reference Q | Independent energy Q |
|---|---:|---:|---:|---:|---:|---:|
| n4, 6 substrate heights | 20,832 | 0.339198756 | 1.438275653 | 2816.188081 | 2914.128028 | 2816.210355 |
| n6, 6 substrate heights | 38,880 | 0.241740916 | 1.434823233 | 2833.213173 | 2914.581461 | 2833.579314 |
| n8, 6 substrate heights | 63,720 | 0.185148635 | 1.431217463 | 2837.276121 | 2914.723301 | 2837.676401 |
| n6, 8 substrate heights | 44,370 | 0.241740916 | 1.434989550 | 2833.891274 | 2914.234247 | 2833.850404 |

The maximum Q target error is 3.360866% against a 5% limit. Successive mesh differences are 0.604544% and 0.143404%. The same-clock box clearance changes Q by 0.023934%. All three limits are 3%. The four Windows CPU records used bundled openEMS 0.37.0rc3 and four host threads serially. Replaying the original voltage samples and native energy proxy reproduces each 22–40 ns pole and the tabulated Q. The energy proxy is an independent decay measurement.

The n8 frequency is 4.949102662 GHz. Its 1.017947% difference from the fixed 5 GHz target exceeds the 1% limit. The closed-box result qualifies the dielectric Q at the measured resonance. The 5 GHz frequency target and the open resonator remain outside this scope.

### Boxed dielectric-Q reproduction

Use the [extended 1600 ns acquisition recipe in PR #81](https://github.com/ismailakdag/fairbeam/pull/81#approved-extended-decay-controls-2026-10-10), including the separately listed coarse n4 case. Run the four acquisitions serially with the bundled Windows runtime in fresh output directories. The recipe retains the native log and uses the fixture's original header audit. The merged fixture revision 352e9c00 retains the numerical and measurement code used for the acquisitions.

The following extracts the Q scope from the four acquired directories. Pass the parent directory containing the four acquisition folders to the script and run with the Fairbeam Python environment and its `python/` source directory on the import path.

```python
import sys
from pathlib import Path

from tests import microstrip_resonator_fixture as f

root = Path(sys.argv[1])
records = {}
for n, air in [(4, 6), (6, 6), (8, 6), (6, 8)]:
    out = root / f"boxed_dielectric_n{n}_air{air}_1600ns"
    row = f.read(out)
    assert all(row[name] for name in (
        "stopped", "grid_ok", "clock_ok", "header_ok", "probe_clock_ok",
        "field_stable", "energy_proxy_passes",
    ))
    assert row["q_target_rel"] <= f.GATES["q_target"]
    records[n, air] = row
    print(n, air, row["f_hz"], row["q"], row["distributed_q_reference"])
for before, after, gate in [
    ((4, 6), (6, 6), "q_mesh"), ((6, 6), (8, 6), "q_mesh"),
    ((6, 6), (6, 8), "q_control"),
]:
    change = abs(records[after]["q"] / records[before]["q"] - 1)
    assert change <= f.GATES[gate]
    print(before, after, change)
```

## Open microstrip dielectric Q for 6.2

The 22.418017399 mm strip uses the open-end geometry, four host threads and the bundled Windows openEMS 0.37.0rc3 runtime. Eight serial acquisitions completed the same broadband source and reached an exact −70 dB energy bound at 36.16–37.63 ns. Within each pair, the geometry, source, time step, two probes and three observation windows agree. The substrate conductivity is 0 for the PEC-only pair member and 0.000231431211659 S/m for the dielectric-loss member.

For each probe and window, subtract the PEC-only amplitude decay rate from the dielectric-loss decay rate. The additional decay rate gives `Q_d = π f_d / mean(α_d − α_PEC)`, with `f_d` the mean dielectric-loss pole frequency. The reference is the distributed dielectric Q evaluated at `f_d`. Independent global energy and local probe fits pass for each record. The largest spread across the six paired Q estimates is 0.114311%.

| Mesh | Cells per acquisition | Time step / ps | Frequency / GHz | Paired dielectric Q | Distributed dielectric Q | Q error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| n4 | 32,256 | 0.300000000 | 4.571380128 | 2780.516438 | 2692.267485 | 3.277867% |
| n6 | 54,432 | 0.243790108 | 4.575515288 | 2795.160966 | 2694.702846 | 3.727985% |
| n8 | 85,320 | 0.185316857 | 4.577298097 | 2784.211721 | 2695.752812 | 3.281418% |
| n6, wider enclosure | 64,090 | 0.243790108 | 4.575545889 | 2794.364341 | 2694.720868 | 3.697729% |

The successive mesh changes are 0.526684% and 0.391721%. The equal-clock enclosure change is 0.028500%. All three are within the 3% numerical limits, and the Q errors are within the 5% formula limit. The original geometry's 5 GHz frequency target remains open.

### Open dielectric-Q reproduction

Use the merged fixture revision `352e9c00` and the bundled rc3 Windows bindings. Run the acquisitions serially from `python/` with a measured conservative throughput. This example uses 25 million cell updates per second for the local process forecast.

```powershell
$studyRoot = Join-Path $env:TEMP ('fairbeam-open-q-' + [guid]::NewGuid())
foreach ($case in @(
    @{ mesh = 4; air = 6; name = 'n4' }
    @{ mesh = 6; air = 6; name = 'n6' }
    @{ mesh = 8; air = 6; name = 'n8' }
    @{ mesh = 6; air = 8; name = 'n6_air' }
)) {
    foreach ($kind in @('pec', 'dielectric')) {
        $out = Join-Path $studyRoot "$kind/$($case.name)"
        python -m tests.test_microstrip_resonator --fdtd --mesh $case.mesh --air $case.air `
            --case $kind --end open --pulse broad --cap-ns 60 --rate-mcps 25 --out $out
        if ($LASTEXITCODE -ne 0) { throw 'Open-resonator acquisition failed' }
    }
}
```

Save the following as `open_dielectric_q.py` and run `python open_dielectric_q.py $studyRoot` with the same source and runtime. The analysis rereads retained outputs without launching FDTD.

```python
import json
from pathlib import Path
import sys
from xml.etree import ElementTree

import numpy as np

from tests import microstrip_resonator_fixture as f


root = Path(sys.argv[1])
records = {}
for n, air in ((4, 6), (6, 6), (8, 6), (6, 8)):
    case = f'n{n}' + ('_air' if air == 8 else '')
    results, models, reports = {}, {}, {}
    for kind in ('pec', 'dielectric'):
        out = root/kind/case
        report = json.loads((out/'report.json').read_text(encoding='utf-8'))
        row = f.read(out)
        assert (row['n'], row['end'], row['air_h'], row['pulse'], row['kind']) == (n, 'open', air, 'broad', kind)
        assert report['run']['exact_endcriteria'] and report['run']['engine'] == 'cpu'
        assert all(row[name] for name in ('stopped', 'grid_ok', 'clock_ok',
            'header_ok', 'probe_clock_ok', 'field_stable', 'energy_proxy_passes'))
        xml = ElementTree.parse(out/'input.xml').getroot()
        substrate = xml.find(".//Material[@Name='substrate']")
        assert substrate.get('Isotropy') == '1'
        kappa = np.fromstring(substrate.find('Property').attrib.pop('Kappa'), sep=',')
        expected = f.reference('dielectric')['sigma_dielectric_s_m'] if kind == 'dielectric' else 0.
        np.testing.assert_allclose(kappa, [expected, 0., 0.], rtol=1e-6, atol=0.)
        models[kind] = ElementTree.canonicalize(ElementTree.tostring(xml, encoding='unicode'),
                                               strip_text=True)
        results[kind], reports[kind] = row, report
    a, b = reports['dielectric'], reports['pec']
    assert models['dielectric'] == models['pec']
    assert a['native']['dt_s'] == b['native']['dt_s'] and a['windows_s'] == b['windows_s']
    p, q = (results[kind]['poles'] for kind in ('dielectric', 'pec'))
    assert len(p) == len(q) == 6
    assert [(s['probe'], s['window']) for s in p] == [(s['probe'], s['window']) for s in q]
    freq = np.array([x['f_hz'] for x in p])
    damping = np.array([x['alpha_s']-y['alpha_s'] for x, y in zip(p, q, strict=True)])
    assert np.all(damping > 0.)
    resonance = float(freq.mean())
    qd = np.pi*resonance/damping.mean()
    target = f.reference('dielectric', resonance)['qd']
    assert abs(qd/target - 1) <= f.GATES['q_target']
    assert np.max(abs(np.pi*freq/damping/qd - 1)) <= f.GATES['q_window']
    records[n, air] = qd
    print(case, resonance, qd, target)
for before, after, gate in (((4, 6), (6, 6), 'q_mesh'), ((6, 6), (8, 6), 'q_mesh'),
                            ((6, 6), (6, 8), 'q_control')):
    change = abs(records[after]/records[before] - 1)
    assert change <= f.GATES[gate]
    print(before, after, change)
```

## Open-strip resonance with a calculated end correction for 6.2

The same open PEC microstrip cross-section uses a physical length of 20.482216260 mm for this separate frequency comparison. Its length was fixed before acquiring these records. At 5 GHz, the dispersion model gives effective permittivity 1.830210286, and the open-end model adds 0.838903376 mm per end. The physical length is `c / (2 f₀ √ε_eff(f₀)) − 2 Δl`. [Getsinger dispersion](https://qucs.github.io/tech/node75.html) and [Kirschning–Jansen–Koster end extension](https://qucs.github.io/tech/node78.html).

| Mesh | Native cells | Time step / ps | Steps at exact −70 dB | Frequency / GHz | Total Q |
| --- | ---: | ---: | ---: | ---: | ---: |
| n4 | 30,912 | 0.300000000 | 98,176 | 4.964830684 | 57.318225 |
| n6 | 51,840 | 0.242519074 | 120,019 | 4.969661474 | 57.261742 |
| n8 | 79,920 | 0.185372957 | 157,042 | 4.971713085 | 57.242675 |
| n6, wider enclosure | 61,132 | 0.242519074 | 120,019 | 4.969709686 | 57.261116 |

The n8 frequency error is 0.565738% against the 1% limit. The successive mesh frequency changes are 0.096616% and 0.041032%, below 0.2%. The equal-clock enclosure change is 0.000964%, below 0.1%. The paired Q differences are 0.098544%, 0.033297% and 0.001092%, below the 3% stability limits. This comparison qualifies the resonance of the independently dimensioned geometry. The separate table above gives the dielectric Q of the original length, and the original PEC strip resonates at 4.577309198 GHz.

### Calculated open-strip resonance reproduction

Save the following as `open_length.py`, use the same pinned fixture and runtime, and run serially from `python/`. Retain each native log for the fixture's header audit. The four acquisitions use a 60 ns numerical cap and the original broadband source.

```powershell
$studyRoot = Join-Path $env:TEMP ('fairbeam-open-length-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $studyRoot | Out-Null
foreach ($case in @('n4', 'n6', 'n8', 'n6_air')) {
    python open_length.py $studyRoot --acquire $case 2>&1 |
        Tee-Object -FilePath (Join-Path $studyRoot "$case.log")
    if ($LASTEXITCODE -ne 0) { throw 'Open-strip acquisition failed' }
}
python open_length.py $studyRoot
```

```python
"""Acquire or replay the independently calculated 5 GHz open-strip geometry."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from tests import microstrip_resonator_fixture as f
from tests import test_microstrip_resonator as jobs


CASES = {'n4': (4, 6), 'n6': (6, 6), 'n8': (8, 6), 'n6_air': (6, 8)}
BASE_REFERENCE = f.reference


def reference(kind, frequency=f.F0):
    base = BASE_REFERENCE(kind, frequency)
    return dict(base, original_length_mm=base['length_mm'],
        original_fringe_frequency_hz=base['fringe_frequency_hz'],
        original_guide_frequency_hz=base['guide_frequency_hz'],
        length_mm=20.48221626028547, fringe_frequency_hz=5087693239.34538,
        guide_frequency_hz=5400961257.052303, design_effective_permittivity=1.8302102857612983,
        corrected_end_extension_mm=0.8389033759544672, corrected_open_design_frequency_hz=f.F0,
        end_extension_reference='https://qucs.github.io/tech/node78.html')


def replay(root, case):
    path = root/case
    report = json.loads((path/'report.json').read_text(encoding='utf-8'))
    audit = jobs.audit_header((root/f'{case}.log').read_text(encoding='utf-8'), report)
    assert report['run']['exact_endcriteria'] and report['run']['engine'] == 'cpu'
    if 'native_header' in report:
        assert report['native_header'] == audit
    else:
        report['native_header'] = audit
        f.save(path/'report.json', report)
    row = f.read(path)
    assert (row['n'], row['air_h']) == CASES[case]
    assert all(row[name] for name in ('stopped', 'grid_ok', 'clock_ok', 'header_ok',
        'probe_clock_ok', 'field_stable', 'energy_proxy_passes'))
    assert row['f_target_rel'] <= f.GATES['f_target']
    print(case, row['f_hz'], row['q'])
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--acquire', choices=CASES)
    modes.add_argument('--replay-case', choices=CASES)
    args = parser.parse_args()
    with patch.object(f, 'reference', reference):
        if args.acquire:
            n, air = CASES[args.acquire]
            f.acquire(args.root/args.acquire, n, 'pec', 'open', air, 60e-9, 'broad')
        elif args.replay_case:
            replay(args.root, args.replay_case)
        else:
            rows = {case: replay(args.root, case) for case in CASES}
            for start, stop, kind in (('n4', 'n6', 'mesh'), ('n6', 'n8', 'mesh'),
                                      ('n6', 'n6_air', 'control')):
                a, b = rows[start], rows[stop]
                fdiff = abs(b['f_hz']-a['f_hz'])/f.F0
                qdiff = abs(b['q']/a['q']-1)
                assert fdiff <= f.GATES[f'f_{kind}'] and qdiff <= f.GATES[f'q_{kind}']
                print(start, stop, fdiff, qdiff)


if __name__ == '__main__':
    main()
```

## Rectangular conducting-sheet decay for 6.3

The closed cavity uses the dimensions and modes defined above. The separate conducting-sheet model represents the six copper faces with 35 µm sheets and PEC backing. Its sheet conductivity is `σ/4`, where `σ = 5.8 × 10⁷ S/m`. The wall-loss reference evaluates `R_s = sqrt(π f μ₀ / σ)` and `Q_c = 2 π f μ₀ / (R_s ρ)` at the measured frequency. The magnetic surface-to-volume ratio `ρ` is `4 k_x²/(a k²) + 2/b + 4 k_z²/(d k²)` with `k² = k_x² + k_z²`. Direct quadrature of the magnetic volume and tangential fields on all six walls gives the same ratio.

| Mode | Mesh | Backing cells | Native cells | Frequency (GHz) | Q from probe decays | Analytical Q |
|---|---:|---:|---:|---:|---:|---:|
| TE101 | 18 | 1 | 19,404 | 4.994669187 | 8410.130965 | 8398.357856 |
| TE101 | 22 | 1 | 33,150 | 4.996386032 | 8404.181308 | 8399.801139 |
| TE101 | 26 | 1 | 52,200 | 4.997372318 | 8401.281230 | 8400.630158 |
| TE101 | 22 | 2 | 40,068 | 4.996386032 | 8404.181308 | 8399.801139 |
| TE102 | 18 | 1 | 34,398 | 4.994721738 | 11887.512338 | 11888.154829 |
| TE102 | 22 | 1 | 59,925 | 4.996433720 | 11884.956739 | 11890.192036 |
| TE102 | 26 | 1 | 94,105 | 4.997415713 | 11883.770548 | 11891.360421 |
| TE102 | 22 | 2 | 70,119 | 4.996433720 | 11884.956739 | 11890.192036 |

| Mode | Successive frequency differences | Successive Q differences | Backing frequency / Q differences |
|---|---:|---:|---:|
| TE101 | 0.034374% / 0.019740% | 0.070744% / 0.034508% | 0 / 0% |
| TE102 | 0.034276% / 0.019654% | 0.021498% / 0.009981% | 0 / 0% |

All eight managed CUDA decays ran serially with four host threads and stopped naturally at the −70 dB threshold. At mesh 18, both probes for each mode were bit-for-bit equal over the shared clock interval of the CPU and CUDA runs. At mesh 22, both modes' full voltage traces were bit-for-bit equal when the backing depth increased from one to two cells. The recorded analysis fits both probes over three fixed post-source windows and three later windows. A separate fit to the native energy proxy checks the damping over its −10 to −60 dB interval. The frequency and Q target limits are 0.2% and 3%, the successive mesh limits are 0.05% and 2%, and the backing limits are 0.02% and 1%. The finest Q errors are 0.007750% and 0.063827%. The measured Q is specific to this conducting-sheet surrogate.

### Conducting-sheet reproduction

Use the [recorded Fairbeam source](https://github.com/ismailakdag/fairbeam/tree/0b987b680fe908c57537ee657043ca1a5cc80963). The measured GPU runtime reports `v0.37.0-beta1+gpu` and the CUDA backend. Its loaded openEMS.dll SHA-256 is `8cb7ab5bc24bcdec87aef0928647cc383f764ff4cb1c349bab38e2d5527e7334`. From `python/`, in an environment with the matching native bindings, save the recipe as `D:/study/rectangular_sheet.py` and use new output directories. Run the cases serially. The fields use an 8 µs numerical cap and the native −70 dB condition.

```powershell
$gpuRuntime = 'D:/fairbeam/gpu-runtime'
$sdk = Join-Path $gpuRuntime 'openEMS'
$python = Join-Path $gpuRuntime 'venv/Scripts/python.exe'
$env:OPENEMS_INSTALL_PATH = $sdk
$env:CSXCAD_INSTALL_PATH = $sdk
$env:PATH = "$sdk;$env:PATH"
$env:PYTHONPATH = (Get-Location).Path
$study = 'D:/study/rectangular-sheet'
foreach ($mode in 1, 2) {
    foreach ($mesh in 18, 22, 26) {
        $case = Join-Path $study "m$mode-n$mesh-wall1"
        & $python D:/study/rectangular_sheet.py $case --mode $mode --mesh $mesh
        if ($LASTEXITCODE -ne 0) { throw 'The decay measurement failed.' }
    }
    $case = Join-Path $study "m$mode-n22-wall2"
    & $python D:/study/rectangular_sheet.py $case --mode $mode --mesh 22 --backing 2
    if ($LASTEXITCODE -ne 0) { throw 'The backing comparison failed.' }
}
```

Add `--read` to replay a completed directory from the retained raw probes and energy samples. Add `--engine cpu` in the matching bundled CPU environment to reproduce a same-mesh exact-stop control. The default GPU case uses natural stopping on the managed CUDA backend.

```python
"""Acquire or replay a rectangular-cavity copper-sheet decay with Fairbeam."""

import argparse
import json
from pathlib import Path

import numpy as np

from tests import rectangular_cavity_fixture as fixture


def acquire(out, mode, mesh, backing, engine):
    out.mkdir(parents=True, exist_ok=False)
    sim, meta = fixture.build(mesh, mode, 'copper_sheet', backing, 8e-6)
    sim.fdtd.Write2XML(str(out/'input.xml'))
    sim.run(str(out/'raw'), threads=4, engine=engine, exact=(engine=='cpu'),
            echo=True, dump_statistics=True)
    (out/'run.json').write_text(json.dumps(dict(run=sim.run_stats, meta=meta), indent=2)+'\n',
                                encoding='utf-8')


def replay(out, mode, mesh, backing):
    state = json.loads((out/'run.json').read_text(encoding='utf-8'))
    run, meta = state['run'], state['meta']
    _, expected = fixture.build(mesh, mode, 'copper_sheet', backing, 8e-6)
    if any(meta[key]!=value for key,value in json.loads(json.dumps(expected)).items()):
        raise ValueError('The recorded cavity parameters differ from the requested model')
    cells, dt, steps, duration, _ = np.loadtxt(out/'raw/openEMS_stats.txt', comments='%')[:5]
    threshold = run.get('final_energy_db',run.get('final_energy_bound_db'))
    if (not np.isfinite((cells,dt,steps,duration)).all() or dt<=0
            or cells!=meta['native_cells'] or run['grid']!=meta['native_lines'] or run['threads']!=4
            or abs(dt/meta['declared_dt_s']-1)>1e-8 or abs(duration-steps*dt)>2*dt
            or steps!=run['timesteps'] or not 0<steps<meta['max_timesteps']
            or not run['converged'] or run['hit_timestep_limit'] or threshold is None or not np.isfinite(threshold)
            or threshold>fixture.END_DB or duration<=meta['source_duration_s']):
        raise ValueError('The native grid, source, clock or natural stop failed')

    traces = [np.loadtxt(out/'raw'/f'u{probe}',comments='%') for probe in (0,1)]
    t = traces[0][:,0]
    np.testing.assert_array_equal(t,traces[1][:,0])
    stride = meta['probe_stride_steps']*dt
    if (len(t)<100 or not np.isfinite(traces).all() or not np.all(np.diff(t)>0)
            or t[-1]>duration+2*dt
            or abs((t[-1]-t[0])/((len(t)-1)*stride)-1)>1e-7):
        raise ValueError('The two probe clocks are inconsistent')
    windows = [*fixture.WINDOWS, *((a*duration,(a+.08)*duration) for a in (.25,.5,.75))]
    poles = []
    for trace in traces:
        for lo, hi in windows:
            if t[0]>lo or t[-1]<hi-stride:
                raise ValueError('An expected probe window is missing')
            window = (lo<=t)&(t<hi)
            poles.append(fixture.pole(t[window],trace[window,1]))
    if any(pole['q'] is None for pole in poles):
        raise ValueError('An extracted pole does not decay')
    freqs = np.asarray([pole['f_hz'] for pole in poles]).reshape(2,len(windows))
    qualities = np.asarray([pole['q'] for pole in poles]).reshape(2,len(windows))
    f, q = float(freqs.mean()), float(qualities.mean())
    target = fixture.reference(mode,'copper_sheet',f)['q_unloaded']
    errors = dict(f_target=abs(f/fixture.F0-1),q_target=abs(q/target-1),
        f_probe=float(np.max(abs(freqs[0]-freqs[1]))/fixture.F0),
        f_window=float(np.max(np.ptp(freqs,axis=1))/fixture.F0),
        q_probe=float(np.max(abs(qualities[0]/qualities[1]-1))),
        q_window=float(np.max(np.ptp(qualities,axis=1))/q),
        residual=max(pole['relative_residual'] for pole in poles))

    values = np.loadtxt(out/'raw/openEMS_run_stats.txt',comments='%',ndmin=2)
    if (values.shape[1]!=4 or not np.isfinite(values).all() or np.any(values[:,3]<=0)
            or np.any(np.diff(values[:,1])<=0) or np.any(values[:,1]>steps)):
        raise ValueError('Invalid independent energy-proxy samples')
    interval = int(1/(2*meta['f_max_hz']*dt))
    times = np.floor(values[:,1]/interval)*interval*dt
    db = 10*np.log10(values[:,3]/values[:,3].max())
    keep = (times>fixture.WINDOWS[0][0])&(db>=-60)&(db<=-10)
    energy = fixture.energy_decay(times[keep],values[keep,3],f,phase_corrected=True)
    errors.update(energy_log_rms=energy['log_rms'],energy_uncertainty=energy['q_rel_95_uncertainty'],
                  energy_agreement=abs(energy['q']/q-1))
    return dict(f_hz=f,q=q,analytic_q=target,errors=errors,energy_proxy_q=energy['q'],
        passes_one_decay=all(value<=fixture.GATES[key] for key,value in errors.items())
        and energy['fitted_span_db']>=fixture.GATES['energy_span_db'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--mode',type=int,choices=fixture.MODES,required=True)
    parser.add_argument('--mesh',type=int,choices=fixture.MESHES,required=True)
    parser.add_argument('--backing',type=int,choices=(1,2),default=1)
    parser.add_argument('--engine',choices=('cpu','gpu'),default='gpu')
    parser.add_argument('--read',action='store_true')
    args = parser.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(Path(fixture.__file__).resolve().parents[2]):
        parser.error('Use output directories outside the checkout')
    if not args.read:
        acquire(out,args.mode,args.mesh,args.backing,args.engine)
    result = replay(out,args.mode,args.mesh,args.backing)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
```

Compare the `f_hz` and `q` values between successive meshes and between the two mesh-22 backing counts. Each individual decay must also pass its target, probe, source, stop and independent energy checks.

## Bulk-copper surface impedance at 5 GHz

This separate planar control measures the copper input to the rectangular and cylindrical wall formulas. A normally incident wave in air reaches copper with conductivity 58 MS/m. The model uses vacuum permittivity and permeability, a 12-skin-depth copper region and a same-clock 18-skin-depth depth check. The incident side uses a matched air-loss ramp. Electric and staggered magnetic probes measure the copper propagation constant, surface impedance, reflection and transmission.

For angular frequency `ω`, the conductive half-space reference is `γ = sqrt(j ω μ (σ + j ω ε))`, `Z_s = j ω μ / γ`, and `δ = 1 / real(γ)`. At 5 GHz this gives `Z_s = (18.448067321 + j18.448067232) mΩ` and `δ = 0.934590008 µm`. The finest result gives `(18.450544279 + j18.438168687) mΩ`. Its real part differs by 0.013427% from the wall resistance used in the cavity formula.

| Case | Native cells | Planned step / fs | Steps at exact −74 dB | Skin depth / µm |
| --- | ---: | ---: | ---: | ---: |
| n4 | 2,268 | 0.623491341 | 7,075,875 | 0.929945339 |
| n6 | 2,502 | 0.415660894 | 12,878,138 | 0.932267120 |
| n8 | 2,727 | 0.311745671 | 20,378,520 | 0.932983030 |
| n8, 18 skin depths | 3,159 | 0.311745671 | 13,019,610 | 0.932986154 |

| Quantity | Fine target error | n4→n6 | n6→n8 | Independent depth change |
| --- | ---: | ---: | ---: | ---: |
| Skin depth | 0.171945% | 0.248428% | 0.076601% | 0.000334% |
| Complex propagation constant | 0.185091% | 0.252508% | 0.077546% | 0.008012% |
| Complex surface impedance | 0.054755% | 0.175242% | 0.060459% | 0.167366% |
| Complex reflection, absolute | 0.000216952 | 0.000019282 | 0.000041150 | 0.000092281 |
| Complex transmission | 0.468575% | 0.830819% | 0.281020% | 0.015135% |

All four Windows CPU captures use bundled rc3 and one thread. The source, probe tails, target, both mesh comparisons and depth check pass the fixture gates. The planar comparison qualifies the wall surface impedance at 5 GHz. The rectangular conducting-sheet Q measurements use the finite wall surrogate.

### Copper surface reproduction

Use [the copper fixture in #439](https://github.com/ismailakdag/fairbeam/pull/439) at `f7f2a5c9`. Save the script as `copper_surface_5ghz.py` and run the cases in series from `python/` with the bundled rc3 bindings.

```powershell
$studyRoot = Join-Path $env:TEMP ('fairbeam-copper-5ghz-' + [guid]::NewGuid())
foreach ($case in @('n4', 'n6', 'n8', 'n8-deep')) {
    python copper_surface_5ghz.py $studyRoot --acquire $case
    if ($LASTEXITCODE -ne 0) { throw 'Copper acquisition failed' }
}
python copper_surface_5ghz.py $studyRoot
```

```python
"""Use the pinned copper half-space fixture at the 5 GHz cavity frequency."""

import argparse
import json
import math
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tests import test_copper_halfspace as f


FREQUENCY, SIGMA = 5e9, 5.8e7
OMEGA = 2*math.pi*FREQUENCY
GAMMA = complex(np.sqrt(1j*OMEGA*f.MUE0*(SIGMA+1j*OMEGA*f.EPS0)))
SKIN_MM = 1000/GAMMA.real
IMPEDANCE = 1j*OMEGA*f.MUE0/GAMMA
CASES = {'n4': (4, 12, 6e-9), 'n6': (6, 12, 12e-9),
         'n8': (8, 12, 12e-9), 'n8-deep': (8, 18, 12e-9)}
AIR_PLANES = {'air_outer': -15., 'air_inner': -7.5}


def grid(case):
    resolution, depth, _ = CASES[case]
    dz = SKIN_MM/resolution
    air = -f.graded(6., dz, .5)[::-1]
    z = np.r_[np.arange(-86., -6., .5), air, np.arange(1, depth*resolution+1)*dz]
    xy = np.linspace(-.8, .8, 3)
    dt = .8*min(np.min(np.diff(z)), np.min(np.diff(xy)))*1e-3/f.C0
    return xy, z, dt


def build(case):
    xy, z, dt = grid(case)
    steps = math.ceil(CASES[case][2]/dt)
    model = f.Simulation(.75*FREQUENCY, 1.7*FREQUENCY,
        boundaries=['PMC', 'PMC', 'PEC', 'PEC', 'MUR', 'PEC'],
        end_criteria_db=f.END_DB, max_timesteps=steps)
    for axis, lines in zip('xyz', (xy, xy, z), strict=True):
        model.mesh.AddLine(axis, lines)
    model.fdtd.SetTimeStep(dt)
    model.fdtd.SetOverSampling(12)
    lo, hi = xy[0], xy[-1]
    model.csx.AddMaterial('bulk_copper', epsilon=1., mue=1., kappa=SIGMA).AddBox(
        [lo, lo, 0.], [hi, hi, z[-1]], priority=1)
    model.csx.AddExcitation('air_source', exc_type=0, exc_val=[0., 1., 0.]).AddBox(
        [lo, lo, -49.], [hi, hi, -49.])
    for name, (kind, plane) in f.probes(z).items():
        transverse = 0. if kind == 2 else .4
        point = [transverse, transverse, plane]
        model.csx.AddProbe(name, p_type=kind).AddBox(point, point)
    intervals = np.linspace(-86., -67., 20)
    scale = 20./(.019)
    for index, (start, stop) in enumerate(zip(intervals[:-1], intervals[1:], strict=True)):
        alpha = scale*((-67.-(start+stop)/2)/19.)**3
        model.csx.AddMaterial(f'matched_air_{index}', epsilon=1., mue=1.,
            kappa=float(f.EPS0*f.C0*alpha), sigma=float(f.MUE0*f.C0*alpha)).AddBox(
            [lo, lo, start], [hi, hi, stop], priority=2)
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--acquire', choices=CASES)
    args = parser.parse_args()
    with patch.multiple(f, FREQUENCY=FREQUENCY, OMEGA=OMEGA, SIGMA=SIGMA, GAMMA=GAMMA,
                        SKIN_MM=SKIN_MM, METAL_IMPEDANCE=IMPEDANCE, CASES=CASES,
                        AIR_PLANES=AIR_PLANES, grid=grid, build=build):
        if args.acquire:
            f.run_case(args.acquire, args.root)
        else:
            result = f.compare(args.root)
            values, _ = f.read('n8', args.root)
            impedance = values['impedance'].mean()
            result['surface_impedance_ohm'] = [float(impedance.real), float(impedance.imag)]
            print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
```

## Cylindrical combined-loss decay for 6.4

The closed TE011 cavity uses the dimensions and dielectric in the earlier section. Its loss model combines fixed dielectric conductivity with a 35 µm conducting sheet on the curved wall and both end caps. The sheet conductivity is `σ/4` with copper `σ = 5.8 × 10⁷ S/m`. The PEC backing sits outside the sheets. At measured frequency `f`, use `R_s = sqrt(π f μ₀ / σ)` and `Q_c = 2 π f μ₀ / (R_s ρ)`, where `ρ = (2 k_r²/R + 4 k_z²/L)/(k_r² + k_z²)`. Here `k_r` is the first positive root of `J₁` divided by radius `R`, and `k_z = π/L`. Independent quadrature of the magnetic field volume and three wall surfaces gives `ρ = 72.990565037884 m⁻¹`. The end caps account for 14.3877% of the surface integral. The combined reference is `Q = 1/(1/Q_c + 1/Q_d)` with `Q_d = f/(5 GHz × 0.0004)`.

| Radial cells | Azimuth intervals | Backing cells | Native cells | Time step (ps) | Frequency (GHz) | Field Q | Analytical Q | Energy samples |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 | 4 | 1 | 7,956 | 0.716203774 | 4.995390470 | 2301.984131 | 2301.533252 | 26 |
| 28 | 4 | 1 | 10,620 | 0.613888949 | 4.996602117 | 2309.362657 | 2302.069571 | 40 |
| 32 | 4 | 1 | 13,668 | 0.537152830 | 4.997388749 | 2307.258923 | 2302.417758 | 58 |
| 28 | 4 | 2 | 11,346 | 0.613888949 | 4.996602117 | 2309.362657 | 2302.069571 | 47 |
| 24 | 8 | 1 | 13,260 | 0.716203774 | 4.995390470 | 2301.984131 | 2301.533252 | 54 |

All five one-thread CPU runs stopped naturally at −70 dB within the 1.6 µs numerical cap. Two probes and three early and three late windows check the field pole. A phase-aware fit to the independent native energy proxy over −10 to −60 dB checks damping. The time step doubles the earlier conservative mesh clock and stays below the native stability limit. Short conductor-only comparisons on the same grids put the largest clock-related frequency and Q changes at 0.001580% and 0.065594%. The field target limits are 0.2% in frequency and 3% in Q. The energy fit requires at least 20 samples. Native progress logging cadence can change that count on another host.

| Comparison | Frequency change | Q change | Frequency / Q limits |
| --- | ---: | ---: | ---: |
| 24 to 28 radial cells | 0.024255% | 0.320529% | 0.05% / 2.00% |
| 28 to 32 radial cells | 0.015743% | 0.091096% | 0.05% / 2.00% |
| Doubled PEC backing at 28 | 0.000000% | 0.000000% | 0.02% / 1.00% |
| Doubled azimuth count at 24 | 0.000000% | 0.000000% | 0.02% / 1.00% |

Doubling the backing retained all 35,601 samples per probe bit-for-bit. Doubling the azimuth count retained the 37,061 samples per probe over the common record bit-for-bit. The two azimuth runs stopped at different times. This result applies to the closed combined-loss sheet surrogate.

### Combined-loss reproduction

Use the [recorded cylindrical fixture](https://github.com/ismailakdag/fairbeam/tree/d69bde55686631baeb298fcc3e2cb7939470d0c5) and a matching Windows rc3 build with the [periodic conducting-sheet opt-in](coax-periodic-sheets.md#rebuild-in-an-isolated-directory). The measured isolated solver reports `v0.37.0-rc3` and was built from native revision `67d378488ee40de815eed00f8aaa808f0a9e3c6d` with the periodic sheet patch and MSVC 14.44.35207 using `/fp:precise`. Its openEMS.dll SHA-256 is `9c906503c22d8cdbbbe0ab3c55fe897205a1ebbcfc7491dcedf38e0d7adfc653`. Use the local build directory for `OPENEMS_INSTALL_PATH` and `CSXCAD_INSTALL_PATH` and put it first on `PATH` in a fresh PowerShell session.

From `python/`, save the recipe as `D:/study/te011_combined.py`. Select a new output path for each case. Run the five cases serially. From a checkout with matching bindings and fixtures, `--read` replays existing outputs without acquiring fields.

```powershell
$study = 'D:/study/te011-combined'
foreach ($mesh in @(24, 28, 32)) {
    python D:/study/te011_combined.py "$study/n$mesh" --mesh $mesh
}
python D:/study/te011_combined.py "$study/n28-wall2" --mesh 28 --backing 2
python D:/study/te011_combined.py "$study/n24-azimuth8" --mesh 24 --azimuth 8
```

<details>
<summary>Combined-loss acquisition and replay recipe</summary>

```python
"""Acquire or replay the closed TE011 dielectric and conducting-sheet comparison."""

import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

import numpy as np

from tests import cylindrical_cavity_fixture as fixture
from tests.test_cylindrical_cavity import audit_header


CAP = 1.6e-6
BASE = fixture.build


def build(mesh, kind, azimuth, backing, cap):
    sim, meta = BASE(mesh, kind, 8, backing, cap)
    sim.mesh.SetLines('y', np.linspace(0., 2*np.pi, azimuth+1))
    if sim.csx.Update():
        raise ValueError('Invalid closed cylindrical grid')
    dt = 2*meta['declared_dt_s']
    steps = math.ceil(cap/dt)
    sim.fdtd.SetTimeStep(dt)
    sim.fdtd.SetNumberOfTimeSteps(steps)
    sim.max_timesteps = steps
    nr, _, nz = meta['native_lines']
    meta.update(angular=azimuth, input_lines=[nr,azimuth+1,nz], native_lines=[nr,azimuth+2,nz],
                reported_grid_lines=[nr,azimuth,nz], native_cells=nr*(azimuth+2)*nz,
                declared_dt_s=dt, max_timesteps=steps,
                probe_stride_steps=int(1/(2*meta['f_max_hz']*dt))//4)
    return sim, meta


def replay(case, mesh, azimuth, backing):
    folder = case/'native'
    report = json.loads((folder/'report.json').read_text(encoding='utf-8'))
    log = (case/'native.log').read_text(encoding='utf-8', errors='replace')
    active_cells = [int(value) for value in re.findall(r'Active cells\s*:\s*(\d+)', log)]
    if (active_cells != [(4*mesh-1)*(azimuth+1)]*2
            or 'Experimental periodic conducting-sheet topology enabled' not in log):
        raise ValueError('Expected active sheets on the complete closed cylinder')
    if (report['n'], report['kind'], report['angular'], report['margin'], report['cap_s']) != (
            mesh, 'both_sheet', azimuth, backing, CAP):
        raise ValueError('Report parameters do not match the requested case')
    if report['native_header'] != audit_header(log, report):
        raise ValueError('The recorded native topology or time step changed')
    observed = fixture.read(folder)
    duration = report['native']['numerical_time_s']
    limits = fixture.GATES
    late = []
    with np.load(folder/'data.npz', allow_pickle=False) as samples:
        t = samples['t']
        for start in (.30,.52,.75):
            lower, upper = start*duration, (start+.075)*duration
            if t[-1] < upper-(t[1]-t[0]):
                raise ValueError('Incomplete late decay window')
            keep = (lower<=t)&(t<upper)
            late.extend(fixture.pole(t[keep], voltage[keep]) for voltage in samples['u'])
    late_ok = observed.get('q') is not None and all(
                  row['q'] is not None and abs(row['q']/observed['q']-1)<=limits['q_window']
                  and abs(row['f_hz']/observed['f_hz']-1)<=limits['f_window']
                  and row['relative_residual']<=limits['residual'] for row in late)
    passes = (all(observed[key] for key in ('grid_ok','clock_ok','header_ok','probe_clock_ok',
                  'stopped','field_stable','energy_proxy_passes')) and late_ok
              and observed['q_target_rel']<=limits['q_target'] and observed['f_target_rel']<=limits['f_target'])
    return dict(f_hz=observed.get('f_hz'), q=observed.get('q'), analytic_q=observed.get('q_reference'),
                energy_proxy_q=(observed['energy_proxy'] or {}).get('q'),
                extraction_errors=observed['extraction_errors'], passes_one_decay=bool(passes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', type=Path)
    parser.add_argument('--mesh', type=int, choices=fixture.MESHES, required=True)
    parser.add_argument('--azimuth', type=int, choices=(4,8), default=4)
    parser.add_argument('--backing', type=int, choices=(1,2), default=1)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--read', action='store_true')
    mode.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    case = args.case.resolve()
    if case.is_relative_to(Path(fixture.__file__).resolve().parents[2]):
        parser.error('Use output directories outside the checkout')
    with patch.object(fixture, 'build', build):
        if args.worker:
            fixture.acquire(case/'native', args.mesh, 'both_sheet', args.azimuth, args.backing, CAP)
            return
        if not args.read:
            case.mkdir(parents=True, exist_ok=False)
            env = dict(os.environ, OPENEMS_EXPERIMENTAL_CLOSED_ALPHA_SHEETS='periodic')
            with (case/'native.log').open('x', encoding='utf-8') as log:
                subprocess.run([sys.executable, '-X', 'utf8', __file__, *sys.argv[1:], '--worker'],
                               env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
            report_path = case/'native/report.json'
            report = json.loads(report_path.read_text(encoding='utf-8'))
            report['native_header'] = audit_header((case/'native.log').read_text(encoding='utf-8',
                                                   errors='replace'), report)
            fixture.save(report_path, report)
        result = replay(case, args.mesh, args.azimuth, args.backing)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
```

</details>

## Cylindrical conducting-sheet decay for 6.4

The conductor-only case keeps the same closed TE011 geometry and sheet conductivity and sets the dielectric conductivity to zero. The reference is the wall-loss term `Q_c` above, evaluated at each measured frequency. The 5 GHz zero-area Gaussian derivative tone uses a 1 ns envelope, a 6 ns center and a declared 12 ns drive interval. Six one-thread Windows rc3 captures reached their natural −70 dB stop within the 16 µs cap.

| Radial cells | Azimuth intervals | Backing cells | Native cells | Time step (ps) | Native stop (µs) | Frequency (GHz) | Field Q | Analytical Q |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 | 4 | 1 | 7,956 | 1.432407548 | 10.776299924 | 4.995706216 | 29347.220861 | 29305.934901 |
| 28 | 4 | 1 | 10,620 | 1.227777898 | 10.486185828 | 4.996834381 | 29330.375499 | 29309.243750 |
| 32 | 4 | 1 | 13,668 | 1.074305661 | 10.238730263 | 4.997566633 | 29320.294211 | 29311.391205 |
| 28 | 4 | 2 | 11,346 | 1.227777898 | 10.486185828 | 4.996834381 | 29330.375499 | 29309.243750 |
| 24 | 4 | 1 | 7,956 | 0.716203774 | 10.810411277 | 4.995390504 | 29405.575082 | 29305.008866 |
| 24 | 8 | 1 | 13,260 | 0.716203774 | 12.091391861 | 4.995390504 | 29405.575082 | 29305.008866 |

| Comparison | Frequency change | Q change | Frequency / Q limits |
| --- | ---: | ---: | ---: |
| 24 to 28 radial cells | 0.022583% | 0.057400% | 0.05% / 2.00% |
| 28 to 32 radial cells | 0.014654% | 0.034371% | 0.05% / 2.00% |
| Doubled PEC backing at 28 | 0.000000% | 0.000000% | 0.02% / 1.00% |
| Halved time step at 24 | 0.006320% | 0.198841% | 0.02% / 1.00% |
| Doubled azimuth count at the smaller clock | 0.000000% | 0.000000% | 0.02% / 1.00% |

The maximum analytical target errors are 0.092190% in frequency and 0.343171% in Q against limits of 0.2% and 3%. The largest field versus independently fitted energy Q difference is 0.001019%. Doubling the PEC backing preserves all 474,489 samples per probe bit-for-bit. Doubling the azimuth count preserves all 486,905 samples per probe in the common record bit-for-bit.

The frequency and Q estimates come from the same three early windows on both probes. Five fixed late windows check stability. For the last 0.5 µs check, the initial comparison ended each window at its own last sample. The eight-interval run has a later natural stop and its relative fit residual in that window is 0.003122, exceeding the 0.002 limit. The individual-terminal protocol remains open.

The shared-time comparison was added after observing the different stop times. It takes the last complete 0.5 µs available on all six runs, 9.738730263–10.238730263 µs here. The largest residual over the early and shared late windows is 0.001290. With the original numerical limits, all six acquisitions and five comparisons pass for the common-time frequency and unloaded-Q scope. The individual-terminal rejection and both sets of residuals are retained.

### Conductor-only reproduction

Use the same [cylindrical fixture and isolated periodic-sheet runtime](#combined-loss-reproduction). Save the combined program beside the conductor-only program as `te011_combined.py`. Save the [recorded direct-fit module](https://github.com/ismailakdag/fairbeam/blob/6ed8d3a10329c840d753290a38cc136a6d3d1a31/python/tests/cavity_decay_fit.py) beside them as `cavity_decay_fit.py`. Keep the fixture's `python/` directory on the import path. The fastest clock passed a setup-only stability check at 60% or less of the native limit.

From `python/`, save the program below as `D:/study/te011_copper.py`. Use a new output directory and run the captures in order. Each run creates a native log and retains both probe traces and the energy record. The second loop only reads existing captures and reports the common and individual-terminal results separately.

```powershell
$study = 'D:/study/te011-copper'
$program = 'D:/study/te011_copper.py'
$cases = @(
    @('n24', 24, 4, 1, 4), @('n28', 28, 4, 1, 4), @('n32', 32, 4, 1, 4),
    @('n28-wall2', 28, 4, 2, 4), @('n24-small-dt', 24, 4, 1, 2),
    @('n24-azimuth8', 24, 8, 1, 2)
)
foreach ($row in $cases) {
    python -X utf8 $program "$study/$($row[0])" --mesh $row[1] --azimuth $row[2] `
        --backing $row[3] --clock-factor $row[4] --acquire-only
    if ($LASTEXITCODE -ne 0) { throw 'The capture failed.' }
}
$samples = $cases | ForEach-Object { "$study/$($_[0])/native/data.npz" }
$end = python -c 'import sys; import numpy as np; print(float(np.nextafter(min(np.load(p)["t"][-1] for p in sys.argv[1:]),np.inf)))' @samples
if ($LASTEXITCODE -ne 0) { throw 'The common end time could not be read.' }
foreach ($row in $cases) {
    python -X utf8 $program "$study/$($row[0])" --mesh $row[1] --azimuth $row[2] `
        --backing $row[3] --clock-factor $row[4] --read --common-end-s $end
    if ($LASTEXITCODE -ne 0) { throw 'The replay failed.' }
}
```

For each comparison in the table, calculate `abs(after/before - 1)` for frequency and Q. With an equal native clock, compare the `t` and `u` arrays up to the earlier last sample for the backing and azimuth controls.

<details>
<summary>Conductor-only acquisition and replay recipe</summary>

```python
"""Acquire or replay the closed, conductor-only TE011 case."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

import numpy as np

import te011_combined as shared
from cavity_decay_fit import compare_window


fixture = shared.fixture
CAP = 16e-6
FIXED_LATE = ((.6, 1.1), (2.4, 2.9), (4.2, 4.7), (6., 6.5), (8., 8.5))


def builder(clock_factor):
    def build(mesh, kind, azimuth, backing, cap):
        sim, meta = shared.build(mesh, kind, azimuth, backing, cap)
        dt = meta["declared_dt_s"] * (clock_factor / 2)
        steps = math.ceil(cap / dt)
        sim.fdtd.SetTimeStep(dt)
        sim.fdtd.SetNumberOfTimeSteps(steps)
        sim.max_timesteps = steps

        carrier, tau, center = 5e9, 1e-9, 6e-9
        omega = 2 * math.pi * carrier
        width = 1.129488e-10
        pulse_scale = (2.33164398 * width * (omega * width / 2)
                       * math.exp(-(omega * width / 2)**2))
        scale = pulse_scale / (tau / 2 * (1 - math.exp(-(omega * tau)**2)))
        wave = f"({omega:.17g}*(t-{center:.17g}))"
        normalized = f"((t-{center:.17g})/{tau:.17g})"
        expression = (
            f"{scale:.17g}*exp(-{normalized}^2)*"
            f"(cos{wave}-{2/(tau*omega):.17g}*{normalized}*sin{wave})"
        )
        sim.fdtd.SetCustomExcite(expression, sim.f_max, sim.f_max)
        sim.excitation = dict(type="windowed-tone-derivative", expression=expression,
                              carrier_hz=carrier, dc_free=True, scale=scale)
        meta.update(declared_dt_s=dt, max_timesteps=steps, clock_factor=clock_factor,
                    source_duration_s=2 * center, stimulus=sim.excitation,
                    probe_stride_steps=int(1 / (2 * meta["f_max_hz"] * dt)) // 4)
        return sim, meta

    return build


def read(case, args):
    folder = case / "native"
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    log = (case / "native.log").read_text(encoding="utf-8", errors="replace")
    active = [int(value) for value in re.findall(r"Active cells\s*:\s*(\d+)", log)]
    assert active == [(4 * args.mesh - 1) * (args.azimuth + 1)] * 2
    assert "Experimental periodic conducting-sheet topology enabled" in log
    assert (report["kind"], report["n"], report["angular"], report["margin"],
            report["cap_s"], report["clock_factor"]) == (
                "copper_sheet", args.mesh, args.azimuth, args.backing, CAP, args.clock_factor,
            )
    assert report["native_header"] == shared.audit_header(log, report)
    observed = fixture.read(folder)
    limits = fixture.GATES
    with np.load(folder / "data.npz", allow_pickle=False) as samples:
        t, u = samples["t"], samples["u"]
        early = [compare_window(t, u, lo, hi) for lo, hi in fixture.WINDOWS]
        ranges = [(lo * 1e-6, hi * 1e-6) for lo, hi in FIXED_LATE]
        terminal_end = float(np.nextafter(t[-1], np.inf))
        common_end = terminal_end if args.common_end_s is None else args.common_end_s
        if not ranges[-1][1] + .5e-6 <= common_end <= terminal_end:
            raise ValueError("The common window must be fully inside the captured trace")
        late = [compare_window(t, u, lo, hi) for lo, hi in ranges]
        final = {
            label: compare_window(t, u, end - .5e-6, end)
            for label, end in (("common", common_end), ("terminal", terminal_end))
        }
        fs = np.array([[r["direct"]["f_hz"] for r in rows] for rows in early])
        qs = np.array([[r["direct"]["q"] for r in rows] for rows in early], dtype=float)
        f_hz, q = float(fs.mean()), float(qs.mean())
        energy, energy_t = samples["energy"], samples["energy_t"]
        db = 10 * np.log10(energy / max(energy))
        selected = (energy_t > fixture.WINDOWS[0][0]) & (db >= -60) & (db <= -10)
        proxy = fixture.energy_decay(energy_t[selected], energy[selected], f_hz, phase_corrected=True)
    target = fixture.reference("copper_sheet", f_hz)["q_unloaded"]
    errors = dict(
        f_target=abs(f_hz / fixture.F0 - 1), q_target=abs(q / target - 1),
        f_probe=max(abs(fs[:, 0] - fs[:, 1])) / fixture.F0,
        f_window=max(np.ptp(fs, axis=0)) / fixture.F0,
        q_probe=max(abs(qs[:, 0] / qs[:, 1] - 1)), q_window=max(np.ptp(qs, axis=0)) / q,
        energy_agreement=abs(proxy["q"] / q - 1), energy_log_rms=proxy["log_rms"],
        energy_uncertainty=proxy["q_rel_95_uncertainty"],
    )
    assert all(observed[k] for k in ("grid_ok", "clock_ok", "header_ok", "probe_clock_ok", "stopped"))
    assert all(value <= limits[key] for key, value in errors.items())
    assert proxy["fitted_span_db"] >= limits["energy_span_db"]
    measurements = {}
    for label, end in (("common", common_end), ("terminal", terminal_end)):
        windows = late + [final[label]]
        residual = max(r["direct"]["relative_residual"] for rows in early + windows for r in rows)
        stable = all(r["direct"]["q"] is not None
                     and abs(r["direct"]["q"] / q - 1) <= limits["q_window"]
                     and abs(r["direct"]["f_hz"] / f_hz - 1) <= limits["f_window"]
                     for rows in windows for r in rows)
        measurements[label] = dict(window_s=[end - .5e-6, end], relative_rms=residual,
                                   passes=bool(stable and residual <= limits["residual"]))
    return dict(f_hz=f_hz, q=q, reference_q=target, independent_energy_q=proxy["q"],
                native=report["native"], **measurements)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--mesh", type=int, choices=(24, 28, 32), required=True)
    parser.add_argument("--azimuth", type=int, choices=(4, 8), default=4)
    parser.add_argument("--backing", type=int, choices=(1, 2), default=1)
    parser.add_argument("--clock-factor", type=int, choices=(2, 4), default=4)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--read", action="store_true")
    modes.add_argument("--acquire-only", action="store_true")
    parser.add_argument("--common-end-s", type=float)
    modes.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    case = args.case.resolve()
    if case.is_relative_to(Path(fixture.__file__).resolve().parents[2]):
        parser.error("Use output directories outside the checkout")
    if args.azimuth == 8 and args.clock_factor != 2:
        parser.error("The eight-interval case uses the smaller clock")

    with patch.object(fixture, "build", builder(args.clock_factor)):
        if args.worker:
            fixture.acquire(case / "native", args.mesh, "copper_sheet", args.azimuth, args.backing, CAP)
            return
        if not args.read:
            case.mkdir(parents=True, exist_ok=False)
            env = dict(os.environ, OPENEMS_EXPERIMENTAL_CLOSED_ALPHA_SHEETS="periodic")
            with (case / "native.log").open("x", encoding="utf-8") as log:
                subprocess.run([sys.executable, "-X", "utf8", __file__, *sys.argv[1:], "--worker"],
                               env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
            path = case / "native/report.json"
            report = json.loads(path.read_text(encoding="utf-8"))
            report["native_header"] = shared.audit_header(
                (case / "native.log").read_text(encoding="utf-8", errors="replace"), report)
            fixture.save(path, report)
        if not args.acquire_only:
            print(json.dumps(read(case, args), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
```

</details>

## Coupled circuit: spatial and temporal controls

The fixed line is l=21.75 mm, effective epsilon_r=1.9, Z0=50 ohm and attenuation 0.01 dB/cm. Our homogeneous TEM geometry has h=0.5 mm and W=2.733088951 mm. The constant-Z0 circuit reference is Z=Z0*coth(gamma*l)+1/(j*omega*C). A shorted line with shunt L=C*Z0^2 is its circuit dual: Zoriginal=Z0^2/Zdual, Gamma_original=-Gamma_dual. Approximate and critical physical capacitances are 31.857959731 and 32.454416820 fF, respectively.

Native spectra are compared to the separately declared conductive TEM reference: gamma=sqrt(j*omega*Lprime*(Gprime+j*omega*Cprime)) and Zc=sqrt(j*omega*Lprime/(Gprime+j*omega*Cprime)), with Lprime=mu*h/W, Cprime=epsilon*W/h and Gprime=kappa*W/h. The impedance inversion is exact for constant Z0; an electric-loss original series-C line is not identical to this conductive shunt-L dual. No substrate, physical microstrip gap, packaged component or Designer port is qualified.

The opt-in geometry-only node-density map supplies Lnative=Lphysical*N/(N+1), where N is the transverse physical-cell count. Physical C/L, geometry, targets and gates remain fixed; both L values are stored. It is not a general production lumped-element correction. At mesh 3, unmapped/mapped critical max complex-Gamma errors are 0.719008093/0.013738269; one passing mapped pilot alone does not qualify convergence.

| Coupled case | Mesh | f (GHz) | Qloaded | Max complex Gamma target error |
|---|---:|---:|---:|---:|
| approx | 4 | 4.921619261 | 316.235559 | 0.008256064 |
| approx | 5 | 4.921640198 | 316.212258 | 0.005751780 |
| approx | 6 | 4.921651693 | 316.199405 | 0.004373325 |
| critical | 4 | 4.920191959 | 310.507070 | 0.008194654 |
| critical | 5 | 4.920212934 | 310.520446 | 0.005659324 |
| critical | 6 | 4.920224440 | 310.525508 | 0.004290668 |

| Case | Mesh Gamma changes | Feed / backing Gamma changes | Stricter-time Gamma / Q change |
|---|---|---|---|
| bare | 0.000032628 / 0.000094148 | 0.000028574 / 0.000000000 | 0.000000000 / not a loaded-Q case |
| approx | 0.002592070 / 0.001422644 | 0.000746168 / 0.000000000 | 0.001141237 / 0.042994% |
| critical | 0.002586696 / 0.001425332 | 0.000733428 / 0.000000000 | 0.001120512 / 0.028253% |

Both current contours and both independently de-embedded feed planes pass <=0.003 complex-Gamma disagreement. Frozen target Gamma/f/Q limits are 0.03/0.2%/5%; both mesh limits are 0.005/0.05%/3%, and feed/backing/time limits are 0.003/0.05%/2%. All three families pass with meshes 4/5/6, doubled feed, doubled metal backing and an independent mesh-5 -100 dB stop against the -90 dB main cohort. The clock is fixed at 0.1 ps; main/time caps are 150/200 ns. Loaded Q comes from interpolated half-maximum accepted-power bandwidth, not a native energy proxy or unloaded-Q partition.

Earlier -70 dB data fail a mesh-Gamma gate (0.005117706 > 0.005). Common time prefixes are diagnostics only. Every accepted record was reacquired with stricter stopping; the frozen gates were not relaxed. Original zero-source, enclosure and time-tail failures remain rejected.

## Open cylindrical pole reproduction

The cylindrical-grid measurements in this section retain the original open-pole diagnostic for Example 6.5 (p. 297). The [Cartesian open-cylinder comparison](#cartesian-open-cylinder-comparison) supplies the separate sampled scope in the [accepted scopes](#accepted-scopes).
[PR #465](https://github.com/ismailakdag/fairbeam/pull/465) compares the frequency and total decay Q of one open-cylinder pole on sampled grids.
It pairs the archived Fairbeam measurements from [PR #353](https://github.com/ismailakdag/fairbeam/pull/353) with an independent numerical solution of the outgoing field integral.
Total Q includes both radiation and dielectric loss.

The isotropic cylinder has radius 4.13 mm, length 8.255 mm, relative permittivity 95 and constant conductivity 0.016644528496575457 S/m. It radiates into vacuum.
The n12, n16 and n20 measurements used a private Windows build of openEMS 0.37.0rc3 from source `67d378488ee40de815eed00f8aaa808f0a9e3c6d` with the opt-in cylindrical radial PML metric from #353.
The baseline used four azimuthal sectors, 30 mm vacuum clearance and a 24 mm PML with 16 cells and a fixed eight-cell grading reference.
The runs used one CPU thread, a common 0.289759641 ps time step, a 110 ns cap and a natural −70 dB energy stop.

The even azimuthal electric field is tangent to every surface of the dielectric. The polarization current is divergence-free, so the outgoing scalar Green function can be applied to the Cartesian field components and projected onto the azimuthal direction. The projected kernel integrates `cos(phi) * exp(i*k*distance) / (2*pi*distance)` over `phi` from 0 to π with the cylindrical radial Jacobian. The contrast is `epsilon_r - 1 + i*sigma/(omega*epsilon_0)` for `exp(-i*omega*t)` and the scalar operator is multiplied by `k^2`. A complex pole occurs when the dominant even-mode eigenvalue is one. The negative imaginary part gives `Q = -Re(omega)/(2*Im(omega))`. [Azimuthal Green function reduction](https://pmc.ncbi.nlm.nih.gov/articles/PMC9512147/)

The [reference calculator](pozar-65-open-reference.py) uses the fixed geometry and material constants above.
It evaluates the static angular kernel analytically and uses Gauss quadrature for the remaining terms of a degree-12 expansion of the outgoing exponential.
The meridian integral handles the logarithmic self term by splitting the diagonal cell into triangles.
As a separate check, #465 reports agreement with the [exact outgoing TE sphere pole](https://doi.org/10.1103/PhysRevResearch.7.013136) at relative permittivity 95 within 0.0240% in frequency and 0.0767% in Q on a 24 × 24 meridian grid.
Increasing the meridian and angular quadrature orders from 4/18 to 6/32 at 16 × 16 changes the cylinder's total Q by 0.0000643%.

| Field or reference grid | Native cells or meridian cells | f (GHz) | Total Q | Native stop (ns) |
|---|---:|---:|---:|---:|
| Fairbeam n12 | 40,020 | 3.310686088 | 132.488587 | 99.320912 |
| Fairbeam n16 | 48,768 | 3.310995845 | 132.563606 | 97.479200 |
| Fairbeam n20 | 58,380 | 3.311130628 | 132.594007 | 95.505937 |
| Outgoing integral 20 × 20 | 400 | 3.309685354 | 132.951546 | |
| Outgoing integral 24 × 24 | 576 | 3.310094225 | 132.906801 | |

Relative to the 24 × 24 integral result, the Fairbeam n20 frequency is 0.03131% higher and total Q is 0.23535% lower.
The two successive Fairbeam refinements change frequency by 0.009356% and 0.004071% and Q by 0.056623% and 0.022933%.
Both steps fall within the Fairbeam mesh limits of 0.2% in frequency and 3% in Q.
Refining the integral grid from 20 × 20 to 24 × 24 changes frequency by 0.012354% and Q by 0.033656%.

| n16 independent control | Frequency change (%) | Total Q change (%) |
|---|---:|---:|
| Time step reduced to 70% | 0.0000756 | 0.035610 |
| Four to eight azimuthal sectors at matched 70% time step | 0.00000594 | 0.000275 |
| Vacuum clearance from 30 to 40 mm | 0.000382 | 0.074835 |
| Outer air refined from two to four cells per interval | 0.005538 | 0.042035 |
| Same-thickness PML sampled with 32 cells | 0.0000163 | 0.115266 |

All five changes fall within the control limits of 0.1% in frequency and 2% in Q.
[PR #353](https://github.com/ismailakdag/fairbeam/pull/353) reports source completion, signed pole fits at two probes across three late windows and a separate decay check using the native energy proxy.
The mesh and control limits measure sensitivity to numerical settings. The comparison gives no bound on the absolute error in frequency or Q.
The native energy proxy cannot establish how much energy resides in the dielectric.
The lossless n16 control alone (Q = 151.241953) leaves radiation-only mesh convergence open, and the lossy and lossless pair cannot establish intrinsic dielectric Q without an independent loss partition.

Run the reference from the repository root with Python 3.10 or later, NumPy and SciPy.
These commands need no field captures or native solver. The table uses the calculator's `cylinder.dielectric` output.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
python docs/benchmarks/pozar-65-open-reference.py
python docs/benchmarks/pozar-65-open-reference.py --mesh 16 --order 6 --angle-order 32
```

Fresh field measurements require the separate candidate SDK and standalone `q_control.py` in [PR #353](https://github.com/ismailakdag/fairbeam/pull/353).
After setting `$candidateSdk` as described there, run the three meshes serially with fresh output paths.
For the five n16 control commands in #353, use `--timing-reference D:/study/open-pole-16/control.json` to match the paths below.

```powershell
$env:OPENEMS_INSTALL_PATH = $candidateSdk
$env:CSXCAD_INSTALL_PATH = $candidateSdk
$env:PYTHONPATH = (Resolve-Path python).Path
foreach ($n in 12, 16, 20) {
  python D:/study/q_control.py "D:/study/open-pole-$n" 30 candidate --mesh $n --kind dielectric --cap-ns 110 --wall-seconds 2700
  if ($LASTEXITCODE -ne 0) { throw 'Capture failed. Retain the raw files and receipts.' }
}
```

## Cartesian open-cylinder comparison

The Cartesian control uses the same 4.13 mm radius, 8.255 mm length and relative permittivity 95. The conductivity is either zero or 0.016644528496575457 S/m. PEC planes at x=0 and y=0 select the azimuthal electric-field symmetry. The other faces use PML_16 and the primary clearance is 30 mm. The two material states share the grid, source, probes and clock. The field runs used Fairbeam with the managed openEMS v0.37.0-beta1+gpu runtime on Windows and four host threads.

All six primary calculations use a 0.205 ps step. The caps are 110 ns with dielectric loss and 140 ns for the radiation-only case. All six reached the native −70 dB stop after source completion. Both azimuthal electric probes passed the signed pole fits in the 10–30, 30–50 and 50–70 ns windows.

| Cartesian mesh | Native cells | Radiation-only f (GHz) / Q | With dielectric loss, f (GHz) / Q | Native stop (ns), lossless / loaded |
| --- | ---: | ---: | ---: | ---: |
| n16 | 520,192 | 3.313503527 / 151.691693 | 3.313489251 / 132.915134 | 88.566970 / 77.397545 |
| n20 | 681,100 | 3.314156743 / 151.645986 | 3.314142826 / 132.871741 | 88.698375 / 76.477710 |
| n24 | 849,375 | 3.311187606 / 151.653596 | 3.311173496 / 132.856609 | 88.172755 / 77.003330 |

| Comparison | Radiation-only f / Q change (%) | With dielectric loss, f / Q change (%) |
| --- | ---: | ---: |
| n16 to n20 | 0.019710 / 0.030141 | 0.019721 / 0.032658 |
| n20 to n24 | 0.089670 / 0.005018 | 0.089676 / 0.011390 |
| n16 clearance, 30 to 40 mm at 0.289759641 ps | 0.000030 / 0.004282 | 0.000046 / 0.006503 |
| n16 clock, 0.289759641 to 0.205 ps | 0.000083 / 0.000167 | 0.000094 / 0.005192 |
| n20 clock, 0.289759641 to 0.205 ps | 0.000071 / 0.000200 | 0.000036 / 0.017668 |

Both mesh differences meet the 0.2% frequency and 3% Q limits. The controls meet 0.1% and 2%. The second frequency change is larger than the first. The earlier n12-to-n16 comparison at 0.289759641 ps reached 0.2611% in frequency and failed its 0.2% limit. The earlier n24 setup at that clock was refused before field propagation.

A separate 18 × 18 bilinear discretization of the outgoing integral gives 3.311039019 GHz / Q=151.601459 without dielectric loss and 3.311024036 GHz / Q=132.805183 with loss. The respective n24 f and Q differences are 0.004488% / 0.034391% and 0.004514% / 0.038723%. These pass the 0.1% / 2% reference limits for this sampled comparison.

The n24 matched-pair rate difference `pi*f_loaded/Q_loaded - pi*f_lossless/Q_lossless` is 9.704454e6 1/s, 0.06522% below the separately calculated conductivity contribution of 9.710787e6 1/s. The open result uses the two radiation-inclusive poles to isolate the added dielectric decay. Its acceptance is for these sampled resonances and numerical controls.

### Cartesian reproduction

The physical parameters and signed pole reader are in the [dielectric-resonator fixture](../../python/tests/dielectric_resonator_fixture.py). Construct the Cartesian grid from the fixture's radial and axial lines at the requested mesh and clearance with `air_refinement=2` and `pml_refinement=2`, using the radial lines for both x and y. The derivative-Gaussian source is azimuthal and weighted by `J1(j01*r/R)*cos(pi*z/L)` inside the cylinder, where `j01` is the first zero of J0. Sample both azimuthal electric probes at oversampling 4. Place them at the Yee locations nearest the requested radii `0.5*R` and `0.75*R` on x=y, at z=0 and z=L/4, respectively. Keep the native inputs and probe files in fresh directories outside the checkout and run the six material/mesh combinations serially with the settings above.

For a separate read-only integral comparison using the tracked constant-cell formulation, run from the repository root with NumPy and SciPy.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
python docs/benchmarks/pozar-65-open-reference.py --mesh 24
```

## Separate radial-PMC calibration for 6.5

[PR #364](https://github.com/ismailakdag/fairbeam/pull/364), associated with Example 6.5 / p. 297, prescribes a radial magnetic wall at R=4.13 mm. This wall excludes radiation and side fringing by construction. The measurements below establish finite mesh/reference agreement for the prescribed wall only.

Our dielectric length is L=8.255 mm, epsilon_r=95 and constant sigma=0.016644528496575457 S/m. The physical PMC is the Yee H plane midway between the final two primary radial lines, rather than the last primary line. Four sectors close the full azimuth; axial vacuum clearance is 30 mm with 24 mm / 16-cell PMLs. The reference solves `beta*tan(beta*L/2)=alpha`, with `beta^2=(epsilon_r*omega^2-j*sigma*omega/epsilon0)/c^2-kr^2`, `alpha^2=kr^2-omega^2/c^2` and `kr=first_zero(J0)/R`. For `exp(+j*omega*t)`, positive Im(omega) decays and `Q=Re(omega)/(2*Im(omega))`. This gives **3.149337750796 GHz / Q=1000.599994699**, an analytical calculation without a fitted frequency correction.

The prospective fine family fixes dt=0.285 ps, the source/material/probes, a 1 us cap and a -80 dB natural stop while refining both core and air grids. Each field runs serially with one native thread. The n12 point reuses the completed smaller-time-step control through its original reader and exact physical-input identity; it is not a new acquisition or a relabeled source epoch.

| Fine family | Native cells | f (GHz) | Q | Absolute f error / % | Absolute Q error / % | Owned field wall / min |
|---|---:|---:|---:|---:|---:|---:|
| n12, reused time control | 8,970 | 3.145137235458 | 995.257848836 | 0.13337773 | 0.53389425 | 14.033 |
| n16 | 12,954 | 3.147102736761 | 995.855985335 | 0.07096775 | 0.47411647 | 22.713 |
| n20 | 17,514 | 3.147975834653 | 996.114925661 | 0.04324452 | 0.44823796 | 27.108 |

Successive frequency changes are 0.06249334% / 0.02774291%; Q changes are 0.06009865% / 0.02600178%. Both shrink and pass the unchanged 0.2% frequency / 2% Q mesh limits. Each row also passes the unchanged 0.2% / 2% absolute-reference limits. This is finite sampled agreement; no asymptotic convergence order is claimed.

Separate n12 independence controls retain the same physical wall, material, source and probes. Each passes the unchanged 0.1% frequency / 2% Q difference limits and its 0.2% / 2% absolute-reference limits:

| Independent change | Comparison | Relative f change / % | Relative Q change / % |
|---|---|---:|---:|
| dt: 0.380 -> 0.285 ps | Smaller step vs original n12 | 0.00010253 | 0.52094036 |
| Azimuth: 4 -> 8 sectors | Against the time control at the same 0.285 ps step | 0.00000023 | 0.00253036 |
| Axial clearance: 30 -> 40 mm | Against original n12 at 0.380 ps | 0.00000019 | 0.00007257 |

The tail control preserves dielectric and near-field air lines through abs(z)=33.221154756 mm and the PML width/cell count. Moving PML regrades the old terminal air interval; this is a tail-extent diagnostic, not full-domain mesh convergence. The original n8/12/16 family at 0.380 ps remains separate: its n8 absolute frequency error is 0.328051%, above 0.2%. That failed cohort and a refused zero-field angular CFL setup remain retained and excluded. The fine-family pass does not erase them. Research flags remain `qualified=false` and `open_example_qualified=false`.

Acquisition sources are `4b67bbcd2233ead0c3db4d41f786e3345630a96e` (original cohort), `cffb5c0b65cb206197442902918c155ed5ece280` (independence controls) and `e818565a52cc1273900b0ff048858e9b88f0208e` (new fine fields), recorded in #364. The later Windows temporary-path assertion correction changes only a unittest; the recorded capture identities stay at those commits. Independent replay verifies raw/NPZ equality, input/source/runtime hashes, actual loaded DLL observations, actual grid/probe clocks, natural stopping, signed field-pole fits at two probes and three late windows, and owned closing receipts. The native energy check is a cache-based proxy, not a physical stored-energy volume integral.

Runtime: Windows 11, Python 3.13.15, NumPy 2.5.3, openEMS 0.37.0rc3 and CSXCAD 0.7.0rc3. The isolated SDK is built from native source `67d378488ee40de815eed00f8aaa808f0a9e3c6d` with [#353](https://github.com/ismailakdag/fairbeam/pull/353)'s default-off cylindrical-metric patch composed; its metric option is omitted in every PMC capture. Actual loaded SHA256 values are `d1b5dfd9a2544dff6681b1b357136587868144abb1e494443df4cfa07c4e14ea` (openEMS.dll) and `9e2ed9ecae8f3de6e1a132cb403834096672abedc2b4de2c73a0f1392ce2abd1` (CSXCAD.dll). The installed application runtime was not changed. This protocol requires fixed-Nyquist `--exact-endcriteria` and time-domain sampling at Nyquist/4, confirmed by the native header and probe clock; a version label or passing unittest alone does not establish these capabilities.

For read-only replay, use an isolated checkout at the recorded fine source `e818565` with its matching SDK and completed external cohorts. Its earlier fixture/reader files are byte-identical to the control source; replay does not rewrite or relabel data. From python/:

```powershell
python -m tests.test_dielectric_pmc_controls --compare --baseline C:/study/pmc/n12 --out C:/study/pmc-controls
python -m tests.test_dielectric_pmc_fine --compare --baseline C:/study/pmc-controls/time --out C:/study/pmc-fine
```

Fresh acquisitions follow #364's explicit opt-in setup/pilot/full commands, with a new path for every epoch and host-specific conservative throughput forecasts. These PMC full fields enforce a 2700-second owned wall deadline including suspend, separately from the older 1800-second fixtures below. The completed fine fields took 22.713 / 27.108 minutes; no old deferred campaign was resumed to create this record. Parameters, reference values and gates were frozen before acquisition.

## Exclusions and deferred work

- The original 5 GHz targets for 6.2 (p. 283) remain open. The boxed frequency error is 1.017947% against a 1% limit. The open geometry gives 4.577298097 GHz at n8. The qualified dielectric Q scopes use their measured pole frequencies. [Full boxed comparison](https://github.com/ismailakdag/fairbeam/pull/81)
- The accepted open-pole scope for 6.5 is the [fixed-profile Cartesian comparison](#cartesian-open-cylinder-comparison).
  The [earlier open cohort](https://github.com/ismailakdag/fairbeam/pull/86) exceeded its 2% Q limit with clearance and PML changes of 4.878555% and 6.610318%.
  The [fixed-thickness PML study](https://github.com/ismailakdag/fairbeam/pull/348) still showed an 8.818181% Q change with clearance.
  In the independent n8 comparison, the [cylindrical PML correction](https://github.com/ismailakdag/fairbeam/pull/353) reduced the Q change for 30 to 40 mm clearance from 4.699046% to 0.070904%. The earlier failed cohort remains excluded.

  On the corrected 48,768-cell open mesh, varying the lossless relative permittivity from 94.05 to 95.95 gave poles at 3.327378956 and 3.294882131 GHz with Q 149.119210 and 153.375747.
  Both runs used a 0.289759641 ps clock, one CPU thread, the same source, and a natural −70 dB stop.
  The centered slope of the complex pole `w = 2*pi*f + j*pi*f/Q`, multiplied by
  `-j*sigma/(eps0*w)` at the nominal pole, predicts added damping of 9.710981e6 1/s for `sigma = 0.0166445285 S/m`.
  The matched lossy and lossless nominal pair gives 9.690283e6 1/s, a 0.214% difference, and the predicted and measured frequency shifts are −14.654 and −14.939 kHz.
  This first-order dielectric-loss check uses one mesh and remains outside the accepted scopes.
- The conductor-only TE011 individual-terminal fit criterion remains open for the longer azimuth record. The common-time frequency and Q scope uses the sheet surrogate. Cavity decay with spatially resolved bulk copper, along with external and radiation Q, remains open.
- 6.7 / 308 and 6.8 / 311 are symbolic perturbation/calculation examples without a specified numerical geometry; no new FDTD is required.
- Physical microstrip coupling, substrate/gap fringing, practical feeds and arbitrary Designer measurements are outside 6.6's declared circuit scope.

## Reproduction and provenance

Check out each linked fixture PR until merged. This documentation PR does not depend on unmerged code being present on main. For the accepted scopes, from python/ use a Fairbeam environment with the bundled native bindings, fresh output directories outside Git and the linked PR's complete serial acquisition commands. The open-cylinder measurements and separate PMC calibration use their specified native builds. The following analysis commands reread the accepted cohorts without launching FDTD:

```powershell
python -m tests.test_coax_resonator --analyse --cases ptfe_dielectric --out C:\Temp\coax-dielectric
python -m tests.test_rectangular_cavity --study --mode 1 --out C:\Temp\rect-m1-d
python -m tests.test_rectangular_cavity --study --mode 2 --out C:\Temp\rect-m2-d
python -m tests.test_cylindrical_cavity --study --case dielectric --out C:\Temp\cyl-d
foreach ($kind in @('bare', 'approx', 'critical')) {
  python -m tests.test_coupled_resonator --study --time-control --cell-map --meshes 4 5 6 --case $kind --out C:\Temp\coupled-final
}
```

Each linked fixture also provides --preflight, explicitly opt-in --fdtd, pure unittest and individual-record analysis commands. Ordinary added unittest discovery launches no native acquisition. Measure conservative throughput on a new host; ordinary fixture acquisition commands forecast each case and enforce an 1800-second deadline including suspend. The separately authorized extended 6.2 controls used the longer per-worker budgets documented in [#81](https://github.com/ismailakdag/fairbeam/pull/81); the boxed dielectric Q is evaluated separately from the fixed-frequency target. Missing controls, incomplete sources/stops, stale identities, incorrect clocks/geometry and failed numerical gates cannot qualify. No generated bundle, gallery model or book file changes.
