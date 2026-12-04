#!/usr/bin/env python3
"""
Formula falsification template (paper-formula-falsify skill)
============================================================
Adapted from cst-paper-sim-skills by Neil2DP (MIT); see agent-skills/NOTICE.md.

Numerically verifies the suspicions found in the paper audit (Step 2 of the skill).
Uses only numpy, scipy and matplotlib. No network access, no external simulator.

How to use:
  1. Copy this file into your working folder as falsify_<formula>.py
  2. Fill in the four experiment functions for the target formula
     (you do not need all four; pick the ones that fit your suspicions)
  3. Run:  python falsify_<formula>.py --exp 1 2 --out-dir results
  4. Output: numerical tables on stdout and PNG plots in --out-dir

Run as-is, the template is a small self-demo of experiments 1 and 2 using the
worked case from the skill (a steering-vector subscript typo, and a
constraint that does not implement the claimed min-norm objective).

Four standard experiments (mapped to the checklist):
  Exp 1 literal-implementation degradation -> typos (T1/T3)              [required for CRITICAL suspicions]
  Exp 2 counterexample                     -> constraint inequivalence (E1/E2) [required for MAJOR suspicions]
  Exp 3 recompute with paper parameters    -> dimensions / claims (D2/E3) [as needed]
  Exp 4 parameter sensitivity sweep        -> unreported limits (E3/C4)   [as needed]

Hard rule: every MAJOR/CRITICAL grade needs at least one numerical experiment.
Paper intuition can be wrong: in one case a projection was judged to damage the
main beam on paper, and the numerical loss turned out to be 0.006 dB (CLEARED).

Physical claims (bandwidth, isolation, gain of a real structure) are not settled
here; check those with a full-wave simulation (Fairbeam/openEMS).
"""
import argparse
import os

import numpy as np

PAPER_NAME = 'PaperName'   # used in plot titles (ASCII avoids font warnings)
SEED = 42                  # fixed seed for reproducibility


def _get_plt():
    """Import matplotlib lazily with a non-GUI backend (safe on servers).
    Returns None (and the experiment prints tables only) if matplotlib is unusable."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except Exception as exc:  # missing or broken install
        print(f'  (plots skipped: matplotlib unavailable: {exc})')
        return None
    return plt


def _header(title):
    print('\n' + '=' * 60)
    print(title)
    print('=' * 60)


# ============================================================
# Experiment 1: literal-implementation degradation (typo / dimension check)
# ============================================================
# Purpose: code the formula exactly as printed (no charitable fixes) and look
#          for rank collapse, divergence or dimension errors.
# Flaws:   T1 subscript typo, T3 matrix dimensions.
# Example: a steering vector b(k) printed with D_1 in every entry instead of D_i.
def experiment_1_literal_implementation(out_dir, plots=True):
    """TODO: replace the example with the LITERAL implementation of your formula.
    Copy it exactly, do not correct suspected typos, then run the simplest case."""
    _header('Experiment 1: literal-implementation degradation')

    # --- example skeleton (steering-vector typo, Hankel rank) ---
    N = 20                                  # number of elements
    K = 60                                  # samples on each side
    D_true = (np.arange(N) + 1) * 0.5       # true element positions (wavelengths)

    def steering_correct(k):
        du = k / K
        return np.exp(1j * 2 * np.pi * D_true * du)     # uses each D_i

    D_typo = np.full_like(D_true, D_true[0])

    def steering_typo(k):
        du = k / K
        return np.exp(1j * 2 * np.pi * D_typo * du)     # literal: D_1 everywhere

    def build_hankel(F, B):
        cols = len(F) - B + 1
        return np.array([[F[i + j] for j in range(cols)] for i in range(B)], dtype=complex)

    w0 = np.cos(np.pi * (np.arange(N) - (N - 1) / 2) / (N + 4)) ** 2
    F_c = np.array([w0.conj() @ steering_correct(k) for k in range(-K, K + 1)])
    F_t = np.array([w0.conj() @ steering_typo(k) for k in range(-K, K + 1)])
    sv_c = np.linalg.svd(build_hankel(F_c, 40), compute_uv=False)
    sv_t = np.linalg.svd(build_hankel(F_t, 40), compute_uv=False)

    rank_c = int(np.sum(sv_c > 1e-10 * sv_c[0]))
    rank_t = int(np.sum(sv_t > 1e-10 * sv_t[0]))
    print(f'  correct: effective rank={rank_c}, top5={np.round(sv_c[:5], 2)}')
    print(f'  literal: effective rank={rank_t}, top5={np.round(sv_t[:5], 2)}')
    verdict = 'CRITICAL (rank collapse)' if rank_t <= 1 < rank_c else 'passed'
    print(f'  verdict: {verdict}')

    plt = _get_plt() if plots else None
    if plt is not None:
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.semilogy(range(1, len(sv_c) + 1), sv_c, 'b-o', ms=4, label='Correct')
        ax.semilogy(range(1, len(sv_t) + 1), np.maximum(sv_t, 1e-300), 'r-s', ms=4,
                    label='Literal (typo)')
        ax.set_xlabel('Singular value index')
        ax.set_ylabel('Value (log)')
        ax.set_title(f'{PAPER_NAME} Exp1: literal implementation degradation')
        ax.legend()
        ax.grid(alpha=0.3)
        ax.set_xlim(0, 20)
        fig.tight_layout()
        path = os.path.join(out_dir, 'falsify_exp1_typo.png')
        fig.savefig(path, dpi=130)
        plt.close(fig)
        print(f'  plot: {path}')
    return verdict


# ============================================================
# Experiment 2: counterexample (constraint-goal inequivalence)
# ============================================================
# Purpose: find a point that satisfies the paper's constraint but violates the
#          claimed objective, proving the two are not equivalent.
# Flaws:   E1 working back from the closed form, E2 min-norm vs equality constraint.
# Example: a closed form with C1=[C, w_A], f1=[f; ||w_A||] claims min ||w_q - w_A||
#          but only enforces the scalar w_A^H w_q = ||w_A||.
def experiment_2_counterexample(out_dir, plots=True):
    """TODO:
    step 1: work back from the closed form to the actual constraint equations
    step 2: build points that satisfy them while the claimed objective is arbitrarily bad
    step 3 (optional): compare the closed form with a true joint optimum
            (scipy.optimize.minimize is available for this)"""
    _header('Experiment 2: counterexample (constraint inequivalence)')

    # Minimal counterexample: w_A = [1, 0]; the constraint reduces to w_q[0] = 1.
    w_A = np.array([1.0, 0.0])
    print('  counterexample: w_A=[1,0]; constraint w_A^H w_q = ||w_A||, i.e. w_q[0]=1')
    rows = []
    for T in [0, 5, 50, 500]:
        w_q = np.array([1.0, float(T)])
        feasible = bool(np.isclose(np.abs(w_A.conj() @ w_q - np.linalg.norm(w_A)), 0))
        dist2 = float(np.linalg.norm(w_q - w_A) ** 2)
        rows.append((T, feasible, dist2))
        print(f'    w_q=[1,{T:>4}]  feasible={feasible}  ||w_q-w_A||^2={dist2:.0f}')

    inequivalent = all(f for _, f, _ in rows) and rows[-1][2] > rows[0][2]
    if inequivalent:
        print('  -> feasible yet arbitrarily far: the constraint is not min||w - w_A||')
    verdict = 'MAJOR (constraint inequivalence holds)' if inequivalent else 'not shown'
    print(f'  verdict: {verdict}')
    return verdict


# ============================================================
# Experiment 3: recompute with the paper's parameters
# ============================================================
# Purpose: run the formula with the paper's stated parameters and compare with
#          the claimed numbers.
# Flaws:   D2 dB vs linear, E3 effect of a projection, novelty claims.
# Example: main-lobe loss after a null-widening projection (is it really lossless?)
def experiment_3_paper_params(out_dir, plots=True):
    """TODO: enter the paper's parameters, evaluate the formula, compare with claimed values."""
    _header('Experiment 3: recompute with the paper parameters')
    print('  TODO: fill in the paper parameters and recompute')
    print('  (optional; not every suspicion needs it)')
    return 'skipped'


# ============================================================
# Experiment 4: parameter sensitivity sweep
# ============================================================
# Purpose: sweep one key parameter to expose validity limits the paper does not report.
# Flaws:   E3 projection limits, C4 element count changing with iteration.
# Example: effect of null width or null spacing on main-lobe loss and sidelobe level.
def experiment_4_sensitivity_scan(out_dir, plots=True):
    """TODO: choose the swept parameter and the metric; plot metric vs parameter."""
    _header('Experiment 4: parameter sensitivity sweep')
    print('  TODO: sweep the key parameter and plot metric vs parameter')
    print('  (exposes papers that only show favorable parameter values)')
    return 'skipped'


EXPERIMENTS = {
    '1': ('exp1_typo', experiment_1_literal_implementation),
    '2': ('exp2_counter', experiment_2_counterexample),
    '3': ('exp3_params', experiment_3_paper_params),
    '4': ('exp4_sens', experiment_4_sensitivity_scan),
}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Numerical falsification of paper formulas (paper-formula-falsify template). '
                    'Run without options for a small self-demo of experiments 1 and 2.')
    parser.add_argument('--exp', nargs='+', choices=sorted(EXPERIMENTS), default=['1', '2'],
                        help='experiments to run (default: 1 2)')
    parser.add_argument('--out-dir', default='.',
                        help='folder for PNG plots (default: current folder)')
    parser.add_argument('--no-plots', action='store_true',
                        help='print tables only, do not write PNG files')
    args = parser.parse_args(argv)

    np.random.seed(SEED)
    plots = not args.no_plots
    if plots:
        os.makedirs(args.out_dir, exist_ok=True)

    print(f'Paper: {PAPER_NAME}')
    print(f'Output folder: {args.out_dir if plots else "(plots disabled)"}')

    results = {}
    for key in args.exp:
        name, func = EXPERIMENTS[key]
        results[name] = func(args.out_dir, plots=plots)

    _header('Falsification summary')
    for k, v in results.items():
        print(f'  {k}: {v}')
    print('\nNote: attach this output as evidence for every MAJOR/CRITICAL grade.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
