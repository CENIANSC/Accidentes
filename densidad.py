"""KDE métrica raster, soporte común y salidas cartográficas reproducibles."""
import io,math
import numpy as np
import pandas as pd
import shapely
from scipy.ndimage import map_coordinates
from espacial import projection,kde_grid
from shapely.geometry import shape,mapping
from matplotlib import colormaps,colors
from PIL import Image

MAX_CELLS=350_000

def raster_kde(geo,geometry,cell,bw):
    if cell<=0 or bw<cell:raise ValueError('El ancho de banda debe ser al menos el tamaño de celda.')
    p,f,inv=projection(geometry);a,b,c,d=p.bounds
    nx=max(1,math.ceil((c-a)/cell));ny=max(1,math.ceil((d-b)/cell))
    if nx*ny>MAX_CELLS:raise ValueError(f'Malla de {nx*ny:,} celdas; aumenta el tamaño de celda o delimita una zona (máximo {MAX_CELLS:,}).')
    if bw/cell>100:raise ValueError('Relación ancho de banda/celda demasiado alta (máximo 100).')
    x,y=f.transform(geo.lon.to_numpy(),geo.lat.to_numpy())
    inside=shapely.covers(p,shapely.points(x,y))
    # Los puntos ya fueron verificados en WGS84; tolerancia de redondeo en bordes proyectados.
    if not np.all(inside):
        close=shapely.distance(p,shapely.points(x,y))<=1e-4
        if not np.all(inside|close):raise ValueError('Hay eventos fuera del área de análisis.')
    ix=np.clip(np.floor((x-a)/cell).astype(int),0,nx-1);iy=np.clip(np.floor((y-b)/cell).astype(int),0,ny-1)
    h=np.zeros((ny,nx));np.add.at(h,(iy,ix),1)
    xx,yy=np.meshgrid(a+(np.arange(nx)+.5)*cell,b+(np.arange(ny)+.5)*cell)
    mask=shapely.covers(p,shapely.points(xx,yy))
    if not mask.any():raise ValueError('Ningún centro de celda dentro del área; disminuye la resolución.')
    density=kde_grid(h,cell,bw);masked=np.where(mask,density,np.nan)
    j,i=np.unravel_index(np.nanargmax(masked),masked.shape);lon,lat=inv.transform(xx[j,i],yy[j,i]);peak=float(masked[j,i])
    return dict(density=density,mask=mask,hist=h,origin=(a,b),cell=cell,bw=bw,geometry=geometry,n=len(geo),maximum=peak,peak=(float(lat),float(lon)),extent=(a,a+nx*cell,b,b+ny*cell))

def geographic_rgba(r,vmax):
    # Reproyección sobre cuadrícula regular WGS84 para ImageOverlay; recorte al centro de píxel.
    p,f,_=projection(r['geometry']);w,s,e,n=shape(r['geometry']).bounds
    ny,nx=r['density'].shape;nx=min(900,max(32,nx*2));ny=min(900,max(32,ny*2))
    lon,lat=np.meshgrid(w+(np.arange(nx)+.5)*(e-w)/nx,n-(np.arange(ny)+.5)*(n-s)/ny)
    x,y=f.transform(lon,lat);a,b=r['origin'];cell=r['cell'];v=map_coordinates(r['density'],[(y-b)/cell-.5,(x-a)/cell-.5],order=1,mode='nearest')
    mask=shapely.covers(shape(r['geometry']),shapely.points(lon,lat));rgba=colormaps['YlOrRd'](np.clip(v/max(vmax,1e-12),0,1),bytes=True);rgba[...,3]=np.where(mask,210,0).astype(np.uint8)
    return rgba,[[s,w],[n,e]]

def raster_table(r):
    j,i=np.where(r['mask']);a,b=r['origin'];c=r['cell'];_,_,inv=projection(r['geometry']);lon,lat=inv.transform(a+(i+.5)*c,b+(j+.5)*c)
    return pd.DataFrame({'i':i,'j':j,'lat':lat,'lon':lon,'densidad_eventos_km2':r['density'][j,i],'conteo_celda':r['hist'][j,i].astype(int)})

def raster_geojson(r,limit=20000):
    from shapely.geometry import box
    p,_,inv=projection(r['geometry']);j,i=np.where(r['mask']);a,b=r['origin'];c=r['cell']
    if len(i)>limit:raise ValueError('GeoJSON vectorial limitado a 20,000 celdas; utiliza CSV raster o una malla más gruesa.')
    from shapely.ops import transform
    fs=[]
    for y,x in zip(j,i):
        g=p.intersection(box(a+x*c,b+y*c,a+(x+1)*c,b+(y+1)*c));fs.append({'type':'Feature','geometry':mapping(transform(inv.transform,g)),'properties':{'i':int(x),'j':int(y),'densidad':float(r['density'][y,x])}})
    return {'type':'FeatureCollection','features':fs}

def map_figure(results,labels,vmax,points=None):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter
    count=len(results);fig,axes=plt.subplots(1,count,figsize=(5.4*count,5.6),squeeze=False,layout='constrained')
    norm=colors.Normalize(0,max(vmax,1e-12));cmap=colormaps['YlOrRd'].copy();cmap.set_bad((1,1,1,0))
    for i,(ax,r,label) in enumerate(zip(axes[0],results,labels)):
        p,f,_=projection(r['geometry']);ax.imshow(np.where(r['mask'],r['density'],np.nan),extent=r['extent'],origin='lower',cmap=cmap,norm=norm,interpolation='nearest');polys=list(p.geoms) if p.geom_type=='MultiPolygon' else [p]
        for poly in polys:
            for ring in [poly.exterior,*poly.interiors]:ax.plot(*ring.xy,color='#164e63',lw=.8)
        if points is not None:
            x,y=f.transform(points[i].lon.to_numpy(),points[i].lat.to_numpy());ax.scatter(x,y,s=1.1,c='#222',alpha=.35,linewidths=0)
        x0,x1,y0,y1=r['extent'];length=10**math.floor(math.log10(max((x1-x0)/4,1)));ax.plot([x0+.05*(x1-x0),x0+.05*(x1-x0)+length],[y0+.04*(y1-y0)]*2,color='black',lw=2);ax.text(x0+.05*(x1-x0)+length/2,y0+.06*(y1-y0),f'{length/1000:g} km',ha='center',fontsize=8)
        ax.annotate('N',xy=(.94,.93),xytext=(.94,.83),xycoords='axes fraction',ha='center',arrowprops=dict(arrowstyle='->',color='black'),fontsize=9)
        ax.set(xlim=(x0,x1),ylim=(y0,y1),aspect='equal',title=f'{label}\n{r["n"]:,} eventos · celda {r["cell"]} m · h {r["bw"]} m',xlabel='Este local (km)',ylabel='Norte local (km)');ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{x/1000:g}'));ax.yaxis.set_major_formatter(FuncFormatter(lambda y,_:f'{y/1000:g}'))
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=list(axes[0]),label='Densidad estimada (eventos/km²)',shrink=.78)
    fig.supxlabel('Proyección azimutal equidistante local · sin corrección de borde o exposición · norte de cuadrícula',fontsize=8)
    return fig

def figure_bytes(results,labels,vmax,ext='jpg',points=None):
    import matplotlib.pyplot as plt
    fig=map_figure(results,labels,vmax,points);out=io.BytesIO();fig.savefig(out,format=ext,dpi=300);plt.close(fig);return out.getvalue()
