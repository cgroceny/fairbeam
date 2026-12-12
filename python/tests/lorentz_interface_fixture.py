"""Opt-in setup-only electric Lorentz comparison for #380. No field time stepping."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import xml.etree.ElementTree as ET
import struct
import subprocess
import time

from fairbeam.dispersion import Dispersion, Lorentz

FLAG = "FAIRBEAM_EXPERIMENTAL_ADE_QUADRATURE"
EPS0 = 8.85418781762e-12
LIMIT = 1e-4
CLOCK = 1e-13
PLASMA, RESONANCE, TAU = 2e9, 10e9, 50e-12
WIDTHS = {1: [6, 7, 8, 9, 10], 1.5: [6.5, 8, 9, 10], 3: [8, 9, 10]}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def build(path, center, width):
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS

    sim = openEMS(NrTS=100000, TimeStep=CLOCK, CellConstantMaterial=center)
    sim.SetGaussExcite(4e9, 2e9)
    sim.SetBoundaryCond(["PEC"] * 6)
    csx = ContinuousStructure()
    sim.SetCSX(csx)
    grid = csx.GetGrid()
    grid.SetDeltaUnit(1e-3)
    for axis in ("x", "y"):
        grid.AddLine(axis, list(range(11)))
    grid.AddLine("z", list(range(6)) + WIDTHS[width])
    slab = Dispersion(eps_inf=3.5, eps_poles=[Lorentz(PLASMA, RESONANCE, TAU)]).add_to(csx, "slab")
    slab.AddBox([0, 0, 0], [10, 10, 5], priority=1)
    # Required by the native parser. The engine is never started.
    source = csx.AddExcitation("inactive", exc_type=0, exc_val=[1., 0., 0.])
    source.AddBox([7, 7, 8], [8, 7, 8], priority=1)
    sim.Write2XML(str(path))


def compare(row, stored, width):
    """Recover a continuous series RLC response from the engine's rounded update arrays."""
    z, dt, ec, inductance, resistance, capacitance, vi, a, b, c, area, length = row
    if (z not in (3, 5) or not all(math.isfinite(v) and v > 0 for v in row)
            or not math.isclose(dt, CLOCK) or not math.isclose(length, .001)
            or not math.isclose(area, 1e-6 * (1 if z == 3 else (1 + width) / 2))):
        raise ValueError("unexpected geometry, clock or branch")
    if (max(a, b, c) > 3.4028234663852886e38
            or tuple(stored) != (z, *struct.unpack("fff", struct.pack("fff", a, b, c)))):
        raise ValueError("stored update does not match the assembled branch")
    _, a, b, c = stored
    if not (0 < a < 1 and math.isfinite(b) and b > 0 and math.isfinite(c) and c > 0):
        raise ValueError("invalid dissipative update")
    d = dt * vi / b
    l_h, r_ohm, c_f = d * (1 + a) / 2, d * (1 - a) / dt, dt / (vi * c)
    fraction = 1. if z == 3 else 1 / (1 + width)
    vacuum = EPS0 * area / length
    expected = vacuum * (1 + 2.5 * fraction)
    strength = vacuum * fraction * 3.5 * (math.tau * PLASMA)**2
    if max(abs(got / want - 1) for got, want in
           ((ec, expected), (l_h, inductance), (r_ohm, resistance), (c_f, capacitance))) > LIMIT:
        raise ValueError("instantaneous mass or recurrence mismatch")
    loss = complex_error = 0.
    for i in range(401):
        w = math.tau * (2e9 + 1e7 * i)
        got = ec + 1 / (1 / c_f - w*w*l_h + 1j*w*r_ohm)
        ref = expected + strength / ((math.tau*RESONANCE)**2 - w*w + 1j*w/TAU)
        if not math.isfinite(abs(got)) or got.imag >= 0:
            raise ValueError("nonfinite or nonpassive capacitance")
        loss = max(loss, abs(got.imag / ref.imag - 1))
        complex_error = max(complex_error, abs((got - ref) / ref))
    return dict(fraction=fraction, loss_rel=loss, complex_rel=complex_error,
                strength_bias=1 / (l_h * strength) - 1)


def read_log(text, code, center, enabled, width):
    # This native revision returns 1 for preprocessing-only AND some setup failures.
    marker = "Experimental electric Lorentz quadrature enabled"
    if (code != 1 or "preprocessing only" not in text or "Max. number of timesteps:" not in text
            or "Multithreaded operator using 1 threads." not in text or "Timestep:" in text
            or (marker in text) != enabled
            or ("Enabling constant cell material assumption." in text) != center
            or "error" in text.lower() or "warning" in text.lower()):
        raise ValueError("incomplete or inconsistent native setup")

    def rows(prefix):
        return [list(map(float, line.split()[1:])) for line in text.splitlines() if line.startswith(prefix)]
    raw, stored = rows("FB380 "), rows("FBSTORE ")
    if any(len(group) != 2 or [r[0] for r in group if r] != [3, 5] for group in (raw, stored)):
        raise ValueError("expected one homogeneous and one interface observation")
    results = [compare(r, s, width) for r, s in zip(raw, stored)]
    for i, result in enumerate(results):
        if enabled or i == 0:
            if max(result["loss_rel"], result["complex_rel"], abs(result["strength_bias"])) > LIMIT:
                raise ValueError("parallel polarization mismatch")
        else:
            excess = width / 3.5
            if any(abs(result[k] - excess) > LIMIT for k in ("strength_bias", "loss_rel")):
                raise ValueError("stock control did not reproduce the full-capacitance bias")
    return dict(raw=raw, stored=stored, homogeneous=results[0], interface=results[1])


def rejection_models(xml):
    """Incompatible samples must fail setup explicitly, before propagation."""
    root = ET.parse(xml)
    props = root.find(".//Properties")
    slab = props.find("LorentzMaterial")
    upper = copy.deepcopy(slab)
    upper.attrib.update(ID="2", Name="upper")
    upper.find(".//P1").set("Z", "5")
    upper.find(".//P2").set("Z", "10")
    upper.find(".//Box").set("Priority", "2")
    props.insert(1, upper)
    material = upper.find("Property")
    for name, key, value in (("pole", "EpsilonLorPoleFrequency_1", "1.1e10,0,0"),
                             ("relaxation", "EpsilonRelaxTime_1", "5.5e-11,0,0")):
        original = material.attrib[key]
        material.set(key, value)
        yield name, ET.tostring(root.getroot()), "mixed pole frequencies or relaxation times"
        material.set(key, original)
    props.remove(upper)
    slab.tag = "DebyeMaterial"
    for element in (slab.find("Weight"), slab.find("Property")):
        for key in list(element.attrib):
            if key.endswith("_1") and key != "EpsilonRelaxTime_1":
                del element.attrib[key]
        element.set("EpsilonDelta_1", "1,0,0")
    yield "debye", ET.tostring(root.getroot()), "native Debye properties are unsupported"


def run(exe, out):
    exe = exe.resolve(strict=True)
    out.mkdir(parents=True, exist_ok=False)
    args = [str(exe), "model.xml", "--no-simulation", "--numThreads=1", "--verbose=1"]
    libraries = [p for p in exe.parent.glob("*.dll") if p.name.lower() in ("openems.dll", "csxcad.dll")]
    report = dict(scope="Cartesian electric interface, operator only", tolerance=LIMIT, args=args,
                  reader_sha256=digest(Path(__file__)), start=time.time(), cases=[],
                  binaries={p.name: digest(p) for p in [exe, *libraries]})

    def setup(case, folder, name, model, enabled):
        work = folder / name
        work.mkdir()
        (work / "model.xml").write_bytes(model)
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENEMS_INSTALL_PATH=str(exe.parent))
        env[FLAG] = str(int(enabled))
        env["PATH"] = str(exe.parent) + os.pathsep + env.get("PATH", "")
        log = work / "native.log"
        start = time.monotonic()
        case[name] = dict(xml_sha256=digest(work / "model.xml"), enabled=enabled)
        with log.open("xb") as stream:
            result = subprocess.run(args, cwd=work, env=env, timeout=20, stdout=stream, stderr=subprocess.STDOUT)
        case[name].update(seconds=time.monotonic()-start, exit=result.returncode, log_sha256=digest(log))
        return log.read_text(encoding="utf-8", errors="replace"), result.returncode

    try:
        for center in (False, True):
            for width in WIDTHS:
                folder = out / (("center" if center else "quarter") + f"-{width}")
                folder.mkdir()
                xml = folder / "model.xml"
                build(xml, center, width)
                case = dict(center=center, upper_mm=width, xml_sha256=digest(xml))
                report["cases"].append(case)
                model = xml.read_bytes()
                for enabled in (False, True):
                    name = "candidate" if enabled else "stock"
                    text, code = setup(case, folder, name, model, enabled)
                    case[name].update(read_log(text, code, center, enabled, width))
                old, new = case["stock"], case["candidate"]
                if old["raw"][0] != new["raw"][0] or old["raw"][1][2] != new["raw"][1][2]:
                    raise ValueError("homogeneous branch or instantaneous mass changed")
                if width == 1:
                    for name, invalid, reason in rejection_models(xml):
                        text, code = setup(case, folder, name, invalid, True)
                        if (code != 2 or "Electric Lorentz quadrature failed: " + reason not in text
                                or "Timestep:" in text):
                            raise ValueError(f"{name} did not fail closed")
        report["passed"] = True
    except BaseException as error:
        report.update(passed=False, failure=repr(error))
        raise
    finally:
        report["finished"] = time.time()
        save(out / "report.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True, help="private, instrumented openEMS CLI")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    options = parser.parse_args()
    run(options.exe, options.out)
