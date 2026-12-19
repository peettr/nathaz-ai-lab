from math import sin
with open('synthetic.vti','x') as f:
 print('<VTKFile type="ImageData" version="0.1" byte_order="LittleEndian"><ImageData WholeExtent="0 70 0 40 0 40" Origin="-1 -2 0" Spacing="0.1 0.1 0.1"><Piece Extent="0 70 0 40 0 40"><PointData/><CellData Vectors="U"><DataArray type="Float64" Name="U" NumberOfComponents="3" format="ascii">',file=f)
 for k in range(40):
  for j in range(40):
   for i in range(70):
    x,y,z=i*.1-.95,j*.1-1.95,k*.1+.05
    print(-5*sin(2*y),5*sin(2*x)-5*sin(2*z),5*sin(2*y),file=f)
 print('</DataArray></CellData></Piece></ImageData></VTKFile>',file=f)
