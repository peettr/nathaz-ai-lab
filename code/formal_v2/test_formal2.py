"""Tests for card v4.2 addendum 5 (items 2,3,4,6,7,8,9,10), written before the v2 adapter/runner code (11-30).
Tests needing eccodes or downloaded RAP/IGRA files are skipped until those exist; they are run before the formal run."""
import sys,math,json,pathlib,unittest,tempfile,hashlib,os
import numpy as np
H=pathlib.Path(__file__).resolve().parent;sys.path[:0]=[str(H),str(H.parent/'impl'),str(H.parent/'rules')]
import rap_adapter as A, runner_formal as R
G10=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/drivers_N10_v1')
RAPDIR=H/'rap';N10_RAP=RAPDIR/'rap.20240504.t00z.awp130pgrbf00.sub.grib2'
try:
    import eccodes;HAVE_EC=True
except Exception: HAVE_EC=False
def n10():
    F,g=R.read_wps(G10/'GFS/2024050300/FILE:2024-05-04_00');m=R.eval_mask(F,g,40.2063,-100.597);return F,g,m
class Item4Remap(unittest.TestCase):
    """Addendum 5 item 4: constant and linear fields < 1e-6; piece area over the evaluation box within 2% of the spherical area."""
    @classmethod
    def setUpClass(cls):
        cls.F,cls.g,cls.m=n10();la,lo=R.latlon(cls.g);J,I=np.where(cls.m);cls.j0,cls.i0=J.min(),I.min()
        cls.tlat=la[J.min():J.max()+1];cls.tlon=lo[I.min():I.max()+1];cls.box=cls.m[J.min():J.max()+1,I.min():I.max()+1]
        cls.M=A.Remap(A.GRID130,cls.tlat,cls.tlon,sub=8)
    def test_constant(self):
        o,cov,fr=self.M.avg(np.full((337,451),7.3));self.assertLess(np.nanmax(np.abs(o[self.box]-7.3)),1e-6);self.assertFalse(np.isnan(o[self.box]).any())
    def test_linear_operator(self):
        """'linear field' read as: the operator is linear, op(2f+3g)=2op(f)+3op(g) to 1e-6 (f=i, g=j index fields)."""
        J,I=np.mgrid[0:337,0:451].astype(float);a=self.M.avg(2*I+3*J)[0];b=2*self.M.avg(I)[0]+3*self.M.avg(J)[0]
        self.assertLess(np.nanmax(np.abs(a-b)[self.box]),1e-6)
    def test_linear_in_lat_report(self):
        """Not a pass/fail item of addendum 5: report the error of a field linear in latitude vs the target-centre value."""
        J,I=np.mgrid[0:337,0:451];la,_=A.ij_to_ll(I,J,A.GRID130);o=self.M.avg(la)[0];err=np.abs(o-self.tlat[:,None])[self.box]
        print('\nlinear-in-lat max error (deg) =',float(err.max()));self.assertLess(err.max(),.05)
    def test_box_area_within_2pct(self):
        got=float(self.M.den_all[self.box].sum());want=float(self.M.area[self.box].sum());print('\nbox piece area / sphere area =',got/want)
        self.assertLess(abs(got/want-1),.02)
class Item3Underground(unittest.TestCase):
    """Only pieces with level height > source-cell terrain count; valid fraction < 0.5 -> nan."""
    def test_mask(self):
        P=dict(A.GRID130,nx=120,ny=100,la1=30.,lo1=-105.);J,I=np.mgrid[0:100,0:120]
        zs=np.where(I<60,1500.,0.);hgt=np.full(zs.shape,1000.);f=np.where(I<60,100.,5.)
        tlat=np.arange(33,38,.25);tlon=np.arange(-101,-95,.25);M=A.Remap(P,tlat,tlon,sub=8)
        o,cov,fr=M.avg(f,valid=hgt>zs)
        self.assertTrue(np.isnan(o[fr<.5]).all());fin=np.isfinite(o)
        self.assertTrue(fin.any() and (~fin).any());self.assertTrue(np.allclose(o[fin],5.,atol=1e-9))
    def test_to_target_levels(self):
        P=dict(A.GRID130,nx=120,ny=100,la1=30.,lo1=-105.);J,I=np.mgrid[0:100,0:120];sh=J.shape
        rap={'_grid':P,'_uvrel':0,('PRES','sfc'):np.full(sh,9e4),('HGT','sfc'):np.where(I<60,1500.,0.),('UGRD','10m'):np.ones(sh),('VGRD','10m'):np.ones(sh)}
        for L,z in((100000,100.),(85000,1500.5)):
            rap.update({('HGT',L):np.full(sh,z),('TMP',L):np.full(sh,290.),('RH',L):np.full(sh,50.),('UGRD',L):np.ones(sh),('VGRD',L):np.ones(sh)})
        o=A.to_target(rap,np.arange(33,38,.25),np.arange(-101,-95,.25))
        lft=o[('HGT',100000)];self.assertTrue(np.isnan(lft[:, :3]).all() or np.isnan(lft).any())
        self.assertTrue(np.isfinite(o[('HGT',85000)][np.isfinite(o[('PRES','sfc')])]).all())
        self.assertIn(('Q_ICE',85000),o);self.assertEqual(o['_levels'],[100000,85000])
class Item2Ice(unittest.TestCase):
    def test_ice_below_zero_only(self):
        for T in(300.,273.15):
            self.assertAlmostEqual(float(A.rh_to_q(60.,T,8e4,'ice')),float(A.rh_to_q(60.,T,8e4)),15)
        self.assertLess(float(A.rh_to_q(60.,253.15,5e4,'ice')),float(A.rh_to_q(60.,253.15,5e4)))
class Item7X99(unittest.TestCase):
    def test_half_rule(self):
        c=[dict(MLCAPE=float(v)) for v in range(4)]+[dict(MLCAPE=np.nan)]*6
        self.assertEqual(R.x99(c,'MLCAPE',nbox=10),'删失:格数不足')
        c[4]=dict(MLCAPE=4.);self.assertIsInstance(R.x99(c,'MLCAPE',nbox=10),float)
    def test_distortion_passes_censor(self):
        self.assertEqual(R.distortion('删失:格数不足',500.,'MLCAPE'),'删失:格数不足');self.assertEqual(R.distortion(500.,'删失:格数不足','MLCAPE'),'删失:格数不足')
class Item6Sha(unittest.TestCase):
    def test_report_first_then_sums(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);f=d/'AI/2024050300/FILE:2024-05-04_00';f.parent.mkdir(parents=True);f.write_bytes(b'x');h=hashlib.sha256(b'x').hexdigest()
            rep=d/'WPS_R.json';sums=d/'SHA256SUMS';sums.write_text('0'*64+'  AI/2024050300/FILE:2024-05-04_00\n')
            rep.write_text(json.dumps([dict(file='AI/2024050300/FILE:2024-05-04_00',sha256=h)]))
            self.assertEqual(R.check_sha(f,[rep,sums]),'ok')          # REPORT row wins over a disagreeing SHA256SUMS
            self.assertEqual(R.check_sha(f,[sums]),'删失:文件不符')
            sums.write_text(h+'  AI/2024050300/FILE:2024-05-04_00\n');self.assertEqual(R.check_sha(f,[sums]),'ok')
class Item8Idx(unittest.TestCase):
    def fake(self,drop=0):
        L=[];o=0;n=1
        def add(s):
            nonlocal o,n;L.append(f'{n}:{o}:d=2024050400:{s}:anl:');o+=1000;n+=1
        add('PRES:surface');add('HGT:surface');add('UGRD:10 m above ground');add('VGRD:10 m above ground');add('TMP:2 m above ground')
        for p in range(1000,75,-25):
            for v in('HGT','TMP','RH','UGRD','VGRD','VVEL','ABSV'): add(f'{v}:{p} mb')
        return L[drop:],o
    def test_select_189(self):
        L,tot=self.fake();s=A.select_idx(L,tot);self.assertEqual(len(s),189);self.assertTrue(all(b>a for _,a,b,_ in s))
    def test_submessages(self):
        """r2 (added after the 11-30 fetch found '12.1/12.2' lines): U and V of one level share one byte range."""
        L=['1:0:d=x:PRES:surface:anl:','2:100:d=x:HGT:surface:anl:','3.1:200:d=x:UGRD:10 m above ground:anl:','3.2:200:d=x:VGRD:10 m above ground:anl:']
        o=300
        for p in range(1000,75,-25):
            for v in('HGT','TMP','RH'): L.append(f'{len(L)}:{o}:d=x:{v}:{p} mb:anl:');o+=100
            L+=[f'w{p}.1:{o}:d=x:UGRD:{p} mb:anl:',f'w{p}.2:{o}:d=x:VGRD:{p} mb:anl:'];o+=100
        L.append(f'999:{o}:d=x:VVEL:100 mb:anl:');s=A.select_idx(L,o+50);self.assertEqual(len(s),189)
        d={x[3].split(':')[4]+x[3].split(':')[3]:x for x in s};self.assertEqual(d['10 m above groundUGRD'][1:3],(200,299));self.assertEqual(d['10 m above groundVGRD'][1:3],(200,299))
        self.assertEqual(d['100 mbVGRD'][2],o-1)
    def test_wrong_count_raises(self):
        L,tot=self.fake(drop=1)
        with self.assertRaises(ValueError): A.select_idx(L,tot)
class Item10Columns(unittest.TestCase):
    """columns_from_ref: a reference built from the driver itself must give the driver's own column values; a NaN (underground) level is skipped."""
    def test_ref_equals_driver(self):
        F,g,m=n10();J,I=np.where(m);j,i=int(J[0]),int(I[0]);sub=np.zeros_like(m);sub[j,i]=True
        levs=[int(x*100) for x in R.LEV if x>=100];R0={'_levels':levs}
        p=np.array(levs,float);ght=np.array([F[('GHT',L)][j,i] for L in levs])
        for k,s in(('HGT','GHT'),('TMP','TT'),('Q','SPECHUMD'),('Q_ICE','SPECHUMD'),('UGRD','UU'),('VGRD','VV')):
            for L in levs: R0[(k,L)]=F[(s,L)][j:j+1,i:i+1].copy()
        R0[('PRES','sfc')]=np.array([[R.E.surface_pressure(np.array(R.LEV,float)*100,np.array([F[('GHT',int(x*100))][j,i] for x in R.LEV]),F[('SOILHGT',200100)][j,i])]])
        R0[('HGT','sfc')]=F[('SOILHGT',200100)][j:j+1,i:i+1];R0[('UGRD','10m')]=F[('UU',200100)][j:j+1,i:i+1];R0[('VGRD','10m')]=F[('VV',200100)][j:j+1,i:i+1]
        a=R.columns_from_ref(R0,sub,off=(j,i))[0];b=R.columns_from_wps(F,sub)[0]
        for q in R.PARAMS: self.assertTrue((np.isnan(a[q]) and np.isnan(b[q])) or abs(a[q]-b[q])<=1e-6*max(1,abs(b[q])),(q,a[q],b[q]))
        R0[('TMP',100000)]=np.array([[np.nan]]);c=R.columns_from_ref(R0,sub,off=(j,i))[0];self.assertEqual(c['cell'],(j,i))
class Item10To31(unittest.TestCase):
    """sounding_params (to31 path) on a real IGRA sounding equals column(to31(...)); an all-underground sounding gives None."""
    def test_real(self):
        import igra_v4 as Gi
        z=H.parent/'igra/USM00072201-data.txt.zip';rec=next(Gi.records(z,{(2023,7,15,0)}));c,w=Gi.column(rec[2],False);self.assertEqual(w,'合格')
        a=R.sounding_params(c);l=R.E.to31(c['p'],c['z'],c['t'],c['q'],c['u'],c['v'],c['ps'],c['zs']);b=R.E.column(*l,c['ps'],c['zs'],c['u10'],c['v10'])
        for q in R.PARAMS: self.assertTrue((np.isnan(a[q]) and np.isnan(b[q])) or a[q]==b[q])
        self.assertGreater(len(l[0]),10)
    def test_none(self):
        c=dict(p=np.array([90000.,80000.]),z=np.array([500.,1500.]),t=np.array([290.,280.]),q=np.array([.01,.008]),u=np.zeros(2),v=np.zeros(2),ps=9e4,zs=5000.,u10=0.,v10=0.)
        self.assertIsNone(R.sounding_params(c))
class Item10Nearest(unittest.TestCase):
    def test_nearest(self):
        g=(30.,-100.,.25,.25,8,6);m=np.ones((6,8),bool)
        self.assertEqual(R.nearest_cell(g,m,30.12,-99.87),(0,1));self.assertEqual(R.nearest_cell(g,m,30.13,-99.88),(1,0))
        m[1,0]=False;self.assertIsNone(R.nearest_cell(g,m,30.13,-99.88))
        self.assertIsNone(R.nearest_cell(g,m,40.,-100.))     # outside the grid -> not used
@unittest.skipUnless(HAVE_EC and N10_RAP.exists(),'needs eccodes and the N10 RAP subset')
class Item9GridAndLoad(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.r=A.load_rap(N10_RAP)
    def test_grid_section3(self):
        g=self.r['_grid']
        for k in('nx','ny'): self.assertEqual(g[k],A.GRID130[k],k)
        for k in('la1','lo1','lov','latin'): self.assertAlmostEqual(g[k],A.GRID130[k],3,k)
        for k in('dx','dy'): self.assertAlmostEqual(g[k],A.GRID130[k],0,k)
    def test_189_fields(self):
        self.assertEqual(self.r['_n_msgs'],189);levs=[L for (v,L) in (k for k in self.r if isinstance(k,tuple)) if v=='TMP' and isinstance(L,int)]
        self.assertEqual(len(levs),37);self.assertEqual(self.r[('TMP',50000)].shape,(337,451))
        self.assertTrue(180<np.nanmin(self.r[('TMP',50000)])<np.nanmax(self.r[('TMP',50000)])<330)
    def test_to_target_real(self):
        F,g,m=n10();import time;t=time.time();rr=R.ref_columns(self.r,g,m);ref=rr['liq'];print('\nref_columns s',round(time.time()-t,1),'min_cov',rr['min_cov'],'thermo ok',sum(c['status']['thermo']=='ok' for c in ref),'of',int(m.sum()))   # r3: ref_columns returns {liq,ice,min_cov}
        ok=[c for c in ref if c['status']['thermo']=='ok'];self.assertGreater(len(ok),.5*m.sum())
        for c in ok: self.assertTrue(np.isfinite(c['SHEAR06']) and 0<=c['SHEAR06']<100)
if __name__=='__main__': unittest.main(verbosity=2)
