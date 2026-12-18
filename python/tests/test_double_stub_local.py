"""Geometry and independent cascade/measurement checks without field propagation."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tests import double_stub_local_fixture as t

f=t.f


def ideal_shunt(length):
    theta=2*np.pi*f.FREQUENCIES*length*1e-3/f.C0
    c,s=np.cos(theta),np.sin(theta)
    transmission=2*c/(2*c+1j*s)
    return np.stack((transmission-1,transmission,transmission,transmission-1),axis=-1).reshape(-1,2,2)


def ideal_fields(n,layout,kind,matrix=None):
    h,_,_=t.geometry(layout)
    shape=(2,2)
    dx=h/n*1e-3
    if matrix is None:
        matrix=f.reference(kind)
    a=np.broadcast_to(np.eye(2),matrix.shape)
    v0=((a+matrix)*np.sqrt(f.Z0)).transpose(2,1,0)
    i0=((a-matrix)/np.sqrt(f.Z0)).transpose(2,1,0)
    gamma=2j*np.pi*f.FREQUENCIES/f.C0
    v=np.empty((2,*shape,3,len(gamma)),complex)
    i=np.empty((2,*shape,2,len(gamma)),complex)
    for p,planes in enumerate(f.PLANES):
        signed=i0[:,p]*(1 if p==0 else -1)
        forward=(v0[:,p]+f.Z0*signed)/2
        reverse=(v0[:,p]-f.Z0*signed)/2
        for q,plane in enumerate(planes):
            d=(plane-f.TARGETS[p])*1e-3
            exp_v=np.exp(-(d+dx*np.arange(-1,2))[:,None]*gamma)
            exp_i=np.exp(-(d+dx*np.array([-.5,.5]))[:,None]*gamma)
            v[:,p,q]=forward[:,None]*exp_v+reverse[:,None]/exp_v
            i[:,p,q]=(forward[:,None]*exp_i-reverse[:,None]/exp_i)/f.Z0
    return v,i


class DoubleStubLocalTests(unittest.TestCase):
    def test_geometry_is_explicit_and_ideal_reference_is_retained(self):
        original=f.reference("stub").copy()
        hr,wr,tips=t.geometry("reference")
        ht,wt,thin=t.geometry("thin")
        he,we,edge=t.geometry("thin-edge")
        self.assertEqual((he,we),(ht,wt))
        np.testing.assert_allclose(edge,[f.STUB_INPUT+wt/2,f.STUB_LOAD+wt/2])
        np.testing.assert_allclose(np.asarray(edge)-thin,t.open_end_extension(ht,wt),atol=1e-12)
        self.assertEqual(ht,hr*t.THIN_SCALE)
        self.assertAlmostEqual(wt/ht,wr/hr)
        np.testing.assert_allclose(tips,[f.STUB_INPUT+wr/2,f.STUB_LOAD+wr/2])
        np.testing.assert_allclose(thin,[f.STUB_INPUT+wt/2-t.open_end_extension(ht,wt),
                                        f.STUB_LOAD+wt/2-t.open_end_extension(ht,wt)])
        self.assertEqual(t.identity("reference",4,"input",1)["cells"],926436)
        for n in f.MESHES:
            axes=t.mesh("thin",n)
            for axis in axes:
                steps = np.diff(axis)
                self.assertLess(max(steps[1:]/steps[:-1]),2.)
                self.assertLess(max(steps[:-1]/steps[1:]),2.)
                np.testing.assert_allclose(steps[-8:],12/n,atol=1e-12,rtol=0.)
            for planes in f.PLANES:
                for plane in planes:
                    index = int(np.flatnonzero(axes[0]==plane)[0])
                    np.testing.assert_allclose(axes[0][index-1:index+2],
                                               plane+ht/n*np.arange(-1,2),atol=1e-12,rtol=0.)
            for kind in ("through","stub"):
                for port in (1,2):
                    sim=t.build("thin",n,kind,port)
                    for axis,wanted in zip("xyz",axes,strict=True):
                        np.testing.assert_array_equal(sim.mesh.GetLines(axis),wanted)
                    self.assertEqual(sim.max_timesteps,t.clock("thin",n)[1])
        for n,expanded in [(n,False) for n in f.MESHES]+[(6,True)]:
            thin_axes=t.mesh("thin",n,expanded)
            edge_axes=t.mesh("thin-edge",n,expanded)
            self.assertEqual(t.clock("thin",n),t.clock("thin-edge",n))
            if n==4:
                np.testing.assert_array_equal(thin_axes[0],edge_axes[0])
                np.testing.assert_array_equal(thin_axes[2],edge_axes[2])
            x_local=lambda a: a[(a>=f.SOURCES[0])&(a<=f.SOURCES[1])]
            np.testing.assert_array_equal(x_local(thin_axes[0]),x_local(edge_axes[0]))
            np.testing.assert_array_equal(thin_axes[2][:n+1],edge_axes[2][:n+1])
            np.testing.assert_allclose([min(np.diff(a)) for a in thin_axes],
                                       [min(np.diff(a)) for a in edge_axes],atol=1e-12,rtol=0.)
            for i,axis in enumerate(edge_axes):
                steps=np.diff(axis)
                self.assertLess(max(steps[1:]/steps[:-1]),2.)
                self.assertLess(max(steps[:-1]/steps[1:]),2.)
                np.testing.assert_allclose(steps[-8:],3.,atol=1e-12,rtol=0.)
                if i<2:
                    np.testing.assert_allclose(steps[:8],3.,atol=1e-12,rtol=0.)
            sim=t.build("thin-edge",n,"stub",1,expanded)
            for axis,wanted in zip("xyz",edge_axes,strict=True):
                np.testing.assert_array_equal(sim.mesh.GetLines(axis),wanted)
            self.assertEqual(sim.max_timesteps,t.clock("thin",n)[1])
        # Model-building patches must restore the original analytical constants.
        np.testing.assert_array_equal(f.reference("stub"),original)
        self.assertAlmostEqual(f.H,hr)

    def test_thin_tee_cross_sections_and_tip_sampling_follow_the_same_edge_rule(self):
        for layout in ("thin","thin-edge"):
            h,w,tips=t.geometry(layout)
            for n,expanded in [(n,False) for n in f.MESHES]+[(6,True)]:
                with self.subTest(layout=layout,mesh=n,expanded=expanded):
                    delta=h/n
                    x,y,_=t.mesh(layout,n,expanded)
                    def local_nodes(axis,center):
                        offsets=axis-center
                        return offsets[(offsets>=-w/2-2*delta/3-1e-10)&
                                       (offsets<=w/2+2*delta/3+1e-10)]
                    for center in (0.,f.D):
                        np.testing.assert_allclose(local_nodes(x,center),local_nodes(y,0.),
                                                   atol=1e-12,rtol=0.)
                    for tip in tips:
                        i=int(np.searchsorted(y,tip))
                        np.testing.assert_allclose(y[i-1:i+1],tip+delta*np.array([-1/3,2/3]),
                                                   atol=1e-12,rtol=0.)

    def test_isolated_cascade_reproduces_independent_ideal_network(self):
        through=f.reference("through")
        left=ideal_shunt(f.STUB_INPUT)
        right=ideal_shunt(f.STUB_LOAD)
        joined=t.join(t.cascade(left,through),through,t.cascade(through,right))
        np.testing.assert_allclose(joined,f.reference("stub"),atol=1e-13,rtol=0)

    def test_complete_thin_cohort_requires_both_meshes_and_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for n,expanded in [(n,False) for n in f.MESHES]+[(6,True)]:
                for kind in ("through","stub"):
                    for port in (1,2):
                        path=t.case_path(root,"thin",n,kind,port,expanded)
                        path.mkdir(parents=True)
                        (path/"report.json").touch()

            def records(path,layout,n,kind,port,expanded=False):
                v,i=ideal_fields(n,layout,kind)
                row=dict(kind=kind,engine="gpu",dt_s=t.clock(layout,n)[0],natural=True)
                return row,dict(f=f.FREQUENCIES,v=v[port-1],i=i[port-1],i_check=i[port-1])

            with patch.object(t,"read_source",side_effect=records):
                result=t.compare(root)
                self.assertTrue(result["qualified"],result)
                self.assertTrue(result["design_frequency_qualified"],result)
                self.assertEqual(len(result["differences"]),6)
                missing=t.case_path(root,"thin",6,"stub",2,True)/"report.json"
                missing.unlink()
                missing_result=t.compare(root)
                self.assertFalse(missing_result["qualified"])
                self.assertFalse(missing_result["design_frequency_qualified"])
                missing.touch()

            def capped(*args,**kwargs):
                row,data=records(*args,**kwargs)
                row["natural"]=False
                return row,data

            with patch.object(t,"read_source",side_effect=capped):
                capped_result=t.compare(root)
                self.assertFalse(capped_result["qualified"])
                self.assertFalse(capped_result["design_frequency_qualified"])

            def boundary_change(path,layout,n,kind,port,expanded=False):
                row,data=records(path,layout,n,kind,port,expanded)
                if expanded and kind=="stub":
                    data["v"]*=1.02
                return row,data

            with patch.object(t,"read_source",side_effect=boundary_change):
                result=t.compare(root)
                self.assertFalse(result["qualified"])
                self.assertFalse(result["differences"][-1]["passes"])

    def test_edge_cohort_and_design_frequency_are_independent_of_broadband_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for n,expanded in [(n,False) for n in f.MESHES]+[(6,True)]:
                for kind in ("through","stub"):
                    for port in (1,2):
                        path=t.case_path(root,"thin-edge",n,kind,port,expanded)
                        path.mkdir(parents=True)
                        (path/"report.json").touch()

            def records(path,layout,n,kind,port,expanded=False):
                matrix=f.reference(kind)
                if kind=="stub":
                    # Off-center phase changes preserve reciprocal lossless S
                    # and leave the independently specified frequency intact.
                    matrix[0]*=np.exp(.2j)
                v,i=ideal_fields(n,layout,kind,matrix)
                row=dict(kind=kind,engine="gpu",dt_s=t.clock(layout,n)[0],natural=True)
                return row,dict(f=f.FREQUENCIES,v=v[port-1],i=i[port-1],i_check=i[port-1])

            with patch.object(t,"read_source",side_effect=records):
                result=t.compare(root,"thin-edge")
                self.assertFalse(result["qualified"])
                self.assertTrue(result["design_frequency_qualified"],result)
                self.assertEqual(result["design_frequency_hz"],f.F0)
                self.assertFalse(t.compare(root,"thin")["design_frequency_qualified"])
            with self.assertRaisesRegex(ValueError,"thinner layout"):
                t.compare(root,"reference")

    def test_stale_physical_plan_is_refused_before_reading_spectra(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"case"
            t.prepare(path,"reference",4,"load",1)
            with (path/"input.xml").open("a",encoding="utf-8") as stream:
                stream.write("\n")
            with self.assertRaisesRegex(ValueError,"Stale physical model"):
                t.read_source(path,"reference",4,"load",1)


if __name__=="__main__":
    unittest.main()
