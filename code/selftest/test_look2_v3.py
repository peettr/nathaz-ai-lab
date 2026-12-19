import sys, json, io, hashlib, tarfile, tempfile, unittest, subprocess
from pathlib import Path
import numpy as np
from scipy.stats import t
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import read_look1_v2 as old
r=__import__(sys.argv.pop(1))
class Tests(unittest.TestCase):
    def test_alpha(self):
        plan=r.load_plan()
        for nu in (8.25,58):
            c=r.critical(plan,nu)
            self.assertAlmostEqual(c,t.ppf(1-.04/80,nu)); print('alpha=.04 M=40',nu,c)
    def test_codes(self):
        for want,d,s,a,b,e in [('0',1,0,1,1,.1),('1a',1,.01,1,1,.1),('1b',.1,.01,.1,.1,.1),('2',.05,.01,.05,.05,.1),('3',.01,.01,.01,.01,.1),('4',.1,.01,-.1,.1,.1),('5',.02,.01,.02,.02,.03)]:
            got=r.verdict('CD',d,s,4,a,b,e,False)
            final=r.resolve_code('待二读',got)
            self.assertEqual((got,final),(want,want)); print('PASS CD c=4 D,s,front,back,E',d,s,a,b,e,'expected,T2,final',want,got,final)
            for prior in ('1a','1b'): self.assertEqual(r.resolve_code(prior,got),prior)
        print('PASS both T1 overrides x 7 codes')
    def test_pair(self):
        with tempfile.TemporaryDirectory() as d:
            tmp=Path(d); conf=dict(kind='synthetic-fixture',run='A1',ref='A0',arms={})
            def entry(p): return dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            first=tmp/'first.json'; first.write_text(json.dumps(dict(kind=conf['kind'],comparison='A1-A0',metrics={k:dict(raw_code=c,look1=old.look1_label(c)) for k,c in zip(r.METRICS,['1a','1b','5','3','0'])})))
            conf['look1']=entry(first); rng=np.random.default_rng(690)
            for name,n,cut,R in [('A1',75,30,2),('A0',50,20,3)]:
                cfg=conf['arms'][name]=dict(st_ref=2,start=0,replicas=[])
                for j in range(1,R+1):
                    parts=[]; cfg['replicas'].append(dict(r=j,segments=parts))
                    for lo,hi in [(0,cut/2),(cut/2,n/2)]:
                        path=tmp/f'{name}-{j}-{lo}.tar'; x=np.linspace(lo,hi,round((hi-lo)/.025)+1)
                        lift=np.sin(2*np.pi*2.013*x) if name=='A1' else rng.normal(size=len(x))
                        drag=1+(j-1)*.2*(name=='A1')+.01*rng.normal(size=len(x))
                        text='# Time Cd Cl\n'+''.join(f'{u} {a} {b}\n' for u,a,b in zip(x,drag,lift))
                        with tarfile.open(path,'w') as tf:
                            for key,txt in [('forceCoeffs1/coefficient.dat',text),('sideCpV12a/p',''.join(str(u)+' 1'*160+'\n' for u in x)),('shearU/U',''.join(str(u)+' (1 0 0)'*200+'\n' for u in x))]:
                                obj,f=key.split('/'); data=txt.encode(); m=tarfile.TarInfo(f'postProcessing/{obj}/{lo}/{f}');m.size=len(data);tf.addfile(m,io.BytesIO(data))
                        parts.append(entry(path))
            arg=tmp/'manifest.json';arg.write_text(json.dumps(conf));out=tmp/'second'
            subprocess.run([sys.executable,'-B',str(root/'read_look2_v3.py'),str(arg),str(out)],check=True)
            doc=json.loads(out.with_suffix('.json').read_text());md=out.with_suffix('.md').read_text()
            rows=doc['metrics']; cd=rows['CD']; diag=doc['independence']
            self.assertTrue(diag['A1']['fallback_r1']);self.assertFalse(diag['A0']['fallback_r1']); self.assertEqual(len(diag['A0']['pairs']),3)
            self.assertEqual(cd['valid_blocks'],[[30,15,7],[60,30,15]])
            self.assertAlmostEqual(cd['c'],t.ppf(1-.04/80,cd['nu']))
            self.assertAlmostEqual(cd['all_replicas']['D']-cd['D'],.1,delta=.003)
            self.assertIn('事后、非确认、不进判词',md)
            self.assertEqual(rows['CLrms']['final'],'1a');self.assertEqual(cd['final'],'1b');self.assertNotEqual(cd['look2'],'1b')
            print('PASS R2/R3 noninteger 75.4875 oscillations; blocks',cd['valid_blocks'],'nu,c',cd['nu'],cd['c'],'D vs descriptive',cd['D'],cd['all_replicas']['D']);print(md)
            for name in ('A0',):
                arm=conf['arms'][name]; arm['replicas'][1]['segments']=arm['replicas'][0]['segments']
                o,dg,_=r.arm(name,arm,True);self.assertTrue(dg['fallback_r1']);self.assertEqual(o['CD']['k'],10); print('PASS R3 correlated k=10')
            with self.assertRaises(ValueError): r.join_series([np.array([[0.,1],[1,1]]),np.array([[.5,1],[2,1]])])
            with self.assertRaises(ValueError): r.compare(dict(conf,kind='production'))
if __name__=='__main__':unittest.main(verbosity=2)
