"""Current-sheet plane waves in a transverse-symmetry TEM cell.

Run from python with the installed openEMS runtime:
  python -m unittest tests.test_current_sheet -q
  python -m tests.test_current_sheet --fdtd --case n4 --out D:/study/current-sheet
Repeat for n6, n10 and n10-expanded, then run --compare with the same --out.
The finite cell implements translational symmetry with PEC/PMC sidewalls.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time
import unittest

import numpy as np
from openEMS.physical_constants import C0, EPS0, MUE0

from fairbeam.excitation import dgauss_duration_s
from fairbeam.procutil import popen_group, release_group, terminate_group
from fairbeam.simulation import Simulation

CASES = {'n4': (4, 180), 'n6': (6, 180), 'n10': (10, 180), 'n10-expanded': (10, 240)}
FREQUENCIES = np.asarray([4.0e9, 5.0e9, 6.0e9])
F_MAX = 8.0e9
DT = 1.5e-3 / (4 * C0)
END_DB = -70.0
CAP_S = 6e-9
MAX_STEPS = math.ceil(CAP_S / DT)
DEADLINE_S = 120.0
Z_VACUUM = float(np.sqrt(MUE0 / EPS0))
PLANES_MM = (15.0, 30.0)
SIDES = (-1, 1)
LIMITS = dict(beta_target_rel=0.01, drive_target_rel=0.015, impedance_target_rel=0.01,
              symmetry_rel=0.005, cross_polar_rel=0.001, mesh_rel=0.02, boundary_rel=0.002,
              probe_tail_db=-58.0)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def geometry(case):
    density, extent = CASES[case]
    dz = PLANES_MM[0] / density
    n = round(extent / dz)
    return dz, np.linspace(-extent, extent, 2 * n + 1)


def build(case):
    dz, z = geometry(case)
    xy = np.linspace(-4., 4., 5)
    boundaries = ('PMC', 'PMC', 'PEC', 'PEC', 'PML_24', 'PML_24')
    sim = Simulation(FREQUENCIES[0], F_MAX, boundaries=boundaries, end_criteria_db=END_DB,
                     max_timesteps=MAX_STEPS)
    for axis, grid in zip('xyz', (xy, xy, z)):
        sim.mesh.AddLine(axis, grid)
    sim.fdtd.SetTimeStep(DT)
    sim.fdtd.SetOverSampling(16)

    # The electric update gets -dt * Js / (eps0 * dz). Native type 0
    # adds the prescribed E increment, after multiplying by the Yee edge length.
    excitation = sim.csx.AddExcitation('electric_sheet', exc_type=0, exc_val=[0., -DT / (EPS0 * dz * 1e-3), 0.])
    excitation.AddBox([xy[0], xy[0], 0.], [xy[-1], xy[-1], 0.])

    probes = {}
    for side, name in zip(SIDES, ('minus', 'plus')):
        for label, distance in zip(('near', 'far'), PLANES_MM):
            point = [0., 0., side * distance]
            probes[f'e_{name}_{label}'] = (2, point)
        for label, offset in zip(('lower', 'upper'), (-dz / 2, dz / 2)):
            point = [0., 0., side * PLANES_MM[0] + offset]
            probes[f'h_{name}_{label}'] = (3, point)
    for name, (probe_type, xyz) in probes.items():
        sim.csx.AddProbe(name, p_type=probe_type).AddBox(xyz, xyz)

    cells = (len(xy) - 1) ** 2 * (len(z) - 1)
    return sim, dict(case=case, dz_mm=dz, cells=cells, dt_s=DT, fixture_sha256=sha(Path(__file__)),
                     max_timesteps=MAX_STEPS, threads=1, probes=probes, limits=LIMITS,
                     frequencies_hz=FREQUENCIES.tolist())


def spectrum(path, columns, dt, expected_origin, *, end_time=None):
    data = np.loadtxt(path, comments='%')
    if (data.ndim != 2 or data.shape[0] < 8 or data.shape[1] != columns
            or not np.isfinite(data).all()):
        raise ValueError(f'Invalid waveform {path.name}')
    clock = data[:, 0]
    sample = np.diff(clock)
    stride = round(np.median(sample) / dt)
    expected_clock = expected_origin + np.arange(len(clock)) * stride * dt
    # The excitation file has fewer printed significant digits than field probes.
    if (stride < 1 or np.any(sample <= 0)
            or not np.allclose(clock, expected_clock, rtol=6e-6, atol=2e-5 * dt)
            or (end_time is not None and not -dt <= end_time - clock[-1] <= (stride + 2) * dt)):
        raise ValueError(f'Invalid or incomplete waveform clock in {path.name}')
    coefficient = np.exp(-2j * np.pi * FREQUENCIES[:, None] * clock) @ data[:, 1:] * stride * dt
    total_peak = max(float(np.max(abs(data[:, 1:]))), np.finfo(float).tiny)
    tail = max(float(np.max(abs(data[-max(3, len(clock)//20):, 1:]))), np.finfo(float).tiny)
    return coefficient, float(20 * np.log10(tail / total_peak))


def field_errors(e_near, e_far, h_pair, drive, dz):
    """Compare outward propagation, field impedance and source normalization."""
    distance = PLANES_MM[0] * 1e-3
    beta = -np.angle(e_far / e_near) / distance
    beta_ref = 2 * np.pi * FREQUENCIES / C0
    # H is recorded on the two dual planes adjacent to each E plane.
    # The temporal dual shift is already included in its recorded timestamps.
    h = np.mean(h_pair, axis=1) / np.cos(beta * dz / 2)
    outward = np.asarray(SIDES)[:, None]
    impedance = -outward * e_near / h
    sheet_e = e_near * np.exp(1j * beta * distance)
    sheet_transfer = sheet_e / drive
    symmetry = abs(sheet_e[0] - sheet_e[1]) / np.maximum(abs(sheet_e[0]), abs(sheet_e[1]))
    return dict(beta=beta, impedance=impedance, sheet_transfer=sheet_transfer,
                metrics=dict(beta_target_rel=float(np.max(abs(beta / beta_ref - 1))),
                             drive_target_rel=float(np.max(abs(2 * abs(sheet_transfer) / Z_VACUUM - 1))),
                             impedance_target_rel=float(np.max(abs(impedance / Z_VACUUM - 1))),
                             symmetry_rel=float(np.max(symmetry))))


def read(case, path, *, run):
    _, model = build(case)
    raw = path / 'raw'
    steps, dt = run.get('timesteps'), run.get('timestep_s')
    energy = [run[k] for k in ('final_energy_db', 'final_energy_bound_db') if k in run]
    if (not isinstance(steps, int) or not 0 < steps < MAX_STEPS or not np.isclose(dt, DT, rtol=5e-6, atol=0)
            or steps * DT < dgauss_duration_s(F_MAX) or run.get('converged') is not True
            or run.get('hit_timestep_limit') is not False or run.get('threads') != 1
            or run.get('engine') != 'cpu' or run.get('exact_endcriteria') is not True
            or not energy or any(not np.isfinite(db) or db > END_DB for db in energy)):
        raise ValueError('Complete excitation and confirmed natural energy stop are required')
    drive, _ = spectrum(raw / 'et', 2, DT, 0.)
    if np.any(abs(drive[:, 0]) < 1e-13):
        raise ValueError('Source spectrum is too small for normalization')
    values, tails, cross = {}, [], []
    _, z = geometry(case)
    for key, (probe_type, xyz) in model['probes'].items():
        trace = raw / key
        electric = probe_type == 2
        with trace.open(encoding='utf-8') as stream:
            next(stream)
            indices = [re.search(r'-> \[(\d+),(\d+),(\d+)\]', next(stream)) for _ in range(2)]
        # openEMS displays the primary node coordinate for both types.
        # Hx itself is defined halfway between adjacent primary z nodes.
        max_index = len(z) - (1 if electric else 2)
        if not all(indices) or indices[0].groups() != indices[1].groups():
            raise ValueError(f'Point probe {key} spans different native indices')
        index = int(indices[0][3])
        if index > max_index:
            raise ValueError(f'Probe {key} lies outside its Yee grid')
        position = z[index] if electric else (z[index] + z[index + 1]) / 2
        if not np.isclose(position, xyz[2], atol=1e-9, rtol=0):
            raise ValueError(f'Probe plane did not snap as intended: {key}')
        coefficients, tail_db = spectrum(trace, 4, DT, 0. if electric else DT/2, end_time=steps*DT)
        primary = 1 if electric else 0
        values[key] = coefficients[:, primary]
        peripheral = abs(np.delete(coefficients, primary, axis=1))
        cross.append(float(np.max(peripheral / np.maximum(abs(values[key][:, None]), 1e-30))))
        tails.append(tail_db)
    e_near = np.asarray([values[f'e_{name}_near'] for name in ('minus', 'plus')])
    e_far = np.asarray([values[f'e_{name}_far'] for name in ('minus', 'plus')])
    h_pair = np.asarray([[values[f'h_{name}_{shift}'] for shift in ('lower', 'upper')]
                         for name in ('minus', 'plus')])
    result = field_errors(e_near, e_far, h_pair, drive[:, 0], model['dz_mm'] * 1e-3)
    metrics = dict(**result['metrics'], cross_polar_rel=max(cross), probe_tail_db=max(tails))
    model.update(steps=steps, energy_db=max(energy), metrics=metrics,
                 target_checks={metric: value <= LIMITS[metric] for metric, value in metrics.items()},
                 input_sha256=sha(path / 'input.xml'), waveform_sha256={k: sha(raw / k) for k in ('et', *values)})
    for name in ('beta', 'impedance', 'sheet_transfer'):
        value = result[name]
        model[name] = dict(real=value.real.tolist(), imag=value.imag.tolist())
    return model


def acquire(case, path):
    path.mkdir(parents=True, exist_ok=False)
    sim, _ = build(case)
    sim.fdtd.Write2XML(str(path / 'input.xml'))
    sim.run(str(path / 'raw'), threads=1, exact=True, echo=True, engine='cpu')
    write(path / 'run.json', sim.run_stats)
    result = read(case, path, run=sim.run_stats)
    write(path / 'report.json', result)


def owned(case, root):
    root.mkdir(parents=True, exist_ok=True)
    path = root / case
    args = [sys.executable, '-m', 'tests.test_current_sheet', '--fdtd', '--worker', '--case', case, '--out', str(root)]
    mono, wall = time.monotonic(), time.time()
    with (root / f'{case}.log').open('x', encoding='utf-8') as log:
        proc = popen_group(args, stdout=log, stderr=subprocess.STDOUT, cwd=Path(__file__).resolve().parents[1])
        try:
            while proc.poll() is None:
                remaining = DEADLINE_S - max(time.monotonic() - mono, time.time() - wall)
                if remaining <= 0:
                    raise TimeoutError('Current-sheet worker exceeded the suspend-inclusive deadline')
                time.sleep(min(.25, remaining))
            elapsed = max(time.monotonic() - mono, time.time() - wall)
            if proc.returncode or elapsed > DEADLINE_S:
                raise RuntimeError(f'Current-sheet worker failed with exit {proc.returncode}. See {log.name}')
        finally:
            if proc.poll() is None:
                terminate_group(proc.pid, grace=0, job=proc.win_job)
                proc.wait(timeout=15)
            release_group(proc)
    write(path / 'worker.json', dict(elapsed_seconds=elapsed, deadline_seconds=DEADLINE_S,
                                     report_sha256=sha(path / 'report.json')))


def compare(root):
    rows = {}
    for case in CASES:
        path = root / case
        receipt = json.loads((path / 'worker.json').read_text(encoding='utf-8'))
        if not 0 < receipt['elapsed_seconds'] <= DEADLINE_S or sha(path / 'report.json') != receipt['report_sha256']:
            raise ValueError(f'Changed or unbounded acquisition for {case}')
        native = json.loads((path / 'run.json').read_text(encoding='utf-8'))
        actual = read(case, path, run=native)
        if json.loads((path / 'report.json').read_text(encoding='utf-8')) != json.loads(json.dumps(actual)):
            raise ValueError(f'Native replay failed for {case}')
        rows[case] = actual

    def difference(left, right):
        metrics = {}
        for name, norm in (('beta', 2 * np.pi * FREQUENCIES / C0), ('impedance', Z_VACUUM),
                           ('sheet_transfer', Z_VACUUM / 2)):
            def complex_array(row):
                return np.asarray(row[name]['real']) + 1j * np.asarray(row[name]['imag'])
            metrics[name] = float(np.max(abs(complex_array(rows[left]) - complex_array(rows[right])) / norm))
        return metrics

    pairs = {f'{left}:{right}': difference(left, right)
             for left, right in (('n4', 'n6'), ('n6', 'n10'), ('n10', 'n10-expanded'))}
    checks = dict(target=all(all(rows[key]['target_checks'].values()) for key in ('n10', 'n10-expanded')),
                  mesh=all(max(values.values()) <= LIMITS['mesh_rel'] for values in list(pairs.values())[:2]),
                  boundary=max(pairs['n10:n10-expanded'].values()) <= LIMITS['boundary_rel'])
    return dict(rows=rows, differences=pairs, checks=checks, qualified=all(checks.values()))


class CurrentSheetTest(unittest.TestCase):
    def test_reference_is_outward_on_both_sides(self):
        beta = 2 * np.pi * FREQUENCIES / C0
        drive = np.asarray([1.+0.2j, -.8j, 1.-.4j])
        distance = PLANES_MM[0] * 1e-3
        e_near = np.tile(-Z_VACUUM / 2 * drive * np.exp(-1j * beta * distance), (2, 1))
        e_far = e_near * np.exp(-1j * beta * distance)
        h_pair = -np.asarray(SIDES)[:, None, None] * e_near[:, None, :] / Z_VACUUM
        shifts = np.asarray([-.5e-3, .5e-3])[None, :, None]
        h_pair = h_pair * np.exp(-1j * np.asarray(SIDES)[:, None, None] * beta * shifts)
        result = field_errors(e_near, e_far, h_pair, drive, 1e-3)
        np.testing.assert_allclose(result['sheet_transfer'], -Z_VACUUM / 2)
        self.assertTrue(all(value < 1e-12 for value in result['metrics'].values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fdtd', action='store_true')
    mode.add_argument('--compare', action='store_true')
    mode.add_argument('--prepare', action='store_true')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--case', choices=CASES)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if args.compare:
        report = compare(out)
        write(out / 'comparison.json', report)
        print(json.dumps({key: report[key] for key in ('differences', 'checks', 'qualified')}))
        sys.exit(0 if report['qualified'] else 2)
    if args.case is None:
        parser.error('--case is required for preparation or acquisition')
    if args.prepare:
        sim, model = build(args.case)
        out.mkdir(parents=True, exist_ok=False)
        sim.fdtd.Write2XML(str(out / 'planned.xml'))
        write(out / 'plan.json', model)
        print(json.dumps({key: model[key] for key in ('case', 'cells', 'dt_s', 'max_timesteps', 'threads')}))
    elif args.worker:
        acquire(args.case, out / args.case)
    else:
        owned(args.case, out)


if __name__ == '__main__':
    main()
