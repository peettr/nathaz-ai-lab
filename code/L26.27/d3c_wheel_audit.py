import glob, zipfile, re, json, pathlib, hashlib
root=pathlib.Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1/stage_D3c')
rows=[]
patterns={'network':rb'\b(requests|urllib|socket|https?://|subprocess)\b','credential':rb'(?i)(\.ssh|\.aws|credentials|token|api[_-]?key)','delete':rb'\b(rmtree|unlink|remove|rm -rf)\b','privilege':rb'\b(sudo|setuid|chmod 777)\b','obfuscation':rb'\b(eval|exec|base64\.b64decode)\b'}
for p in root.joinpath('wheels').glob('*.whl'):
 with zipfile.ZipFile(p) as z:
  meta=z.read(next(x for x in z.namelist() if x.endswith('.dist-info/METADATA'))).decode(errors='replace')
  hits={k:[] for k in patterns}
  for name in z.namelist():
   if not name.endswith(('.py','.pth','.sh')):continue
   data=z.read(name)
   for key,pattern in patterns.items():
    if re.search(pattern,data):hits[key].append(name)
  rows.append(dict(wheel=p.name,sha256=hashlib.file_digest(p.open('rb'),'sha256').hexdigest(),license=[x for x in meta.splitlines() if x.startswith('License-')][:3],script_hits=hits,entrypoints=[n for n in z.namelist() if n.endswith(('.pth','entry_points.txt'))]))
print(json.dumps(rows,indent=2,ensure_ascii=False))
