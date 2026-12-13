"""Reproduce the open-boundary TE-pole reference for Example 6.5.

The field in the isotropic cylinder is azimuthal and has no divergence, even
across the dielectric surface. The outgoing scalar Green function for each
Cartesian component can therefore be projected onto the azimuthal direction.
This evaluates that integral in the even axial sector. It uses the geometry
and material constants below, plus an exact outgoing TE sphere check.
"""

import argparse
import json
from math import factorial

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.optimize import newton
from scipy.special import ellipe, ellipkm1, spherical_jn, spherical_yn


C0 = 299792458.0
EPS0 = 8.8541878128e-12
RADIUS_M = 0.00413
LENGTH_M = 0.008255
EPSILON_R = 95.0
CONDUCTIVITY_S_M = 0.016644528496575457
DEGREE = 12
POWERS = np.arange(2, DEGREE + 1)
FACTORIALS = np.array([factorial(int(p)) for p in POWERS])


def gauss(order):
    nodes, weights = leggauss(order)
    return (nodes + 1) / 2, weights / 2


def physical(u, z, shape):
    radius = np.sqrt(1 - z*z) if shape == "sphere" else np.ones_like(z)
    return u * radius, radius


def static_kernel(rt, rs, dz):
    # Integral of cos(phi)/R for 0 <= phi <= pi. Separating the exact
    # Laplace term removes the logarithmic peak from angular quadrature.
    high = (rt + rs)**2 + dz**2
    low = (rt - rs)**2 + dz**2
    complement = low / high
    m = 4 * rt * rs / high
    near_axis = m < 5e-4
    formula = np.empty_like(m)
    small = m[near_axis]
    formula[near_axis] = np.pi * small * (1/8 + small*(3/32 + small*75/1024))
    m_regular = m[~near_axis]
    k = ellipkm1(complement[~near_axis])
    e = ellipe(m_regular)
    formula[~near_axis] = 2 * (2*(k - e) / m_regular - k)
    return formula / np.sqrt(high)


def kernel_terms(rt, rs, dz, cosines, weights):
    radial = (rt - rs)**2 + dz**2
    ranges = np.sqrt(radial[..., None] + 2 * (rt * rs)[..., None] * (1 - cosines))
    terms = [static_kernel(rt, rs, dz)]
    power = ranges.copy()
    for _ in POWERS:
        terms.append(power @ weights)
        power *= ranges
    return np.stack(terms, axis=0)


def check_static_kernel():
    nodes, w = gauss(160)
    cosines = np.cos(np.pi * nodes)
    r = np.array([0.05, 0.65, 0.91, 0.002, 0.0001])
    rp = np.array([.7, .4, .95, .9, .5])
    dz = np.array([.38, .51, .12, .31, .92])
    ranges = np.sqrt((r - rp)[:, None]**2 + dz[:, None]**2
                     + 2*(r*rp)[:, None]*(1-cosines))
    expected = (1/ranges) @ (np.pi*w*cosines)
    error = float(np.max(abs(static_kernel(r, rp, dz) - expected)))
    if error > 2e-11:
        raise ValueError(f"The static angular integral failed: {error:.3g}")
    return error


def duffy(u, z, hu, hz, order):
    t, w = gauss(order)
    x, y = np.meshgrid(t, t, indexing="ij")
    tw = (w[:, None] * w * x * hu * hz).ravel()
    x, xy = x.ravel(), (x*y).ravel()
    a, b, weights = [], [], []
    for su in (-1, 1):
        for sz in (-1, 1):
            a.extend((u + su*hu*x, u + su*hu*xy))
            b.extend((z + sz*hz*xy, z + sz*hz*x))
            weights.extend((tw, tw))
    return np.concatenate(a), np.concatenate(b), np.concatenate(weights)


def coefficients(n, half_length, shape, order, angle_order):
    hu, hz = 1/(2*n), half_length/(2*n)
    uc, zc = (v.ravel() for v in np.meshgrid((np.arange(n) + .5)/n,
                                           (np.arange(n) + .5)*half_length/n,
                                           indexing="ij"))
    rc = physical(uc, zc, shape)[0]
    step, qw = gauss(order)
    a, b = (v.ravel() for v in np.meshgrid(2*step - 1, 2*step - 1, indexing="ij"))
    cell_weight = (qw[:, None] * qw * 4*hu*hz).ravel()
    zs = zc[:, None] + hz*b
    rs, jacobian = physical(uc[:, None] + hu*a, zs, shape)
    phi, pw = gauss(angle_order)
    cosines = np.cos(np.pi*phi)
    wcos = np.pi*pw*cosines

    # Store moments of exp(i*k*R). Each is independent of frequency, so
    # model the dispersive conductivity and the complex pole exactly in k.
    result = np.empty((1+len(POWERS), n*n, n*n))
    for i, (rt, zt) in enumerate(zip(rc, zc, strict=True)):
        selected = np.arange(len(rc)) != i
        direct = kernel_terms(rt, rs[selected], zt - zs[selected], cosines, wcos)
        mirror = kernel_terms(rt, rs, zt + zs, cosines, wcos)
        source_weight = cell_weight * rs**2 * jacobian / (2*np.pi*rt)
        result[:, i, :] = np.sum(mirror*source_weight, axis=2)
        result[:, i, selected] += np.sum(direct*source_weight[selected], axis=2)
        u, z, weights = duffy(uc[i], zt, hu, hz, max(12, 2*order))
        local, local_jacobian = physical(u, z, shape)
        near = kernel_terms(rt, local, zt-z, cosines, wcos)
        result[:, i, i] += near @ (weights * local**2 * local_jacobian / (2*np.pi*rt))

    if not np.all(np.isfinite(result)) or np.any(result[0] <= 0):
        raise ValueError("The static azimuthal operator must be finite and positive")
    return result


def dominant(matrix, start):
    state = np.array(start, dtype=np.result_type(matrix, start))
    scale = np.max(abs(state))
    for _ in range(160):
        update = matrix @ state
        index = np.argmax(abs(update))
        eigenvalue = update[index] / state[index]
        update /= eigenvalue
        error = np.max(abs(update - state)) / scale
        state = update
        if error <= 4e-14:
            return eigenvalue, state, float(error)
    raise ValueError("The lowest even electric mode did not separate")


def pole(moments, er, loss):
    static, state, _ = dominant(moments[0], np.ones(moments.shape[1]))
    approximate = float(1 / np.sqrt(static*(er - 1)))
    shape = moments.shape[1:]
    flat = moments.reshape(len(moments), -1)

    def apply(x):
        expansion = np.r_[1, (1j*x)**POWERS / FACTORIALS]
        matrix = (expansion @ flat).reshape(shape) * (x*x*(er - 1) + 1j*x*loss)
        return dominant(matrix, state)

    x, info = newton(lambda k: apply(k)[0]-1, approximate*(1-.008j),
                     x1=approximate*(1.008-.005j), tol=8e-14, maxiter=35,
                     full_output=True)
    eigenvalue, vector, power_error = apply(x)
    residual = float(abs(eigenvalue - 1))
    omitted_bound = (3.1*abs(x))**(DEGREE+1)/factorial(DEGREE+1) * np.exp(3.1*abs(x))
    if (not info.converged or x.imag >= 0 or residual > 8e-11 or omitted_bound > 1e-8
            or np.min((vector/vector[np.argmax(abs(vector))]).real) <= 0):
        raise ValueError(f"Bad outgoing dipole-like pole {x!r} with residual {residual:.3g}")
    return dict(ka_real=float(x.real), ka_imag=float(x.imag), q=float(-x.real/(2*x.imag)),
                pole_residual=residual, power_iteration_error=power_error,
                taylor_remainder_bound=float(omitted_bound), static_ka=approximate)


def sphere_formula(er):
    n = np.sqrt(er)

    def identity(x):
        j = spherical_jn(1, x)
        jd = spherical_jn(1, x, derivative=True)
        h = j + 1j*spherical_yn(1, x)
        hd = jd + 1j*spherical_yn(1, x, derivative=True)
        g = spherical_jn(1, n*x)
        gd = spherical_jn(1, n*x, derivative=True)
        return n*x*g*(h + x*hd) - n*x*h*(g + n*x*gd)

    x = newton(identity, (1-.005j)*np.pi/n, tol=5e-15)
    return dict(ka_real=float(x.real), ka_imag=float(x.imag), q=float(-x.real/(2*x.imag)),
                scalar_determinant_residual=float(abs(identity(x))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", type=int, nargs="+", default=[8, 12, 16, 20, 24])
    parser.add_argument("--order", type=int, default=4)
    parser.add_argument("--angle-order", type=int, default=18)
    args = parser.parse_args()
    if not all(4 <= n <= 28 for n in args.mesh) or len(set(args.mesh)) != len(args.mesh):
        parser.error("The mesh counts must be distinct and within 4-28.")
    if not 2 <= args.order <= 8 or not 12 <= args.angle_order <= 48:
        parser.error("Use meridian order 2-8 and angular order 12-48.")
    half = LENGTH_M / (2*RADIUS_M)
    loss = CONDUCTIVITY_S_M * RADIUS_M / (EPS0*C0)
    sphere = sphere_formula(EPSILON_R)
    print(json.dumps(dict(exact_te_sphere=sphere, static_angular_check_abs=check_static_kernel())),flush=True)
    for n in sorted(args.mesh):
        trial = coefficients(n, 1., "sphere", args.order, args.angle_order)
        benchmark = pole(trial, EPSILON_R, 0.)
        del trial
        benchmark["frequency_difference_relative"] = benchmark["ka_real"]/sphere["ka_real"] - 1
        benchmark["q_difference_relative"] = benchmark["q"]/sphere["q"] - 1
        if abs(benchmark["frequency_difference_relative"]) > .025 or abs(benchmark["q_difference_relative"]) > .10:
            raise ValueError(f"The exact spherical reference check failed for mesh {n}: {benchmark!r}")

        integral = coefficients(n, half, "cylinder", args.order, args.angle_order)
        predictions = {}
        for name, conductivity in (("lossless", 0.), ("dielectric", loss)):
            computed = pole(integral, EPSILON_R, conductivity)
            computed["f_hz"] = float(computed["ka_real"] * C0 / (2*np.pi*RADIUS_M))
            predictions[name] = computed
        row = dict(mesh=n, meridian_cells=n*n, exact_sphere_check=benchmark, cylinder=predictions)
        print(json.dumps(row, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
