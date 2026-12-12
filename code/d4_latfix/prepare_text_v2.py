"""D4 coordinate correction: use native WB NetCDF lat/lon, retain D2 summary logic.
Only t and t-6 are read as fields. Coordinates are static geometry, never future data.
"""
import importlib.util, pathlib, sys, zipfile, io, json
import numpy as np
import netCDF4

HERE=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('d2_original_prepare', HERE/'prepare_text.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
PROMPT=old.PROMPT
FIELDS=old.FIELDS
load_pair=old.load_pair
templ=old.templ
summary=old.summary

def coordinates(root, training_lat=None):
    """Read source coordinate variables, assert training layout, configure D2 logic."""
    archive=pathlib.Path(root)/'geopotential_500_5.625deg.zip'
    with zipfile.ZipFile(archive) as z:
        names=[n for n in z.namelist() if n.endswith('z_1979_5.625deg.nc') or n.endswith('geopotential_500_1979_5.625deg.nc')]
        if len(names)!=1:
            names=[n for n in z.namelist() if n.endswith('_1979_5.625deg.nc')]
        assert len(names)==1,names
        nc=netCDF4.Dataset('inmemory',memory=z.read(names[0]))
        lat=np.asarray(nc.variables['lat'][:],dtype=np.float32)
        lon=np.asarray(nc.variables['lon'][:],dtype=np.float32)
        nc.close()
    assert lat.shape==(32,) and lon.shape==(64,)
    assert np.all(np.diff(lat)>0),'latitude must increase south-to-north'
    assert np.all(np.diff(lon)>0),'longitude must increase'
    north=int(np.searchsorted(lat,0,side='right'))
    assert 0<north<32 and np.all(lat[:north]<=0) and np.all(lat[north:]>0)
    with netCDF4.Dataset(str(pathlib.Path(root)/'constants_5.625deg.nc')) as nc:
        training_lat=np.asarray(nc.variables['lat'][:],dtype=np.float32)
    assert np.array_equal(lat,np.asarray(training_lat,dtype=np.float32)),'text/train latitude disagreement'
    original=old.REGIONS.copy()
    old.REGIONS={
      'north_west':(north,32,0,32),'north_east':(north,32,32,64),
      'south_west':(0,north,0,32),'south_east':(0,north,32,64)}
    assert lat[old.REGIONS['north_west'][0]]>0 and lat[old.REGIONS['south_west'][1]-1]<=0
    def native_coord(i,j):
        la,lo=float(lat[i]),float(lon[j])
        return f'{abs(la):.3f}°{"N" if la>=0 else "S"}, {abs(lo):.3f}°{"E" if lo>=0 else "W"}'
    old.coord=native_coord
    return {'source':str(archive.name)+'/'+names[0], 'lat':lat.tolist(),'lon':lon.tolist(),
            'training_lat_elementwise_equal':True,'lat_monotone_increasing':True,
            'north_lat_positive':True,'south_lat_negative':True,'regions':old.REGIONS,'old_regions':original}

def regional_reference(root):return old.regional_reference(root)
