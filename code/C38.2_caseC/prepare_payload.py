#!/usr/bin/env python3
"""Prepare immutable Case C upload payload in a fresh root; input is read only."""
import hashlib,json,pathlib,shutil,sys,tarfile
R=pathlib.Path(__file__).resolve().parent.parent
SRC=pathlib.Path('./38_Collaborative_Research_Lab/06_Work/C38.2/data_caseC_derived')
SOURCE=R/'caseA_r9_2m_tacc_v2/stage/source_dd438c1.tar.gz'
PARTS=R/'C38.2_caseD_bg/CaseD_retry9_20261115_0756/source_parts'

def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()

def run(root):
 root=pathlib.Path(root);root.mkdir(parents=True,exist_ok=False)
 payload=root/'payload';payload.mkdir()
 manifest=json.loads((SRC/'SHA256.json').read_text())
 assert sha(SRC/'SHA256.json')=='35bc7bd6f31d7f0e116184097f104dbb52ca74a9da857c54c1ab4b899d683653'
 assert len(manifest)==15 and all(sha(SRC/name)==digest for name,digest in manifest.items())
 stage=json.loads((R/'C38.2_caseC/STAGING.json').read_text())
 for label in ('0D','1D','2D'):
  for name,src in [(f'caseC_{label}.tar.gz',R/'C38.2_caseC'/f'caseC_{label}.tar.gz'),
                   (f'caseC_{label}_points.csv',SRC/f'caseC_{label}_points.csv')]:
   shutil.copyfile(src,payload/name)
  assert sha(payload/f'caseC_{label}.tar.gz')==stage['cases'][label]['tar_sha256']
  assert sha(payload/f'caseC_{label}_points.csv')==stage['cases'][label]['points_sha256']
 for name in ('STAGING.json','stub_solver.py'):
  shutil.copyfile(R/'C38.2_caseC'/name,payload/name)
 assert sha(SOURCE)=='88ac44d3005dde28267a18f40fe6d5f5071105719ead40ca12509a5c492204d0'
 parts=sorted(PARTS.glob('part_*'));assert len(parts)==13
 assert sum(p.stat().st_size for p in parts)==SOURCE.stat().st_size
 for part in parts:shutil.copyfile(part,payload/part.name)
 hashes={}
 with tarfile.open(SOURCE) as t:
  for member in t:
   if member.isfile():
    assert '..' not in pathlib.PurePosixPath(member.name).parts
    f=t.extractfile(member);h=hashlib.sha256()
    for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    hashes[member.name]=h.hexdigest()
 assert len(hashes)>100 and hashes['core/cfd_core/FluidX3D/src/setup.cpp']=='d5641072b1e4c3b9ea3ed85a0109b850e7022c90ff30e8844dd80edbb4ed7829'
 (payload/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
 for name in ('extract_caseC.py','patch_scalar_mean.py','controller_caseC.py',
              'launch_caseC.py','check_caseC.py','probe_gpu.py'):
  shutil.copyfile(R/'C38.2_caseC'/name,root/name)
 shutil.copyfile(R/'C38.2_caseD_bg/BG_3H_v4_20261115_1050/v4_alignment.py',root/'v4_alignment.py')
 shutil.copyfile(R/'C38.2_caseC/remote_caseC.py',root/'remote_caseC.py')
 summary={str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
 (root/'upload_sha256.json').write_text(json.dumps(summary,indent=2))
 print('INPUT_SHA_15_OF_15_PASS; PAYLOAD',root,'files',len(summary),'parts',len(parts))
if __name__=='__main__':
 assert len(sys.argv)==2;run(sys.argv[1])
