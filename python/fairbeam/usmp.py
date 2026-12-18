"""Experimental inset-fed U-slot patch with finite copper and a lower-y aperture.

The launch and all geometry are explicit. Coordinates and lengths are in mm.
This module does not change the generic mesher or supply a default port mode.
"""
from dataclasses import dataclass
from numbers import Real
import re

import numpy as np

from .automesh import axis_bottleneck, fill, mesh_report
from .polyclip import clip_polygons


_RATIO = 1.32
_TARGETS = (3, 4, 6)


@dataclass(frozen=True)
class USMP:
    """Patch centered on x=0, opening toward +y, on a solid lower ground.

    Board and patch are (xmin, xmax, ymin, ymax). bar gives the y interval
    of the horizontal opening. arm gives (inner x, outer x, tip y) of the
    right arm. The left arm is mirrored. aperture gives (half-width, top z)
    and launch_y gives the first three grid planes starting at the board edge.
    """
    board: tuple[float, float, float, float]
    patch: tuple[float, float, float, float]
    strip_width: float
    inset_gap: float
    inset_end: float
    bar: tuple[float, float]
    arm: tuple[float, float, float]
    height: float
    copper: float
    aperture: tuple[float, float]
    launch_y: tuple[float, float, float]

    def openings(self):
        xmin, xmax, ymin, ymax = self.board
        left, right, bottom, top = self.patch
        feed, end = self.strip_width / 2, self.inset_end
        flank = feed + self.inset_gap
        low, high = self.bar
        inner, outer, tip = self.arm
        width, roof = self.aperture
        start, next_y, last = self.launch_y
        values = (*self.board, *self.patch, *self.arm, *self.bar, *self.aperture,
                  *self.launch_y, feed, end, flank, self.height, self.copper)
        if not np.isfinite(values).all() or not (
                xmin < left == -right and 0 < feed < flank < inner < outer < width < right < xmax
                and ymin == start < next_y < last < bottom < end < low < high < tip < top < ymax
                and 0 < self.copper < self.height and self.height + self.copper < roof):
            raise ValueError("Invalid or overlapping USMP dimensions, aperture or launch planes")
        return ((-flank, -feed, bottom, end), (feed, flank, bottom, end),
                (-outer, outer, low, high), (-outer, -inner, low, tip), (inner, outer, low, tip))


def _ring(rect):
    a, b, c, d = rect
    return [[a, c], [b, c], [b, d], [a, d]]


def _splice(base, outer, low, high):
    """Preserve both complete cut cells, including their outside lines."""
    j = np.searchsorted(base, low, side="right") - 1
    k = np.searchsorted(base, high, side="left")
    u = np.searchsorted(outer, low, side="right") - 1
    v = np.searchsorted(outer, high, side="left")
    return np.r_[outer[:u], base[j:k+1], outer[v+1:]]


def _bridge(a, b, limit, left, right):
    if not a < b or min(limit, left, right) <= 0:
        raise ValueError("USMP edges leave no room for graded cells")
    return fill([a, b], lambda t: np.full_like(t, limit), _RATIO, monotone=True,
                boundary_cells=[left, right], max_cells=10000)


def _inset(x, feed, flank, inner, cap, step):
    # Soft feature lines can collide with a fixed strip line. Repair only
    # the affected interval, leaving the strip, U arm and launch frame fixed.
    j, k = np.searchsorted(x, [feed - 1e-9, inner])
    k -= 1
    i = np.searchsorted(x, flank)
    width = x[i] - x[i-1]
    fraction = (flank - x[i-1]) / width
    if (abs(fraction - 2/3) <= 1e-8
            and axis_bottleneck(x[j-1:k+2])["max_neighbour_ratio"] <= 1.321):
        return x
    inside = _bridge(x[j], flank - 2*cap/3, cap, x[j] - x[j-1], cap)
    outside = _bridge(flank + cap/3, x[k], step, cap, x[k+1] - x[k])
    return np.r_[x[:j], inside, outside, x[k+1:]]


def _audit(axes, geom, target, cap, anchors, pad):
    x, y, z = axes
    xmin, xmax, _, ymax = geom.board
    if (x[0] > xmin-pad or x[-1] < xmax+pad or y[-1] < ymax+pad
            or z[0] > -geom.copper-pad or z[-1] < geom.height+geom.copper+pad):
        raise ValueError("USMP open-face standoff is too short")
    for lines, fixed in zip(axes, anchors):
        axis_bottleneck(lines)
        if any(np.min(np.abs(lines - value)) > 1e-10 for value in fixed):
            raise ValueError("Lost a USMP launch plane")
    ends = [geom.patch[2], geom.inset_end, geom.arm[2], geom.patch[3]]
    for lines, edges in ((x, geom.patch[:2]), (y, ends)):
        if axis_bottleneck(lines)["max_neighbour_ratio"] > 1.321:
            raise ValueError("Excessive growth at a USMP mesh transition")
        for edge in edges:
            j = np.searchsorted(lines, edge)
            if (abs(lines[j] - lines[j-1] - cap) > 1e-9
                    or abs(min(lines[j] - edge, edge - lines[j-1]) - cap/3) > 1e-9):
                raise ValueError("USMP perimeter or tip lost its thirds cell")
    coverage = []
    for index, box in enumerate(geom.openings()):
        lines, (lo, hi) = (y, box[2:]) if index == 2 else (x, box[:2])
        hit = (lines[:-1] < hi-1e-9) & (lines[1:] > lo+1e-9)
        left, right = np.flatnonzero(hit)[[0, -1]]
        widths = np.diff(lines)[hit]
        count = float((hi-lo) / max(widths))
        fractions = [(lo-lines[left]) / widths[0], (hi-lines[right]) / widths[-1]]
        expected = [0 if index == 1 else 1/3, 1 if index == 0 else 2/3]
        if count < target-1e-8 or not np.allclose(fractions, expected, rtol=0, atol=1e-8):
            raise ValueError(f"USMP opening {index} violates the resolution or cut-cell condition")
        coverage.append(count)
    return coverage


def _mesh(sim, geom, level, pad):
    h, copper = geom.height, geom.copper
    width, roof = geom.aperture
    feed = geom.strip_width / 2
    ymin = geom.board[2]
    anchors = ([-width, -feed, 0, feed, width], geom.launch_y, [-copper, 0, h, h+copper, roof])
    scale = 1.5**level
    step, target = .6 / scale, _TARGETS[level]
    inner, outer, tip = geom.arm
    low, high = geom.bar
    cap = min(geom.inset_gap, outer-inner, high-low) / (1.1 * target)

    def generate(res):
        for axis, lines in enumerate(anchors):
            sim.mesh.SetLines(axis, np.asarray(lines, float))
        sim.auto_mesh(cells_per_wavelength=22*scale, air_cells_per_wavelength=20,
                      edge_rule="thirds", edge_res=res, dielectric_cells=int(np.ceil(8*scale)),
                      metal_cells=3, refine_features=True, feature_cells=target,
                      pad=[pad, pad, 0, pad, pad, pad], max_ratio=_RATIO, min_cell=step/6)
        return [np.array(sim.mesh.GetLines(j)) for j in range(3)]

    # Keep the original aperture, slot and layer grid. Use the finest
    # opening to size free radiating edges and tips missed by gap detection.
    original = generate(step)
    outer_grid = generate(cap)
    x = _splice(original[0], outer_grid[0], -width, width)
    x = _inset(x, feed, feed+geom.inset_gap, inner, cap, step)
    x = -_inset(-x[::-1], feed, feed+geom.inset_gap, inner, cap, step)[::-1]
    y = _splice(original[1], outer_grid[1], low, high)
    y = y[y >= ymin - 1e-10]
    y[0] = ymin
    limit = np.max(np.diff(y[y < geom.patch[2]]))
    for a, b in ((geom.inset_end, low), (high, tip)):
        j, k = np.searchsorted(y, [a, b])
        k -= 1
        bridge = _bridge(y[j], y[k], limit, y[j]-y[j-1], y[k+1]-y[k])
        y = np.r_[y[:j], bridge, y[k+1:]]
    z = original[2]
    inside = ((z > h+1e-10) & (z < h+copper-1e-10)) | ((z > -copper+1e-10) & (z < -1e-10))
    close = ((z > h+copper+1e-10) & (z < h+1.25*copper)) | ((z < -copper-1e-10) & (z > -1.25*copper))
    z = np.unique(np.r_[z[~(inside | close)], anchors[2]])
    extra = []
    for a, b in zip(z[:-1], z[1:]):
        if a >= h+copper-1e-10 and b <= roof+1e-10:
            extra.extend(np.linspace(a, b, int(np.ceil((b-a)/step))+1)[1:-1])
    axes = x, y, np.sort(np.r_[z, extra])
    coverage = _audit(axes, geom, target, cap, anchors, pad)
    for axis, lines in enumerate(axes):
        sim.mesh.SetLines(axis, np.ascontiguousarray(lines))
    old = sim.mesh_report
    sim.mesh_report = mesh_report(sim, old["res_air"], old["res_dielectric"],
                                  step/6, old["warnings"], old["settings"])
    sim.mesh_report["usmp"] = dict(level=level, feature_cells=target, edge_cell_mm=cap,
                                   base_step_mm=step, cells_across_openings=coverage)
    return axes


def build_usmp(geom: USMP, *, level: int, f_min: float, f_max: float, laminate,
               conductivity=5.8e7, pad=37.5):
    """Build a new screened microstrip model for the experimental native port.

    Use levels 0, 1 and 2 for a fixed geometry. Pass a relative permittivity
    or a dispersive material model. The caller supplies the independently
    prepared aperture mode for this exact grid. Requires orthogonal-hole
    support for the volume conductor in the native backend.
    """
    from .simulation import Simulation

    if type(level) is not int or level not in range(3):
        raise ValueError("USMP level must be 0, 1 or 2")
    if not np.isfinite([conductivity, pad]).all() or min(conductivity, pad) <= 0:
        raise ValueError("Conductivity and open-face padding must be positive and finite")
    holes = geom.openings()
    xmin, xmax, ymin, ymax = geom.board
    h, t = geom.height, geom.copper
    # Continue the uniform feed through the exterior face to avoid an end cap.
    start = ymin - 2.
    half = geom.strip_width / 2
    feed = (-half, half, start, geom.inset_end)
    joined = clip_polygons([_ring(geom.patch), _ring(feed)], [], "union")
    rings = clip_polygons(joined, [_ring(box) for box in holes], "subtract")
    if len(rings) != 2:
        raise ValueError("Expected a single USMP radiator with one closed U opening")
    sim = Simulation(f_min, f_max, boundaries=["PML_12"]*6)
    if isinstance(laminate, Real):
        substrate = sim.dielectric("substrate", laminate)
    else:
        substrate = sim.dispersive("substrate", laminate)
    substrate.AddBox(priority=0, start=[xmin, start, 0], stop=[xmax, ymax, h])
    for name, contours, z in (("usmp_closed_copper", rings, h),
                               ("usmp_ground_copper", [_ring((xmin, xmax, start, ymax))], -t)):
        metal = sim.csx.AddConductingSheet(name, conductivity=conductivity, thickness=t*1e-3)
        sim._record(name, kind="metal", conductivity=conductivity, thickness=t,
                    native_model="experimental_closed_volume_surface_admittance")
        for ring in contours:
            metal.AddLinPoly(np.asarray(ring, float).T, "z", z, t, priority=10)

    x, _, z = _mesh(sim, geom, level, pad)
    width, roof = geom.aperture
    screen = sim.metal("electric_launch_screen")
    for a, b, c, d in ((x[0], -width, z[0], z[-1]), (width, x[-1], z[0], z[-1]),
                       (-width, width, z[0], -t), (-width, width, roof, z[-1])):
        screen.AddBox(start=[a, ymin, c], stop=[b, ymin, d], priority=30)
    for side in (-width, width):
        screen.AddBox(start=[side, ymin, -t], stop=[side, geom.launch_y[2], roof], priority=30)
    for face in (-t, roof):
        screen.AddBox(start=[-width, ymin, face], stop=[width, geom.launch_y[2], face], priority=30)
    sim.boundaries[2] = -1
    sim.fdtd.SetBoundaryCond(sim.boundaries)
    sim.csx.Update()
    for depth, name in ((h+t/2, "usmp_closed_copper"), (-t/2, "usmp_ground_copper")):
        prop = sim.csx.GetPropertyByCoordPriority([0., ymin, depth])
        if prop is None or prop.GetName() != name:
            raise ValueError("Missing physical conductor at the launch")
    return sim


def _check_aperture(entry_file, mode, log, timestep):
    bound = re.search(r"recommended_timestep_s=([0-9.eE+-]+)", log)
    if not bound or not timestep <= .8 * float(bound[1]):
        raise RuntimeError("Reduce the timestep for the USMP volume operator")
    entries = np.genfromtxt(entry_file, names=True, delimiter=",", ndmin=1)
    if (not np.isfinite(entries["electric_mass"]).all() or not np.all(entries["electric_mass"] > 0)
            or not np.all(entries["open_fraction"] == 1.)):
        raise ValueError("USMP requires a positive-mass aperture with full free traces")
    _, _, _, u, h = mode
    if not any(np.allclose(e.real, entries["mode_u"], rtol=0, atol=1e-14)
               and np.allclose(m.real, entries["mode_h"], rtol=0, atol=1e-14)
               for e, m in zip(u, h)):
        raise ValueError("USMP drive does not match a calibrated aperture mode")


def run_usmp(sim, output, *, profile, mode_bank, timestep_s, steps, native_sha256,
             reference_ohm=50., threads=0, echo=True, setup_only=False, prefixes=()):
    """Run one screened port with an explicitly selected volume-enabled library.

    Supply a real drive and a broadband free-trace bank for the exact launch.
    Run setup_only on a fresh model first to check the aperture and timestep.
    Optional prefix clocks record additional spectra in the same field run.
    """
    from .paired_cpw import _run_exterior
    if "usmp" not in getattr(sim, "mesh_report", {}):
        raise ValueError("Build a fresh USMP model before supplying its excitation")
    prefixes = tuple(prefixes)
    if (len(prefixes) > 4 or any(type(n) is not int or not 0 < n < steps for n in prefixes)
            or tuple(sorted(set(prefixes))) != prefixes):
        raise ValueError("Prefix lengths must be increasing interior timestep indices")
    if not 0 < timestep_s <= sim.cfl_timestep():
        raise ValueError("USMP timestep exceeds the grid stability limit")
    for model in sim.dispersions.values():
        for pole in model.eps_poles:
            if max(timestep_s * 2 * np.pi * pole.f_pole, timestep_s / pole.tau) > .1:
                raise ValueError("Reduce the USMP timestep to resolve the dielectric poles")
    return _run_exterior(sim, output, axis="y", profile=profile, plans=None, mode_bank=mode_bank,
                         timestep_s=timestep_s, steps=steps, native_sha256=native_sha256,
                         reference_ohm=reference_ohm, threads=threads, echo=echo,
                         setup_only=setup_only, prefixes=prefixes)
