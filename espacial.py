"""Métodos exploratorios en unidades métricas; permutaciones reproducibles."""
import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter
from scipy.sparse import csr_matrix,diags
from sklearn.cluster import DBSCAN
from pyproj import CRS,Transformer
from shapely.geometry import shape,box,mapping
from shapely.ops import transform
from shapely.prepared import prep

def projection(geometry):
    p=shape(geometry);c=p.centroid
    crs=CRS.from_proj4(f'+proj=aeqd +lat_0={c.y} +lon_0={c.x} +datum=WGS84 +units=m +no_defs')
    f=Transformer.from_crs('EPSG:4326',crs,always_xy=True);inv=Transformer.from_crs(crs,'EPSG:4326',always_xy=True)
    return transform(f.transform,p),f,inv

def grid_data(geo,geometry,cell,max_cells=4000):
    if cell<=0:raise ValueError('Tamaño de celda inválido')
    p,f,inv=projection(geometry);a,b,c,d=p.bounds
    nx=max(1,int(np.ceil((c-a)/cell)));ny=max(1,int(np.ceil((d-b)/cell)))
    if nx*ny>max_cells:raise ValueError(f'La malla tendría {nx*ny:,} celdas; aumenta el tamaño (límite {max_cells:,}).')
    x,y=f.transform(geo.lon.to_numpy(),geo.lat.to_numpy());ix=np.clip(((x-a)/cell).astype(int),0,nx-1);iy=np.clip(((y-b)/cell).astype(int),0,ny-1)
    hist=np.zeros((ny,nx));np.add.at(hist,(iy,ix),1)
    cells=[];pp=prep(p)
    for j in range(ny):
        for i in range(nx):
            sq=box(a+i*cell,b+j*cell,a+(i+1)*cell,b+(j+1)*cell)
            if pp.intersects(sq):
                area=p.intersection(sq).area
                if area>0:cells.append((i,j,int(hist[j,i]),area,sq))
    return hist,cells,(a,b),inv

def kde_grid(hist,cell,bandwidth):
    if bandwidth<=0:raise ValueError('Ancho de banda inválido')
    return gaussian_filter(hist.astype(float),bandwidth/cell,mode='constant',truncate=4)/(cell/1000)**2

def bh(p):
    p=np.asarray(p,float);out=np.full(len(p),np.nan);ok=np.flatnonzero(np.isfinite(p));order=ok[np.argsort(p[ok])];n=len(order)
    if n:out[order]=np.minimum(1,np.minimum.accumulate((p[order]*n/np.arange(1,n+1))[::-1])[::-1])
    return out

def spatial_stats(cells,perms=199,seed=42):
    # Reina de primer orden, sin diagonal para Moran; Gi* incluye celda focal.
    n=len(cells);x=np.asarray([r[2] for r in cells],float)
    if n<5 or np.std(x)==0:raise ValueError('Se requieren al menos cinco celdas y variación en los conteos.')
    coords={(r[0],r[1]):k for k,r in enumerate(cells)};ii=[];jj=[]
    for k,(i,j,*_) in enumerate(cells):
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                if (dx or dy) and (i+dx,j+dy) in coords:ii.append(k);jj.append(coords[i+dx,j+dy])
    A=csr_matrix((np.ones(len(ii)),(ii,jj)),shape=(n,n));deg=np.asarray(A.sum(axis=1)).ravel();W=diags(np.divide(1,deg,out=np.zeros_like(deg),where=deg>0))@A
    from scipy.sparse import eye
    G=A+eye(n,format='csr');s0=W.sum();z=(x-x.mean())/x.std()
    if s0==0:raise ValueError('La malla no tiene vecinos.')
    lag=W@z;local=z*lag;glob=float(n/s0*np.dot(z,lag)/np.dot(z,z));gcount=deg+1;den=x.std()*np.sqrt(np.maximum(0,(n*gcount-gcount*gcount)/(n-1)))
    gi=np.divide(G@x-x.mean()*gcount,den,out=np.full(n,np.nan),where=den>0)
    # Permutación global de valores con pesos fijos; contraste bilateral centrado en E[I].
    expectation=-1/(n-1);local_expected=-np.asarray(W.sum(axis=1)).ravel()/(n-1)
    cg=0;cl=np.zeros(n);ch=np.zeros(n);rng=np.random.default_rng(seed)
    for _ in range(perms):
        order=rng.permutation(n);zp=z[order];xp=x[order];lp=W@zp;gp=float(n/s0*np.dot(zp,lp)/np.dot(zp,zp));li=zp*lp;hg=np.divide(G@xp-x.mean()*gcount,den,out=np.full(n,np.nan),where=den>0)
        cg+=abs(gp-expectation)>=abs(glob-expectation)-1e-12;cl+=np.abs(li-local_expected)>=np.abs(local-local_expected)-1e-12;ch+=np.abs(hg)>=np.abs(gi)-1e-12
    pl=(cl+1)/(perms+1);pl[deg==0]=np.nan;pg=(ch+1)/(perms+1);pg[~np.isfinite(gi)]=np.nan
    ql=bh(pl);qg=bh(pg);quadr=np.select([(z>0)&(lag>0),(z<0)&(lag<0),(z>0)&(lag<0),(z<0)&(lag>0)],['Alto-alto','Bajo-bajo','Alto-bajo','Bajo-alto'],default='Sin cuadrante')
    return glob,(cg+1)/(perms+1),pd.DataFrame({'Moran_local':local,'p_Moran':pl,'q_Moran_BH':ql,'LISA':np.where(ql<=.05,quadr,'No significativo'),'Gi_z':gi,'p_Gi':pg,'q_Gi_BH':qg,'Gi_clase':np.where(qg<=.05,np.where(gi>0,'Caliente','Frío'),'No significativo'),'Vecinos':deg})

def clusters(geo,geometry,eps,min_samples):
    if len(geo)>30000:raise ValueError('DBSCAN limitado a 30,000 eventos por ejecución; reduce el periodo o zona.')
    _,f,_=projection(geometry);x,y=f.transform(geo.lon.to_numpy(),geo.lat.to_numpy());return DBSCAN(eps=eps,min_samples=min_samples,algorithm='ball_tree').fit_predict(np.c_[x,y])

def grid_geojson(cells,inv,values):
    features=[]
    for k,(i,j,count,area,sq) in enumerate(cells):
        props={'celda':f'{i}:{j}','accidentes':count,'area_intersectada_m2':round(area,2)}
        for name,v in values.iloc[k].items():props[name]=None if pd.isna(v) else (v.item() if hasattr(v,'item') else v)
        features.append({'type':'Feature','geometry':mapping(transform(inv.transform,sq)),'properties':props})
    return {'type':'FeatureCollection','features':features}
