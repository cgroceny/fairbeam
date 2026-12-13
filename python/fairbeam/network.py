"""Small linear circuit references for multi-port electromagnetic models.

Lossless TEM lines are stamped with their voltage/current equations, rather than a
cotangent admittance. This remains well behaved at integer half wavelengths. Nodes
are zero based; a node of -1 denotes ground for a lumped admittance or impedance. Power waves use
real, positive port reference impedances and the exp(+j omega t) convention.

This solver ignores discontinuities, radiation and dispersion. It provides the
ideal circuit baseline; it does not replace openEMS.
"""
from __future__ import annotations

import numpy as np


def _node(value, *, ground=False):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise ValueError("nodes must be integers; ground is -1")
    value = int(value)
    if value < (-1 if ground else 0):
        raise ValueError("nodes must be nonnegative; ground is -1")
    return value


def _positive(value, what):
    if np.iscomplexobj(value) or np.ndim(value) != 0:
        raise ValueError(f"{what} must be a positive finite real scalar")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{what} must be a positive finite real scalar") from None
    if not np.isfinite(value) or value <= 0:
        raise ValueError(f"{what} must be a positive finite real scalar")
    return value


def network_s(f, ports, lines=(), *, z_ref=50.0, admittances=(), impedances=()):
    """Return (frequency, port, port) S for a network of lines and admittances.

    ``ports`` gives the node at each port, in S-matrix order. ``lines`` contains
    (node_a, node_b, impedance_ohm, delay_seconds). ``admittances`` contains
    (node_a, node_b, siemens), where siemens is a scalar or an array matching f.
    ``impedances`` contains (node_a, node_b, ohms), allowing exact series shorts.
    Ground (-1) may be used at one end of an admittance or impedance. Internal nodes must be
    connected and node numbers must span 0..N-1. Frequencies must be positive.

    Each line contributes two current unknowns and its ABCD equations. At the
    ports, KCL is I_network + V/Zref = 2*a/sqrt(Zref); b = V/sqrt(Zref) - a.
    Singular floating or resonant networks raise numpy.linalg.LinAlgError.
    """
    if np.iscomplexobj(f):
        raise ValueError("frequencies must be real")
    f = np.atleast_1d(np.asarray(f, dtype=float))
    if f.ndim != 1 or not f.size or not np.all(np.isfinite(f)) or np.any(f <= 0):
        raise ValueError("frequencies must be a nonempty positive finite vector")
    ports = [_node(n) for n in ports]
    lines, admittances, impedances = list(lines), list(admittances), list(impedances)
    if not ports or len(set(ports)) != len(ports):
        raise ValueError("ports must be distinct nodes")
    nodes = list(ports)
    normalized_lines = []
    for a, b, z, delay in lines:
        a, b = _node(a), _node(b)
        if a == b or a < 0 or b < 0:
            raise ValueError("a line needs two distinct non-ground nodes")
        z, delay = _positive(z, "line impedance"), _positive(delay, "line delay")
        normalized_lines.append((a, b, z, delay))
        nodes.extend((a, b))
    lines = normalized_lines
    ys = []
    for a, b, y in admittances:
        a, b = _node(a, ground=True), _node(b, ground=True)
        if a == b or a < -1 or b < -1:
            raise ValueError("an admittance needs two distinct nodes; ground is -1")
        nodes.extend(n for n in (a, b) if n >= 0)
        y = np.broadcast_to(np.asarray(y, complex), f.shape)
        if not np.all(np.isfinite(y)):
            raise ValueError("admittances must be finite")
        ys.append((a, b, y))
    zs = []
    for a, b, z in impedances:
        a, b = _node(a, ground=True), _node(b, ground=True)
        if a == b or a < -1 or b < -1:
            raise ValueError("an impedance needs two distinct nodes; ground is -1")
        nodes.extend(n for n in (a, b) if n >= 0)
        z = np.broadcast_to(np.asarray(z, complex), f.shape)
        if not np.all(np.isfinite(z)):
            raise ValueError("impedances must be finite")
        zs.append((a, b, z))
    n_nodes = int(max(nodes)) + 1
    if len(set(nodes)) != n_nodes:
        raise ValueError("node numbers must span 0..N-1")
    ports = np.asarray(ports, dtype=int)
    if np.iscomplexobj(z_ref):
        raise ValueError("reference impedances must be real")
    z_ref = np.broadcast_to(np.asarray(z_ref, float), (len(ports),))
    if not np.all(np.isfinite(z_ref)) or np.any(z_ref <= 0):
        raise ValueError("reference impedances must be positive and finite")
    dim = n_nodes + 2 * len(lines) + len(zs)
    out = np.empty((len(f), len(ports), len(ports)), complex)
    drive = np.eye(len(ports))
    rhs = np.zeros((dim, len(ports)), complex)
    rhs[ports] = 2 * drive / np.sqrt(z_ref)[:, None]
    for k, fk in enumerate(f):
        m = np.zeros((dim, dim), complex)
        m[ports, ports] += 1 / z_ref
        for a, b, y in ys:
            for u, v, sign in ((a, a, 1), (b, b, 1), (a, b, -1), (b, a, -1)):
                if u != -1 and v != -1:
                    m[int(u), int(v)] += sign * y[k]
        for q, (a, b, z, delay) in enumerate(lines):
            a, b = int(a), int(b)
            ia, ib = n_nodes + 2*q, n_nodes + 2*q + 1
            theta = 2 * np.pi * fk * delay
            c, s = np.cos(theta), np.sin(theta)
            m[a, ia] += 1
            m[b, ib] += 1
            m[ia, a], m[ia, b], m[ia, ib] = 1, -c, 1j*z*s
            m[ib, ia], m[ib, b], m[ib, ib] = 1, -1j*s/z, c
        for q, (a, b, z) in enumerate(zs):
            iq = n_nodes + 2*len(lines) + q
            if a != -1:
                m[int(a), iq] += 1
                m[iq, int(a)] += 1
            if b != -1:
                m[int(b), iq] -= 1
                m[iq, int(b)] -= 1
            m[iq, iq] = -z[k]
        v = np.linalg.solve(m, rhs)[ports]
        out[k] = v / np.sqrt(z_ref)[:, None] - drive
    return out


def wilkinson_s(f, f0, z0=50.0):
    """Ideal equal-split Wilkinson; ports input, output 2, output 3 (Pozar 7.2)."""
    f0, z0 = _positive(f0, "design frequency"), _positive(z0, "reference impedance")
    arm = z0 * np.sqrt(2)
    return network_s(f, [0, 1, 2], [(0, 1, arm, 1/(4*f0)), (0, 2, arm, 1/(4*f0))],
                     z_ref=z0, admittances=[(1, 2, 1/(2*z0))])


def branchline_s(f, f0, z0=50.0):
    """Ideal 90-degree hybrid; ports top-left, top-right, bottom-right, bottom-left."""
    f0, z0 = _positive(f0, "design frequency"), _positive(z0, "reference impedance")
    t = 1/(4*f0)
    return network_s(f, [0, 1, 2, 3], [(0, 1, z0/np.sqrt(2), t), (1, 2, z0, t),
                                      (2, 3, z0/np.sqrt(2), t), (3, 0, z0, t)], z_ref=z0)


def _s_matrix(s, n_freq=None, n_ports=None):
    s = np.asarray(s, complex)
    if (s.ndim != 3 or not s.shape[0] or not s.shape[1] or s.shape[1] != s.shape[2]
            or (n_freq is not None and s.shape[0] != n_freq)
            or (n_ports is not None and s.shape[1] != n_ports) or not np.isfinite(s).all()):
        raise ValueError("S must be a complete finite (frequency, port, port) matrix")
    return s


def _real_nonnegative(value, what):
    if isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value) or np.ndim(value):
        raise ValueError(f"{what} must be a nonnegative finite real scalar")
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        raise ValueError(f"{what} must be a nonnegative finite real scalar") from None
    if not np.isfinite(value) or value < 0:
        raise ValueError(f"{what} must be a nonnegative finite real scalar")
    return value


def _finite_exp(value):
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        out = np.exp(value)
    if not np.isfinite(out).all() or np.any(out == 0):
        raise ValueError("feed correction overflows or underflows; use a shorter distance/band")
    return out


def _line_beta_hint(value, n_freq):
    if np.iscomplexobj(value):
        raise ValueError("beta_hint must be a nonnegative real rad/m vector matching f")
    hint = np.asarray(value, float)
    if hint.shape != (n_freq,) or not np.isfinite(hint).all() or np.any(hint < 0):
        raise ValueError("beta_hint must be a nonnegative finite rad/m vector matching f")
    return hint


def _line_transmissions(controls, floor, reciprocity_tol):
    transmissions = [s[:, (1, 0), (0, 1)] for s in controls]  # forward, reverse
    if any(np.any(np.abs(t) < floor) for t in transmissions):
        raise ValueError("line control transmission is below transmission_floor")
    reciprocity = max(float(np.max(np.abs(t[:, 0] - t[:, 1]) / np.max(np.abs(t), axis=1)))
                      for t in transmissions)
    if reciprocity > reciprocity_tol:
        raise ValueError(f"line control reciprocity error {reciprocity:g} exceeds reciprocity_tol")
    return transmissions, reciprocity


def two_line_calibration(f, s_short, s_long, *, short_length_m, long_length_m,
                         beta_hint, match_tol=0.05, reciprocity_tol=0.01,
                         transmission_floor=1e-6):
    """Extract gamma = alpha + j*beta and the common launch product from two lines.

    Model: S21(l) = g1*g2*exp(-gamma*l), exp(+j omega t) convention.
    Both controls must have identical reciprocal, matched launches, cross-section,
    port reference impedances and frequency grid. This is NOT a full TRL/error-box
    calibration. Low measured reflections are necessary, not proof of these assumptions.

    f is a strictly increasing positive Hz vector. beta_hint is a nonnegative real
    rad/m vector at every frequency, accurate within pi/(long_length-short_length)
    of the physical beta. It selects the otherwise ambiguous logarithm branch;
    no frequency unwrapping or implicit material estimate chooses the branch.
    A hint at a branch tie is refused. Loss is never clipped to make a line passive.

    Returns an in-memory dict with frequency_hz, gamma_per_m, launch_product,
    branch (one column per direction), length_difference_m, match_max and
    reciprocity_max. Individual g1/g2 cannot be recovered from their product.
    No bundle, schema, port metadata or saved result is modified.
    """
    if np.iscomplexobj(f):
        raise ValueError("frequencies must be real")
    f = np.asarray(f, float)
    if (f.ndim != 1 or not f.size or not np.isfinite(f).all()
            or np.any(f <= 0) or np.any(np.diff(f) <= 0)):
        raise ValueError("frequencies must be a strictly increasing positive finite vector")
    short = _real_nonnegative(short_length_m, "short length")
    long = _real_nonnegative(long_length_m, "long length")
    if long <= short:
        raise ValueError("long length must exceed short length")
    dl = long - short
    match_tol = _real_nonnegative(match_tol, "match tolerance")
    reciprocity_tol = _real_nonnegative(reciprocity_tol, "reciprocity tolerance")
    floor = _positive(transmission_floor, "transmission floor")
    if match_tol >= 1 or reciprocity_tol >= 1 or floor >= 1:
        raise ValueError("control tolerances and transmission floor must be below 1")
    hint = _line_beta_hint(beta_hint, len(f))
    controls = [_s_matrix(s, len(f), 2) for s in (s_short, s_long)]
    match = max(float(np.max(np.abs(s[:, (0, 1), (0, 1)]))) for s in controls)
    if match > match_tol:
        raise ValueError(f"line control reflection {match:g} exceeds match_tol {match_tol:g}; "
                         "matched-feed extraction cannot remove launch mismatch")
    transmissions, reciprocity = _line_transmissions(controls, floor, reciprocity_tol)
    ts, tl = transmissions
    # Angles/log magnitudes avoid a potentially ill-conditioned complex division.
    phase = (np.angle(tl) - np.angle(ts) + np.pi) % (2 * np.pi) - np.pi
    principal = -phase / dl
    with np.errstate(over="ignore", invalid="ignore"):
        branch_float = (hint[:, None] - principal) * dl / (2 * np.pi)
    if not np.isfinite(branch_float).all() or np.any(np.abs(branch_float) > 2**52):
        raise ValueError("beta_hint is too large to select a reliable phase branch")
    branch = np.rint(branch_float)
    if np.any(np.abs(np.abs(branch_float - branch) - .5) < 1e-10):
        raise ValueError("beta_hint is at an ambiguous logarithm branch tie")
    alpha = -(np.log(np.abs(tl)) - np.log(np.abs(ts))) / dl
    beta = principal + 2 * np.pi * branch / dl
    if np.any(np.abs(beta[:, 0] - beta[:, 1]) * dl >= np.pi):
        raise ValueError("beta_hint selects incompatible forward/reverse phase branches")
    gamma = np.mean(alpha + 1j * beta, axis=1)
    if not np.isfinite(gamma).all():
        raise ValueError("line propagation constant is not finite")
    launch = np.mean(ts, axis=1) * _finite_exp(gamma * short)
    if not np.isfinite(launch).all() or np.any(launch == 0):
        raise ValueError("common launch product is not finite/nonzero")
    return {"frequency_hz": f.copy(), "gamma_per_m": gamma, "launch_product": launch,
            "length_difference_m": dl, "branch": branch.astype(np.int64),
            "match_max": match, "reciprocity_max": reciprocity}


def _plane_distances(distances_m, n_ports):
    if np.iscomplexobj(distances_m):
        raise ValueError("distances_m must be real meters")
    distances = np.asarray(distances_m, float)
    if distances.shape not in ((), (n_ports,)) or not np.isfinite(distances).all():
        raise ValueError("distances_m must be a finite scalar or (port,) vector")
    return distances


def shift_reference_planes(s, gamma_per_m, distances_m, *, launch_factors=None):
    """Return a copy of S with matched feed sections removed, for any port count.

    Positive distances move into the device; negative distances add line back.
    gamma has shape (frequency,) for a common line or (frequency, port).
    distances is one real scalar for all ports or a real (port,) vector in meters.
    S'_ij = S_ij * exp(gamma_i*d_i + gamma_j*d_j); reflection uses twice the distance.
    The port reference impedances must match each feed's characteristic impedance.

    Optional launch_factors is a finite nonzero complex (frequency, port) array
    of independently known matched one-way g_i, dividing S'_ij by g_i*g_j.
    Two lines only determine g1*g2; this API never invents a split or square root.
    Feed mismatch, higher modes, radiation, renormalization, fixture cross-coupling
    and a full TRL/error-box calibration are outside this model.
    """
    s = _s_matrix(s)
    n_f, n, _ = s.shape
    gamma = np.asarray(gamma_per_m, complex)
    if gamma.shape == (n_f,):
        gamma = np.broadcast_to(gamma[:, None], (n_f, n))
    if gamma.shape != (n_f, n) or not np.isfinite(gamma).all():
        raise ValueError("gamma_per_m must be finite with shape (frequency,) or (frequency, port)")
    distances = _plane_distances(distances_m, n)
    exponent = gamma * distances
    factor = _finite_exp(exponent[:, :, None] + exponent[:, None, :])
    if launch_factors is not None:
        launch = np.asarray(launch_factors, complex)
        if launch.shape != (n_f, n) or not np.isfinite(launch).all() or np.any(launch == 0):
            raise ValueError("launch_factors must be finite/nonzero with shape (frequency, port)")
        with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
            product = launch[:, :, None] * launch[:, None, :]
            if not np.isfinite(product).all() or np.any(product == 0):
                raise ValueError("launch product overflows or underflows")
            factor = factor / product
    with np.errstate(over="ignore", invalid="ignore"):
        out = s * factor
    if not np.isfinite(factor).all() or np.any(factor == 0) or not np.isfinite(out).all():
        raise ValueError("matched-feed correction is not finite")
    return out


def _wave_cascade(s):
    """Map right-going/left-going waves at port 2 to the same order at port 1."""
    r1, t2, t1, r2 = s[:, 0, 0], s[:, 0, 1], s[:, 1, 0], s[:, 1, 1]
    with np.errstate(over="ignore", invalid="ignore"):
        entries = (1/t1, -r2/t1, r1/t1, t2-(r1/t1)*r2)
        cascade = np.stack(entries, axis=-1).reshape(-1, 2, 2)
    if not np.isfinite(cascade).all():
        raise ValueError("line standard has no finite cascade representation")
    return cascade


def _relative_line_modes(short, long, phase_hint):
    # Q(l) = E1 P(l) E2 gives Q(long) Q(short)^-1 = E1 P(delta) E1^-1.
    a, b = _wave_cascade(short), _wave_cascade(long)
    if np.any(np.linalg.cond(a) > 1e6):
        raise ValueError("short line cascade is ill-conditioned")
    relative = np.linalg.solve(a.swapaxes(-1, -2), b.swapaxes(-1, -2)).swapaxes(-1, -2)
    values, vectors = np.linalg.eig(relative)
    scale = np.maximum(1., np.max(np.abs(values), axis=1))
    if (np.any(np.abs(values[:, 0] - values[:, 1]) < 1e-6 * scale)
            or np.any(values == 0) or np.any(np.linalg.cond(vectors) > 1e6)):
        raise ValueError("line pair has unresolved propagation modes")
    targets = np.stack((phase_hint, -phase_hint), axis=1)
    delta = np.angle(values)[:, :, None] - targets[:, None, :]
    residual = (delta + np.pi) % (2 * np.pi) - np.pi
    error = np.abs(residual)
    order = np.argmin(error, axis=1)
    if np.any(order[:, 0] == order[:, 1]) or np.any(np.abs(error[:, 0] - error[:, 1]) < 1e-10):
        raise ValueError("beta_hint is ambiguous for the line propagation modes")
    phases = targets + np.take_along_axis(residual, order[:, None, :], axis=1)[:, 0]
    logs = np.log(np.abs(np.take_along_axis(values, order, axis=1))) + 1j * phases
    return logs, np.take_along_axis(vectors, order[:, None, :], axis=-1)


def shift_reference_planes_from_lines(s, s_short, s_long, *, length_difference_m, beta_hint,
                                      distances_m, line_ports):
    """Remove relative lengths of a common feed line while retaining its launches.

    S and the two 2-port line standards share a frequency grid and real reference
    impedance. The standards must consist of the same reciprocal, separable
    launches and one uniform single-mode feed, with only its length changed.
    Their reflections can be nonzero. ``line_ports`` maps each device port to
    the identical type and orientation of launch at port 1 or 2 of the standards.
    Each standard needs transmission above 1e-6 and relative reciprocity
    error below 0.01.

    Positive ``distances_m`` remove line inside the launch and negative values
    add line. Pass a scalar or one real distance per device port. ``beta_hint``
    gives a nonnegative rad/m phase estimate per sample that identifies both
    propagation modes and their logarithm branches on the length difference.
    Degenerate line lengths at a frequency require a different standard pair.
    The returned matrix retains the same external wave normalization and launch
    boxes. Absolute launch calibration and inter-launch coupling are outside
    this model.
    """
    s = _s_matrix(s)
    n_f, n, _ = s.shape
    separation = _positive(length_difference_m, "length difference")
    distances = np.broadcast_to(_plane_distances(distances_m, n), (n,))
    sides = np.asarray(line_ports)
    if sides.shape != (n,) or sides.dtype.kind not in "iu" or np.any((sides != 1) & (sides != 2)):
        raise ValueError("line_ports must contain 1 or 2 for each device port")
    hint = _line_beta_hint(beta_hint, n_f)
    with np.errstate(over="ignore", invalid="ignore"):
        phase_hint = hint * separation
    if not np.isfinite(phase_hint).all() or np.any(phase_hint > 2*np.pi*2**50):
        raise ValueError("beta_hint is too large to select a reliable phase branch")
    short, long = (_s_matrix(line, n_f, 2) for line in (s_short, s_long))
    _line_transmissions((short, long), 1e-6, .01)

    modes = [_relative_line_modes(short, long, phase_hint),
             _relative_line_modes(short[:, ::-1, ::-1], long[:, ::-1, ::-1], phase_hint)]
    # Validate both orientations, then invert once per used side. Ports sharing
    # a basis can still have different signed distances.
    used, index = np.unique(sides - 1, return_inverse=True)
    used_modes = [modes[i] for i in used]
    logs, bases = (np.stack(pair, axis=1) for pair in zip(*used_modes))
    with np.errstate(over="ignore", invalid="ignore"):
        exponents = -logs[:, index] * (distances / separation)[None, :, None]
        eigen = _finite_exp(exponents)
        # Similarity preserves the determinant. Subtracting a*d - b*c can
        # lose it entirely for a long, lossy line behind a mismatched launch.
        determinant = _finite_exp(exponents.sum(axis=-1))
    embed = (bases[:, index] * eigen[..., None, :]) @ np.linalg.inv(bases)[:, index]
    if not np.isfinite(embed).all() or np.any(np.abs(embed[..., 0, 0]) < 1e-12):
        raise ValueError("relative feed cascade has no finite scattering representation")
    a, b, c = embed[..., 0, 0], embed[..., 0, 1], embed[..., 1, 0]
    r1, t2, t1, r2 = c/a, determinant/a, 1/a, -b/a
    eye = np.eye(n)
    try:
        incident = np.linalg.solve(eye - r2[..., None]*s, t1[..., None]*eye)
    except np.linalg.LinAlgError as exc:
        raise ValueError("relative feed connection is singular") from exc
    out = r1[..., None]*eye + t2[..., None]*(s @ incident)
    if not np.isfinite(out).all():
        raise ValueError("relative feed shift is not finite")
    return out


def _launch_box_from_short(basis, measured, physical):
    diagonal = np.diagonal(basis, axis1=-2, axis2=-1)
    if np.any(np.abs(diagonal) < 1e-8):
        raise ValueError("the incident and reflected launch modes cannot be normalized")
    basis = basis / diagonal[:, None, :]
    a, b, c, d = basis.reshape(-1, 4).T
    # The measured reflection is (c + d*r*physical)/(a + b*r*physical).
    # Its value fixes the ratio r between the two propagation eigenvectors.
    denominator = physical*(measured*b - d)
    if np.any(np.abs(denominator) < 1e-10):
        raise ValueError("the short standard cannot identify the launch normalization")
    ratio = (c - measured*a) / denominator
    determinant = np.linalg.det(basis)*ratio
    if not np.isfinite(determinant).all() or np.any(np.abs(determinant) < 1e-10):
        raise ValueError("the short standard yields a singular launch box")
    # The power-wave cascade of a reciprocal launch has unit determinant.
    scale = np.sqrt(1/determinant)
    return basis*np.stack((scale, ratio*scale), axis=-1)[:, None, :]


def _replay_launch_line(left, right, gamma, length):
    propagation = _finite_exp(gamma[:, None]*length*np.array([1., -1.]))
    reverse = np.linalg.inv(right)[:, ::-1, ::-1]
    a, b, c, _ = ((left*propagation[:, None, :]) @ reverse).reshape(-1, 4).T
    if not np.isfinite(a).all() or np.any(np.abs(a) < 1e-12):
        raise ValueError("the calibrated line has no finite scattering representation")
    transmission = 1/a
    return np.stack((c/a, transmission, transmission, -b/a), axis=-1).reshape(-1, 2, 2)


def deembed_launches_from_short(s, s_short, s_long, s_reflect, *, short_length_m, long_length_m,
                                beta_hint, line_ports, distances_m=0., standard_tol=.003):
    """Calibrate two reciprocal launches with two lines and a centered electric short.

    All matrices share the frequency samples and external real wave references.
    The standards use the same separable launches and uniform single-mode line.
    The reflect standard matches the short line with a PEC plane halfway along it,
    so each side terminates in a known short with a round trip of ``short_length_m``.
    ``beta_hint`` in rad/m identifies the two propagation branches. ``line_ports``
    identifies the identical launch type (1 or 2) for every device port.

    Returns an in-memory dictionary with ``s``, ``gamma_per_m``, the maximum
    complex line replay error, reduced propagation-direction discrepancy, and
    measured reflect leakage. Corrected S uses the uniform line's modal wave
    normalization. Positive optional ``distances_m`` removes additional uniform
    line after calibration. ``standard_tol`` bounds each of the three diagnostics.
    """
    s = _s_matrix(s)
    n_f, n, _ = s.shape
    short_length = _positive(short_length_m, "short length")
    long_length = _positive(long_length_m, "long length")
    separation = long_length - short_length
    if separation <= 0:
        raise ValueError("long length must exceed short length")
    tolerance = _positive(standard_tol, "standard tolerance")
    if tolerance >= 1:
        raise ValueError("standard_tol must be below 1")
    sides = np.asarray(line_ports)
    if sides.shape != (n,) or sides.dtype.kind not in "iu" or np.any((sides != 1) & (sides != 2)):
        raise ValueError("line_ports must contain 1 or 2 for each device port")
    distances = _plane_distances(distances_m, n)
    with np.errstate(over="ignore", invalid="ignore"):
        phase_hint = _line_beta_hint(beta_hint, n_f)*separation
    if not np.isfinite(phase_hint).all() or np.any(phase_hint > 2*np.pi*2**50):
        raise ValueError("beta_hint is too large to select a reliable phase branch")
    short, long, reflect = (_s_matrix(data, n_f, 2) for data in (s_short, s_long, s_reflect))
    _line_transmissions((short, long), 1e-6, .01)
    leakage = float(np.abs(reflect[:, (0, 1), (1, 0)]).max())
    if leakage > tolerance:
        raise ValueError("reflect standard has excessive transmission between the isolated ports")
    forward, reverse = (_relative_line_modes(a, b, phase_hint) for a, b in (
        (short, long), (short[:, ::-1, ::-1], long[:, ::-1, ::-1]),
    ))
    modal_logs = np.stack((forward[0], reverse[0]))
    propagation = (modal_logs[:, :, 0] - modal_logs[:, :, 1])/(2*separation)
    agreement = float(np.abs((propagation[0] - propagation[1])*separation).max())
    if agreement > tolerance:
        raise ValueError("the line standards identify inconsistent forward and reverse propagation")
    gamma = propagation.mean(axis=0)
    physical = -_finite_exp(-gamma*short_length)
    left = _launch_box_from_short(forward[1], reflect[:, 0, 0], physical)
    right = _launch_box_from_short(reverse[1], reflect[:, 1, 1], physical)
    # Reflection fixes each box up to a common sign on its columns. The short
    # line's transmission resolves the relative sign of the two launch boxes.
    guess = _replay_launch_line(left, right, gamma, short_length)
    align = np.real(guess[:, 1, 0]*np.conj(short[:, 1, 0]))
    right *= np.where(align < 0, -1., 1.)[:, None, None]
    error = max(float(np.abs(_replay_launch_line(left, right, gamma, length) - line).max())
                for length, line in ((short_length, short), (long_length, long)))
    if not np.isfinite(error) or error > tolerance:
        raise ValueError("the recovered launches do not reproduce the line standards")

    boxes = np.stack((left, right), axis=1)[:, sides - 1]
    a, b, c, d = (boxes[..., i, j][:, None, :] for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)))
    eye = np.eye(n)
    # With b_ext = S_ext*a_ext, solve (D - S_ext*B)*S_int = S_ext*A - C.
    try:
        intrinsic = np.linalg.solve(eye*d - s*b, s*a - eye*c)
    except np.linalg.LinAlgError as exc:
        raise ValueError("the calibrated launch connection is singular") from exc
    return {"s": shift_reference_planes(intrinsic, gamma, distances), "gamma_per_m": gamma,
            "line_replay_max_abs": error, "direction_difference": agreement, "reflect_leakage_abs": leakage}
