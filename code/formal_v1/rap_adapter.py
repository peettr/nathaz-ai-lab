"""RAP grid-130 (13 km Lambert conformal) -> 0.25 deg lat-lon, area-weighted (conservative by sub-cell sampling).
Choices marked [待卡主定] change numbers and are parameters, not decided here."""
import math,numpy as np
R_E=6371229.
GRID130=dict(nx=451,ny=337,la1=16.281,lo1=-126.138,lov=-95.,latin=25.,dx=13545.087,dy=13545.087)   # values to be confirmed from GRIB section 3 at read time
def _cone(P):
    p1=math.radians(P['latin']);n=math.sin(p1);F=math.cos(p1)*math.tan(math.pi/4+p1/2)**n/n;return n,F
def _xy(la,lo,P):
    n,F=_cone(P);rho=R_E*F/np.tan(np.pi/4+np.radians(la)/2)**n;th=n*np.radians((np.asarray(lo)-P['lov']+180)%360-180)
    return rho*np.sin(th),-rho*np.cos(th)
def ll_to_ij(la,lo,P):
    x,y=_xy(la,lo,P);x0,y0=_xy(P['la1'],P['lo1'],P);return (x-x0)/P['dx'],(y-y0)/P['dy']
def ij_to_ll(i,j,P):
    n,F=_cone(P);x0,y0=_xy(P['la1'],P['lo1'],P);x=x0+np.asarray(i,float)*P['dx'];y=y0+np.asarray(j,float)*P['dy']
    rho=np.hypot(x,y);th=np.arctan2(x,-y);la=np.degrees(2*np.arctan((R_E*F/rho)**(1/n))-np.pi/2);lo=P['lov']+np.degrees(th/n)
    return la,(lo+180)%360-180
def map_factor(la,P):
    n,F=_cone(P);phi=np.radians(la);return n*F/np.cos(phi)/np.tan(np.pi/4+phi/2)**n
def gcdist(a,b,c,d):
    a,b,c,d=map(np.radians,(a,b,c,d));x=np.sin((c-a)/2)**2+np.cos(a)*np.cos(c)*np.sin((d-b)/2)**2;return 2*R_E*np.arcsin(np.sqrt(x))
def grid_to_earth(ug,vg,lon,P):
    a=math.sin(math.radians(P['latin']))*np.radians((np.asarray(lon)-P['lov']+180)%360-180)
    return np.cos(a)*ug+np.sin(a)*vg,-np.sin(a)*ug+np.cos(a)*vg
def conservative(field,P,tlat,tlon,sub=8,min_cov=.8):
    # run 2: piece sampling gives coverage 0.90-1.07 at sub=8 inside the domain; min_cov only detects the domain edge.
    """field[ny,nx] on RAP cells; targets are 0.25 deg cells centred on tlat x tlon. Each source cell split into sub x sub
    pieces, piece area = (dx/sub)^2/m^2 on the sphere; piece assigned to the target cell containing its centre."""
    ny,nx=field.shape;o=(np.arange(sub)+.5)/sub-.5
    I,J=np.meshgrid(np.arange(nx),np.arange(ny));num=np.zeros((len(tlat),len(tlon)));den=np.zeros_like(num)
    d=tlat[1]-tlat[0] if len(tlat)>1 else .25;e=tlon[1]-tlon[0] if len(tlon)>1 else .25
    for a in o:
        for b in o:
            la,lo=ij_to_ll(I+a,J+b,P);w=(P['dx']/sub)**2/map_factor(la,P)**2
            r=np.rint((la-tlat[0])/d).astype(int);c=np.rint((lo-tlon[0])/e).astype(int);k=(r>=0)&(r<len(tlat))&(c>=0)&(c<len(tlon))&np.isfinite(field)
            np.add.at(num,(r[k],c[k]),(w*field)[k]);np.add.at(den,(r[k],c[k]),w[k])
    area=(R_E**2)*np.radians(e)*np.abs(np.sin(np.radians(tlat[:,None]+d/2))-np.sin(np.radians(tlat[:,None]-d/2)))+0*tlon
    cov=den/area;out=np.where(cov>=min_cov,num/np.where(den>0,den,1),np.nan);return out,cov
def rh_to_q(rh,t,p):
    """[待卡主定] RH relative to liquid water with the card's es (v4.1 甲1); RAP's own RH definition not checked."""
    e=np.asarray(rh)/100*611.2*np.exp(17.67*(np.asarray(t)-273.15)/(np.asarray(t)-29.65));r=.622*e/(np.asarray(p)-e);return r/(1+r)
NEED={'iso':('HGT','TMP','RH','UGRD','VGRD'),'sfc':('PRES','HGT'),'10m':('UGRD','VGRD')}
def load_rap(path,decoder):
    """decoder(path)->dict {(name, level_desc): 2D array, '_grid': section-3 params}. No GRIB decoder is installed on CRC (11-30);
    this function is not covered by tests."""
    raise NotImplementedError('GRIB2 decoding needs eccodes or equivalent; not installed')
def to_target(rap,tlat,tlon,sub=8):
    """rap: {('TMP',85000):2D,...,('PRES','sfc'),('HGT','sfc'),('UGRD','10m'),('VGRD','10m'),'_grid':P}. Winds rotated to earth before averaging.
    [待卡主定] isobaric levels below RAP terrain are averaged as given (RAP extrapolated values); ps, zs = averaged RAP PRES/HGT surface."""
    P=rap['_grid'];I,J=np.meshgrid(np.arange(P['nx']),np.arange(P['ny']));_,LO=ij_to_ll(I,J,P);out={}
    levs=sorted({k[1] for k in rap if isinstance(k,tuple) and k[0]=='TMP' and isinstance(k[1],int)},reverse=True)
    for L in levs+['10m']:
        if ('UGRD',L) in rap:
            u,v=grid_to_earth(rap[('UGRD',L)],rap[('VGRD',L)],LO,P);rap=dict(rap);rap[('UGRD',L)],rap[('VGRD',L)]=u,v
    cov_min=np.inf
    for k,f in rap.items():
        if k=='_grid': continue
        out[k],c=conservative(f,P,tlat,tlon,sub);cov_min=min(cov_min,float(np.nanmin(c)))
    for L in levs: out[('Q',L)]=rh_to_q(out[('RH',L)],out[('TMP',L)],float(L))
    out['_levels']=levs;out['_min_cov']=cov_min;return out
