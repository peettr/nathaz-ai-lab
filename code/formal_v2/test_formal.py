"""Unit tests written before rap_adapter.py / runner_formal.py (11-30). Synthetic data only, plus one read-only real WPS file."""
import sys,math,json,pathlib,unittest,datetime as dt,hashlib
import numpy as np
H=pathlib.Path(__file__).resolve().parent;sys.path[:0]=[str(H),str(H.parent/'impl')]
import rap_adapter as A, runner_formal as R
class LCC(unittest.TestCase):
    P=A.GRID130
    def test_corner_is_origin(self):
        i,j=A.ll_to_ij(self.P['la1'],self.P['lo1'],self.P);self.assertAlmostEqual(i,0,6);self.assertAlmostEqual(j,0,6)
    def test_round_trip(self):
        for la,lo in((30,-100),(45,-80),(20,-120),(50,-70)):
            i,j=A.ll_to_ij(la,lo,self.P);b,c=A.ij_to_ll(i,j,self.P);self.assertAlmostEqual(b,la,6);self.assertAlmostEqual(c,lo,6)
    def test_grid_spacing_true_at_25N(self):
        i,j=A.ll_to_ij(25.,-95.,self.P);a=A.ij_to_ll(i,j,self.P);b=A.ij_to_ll(i+1,j,self.P)
        d=A.gcdist(a[0],a[1],b[0],b[1]);self.assertAlmostEqual(d/self.P['dx'],1,4)
class Rotation(unittest.TestCase):
    def test_no_rotation_on_central_meridian(self):
        u,v=A.grid_to_earth(np.array(3.),np.array(4.),np.array(-95.),A.GRID130);self.assertAlmostEqual(float(u),3,9);self.assertAlmostEqual(float(v),4,9)
    def test_against_finite_difference(self):
        P=A.GRID130
        for la,lo in((40,-75),(35,-115),(48,-100)):
            i,j=A.ll_to_ij(la,lo,P);n=A.ij_to_ll(i,j+1e-3,P)     # grid +y direction in earth frame
            east=(n[1]-lo)*math.cos(math.radians(la));north=n[0]-la;m=math.hypot(east,north)
            u,v=A.grid_to_earth(np.array(0.),np.array(1.),np.array(lo),P)   # unit grid-y wind
            self.assertAlmostEqual(float(u),east/m,4);self.assertAlmostEqual(float(v),north/m,4)
class Regrid(unittest.TestCase):
    def setUp(self):
        self.P=dict(A.GRID130,nx=120,ny=100,la1=30.,lo1=-105.)  # run 2: run-1 domain did not cover the targets
        self.tlat=np.arange(33,38,.25);self.tlon=np.arange(-101,-95,.25)
    def test_constant(self):
        f=np.full((self.P['ny'],self.P['nx']),7.);o,cov=A.conservative(f,self.P,self.tlat,self.tlon,sub=6)
        self.assertTrue(np.allclose(o,7));self.assertTrue((cov>.8).all())
    def test_linear_in_lat(self):
        i,j=np.meshgrid(np.arange(self.P['nx']),np.arange(self.P['ny']));la,lo=A.ij_to_ll(i,j,self.P);f=2*la+1
        o,cov=A.conservative(f,self.P,self.tlat,self.tlon,sub=8);want=2*self.tlat[:,None]+1+0*self.tlon
        self.assertLess(np.max(np.abs(o-want)),.06)
    def test_uncovered_is_nan(self):
        f=np.ones((self.P['ny'],self.P['nx']));o,cov=A.conservative(f,self.P,np.array([60.]),np.array([-50.]),sub=4);self.assertTrue(np.isnan(o).all())
    def test_rh_to_q(self):
        q=A.rh_to_q(np.array(50.),np.array(300.),np.array(9e4));e=.5*611.2*math.exp(17.67*26.85/(300-29.65));r=.622*e/(9e4-e)
        self.assertAlmostEqual(float(q),r/(1+r),12)
class Times(unittest.TestCase):
    def test_V(self):
        self.assertEqual(R.validation_time('2024-06-15T20:40:00'),dt.datetime(2024,6,15,12))
        self.assertEqual(R.validation_time('2024-05-04T00:00:00'),dt.datetime(2024,5,4,0))
        self.assertEqual(R.validation_time('2024-05-04T00:40:00'),dt.datetime(2024,5,4,0))
    def test_lead_censor(self):
        self.assertEqual(R.lead_status(dt.datetime(2024,5,4),'2024-05-03T00:00:00'),(24.,'ok'))
        self.assertEqual(R.lead_status(dt.datetime(2024,5,4),'2024-05-03T21:00:00'),(3.,'删失:与初值相同'))
class Distortion(unittest.TestCase):
    def test_D(self):
        self.assertAlmostEqual(R.distortion(120.,100.,'SRH01'),.2);self.assertAlmostEqual(R.distortion(-60.,-100.,'SRH03'),.4)
        self.assertEqual(R.distortion(50.,-20.,'SRH01'),'不判:参照近零');self.assertEqual(R.distortion(500.,99.,'MLCAPE'),'不判:参照近零')
        self.assertEqual(R.distortion(5.,4.99,'SHEAR06'),'不判:参照近零');self.assertAlmostEqual(R.distortion(6.,5.,'SHEAR06'),.2)
class Votes(unittest.TestCase):
    E=dict(MLCAPE=.2)
    def test_h1_resolution(self):
        # events: |D72-D24| = .3 (counted, up), .1 (unresolved), .25 (up), -.4 (down), .5 (up) -> n=4, up=3 >= ceil(8/3)=3, median(.3,.25,-.4,.5)=.275>0
        d={'a':(.1,.4),'b':(.2,.3),'c':(0,.25),'d':(.6,.2),'e':(.1,.6)}
        o=R.h1(d,.2);self.assertEqual(o['unresolved'],1);self.assertEqual(o['n'],4);self.assertEqual(o['verdict'],'符合预期')
    def test_h1_small_n(self):
        o=R.h1({'a':(.1,.4),'b':(.2,.25),'c':(.3,.31)},.2);self.assertEqual(o['n'],1);self.assertEqual(o['verdict'],'不判')
    def test_h1_not(self):
        o=R.h1({'a':(.5,.1),'b':(.6,.1),'c':(.7,.2),'d':(.1,.5)},.2);self.assertEqual(o['verdict'],'不符合预期')
    def test_h2_point(self):
        # AI-GFS median abs errors: 30 (>), 5 (unresolved, < e90a 10), 20 (>), -15 (<)  -> n=3, bigger 2 >= ceil(2)=2
        o=R.h2({'a':(40,10),'b':(12,7),'c':(25,5),'d':(5,20)},10.,'探空点误差');self.assertEqual(o['unresolved'],1);self.assertEqual(o['verdict'],'AI 较大')
    def test_h2_D_bias_flag(self):
        o=R.h2({'a':(.5,.1),'b':(.6,.1),'c':(.7,.2)},.2,'极值失真 D');self.assertEqual(o['verdict'],'AI 较大');self.assertEqual(o['reference_bias'],'参照偏向 GFS 组')
class Driver(unittest.TestCase):
    F=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/drivers_N10_v1/GFS/2024050300/FILE:2024-05-04_00')
    def test_read_and_mask(self):
        f,g=R.read_wps(self.F);self.assertEqual(len([k for k in f if k[0]=='GHT']),31)
        m=R.eval_mask(f,g,40.2063,-100.597);self.assertEqual(int(m.sum()),1242)
    def test_sha_check(self):
        rep=self.F.parents[2]/'ops_N10_24h_GFS_b2/WPS_2024050300_GFS_REPORT.json'
        self.assertEqual(R.check_sha(self.F,[rep]),'ok')
        self.assertEqual(R.check_sha(self.F,[]),'删失:文件不符')
    def test_identity_reference_gives_zero_D(self):
        f,g=R.read_wps(self.F);m=R.eval_mask(f,g,40.2063,-100.597);c=R.columns_from_wps(f,m,limit=40)
        ref=R.columns_from_wps(f,m,limit=40)
        for p in R.PARAMS:
            x=R.x99(c,p);y=R.x99(ref,p);self.assertEqual(x,y)
if __name__=='__main__': unittest.main(verbosity=2)
