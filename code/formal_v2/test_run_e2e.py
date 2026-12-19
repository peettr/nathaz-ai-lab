"""End-to-end plumbing test (written before run()): N10 driver files, first 20 evaluation cells; reference = the GFS 24 h file itself
(identity), soundings = driver columns placed at two cells. Expected: GFS-24h D=0 for every param; point error 0 for GFS-24h;
censoring counted; no real reference, no real sounding."""
import sys,json,pathlib,unittest,datetime as dt
H=pathlib.Path(__file__).resolve().parent;sys.path[:0]=[str(H),str(H.parent/'impl')]
import numpy as np,runner_formal as R
G=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/drivers_N10_v1')
EV={'N10':dict(cohort='main',lat=40.2063,lon=-100.597,anchor='2024-05-04T00:40:00',t0={'24h':'2024-05-03T00:00:00','48h':'2024-05-02T00:00:00','72h':'2024-05-01T00:00:00'},root=str(G))}
REP=sorted(G.glob('ops_*/WPS_*_REPORT.json'))
class E2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f=G/'GFS/2024050300/FILE:2024-05-04_00';F,g=R.read_wps(f);m=R.eval_mask(F,g,40.2063,-100.597)
        cols=R.columns_from_wps(F,m,limit=20);cells=[c['cell'] for c in cols[:2]]
        def ref(ev,grid,mask): return cols
        def snd(ev,grid,mask):
            la,lo=R.latlon(grid);out=[]
            for (j,i) in cells:
                p=np.array(R.LEV,float)*100;gg=lambda k:np.array([F[(k,int(x))][j,i] for x in p]);zs=F[('SOILHGT',200100)][j,i]
                out.append(dict(station=f'fake{j}_{i}',lat=float(la[j]),lon=float(lo[i]),col=dict(p=p,z=gg('GHT'),t=gg('TT'),q=gg('SPECHUMD'),u=gg('UU'),v=gg('VV'),ps=R.E.surface_pressure(p,gg('GHT'),zs),zs=zs,u10=F[('UU',200100)][j,i],v10=F[('VV',200100)][j,i])))
            return out
        e90={p:dict(e90a=1e-9,e90r=1e-9,verdict='可用') for p in R.PARAMS}
        cls.r=R.run(dict(events=EV,reports={'N10':REP},ref=ref,snd=snd,e90=e90,limit=20,sounding_mode='column'))
    def test_identity_D_zero(self):
        for p in R.PARAMS:
            d=self.r['events']['N10']['GFS']['24h']['D'][p];self.assertTrue(d==0 or str(d).startswith('不判'),(p,d))
    def test_point_error_zero(self):
        for p in R.PARAMS:
            e=self.r['events']['N10']['GFS']['24h']['point_err'][p];self.assertTrue(e is None or e==0,(p,e))
    def test_all_six_files_ok(self):
        for a in('AI','GFS'):
            for L in('24h','48h','72h'): self.assertEqual(self.r['events']['N10'][a][L]['status'],'ok')
    def test_votes_present_and_small_n(self):
        self.assertEqual(self.r['votes']['main']['H1']['GFS MLCAPE']['verdict'],'不判')
    def test_sha_mismatch_censors(self):
        r=R.run(dict(events=EV,reports={'N10':[]},ref=lambda *a:None,snd=lambda *a:[],e90={p:dict(e90a=1,e90r=1,verdict='可用') for p in R.PARAMS},limit=2,sounding_mode='column'))
        self.assertEqual(r['events']['N10']['AI']['24h']['status'],'删失:文件不符');self.assertEqual(r['censor_counts']['main']['删失:文件不符'],6)
if __name__=='__main__': unittest.main(verbosity=2)
