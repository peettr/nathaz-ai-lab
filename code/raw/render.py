import builtins, traceback
from paraview.simple import (XMLImageDataReader, OpenFOAMReader, GetActiveViewOrCreate,
 Gradient, ProgrammableFilter, CellDatatoPointData, Contour, Clip, Show, ColorBy,
 GetColorTransferFunction, Render, SaveScreenshot, Hide)
def diagnostic(label, action):
 try: print(label,action(),flush=True)
 except Exception: print('WARN',label,traceback.format_exc(),flush=True)
from pathlib import Path as P
import os
import hashlib,shutil,time
arm=os.environ['ARM']
if arm=='SYN':
 reader=XMLImageDataReader(FileName=[str(P('synthetic.vti').resolve())]);times=[0.0]
else:
 assert arm in ('C1','C2','A1','A2','A3','A4')
 root=P(arm);end=float((root/'time.txt').read_text())
 reader=OpenFOAMReader(FileName=str((root/'case.foam').resolve()));reader.MeshRegions=['internalMesh'];reader.CellArrays=['U'];reader.UpdatePipelineInformation();times=list(reader.TimestepValues);print(arm,times,flush=True);assert builtins.abs(times[-1]-end)<1e-8
view=GetActiveViewOrCreate('RenderView');view.ViewTime=times[-1];view.ViewSize=[1600,1060];view.UseColorPaletteForBackground=0;view.Background=[1,1,1];view.OrientationAxesVisibility=0
reader.UpdatePipeline(times[-1]);n=reader.GetDataInformation().GetNumberOfCells();print('CELLS',n);assert n== (112000 if arm=='SYN' else {'A':(2209280 if arm in ('A1','A2') else 1104640),'C':840200}[arm[0]])
g=Gradient(Input=reader);g.ScalarArray=['CELLS','U'];g.ResultArrayName='GradU';g.ComputeGradient=1;g.ComputeQCriterion=0;g.QCriterionArrayName='Qstar';g.ComputeVorticity=1;g.VorticityArrayName='omega';g.UpdatePipeline(times[-1]);diagnostic('ARRAYS',lambda:g.CellData.keys())
import paraview.simple as ps
diagnostic('LIUTEX',lambda:[k for k in dir(ps) if 'liutex' in k.lower() or 'rortex' in k.lower()])
h=ProgrammableFilter(Input=g)
h.Script="""
from vtkmodules.util.numpy_support import vtk_to_numpy,numpy_to_vtk
import numpy as np
src=self.GetInputDataObject(0,0);dst=self.GetOutputDataObject(0);dst.ShallowCopy(src)
def calc(b):
 if b is None or b.GetNumberOfCells()==0:return
 G=vtk_to_numpy(b.GetCellData().GetArray('GradU')).reshape(-1,3,3)
 vals=np.empty(len(G))
 for i in range(0,len(G),100000):
  A=G[i:i+100000].astype(float);B=A@A
  vals[i:i+len(A)]=np.linalg.eigvalsh((B+B.transpose(0,2,1))/2)[:,1]
 z=numpy_to_vtk(vals,deep=True);z.SetName('L2');b.GetCellData().AddArray(z)
if src.IsA('vtkCompositeDataSet'):
 it=src.NewIterator();it.InitTraversal()
 while not it.IsDoneWithTraversal():
  u=it.GetCurrentDataObject();b=u.NewInstance();b.ShallowCopy(u);calc(b);dst.SetDataSet(it,b);it.GoToNextItem()
else:calc(dst)
"""
h.UpdatePipeline(times[-1]);assert 'L2' in h.CellData.keys()
p=CellDatatoPointData(Input=h);p.UpdatePipeline(times[-1]);c=Contour(Input=p);c.ContourBy=['POINTS','L2']
tags=['top2','near2','top5','near5']
# Serial worker.sh order; each arm starts a fresh pvbatch process.
done=0 if arm=='SYN' else ('C1','C2','A1','A2','A3','A4').index(arm)*len(tags)
for tag in tags:
 comp='X';c.Isosurfaces=[-float(tag[-1])];c.UpdatePipeline(times[-1]);obj=Clip(Input=c);obj.ClipType='Box';obj.Invert=1
 if tag.startswith('top'):
  obj.ClipType.Position=[.75,0,-.01];obj.ClipType.Length=[7,2,4.02];pos=[4.25,16,2];focus=[4.25,0,2];up=[0,0,-1];scale=2.45
 else:
  obj.ClipType.Position=[1,-2,-.01];obj.ClipType.Length=[3,4,4.02];pos=[-3,15,12];focus=[2.5,0,2];up=[0,0,-1];scale=3.1
 obj.UpdatePipeline(times[-1]);diagnostic(tag,lambda:obj.GetDataInformation().GetBounds())
 L=4 if comp=='X' else 12
 rep=Show(obj,view);rep.Representation='Surface';ColorBy(rep,('POINTS','omega',comp));lut=GetColorTransferFunction('omega');lut.AutomaticRescaleRangeMode='Never';lut.ColorSpace='RGB';lut.RGBPoints=[-L,.03,.22,.68,0,.91,.92,.94,L,.78,.04,.08];lut.RescaleTransferFunction(-L,L);rep.SetScalarBarVisibility(view,False)
 rep.Ambient=.77 if comp=='X' else 1.;rep.Diffuse=1.-rep.Ambient;rep.Specular=0.
 view.CameraParallelProjection=1;view.CameraPosition=pos;view.CameraFocalPoint=focus;view.CameraViewUp=up;view.CameraParallelScale=scale
 Render(view);view.CameraPosition=pos;view.CameraFocalPoint=focus;view.CameraViewUp=up;view.CameraParallelScale=scale
 name=arm+'_'+tag+'.png'
 assert not P(name).exists()
 SaveScreenshot(name,view,ImageResolution=[1600,1060])
 try:
  data=P(name).read_bytes()
  assert data.startswith(bytes.fromhex('89504e470d0a1a0a')) and data[-8:-4]==b'IEND'
  dest=P(os.environ['PUBLISH'])
  assert dest==(P.cwd()/'published' if arm=='SYN' else P("/groups/kareem/[用户]/R50_1_hairpin_v3_ae469e73"))
  assert time.time()<float(os.environ['UNTIL']) and shutil.disk_usage(dest).free>=int(os.environ['FLOOR'])+len(data)
  assert builtins.sum(x.stat().st_size for x in dest.glob('*.png'))+len(data)<=int(os.environ['PNG_CAP'])
  with (dest/name).open('xb') as f:
   f.write(data);f.flush();os.fsync(f.fileno())
 except Exception:
  print('PUBLISH ERROR',name,traceback.format_exc(),flush=True)
  raise
 done+=1
 print('DONE',done,flush=True)
 try:
  with (dest/'progress.log').open('a') as f:print('DONE',done,file=f,flush=True)
 except Exception: print('WARN progress',name,traceback.format_exc(),flush=True)
 try:
  assert (dest/name).read_bytes()==data
  print('SAVED',name,hashlib.sha256(data).hexdigest(),flush=True)
 except Exception: print('WARN verify',name,traceback.format_exc(),flush=True)
 Hide(obj,view)
