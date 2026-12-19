"""v2 (addendum 5, 11-30). RAP grid-130 (13 km Lambert conformal) -> 0.25 deg lat-lon, area-weighted (conservative by sub-cell sampling).
Choices follow card v4.2 addendum 5 (sha 1becadc0...)."""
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
class Remap:
    """Area-weighted average RAP -> 0.25 deg (addendum 5 item 4): each source cell cut into sub x sub pieces, piece area (dx/sub)^2/m^2,
    piece assigned to the target cell containing its centre. Built once per grid and target box."""
    def __init__(self,P,tlat,tlon,sub=8):
        nx,ny=P['nx'],P['ny'];o=(np.arange(sub)+.5)/sub-.5;I,J=np.meshgrid(np.arange(nx),np.arange(ny));S=(J*nx+I).ravel()
        d=tlat[1]-tlat[0] if len(tlat)>1 else .25;e=tlon[1]-tlon[0] if len(tlon)>1 else .25;self.shape=(len(tlat),len(tlon));t=[];s=[];w=[]
        for a in o:
            for b in o:
                la,lo=ij_to_ll(I+a,J+b,P);ww=((P['dx']/sub)**2/map_factor(la,P)**2).ravel()
                r=np.rint((la-tlat[0])/d).astype(int).ravel();c=np.rint((lo-tlon[0])/e).astype(int).ravel();k=(r>=0)&(r<len(tlat))&(c>=0)&(c<len(tlon))
                t.append(r[k]*len(tlon)+c[k]);s.append(S[k]);w.append(ww[k])
        self.t=np.concatenate(t);self.s=np.concatenate(s);self.w=np.concatenate(w);n=len(tlat)*len(tlon)
        self.den_all=np.bincount(self.t,self.w,n).reshape(self.shape)
        self.area=(R_E**2)*np.radians(abs(e))*np.abs(np.sin(np.radians(tlat[:,None]+d/2))-np.sin(np.radians(tlat[:,None]-d/2)))+0*tlon
    def avg(self,field,valid=None,min_cov=.8,min_frac=.5):
        """valid: source-cell mask (item 3, underground levels); returns (mean, coverage, valid fraction). coverage<min_cov or fraction<min_frac -> nan."""
        f=np.asarray(field,float).ravel()[self.s];v=np.isfinite(f) if valid is None else (np.asarray(valid,bool).ravel()[self.s]&np.isfinite(f))
        n=self.shape[0]*self.shape[1];wv=self.w*v;den=np.bincount(self.t,wv,n).reshape(self.shape);num=np.bincount(self.t,np.where(v,self.w*f,0.),n).reshape(self.shape)
        cov=self.den_all/self.area;fr=den/np.where(self.den_all>0,self.den_all,1)
        return np.where((cov>=min_cov)&(fr>=min_frac)&(den>0),num/np.where(den>0,den,1),np.nan),cov,fr
def conservative(field,P,tlat,tlon,sub=8,min_cov=.8):
    """v1 interface kept for the v1 tests."""
    o,cov,_=Remap(P,tlat,tlon,sub).avg(field,min_cov=min_cov);return o,cov
def es_liq(t): t=np.asarray(t,float);return 611.2*np.exp(17.67*(t-273.15)/(t-29.65))
def es_ice(t):
    """Parallel reading only (item 2). Assumption (本线选定): Magnus form over ice, 611.2*exp(22.46*Tc/(Tc+272.62)), used only for T<273.15."""
    t=np.asarray(t,float);return 611.2*np.exp(22.46*(t-273.15)/(t-.53))
def rh_to_q(rh,t,p,phase='liq'):
    """Item 2: RH relative to liquid water with the card's es (v4.1 甲1); phase='ice' -> ice es below 0 C (reported, not judged)."""
    t=np.asarray(t,float);es=es_liq(t) if phase=='liq' else np.where(t<273.15,es_ice(t),es_liq(t))
    e=np.asarray(rh,float)/100*es;r=.622*e/(np.asarray(p,float)-e);return r/(1+r)
import re
ISO_LEVELS=list(range(100000,9999,-2500))          # 1000..100 hPa every 25 hPa = 37 levels
_NEED=re.compile(r':(?:(HGT|TMP|RH|UGRD|VGRD):(\d+) mb|(PRES|HGT):surface|(UGRD|VGRD):10 m above ground):')
N_NEED=len(ISO_LEVELS)*5+4
def select_idx(lines,total_bytes):
    """Item 8: pick the 189 needed records (fields) from a .idx; returns [(n,start,end_inclusive,desc)]; count != 189 -> ValueError.
    r2 (11-30): RAP packs UGRD/VGRD of one level in one GRIB message ('12.1', '12.2', same offset); a record ends before the next larger offset."""
    off=[int(l.split(':')[1]) for l in lines];nxt=sorted(set(off))+[int(total_bytes)];out=[]
    import bisect
    for k,l in enumerate(lines):
        m=_NEED.search(l)
        if not m: continue
        if m.group(1) and int(m.group(2))*100 not in ISO_LEVELS: continue
        out.append((l.split(':')[0],off[k],nxt[bisect.bisect_right(nxt,off[k])]-1,l))
    if len(out)!=N_NEED: raise ValueError(f'{len(out)} records selected, need {N_NEED}')
    return out
_SN={'gh':'HGT','t':'TMP','r':'RH','u':'UGRD','v':'VGRD','sp':'PRES','orog':'HGT','10u':'UGRD','10v':'VGRD','pres':'PRES','h':'HGT'}
def load_rap(path):
    """Item 9: decode the subset with eccodes. Returns {(var,level_Pa)|(var,'sfc')|(var,'10m'): array[ny,nx]} plus '_grid' read from
    GRIB section 3, '_uvrel' (1 = grid-relative winds), '_n_msgs'. Rows ordered south->north, columns west->east."""
    import eccodes as ec
    out={};n=0;grid=None;ec.codes_grib_multi_support_on()      # r2: count fields inside multi-field messages (U/V pairs)
    with open(path,'rb') as f:
        while True:
            h=ec.codes_grib_new_from_file(f)
            if h is None: break
            try:
                n+=1;g=lambda k:ec.codes_get(h,k);sn=g('shortName');tl=g('typeOfLevel');lev=g('level')
                P=dict(nx=g('Nx'),ny=g('Ny'),la1=g('latitudeOfFirstGridPointInDegrees'),lo1=(g('longitudeOfFirstGridPointInDegrees')+180)%360-180,
                       lov=(g('LoVInDegrees')+180)%360-180,latin=g('Latin1InDegrees'),dx=g('DxInMetres'),dy=g('DyInMetres'))
                if grid is None: grid=P;uvrel=g('uvRelativeToGrid')
                elif P!=grid: raise ValueError('grid differs between messages')
                a=ec.codes_get_values(h).reshape(P['ny'],P['nx'])
                if g('jScansPositively')==0: a=a[::-1]
                if g('iScansNegatively')==1: a=a[:,::-1]
                a=np.where(a==g('missingValue'),np.nan,a) if g('bitmapPresent') else a
                if tl=='isobaricInhPa': key=(_SN[sn],int(lev)*100)
                elif tl=='surface': key=(_SN[sn],'sfc')
                elif tl=='heightAboveGround' and lev==10: key=(_SN[sn],'10m')
                else: raise ValueError(f'unexpected record {sn} {tl} {lev}')
                if key in out: raise ValueError(f'duplicate {key}')
                out[key]=a
            finally: ec.codes_release(h)
    out['_grid']=grid;out['_uvrel']=uvrel;out['_n_msgs']=n;return out
def to_target(rap,tlat,tlon,sub=8,remap=None):
    """Item 3: winds rotated to earth first (if grid-relative); for isobaric level L only pieces whose source cell has HGT_L > surface HGT
    are averaged, valid fraction < 0.5 -> nan (underground). ps, zs, 10 m wind = area mean of RAP surface fields. Q (liquid es, judged)
    and Q_ICE (ice es below 0 C, parallel reading) computed from the averaged RH, T."""
    P=rap['_grid'];M=remap or Remap(P,tlat,tlon,sub);rap=dict(rap)
    levs=sorted({k[1] for k in rap if isinstance(k,tuple) and k[0]=='TMP' and isinstance(k[1],int)},reverse=True)
    if rap.get('_uvrel',1):
        I,J=np.meshgrid(np.arange(P['nx']),np.arange(P['ny']));_,LO=ij_to_ll(I,J,P)
        for L in levs+['10m']: rap[('UGRD',L)],rap[('VGRD',L)]=grid_to_earth(rap[('UGRD',L)],rap[('VGRD',L)],LO,P)
    out={};cov_min=np.inf;zs=rap[('HGT','sfc')]
    for k in(('PRES','sfc'),('HGT','sfc'),('UGRD','10m'),('VGRD','10m')):
        out[k],c,_=M.avg(rap[k]);cov_min=min(cov_min,float(np.nanmin(c)))
    for L in levs:
        v=rap[('HGT',L)]>zs
        for var in('HGT','TMP','RH','UGRD','VGRD'): out[(var,L)]=M.avg(rap[(var,L)],valid=v)[0]
        out[('Q',L)]=rh_to_q(out[('RH',L)],out[('TMP',L)],float(L));out[('Q_ICE',L)]=rh_to_q(out[('RH',L)],out[('TMP',L)],float(L),'ice')
    out['_levels']=levs;out['_min_cov']=cov_min;return out
