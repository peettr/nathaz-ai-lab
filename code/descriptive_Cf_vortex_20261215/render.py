from paraview.simple import *
from pathlib import Path as P
import os
arm=os.environ['ARM'];root=P(arm);end=float((root/'time.txt').read_text())
reader=OpenFOAMReader(FileName=str((root/'case.foam').resolve()));reader.MeshRegions=['internalMesh'];reader.CellArrays=['U'];reader.UpdatePipelineInformation();times=list(reader.TimestepValues);print(arm,times,flush=True);assert abs(times[-1]-end)<1e-8
view=GetActiveViewOrCreate('RenderView');view.ViewTime=times[-1];view.ViewSize=[1600,1060];view.UseColorPaletteForBackground=0;view.Background=[1,1,1];view.OrientationAxesVisibility=0
reader.UpdatePipeline(times[-1]);n=reader.GetDataInformation().GetNumberOfCells();print('CELLS',n);assert n=={'A':(2209280 if arm in ('A1','A2') else 1104640),'C':840200}[arm[0]]
g=Gradient(Input=reader);g.ScalarArray=['CELLS','U'];g.ComputeQCriterion=1;g.QCriterionArrayName='Qstar';g.ComputeVorticity=1;g.VorticityArrayName='omega';g.UpdatePipeline(times[-1]);print(g.CellData.keys(),flush=True)
p=CellDatatoPointData(Input=g);p.UpdatePipeline(times[-1]);c=Contour(Input=p);c.ContourBy=['POINTS','Qstar'];c.Isosurfaces=[5.];c.UpdatePipeline(times[-1]);print('Q=5',c.GetDataInformation().GetNumberOfCells(),flush=True);assert c.GetDataInformation().GetNumberOfCells()>0
box=Box(XLength=1,YLength=1,ZLength=4,Center=[0,0,2]);b=Show(box,view);ColorBy(b,None);b.DiffuseColor=[.22,.27,.33];b.AmbientColor=[.22,.27,.33];b.Representation='Surface With Edges';b.EdgeColor=[.1,.14,.18]
for tag,comp in [('Q','X'),('slice','Z')]:
 if tag=='Q':
  obj=Clip(Input=c);obj.ClipType='Box';obj.ClipType.Position=[-1,-2.25,-.01];obj.ClipType.Length=[7,4.5,4.02];obj.Invert=1
  pos=[-1,-12,10];focus=[2.45,0,2];up=[0,0,1];scale=3.35
 else:
  Hide(box,view);obj=Slice(Input=p);obj.SliceType='Plane';obj.SliceType.Origin=[0,0,2];obj.SliceType.Normal=[0,0,1];pos=[2.5,0,15];focus=[2.5,0,2];up=[0,1,0];scale=2.32
 obj.UpdatePipeline(times[-1]);assert obj.GetDataInformation().GetNumberOfCells()>0
 rep=Show(obj,view);rep.Representation='Surface';ColorBy(rep,('POINTS','omega',comp));lut=GetColorTransferFunction('omega');lut.AutomaticRescaleRangeMode='Never';lut.ColorSpace='RGB';lut.RGBPoints=[-12,.08,.26,.68,0,.94,.95,.96,12,.78,.08,.08];lut.RescaleTransferFunction(-12,12);rep.SetScalarBarVisibility(view,False)
 if tag=='slice':rep.Lighting=0
 view.CameraParallelProjection=1;view.CameraPosition=pos;view.CameraFocalPoint=focus;view.CameraViewUp=up;view.CameraParallelScale=scale
 Render(view);view.CameraPosition=pos;view.CameraFocalPoint=focus;view.CameraViewUp=up;view.CameraParallelScale=scale;SaveScreenshot(arm+'_'+tag+'.png',view,ImageResolution=[1600,1060]);Hide(obj,view)
