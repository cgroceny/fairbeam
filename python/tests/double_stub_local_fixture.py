"""Opt-in local-tee and smaller-cross-section checks (Example 5.4, p. 243)."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from unittest.mock import patch

import numpy as np

from fairbeam.analytic import microstrip_eps_eff, patch_delta_l
from tests import double_stub_fixture as f
from tests import test_double_stub as analysis

LAYOUTS = ("reference", "thin", "thin-edge")
KINDS = ("through", "stub", "input", "load")
REFERENCE_STEP_S = 2.35571148823597e-13
REFERENCE_STEPS = 169802
THIN_SCALE = .25
THIN_CAP_S = 60e-9
PROTOCOL = "double-stub-local-tee-v1"


def open_end_extension(h, w):
    """Use the existing Hammerstad edge approximation for this air section."""
    return patch_delta_l(microstrip_eps_eff(f.ER,h,w),h,w)


def geometry(layout):
    if layout not in LAYOUTS:
        raise ValueError("Use the declared reference, corrected-tip, or edge-only section")
    scale = 1. if layout == "reference" else THIN_SCALE
    h, w = f.H*scale, f.W*scale
    tips = np.array([f.STUB_INPUT, f.STUB_LOAD])+w/2
    if layout == "thin":
        tips -= open_end_extension(h,w)
    return h, w, tuple(map(float,tips))


def exterior_lines(origin, clearance, direction, first, maximum):
    """Grade from a physical anchor to uniform PML cells."""
    offsets = []
    distance, step = 0., first
    while True:
        distance += step
        offsets.append(distance)
        if distance >= clearance and step == maximum:
            break
        step = min(1.25*step, maximum)
    offsets.extend(distance + maximum*np.arange(1, 9))
    return origin + direction*np.asarray(offsets)


def balanced_axis(anchors, delta, maximum):
    """Preserve physical anchors and distribute a short center remainder."""
    anchors = np.unique(anchors)
    pieces = []
    for lo, hi in zip(anchors[:-1], anchors[1:], strict=True):
        if hi-lo <= 2*delta*(1+1e-12):
            pieces.extend((lo, hi))
            continue
        half = f.graded((hi-lo)/2, delta, maximum)
        if len(half) > 2 and half[-1]-half[-2] < (half[-2]-half[-3])/1.5:
            half[-2] = (half[-3]+half[-1])/2
        pieces.extend(np.r_[lo+half, hi-half[-2::-1]])
    return np.unique(pieces)


def thin_mesh(h, w, tips, n, expanded, fixed_exterior=False):
    delta, maximum = h/n, 12/n
    # The edge-only cohort keeps eight 3 mm PML cells at every level.
    # Refine the local physical structure without thinning the absorber.
    exterior_maximum = 12/f.MESHES[0] if fixed_exterior else maximum
    air, margin = (30., 100.) if expanded else (20., 80.)
    half = w/2
    x_anchors = [f.SOURCES[0], -10., 0., f.D, f.D+10., f.SOURCES[1]]
    for planes in f.PLANES:
        for plane in planes:
            x_anchors.extend((plane-delta, plane, plane+delta))
    for center in (0., f.D):
        x_anchors.extend((center-half-2*delta/3, center-half+delta/3,
                          center+half-delta/3, center+half+2*delta/3))
    x = balanced_axis(x_anchors, delta, maximum)
    y_anchors = [-half-2*delta/3, -half+delta/3, 0., half-delta/3, half+2*delta/3]
    for tip in tips:
        y_anchors.extend((tip-delta/3, tip+2*delta/3))
    y = balanced_axis(y_anchors, delta, maximum)
    z = np.linspace(0., h, n+1)
    # The physical launch and edge nodes stay fixed. Grow the remote cells
    # smoothly before adding the eight uniform PML layers on each open face.
    x = np.r_[exterior_lines(x[0], x[0]+margin, -1, delta, exterior_maximum)[::-1], x,
              exterior_lines(x[-1], f.D+margin-x[-1], 1, delta, exterior_maximum)]
    y = np.r_[exterior_lines(y[0], y[0]+air, -1, delta, exterior_maximum)[::-1], y,
              exterior_lines(y[-1], max(tips)+air-y[-1], 1, delta, exterior_maximum)]
    z = np.r_[z, exterior_lines(h, air, 1, delta, exterior_maximum)]
    return x, y, z


def mesh(layout, n, expanded=False):
    h,w,tips = geometry(layout)
    if n not in f.MESHES or (layout == "reference" and (n != 4 or expanded)):
        raise ValueError("The retained reference has one fixed n4 enclosure")
    if layout == "reference":
        x,y,z = f.mesh_lines(n,False)
        tips = np.asarray(tips)
        return x,np.unique(np.r_[y,tips,tips-open_end_extension(h,w)]),z
    axes = thin_mesh(h, w, tips, n, expanded, fixed_exterior=layout=="thin-edge")
    if min(min(np.diff(a)) for a in axes)<h/n/5:
        raise ValueError("Near-coincident mesh lines in the thinner physical section")
    return axes


def clock(layout,n):
    if layout == "reference":
        return REFERENCE_STEP_S,REFERENCE_STEPS
    # Keep the independently declared clock equal for both tip conventions.
    axes=mesh("thin" if layout=="thin-edge" else layout,n)
    dt=.5/(f.C0*np.sqrt(sum((min(np.diff(a))*1e-3)**-2 for a in axes)))
    return float(dt),math.ceil(THIN_CAP_S/dt)


def build(layout,n,kind,port,expanded=False):
    if kind not in KINDS or port not in (1,2):
        raise ValueError("Declare one physical geometry and one driven port")
    h,w,tips=geometry(layout)
    axes=mesh(layout,n,expanded)
    dt,steps=clock(layout,n)
    with patch.multiple(f,H=h,W=w,STUB_INPUT=tips[0],STUB_LOAD=tips[1],
                        mesh_lines=lambda *_:axes,BASE_STEPS=REFERENCE_STEPS):
        sim=f.build(n,"stub" if kind=="stub" else "through",port-1,expanded)
        if kind in ("input","load"):
            i=("input","load").index(kind)
            x=(0.,f.D)[i]
            metal,=sim.csx.GetPropertiesByName("conductors")
            metal.AddBox([x-w/2,0.,h],[x+w/2,tips[i],h],priority=10)
    if sim.csx.Update():
        raise ValueError("Invalid double-stub physical geometry")
    if layout != "reference":
        sim.fdtd.SetTimeStep(dt)
    sim.fdtd.SetNumberOfTimeSteps(steps)
    sim.max_timesteps=steps
    return sim


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path,value):
    with Path(path).open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write("\n")


def identity(layout,n,kind,port,expanded=False):
    h,w,tips=geometry(layout)
    grid=[len(a) for a in mesh(layout,n,expanded)]
    dt,steps=clock(layout,n)
    return dict(protocol=PROTOCOL,layout=layout,mesh=n,kind=kind,port=port,expanded=expanded,
                height_mm=h,width_mm=w,physical_tips_mm=list(tips),grid=grid,cells=math.prod(grid),
                dt_s=dt,max_steps=steps,fixture_sha256=sha(__file__),source_ids=f.source_ids())


def case_path(root,layout,n,kind,port,expanded=False):
    return Path(root)/layout/f"n{n}{'-air' if expanded else ''}"/kind/f"port{port}"


def prepare(path,layout,n,kind,port,expanded=False):
    sim=build(layout,n,kind,port,expanded)
    path.mkdir(parents=True,exist_ok=False)
    sim.fdtd.Write2XML(str(path/"input.xml"))
    write_json(path/"plan.json",identity(layout,n,kind,port,expanded)|{"input_sha256":sha(path/"input.xml")})
    return sim


def run(path,layout,n,kind,port,expanded=False,engine="gpu"):
    sim=prepare(path,layout,n,kind,port,expanded)
    operator=build(layout,n,kind,port,expanded)
    operator.fdtd.SetTimeStep(0.)
    setup=operator.run(str(path/"operator"),threads=f.THREADS,setup_only=True,exact=True)
    stable=setup.get("timestep_s",0.)
    expected=clock(layout,n)[0]
    if (not stable>0 or setup.get("timesteps") is not None
            or (layout!="reference" and expected>.8*stable)
            or (layout=="reference" and not math.isclose(stable,expected,rel_tol=1e-5))):
        raise ValueError("The native operator did not confirm the declared time step")
    sim.run(str(path/"raw"),threads=f.THREADS,engine=engine,exact=True,dump_statistics=True)
    write_json(path/"report.json",dict(run=sim.run_stats,engine=engine,operator_dt_s=stable))
    return read_source(path,layout,n,kind,port,expanded)[0]


def read_source(path,layout,n,kind,port,expanded=False):
    expected=identity(layout,n,kind,port,expanded)
    plan=json.loads((path/"plan.json").read_text(encoding="utf-8"))
    if any(plan.get(k)!=value for k,value in expected.items()) or plan["input_sha256"]!=sha(path/"input.xml"):
        raise ValueError("Stale physical model or source identity")
    report=json.loads((path/"report.json").read_text(encoding="utf-8"))
    native=report["run"]
    stats=np.loadtxt(path/"raw/openEMS_stats.txt",comments="%")
    bound_fraction = 1.00001 if layout == "reference" else .8
    if (stats.shape!=(6,) or not np.isfinite(stats).all() or np.any(stats<=0)
            or stats[0]!=expected["cells"] or not math.isclose(stats[1],expected["dt_s"],rel_tol=1e-10)
            or not 0<stats[2]==native.get("timesteps")<=expected["max_steps"]
            or not math.isclose(stats[3],stats[1]*stats[2],rel_tol=1e-10)
            or native.get("grid")!=expected["grid"] or native.get("threads")!=f.THREADS
            or report["engine"] not in ("cpu","gpu") or native.get("engine")!=report["engine"]
            or not 0<stats[1]<=bound_fraction*report["operator_dt_s"]):
        raise ValueError("Invalid native grid, clock or engine receipt")
    energy=native.get("final_energy_db")
    if energy is None:
        energy=native.get("final_energy_bound_db")
    natural=bool(native.get("converged") is True and native.get("hit_timestep_limit") is False
                 and energy is not None and np.isfinite(energy) and energy<=f.END_DB
                 and stats[2]<expected["max_steps"] and stats[3]>f.excitation.dgauss_duration_s(3.5e9))
    raw=str(path/"raw")
    data={"f":f.FREQUENCIES.copy()}
    for key,prefix,count in (("v","v",3),("i","i",2),("i_check","j",2)):
        values=f.UI_data([f"{prefix}{p}_{q}_{k}" for p in range(2) for q in range(2) for k in range(count)],
                         raw,f.FREQUENCIES).ui_f_val
        data[key]=np.asarray(values).reshape(2,2,count,-1)
    if any(not np.isfinite(v).all() for v in data.values()):
        raise ValueError("Finite physical probe spectra are required")
    row=dict(layout=layout,mesh=n,kind=kind,port=port,expanded=expanded,cells=expected["cells"],
             dt_s=float(stats[1]),steps=int(stats[2]),physical_s=float(stats[3]),seconds=float(stats[4]),
             engine=report["engine"],natural=natural,end_db=energy)
    return row,data


def normalized_chain(s):
    a,b,c,d=s[:,0,0],s[:,0,1],s[:,1,0],s[:,1,1]
    if np.any(abs(c)<1e-9):
        raise ValueError("Through inversion requires nonzero transmission")
    return np.stack(((1+a)*(1-d)+b*c,(1+a)*(1+d)-b*c,
                     (1-a)*(1-d)-b*c,(1-a)*(1+d)+b*c),axis=-1).reshape(s.shape)/(2*c[:,None,None])


def scattering(t):
    a,b,c,d=t[:,0,0],t[:,0,1],t[:,1,0],t[:,1,1]
    den=a+b+c+d
    if np.any(abs(den)<1e-9):
        raise ValueError("Indeterminate physical cascade")
    return np.stack((a+b-c-d,2*np.linalg.det(t),np.full_like(a,2),-a+b-c+d),axis=-1).reshape(t.shape)/den[:,None,None]


def cascade(a,b):
    den=1-a[:,1,1]*b[:,0,0]
    if np.any(abs(den)<1e-9):
        raise ValueError("Indeterminate interface")
    out=np.empty_like(a)
    out[:,0,0]=a[:,0,0]+a[:,0,1]*b[:,0,0]*a[:,1,0]/den
    out[:,0,1]=a[:,0,1]*b[:,0,1]/den
    out[:,1,0]=b[:,1,0]*a[:,1,0]/den
    out[:,1,1]=b[:,1,1]+b[:,1,0]*a[:,1,1]*b[:,0,1]/den
    return out


def join(input_tee,through,load_tee):
    return cascade(cascade(input_tee,scattering(np.linalg.inv(normalized_chain(through)))),load_tee)


def evaluate_columns(records,layout,n,expanded=False):
    h,_,_=geometry(layout)
    rows=[r[0] for group in records.values() for r in group]
    if len({r["engine"] for r in rows})!=1 or len({r["dt_s"] for r in rows})!=1:
        raise ValueError("All columns require the same native engine and clock")
    fields={kind:[r[1] for r in group] for kind,group in records.items()}
    with patch.object(f,"H",h):
        gamma,zc,cal=analysis.calibration(fields["through"],n)
        values={kind:analysis.measurement(data,n,"through" if kind=="through" else "stub",gamma,zc)
                for kind,data in fields.items()}
    summaries={}
    center=np.flatnonzero(f.FREQUENCIES==f.F0).item()
    for kind in ("through","stub"):
        s,z,g,metrics,condition=values[kind]
        quality=cal|metrics
        target=f.reference(kind)
        target_z,target_gamma=f.terminate(target)
        point_targets=dict(s_target_abs=float(np.max(abs(s[center]-target[center]))),
                           gamma_target_abs=float(abs(g[center]-target_gamma[center])),
                           z_target_rel=float(abs(z[center]-target_z[center])/max(abs(target_z[center]),f.Z0)))
        # The independently specified matching frequency has its own scope.
        # Keep all broadband calibration and physical quality gates for it.
        point_quality=quality|point_targets
        summaries[kind]=dict(metrics=quality,passes=all(v<=f.LIMITS[k] for k,v in quality.items()),
                             incident_condition=condition,center_z_ohm=[float(z[center].real),float(z[center].imag)],
                             center_gamma=float(abs(g[center])),
                             design_frequency=dict(frequency_hz=float(f.F0),target_metrics=point_targets,
                                                   passes=all(v<=f.LIMITS[k] for k,v in point_quality.items())))
    result=dict(layout=layout,mesh=n,expanded=expanded,rows=rows,natural=all(r["natural"] for r in rows),
                cases=summaries)
    if "input" in values and "load" in values:
        predicted=join(values["input"][0],values["through"][0],values["load"][0])
        result["isolated_tee_cascade"]=dict(complex_error_to_full=float(np.max(abs(predicted-values["stub"][0]))),
                                            complex_error_to_ideal=float(np.max(abs(predicted-f.reference("stub")))))
    return result,{kind:(values[kind][0],values[kind][2]) for kind in ("through","stub")}


def evaluate(root,layout,n,expanded=False):
    kinds=KINDS if layout=="reference" else ("through","stub")
    records={kind:[read_source(case_path(root,layout,n,kind,p,expanded),layout,n,kind,p,expanded)
                   for p in (1,2)] for kind in kinds}
    return evaluate_columns(records,layout,n,expanded)


def compare(root,layout="thin"):
    if layout not in ("thin","thin-edge"):
        raise ValueError("A complete three-mesh comparison requires a thinner layout")
    points=[(n,False) for n in f.MESHES]+[(f.MESHES[1],True)]
    center=np.flatnonzero(f.FREQUENCIES==f.F0).item()
    observed,missing={},[]
    for n,expanded in points:
        paths=[case_path(root,layout,n,k,p,expanded) for k in ("through","stub") for p in (1,2)]
        absent=[str(path) for path in paths if not (path/"report.json").is_file()]
        missing.extend(absent)
        if not absent:
            observed[n,expanded]=evaluate(root,layout,n,expanded)
    differences=[]
    for a,b,gate in ((points[0],points[1],"mesh"),(points[1],points[2],"mesh"),
                     (points[1],points[3],"boundary")):
        if a not in observed or b not in observed:
            continue
        ra,va=observed[a]
        rb,vb=observed[b]
        same_clock=ra["rows"][0]["dt_s"]==rb["rows"][0]["dt_s"]
        for kind in ("through","stub"):
            sa,ga=va[kind]
            sb,gb=vb[kind]
            ds,dg=float(np.max(abs(sa-sb))),float(np.max(abs(ga-gb)))
            point_ds,point_dg=float(np.max(abs(sa[center]-sb[center]))),float(abs(ga[center]-gb[center]))
            clock_ok=same_clock or gate=="mesh"
            passed=clock_ok and ds<=f.LIMITS[f"s_{gate}_abs"] and dg<=f.LIMITS[f"gamma_{gate}_abs"]
            point_passed=clock_ok and point_ds<=f.LIMITS[f"s_{gate}_abs"] and point_dg<=f.LIMITS[f"gamma_{gate}_abs"]
            differences.append(dict(cases=[a,b],kind=kind,gate=gate,s_abs=ds,gamma_abs=dg,
                                    same_clock=same_clock,passes=passed,
                                    design_frequency_s_abs=point_ds,design_frequency_gamma_abs=point_dg,
                                    design_frequency_passes=point_passed))
    rows=[r[0] for r in observed.values()]
    engines={source["engine"] for row in rows for source in row["rows"]}
    complete=(not missing and len(engines)==1 and len(differences)==6 and all(row["natural"] for row in rows))
    qualified=(complete and all(d["passes"] for d in differences)
               and all(c["passes"] for row in rows for c in row["cases"].values()))
    point_qualified=(complete and all(d["design_frequency_passes"] for d in differences)
                     and all(c["design_frequency"]["passes"] for row in rows for c in row["cases"].values()))
    return dict(protocol=PROTOCOL,layout=layout,points=rows,differences=differences,missing=missing,
                qualified=qualified,design_frequency_hz=float(f.F0),design_frequency_qualified=point_qualified)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","run","evaluate","compare"))
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--layout",choices=LAYOUTS,default="thin")
    parser.add_argument("--mesh",type=int,choices=f.MESHES,default=4)
    parser.add_argument("--kind",choices=KINDS,default="through")
    parser.add_argument("--port",type=int,choices=(1,2),default=1)
    parser.add_argument("--expanded",action="store_true")
    parser.add_argument("--engine",choices=("cpu","gpu"),default="gpu")
    a=parser.parse_args()
    params=(a.layout,a.mesh,a.kind,a.port,a.expanded)
    path=case_path(a.out.resolve(),*params)
    if a.action=="prepare":
        prepare(path,*params)
        result=identity(*params)
    elif a.action=="run":
        result=run(path,*params,a.engine)
    elif a.action=="evaluate":
        result=evaluate(a.out,a.layout,a.mesh,a.expanded)[0]
    else:
        result=compare(a.out,a.layout)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
