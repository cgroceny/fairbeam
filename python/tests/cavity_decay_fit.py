"""Optional fit of one damped mode to retained cylindrical cavity probe traces."""

import argparse
import json
from pathlib import Path

import numpy as np

from tests.cylindrical_cavity_fixture import pole as ar2_pole


def damped_pole(time, voltage):
    """Fit frequency and signed damping directly to the full voltage window."""
    time, voltage = np.asarray(time, float), np.asarray(voltage, float)
    peak = np.max(np.abs(voltage), initial=0.)
    if not np.isfinite(peak) or peak <= 0:
        raise ValueError("Expected a finite, nonzero voltage")
    y = voltage / peak
    seed = ar2_pole(time, y)
    duration = time[-1] - time[0]
    x = (time - time[0])/duration - .5
    nyquist_cycles = (len(time)-1)/2
    parameters = np.array([seed["f_hz"]*duration, seed["alpha_s"]*duration])

    seed_cycles = parameters[0]
    seed_phase = 2*np.pi*seed_cycles*x
    seed_cos, seed_sin = np.cos(seed_phase), np.sin(seed_phase)

    def project(trial):
        # Keep small optimizer corrections separate from the accumulated carrier phase.
        offset = 2*np.pi*(trial[0]-seed_cycles)*x
        cosine, sine = np.cos(offset), np.sin(offset)
        with np.errstate(over="raise", invalid="raise"):
            envelope = np.exp(-trial[1]*x)
        cos_column = envelope*(seed_cos*cosine-seed_sin*sine)
        sin_column = envelope*(seed_sin*cosine+seed_cos*sine)
        matrix = np.column_stack((cos_column, sin_column, np.ones(len(x))))
        coefficients = np.linalg.lstsq(matrix, y, rcond=None)[0]
        return matrix, coefficients, y-matrix@coefficients

    matrix, coefficients, residual = project(parameters)
    for _ in range(20):
        c, s = matrix[:, 0], matrix[:, 1]
        cos_amp, sin_amp = coefficients[:2]
        derivatives = np.column_stack((2*np.pi*x*(sin_amp*c-cos_amp*s), -x*(cos_amp*c+sin_amp*s)))
        # Project out the two amplitudes and DC offset before updating the pole.
        derivatives -= matrix @ np.linalg.lstsq(matrix, derivatives, rcond=None)[0]
        step = np.linalg.lstsq(derivatives, residual, rcond=None)[0]
        if np.linalg.norm(step) <= 1e-9:
            break
        loss = np.dot(residual, residual)
        for scale in (1., .5, .25, .125, .0625):
            trial = parameters + scale*step
            if not 0 < trial[0] < nyquist_cycles:
                continue
            try:
                trial_matrix, trial_coefficients, trial_residual = project(trial)
            except FloatingPointError:
                continue
            if np.dot(trial_residual, trial_residual) < loss:
                parameters = trial
                matrix, coefficients, residual = trial_matrix, trial_coefficients, trial_residual
                break
        else:
            raise ValueError("The damped pole fit could not reduce the voltage residual")
    else:
        raise ValueError("The damped pole fit did not converge")

    frequency, alpha = parameters/duration
    return dict(f_hz=float(frequency), alpha_s=float(alpha),
                q=float(np.pi*frequency/alpha) if alpha>0 else None,
                relative_residual=float(np.linalg.norm(residual)/np.linalg.norm(y)))


def compare_window(time, probes, start_s, end_s):
    """Return independent AR2 and direct estimates for a complete sampled window."""
    time, probes = np.asarray(time, float), np.asarray(probes, float)
    if (time.ndim != 1 or len(time) < 2 or probes.ndim != 2 or probes.shape[1] != len(time)
            or probes.shape[0] == 0 or not np.isfinite((start_s,end_s)).all() or start_s >= end_s
            or not np.isfinite(time).all() or np.any(np.diff(time) <= 0)):
        raise ValueError("Expected ordered samples, one or more probes and a finite window")
    stride = (time[-1]-time[0])/(len(time)-1)
    if time[0] > start_s or time[-1] < end_s-stride:
        raise ValueError("Incomplete decay window")
    # Check before slicing. A gap crossing either boundary can leave a
    # uniformly spaced subset that passes the pole estimator's clock check.
    if np.any(np.abs(np.diff(time) / stride - 1) > .01):
        raise ValueError("Incomplete decay window or nonuniform field clock")
    selected = (time>=start_s)&(time<end_s)
    return [
        dict(probe=index, ar2=ar2_pole(time[selected], values[selected]),
             direct=damped_pole(time[selected], values[selected]))
        for index, values in enumerate(probes)
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="Retained cylindrical cavity data.npz")
    parser.add_argument("--window-ns", type=float, nargs=2, required=True, metavar=("START", "END"))
    args = parser.parse_args()
    with np.load(args.data, allow_pickle=False) as data:
        result = compare_window(data["t"], data["u"], *(value*1e-9 for value in args.window_ns))
    print(json.dumps(result, indent=2, allow_nan=False))
