import hashlib, io, json, math, subprocess, sys, tarfile, tempfile, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import read_look1_v2 as r

class Test(unittest.TestCase):
    def test_verdicts(self):
        table=[('0',1,0,1,1,0.1),('1a',1,.01,1,1,.1),('1b',.1,.01,.1,.1,.1),('2',.05,.01,.05,.05,.1),('3',.01,.01,.01,.01,.1),('4',.1,.01,-.1,.1,.1),('5',.02,.01,.02,.02,.03)]
        for code,d,s,a,b,e in table:
            actual=r.verdict('CD',d,s,4,a,b,e,False)
            self.assertEqual(actual,code)
            self.assertEqual(r.look1_label(actual),code if code in ('1a','1b') else '待二读')
            print('BRANCH',code,actual,r.look1_label(actual))
        self.assertEqual(r.verdict('St',.05,.01,4,.05,.05,.1,False),'5')
        self.assertEqual(r.verdict('CD',1,.01,4,1,1,.1,True),'0')
        self.assertEqual(r.verdict('CD',1,.01,4,0,1,.1,False),'4')
    def test_noise(self):
        self.assertAlmostEqual(r.block_se([1,2,3]),1/math.sqrt(3))
        self.assertIsNone(r.slope([0,1,2]))
        self.assertGreater(r.slope([1,2,4]),0)
        self.assertLess(r.slope([4,2,1]),0)
        p=r.load_plan(); s,nu=p['welch'](.02,12,1.1*.03,6)
        self.assertAlmostEqual(s*s,.02**2+1.21*.03**2)
        self.assertGreater(r.critical(p,nu),r.critical(p,22))
    def test_synthetic_tars(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root/'selftest') as tmp:
            tmp=Path(tmp); manifest={'kind':'synthetic-fixture','run':'C2','ref':'C1','arms':{}}
            x=np.arange(0,240.001,.04); rng=np.random.default_rng(707)
            for arm,offset in [('C1',0),('C2',.1)]:
                paths=[]
                for i in (1,2):
                    p=tmp/f'{arm}-{i}.tar'; paths.append({'r':i,'path':str(p),'sha256':None})
                    phase=2*np.pi*x/8; lift=np.sin(phase)+.12*np.sin(3.41*phase); drag=1+offset+np.repeat(rng.normal(0,.012,601),10)[:len(x)]
                    pressure=np.sin(phase); vel=np.sin(phase+.1)
                    rows=[('forceCoeffs1','coefficient.dat','# Time Cd Cs Cl\n'+''.join(f'{t:.2f} {d:.12g} 0 {l:.12g}\n' for t,d,l in zip(x,drag,lift))),('sideCpV12a','p',''.join(f'{t:.2f}'+f' {v:.9g}'*160+'\n' for t,v in zip(x,pressure))),('shearU','U',''.join(f'{t:.2f}'+(f' ({v:.9g} {-v:.9g} 0)'*50+f' ({v:.9g} {v:.9g} 0)'*50)*2+'\n' for t,v in zip(x,vel)))]
                    with tarfile.open(p,'w') as tf:
                        for obj,name,text in rows:
                            data=text.encode(); m=tarfile.TarInfo(f'postProcessing/{obj}/0/{name}'); m.size=len(data); tf.addfile(m,io.BytesIO(data))
                    paths[-1]['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
                manifest['arms'][arm]={'st_ref':.125,'start':0,'replicas':paths}
            conf=tmp/'input.json'; conf.write_text(json.dumps(manifest)); out=tmp/'result'
            subprocess.run([sys.executable,'-B',str(root/'read_look1_v2.py'),str(conf),str(out)],check=True)
            report=json.loads(out.with_suffix('.json').read_text()); self.assertTrue(out.with_suffix('.md').is_file())
            self.assertEqual(set(report['metrics']),{'CLrms','CD','St','Cp_rms','tau_SL'})
            self.assertAlmostEqual(report['metrics']['CD']['D'],.1,places=2)
            self.assertAlmostEqual(report['metrics']['St']['run'],.125,places=3)
            self.assertAlmostEqual(report['metrics']['Cp_rms']['run'],math.sqrt(2),places=3)
            self.assertAlmostEqual(report['metrics']['tau_SL']['run'],.5,places=3)
            self.assertEqual(report['metrics']['CD']['k'],[6,6]); self.assertGreater(report['independence']['C1']['rho_max'],.99)
            print('END_TO_END',report['metrics']['CD']['D'],report['metrics']['St']['run'], report['metrics']['CD']['k'],report['independence']['C1']['rho_max'])
            manifest['kind']='production'; manifest['arms']['C1']['replicas'][0]['path']='/nonexistent/read1.tar'; conf.write_text(json.dumps(manifest))
            p=subprocess.run([sys.executable,'-B',str(root/'read_look1_v2.py'),str(conf),str(tmp/'blocked')],capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0); self.assertIn('PRODUCTION HOLD',p.stderr)

if __name__=='__main__': unittest.main(verbosity=2)
