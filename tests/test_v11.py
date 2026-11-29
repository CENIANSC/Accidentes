import io,json
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box,mapping,shape,Point,Polygon
from comparativa import normalize_annual,with_rates,time_panel,endpoints,benchmark,METRICS
from densidad import raster_kde,geographic_rgba,raster_table,raster_geojson,figure_bytes

def test_comparison_rates_missing_zero_and_weighted():
    s=normalize_annual(pd.DataFrame({'CVEGEO':[11017,11017,11017,11020,11020,1001],'ANIO':[2020,2022,2023,2020,2022,2020],'ACCIDENTES':[10,20,0,30,50,0]}))
    d=normalize_annual(pd.DataFrame({'CVEGEO':[11017,11017,11020,11020,1001],'ANIO':[2020,2022,2020,2022,2020],'VEHICULOS':[10000,20000,90000,0,1000],'POBLACION':[20000,30000,100000,100000,5000]}),True)
    t=with_rates(s,d);assert t.loc[t.CVEGEO.eq('11017')&t.ANIO.eq(2020),METRICS[1]].iloc[0]==100
    assert pd.isna(t.loc[t.CVEGEO.eq('11020')&t.ANIO.eq(2022),METRICS[1]].iloc[0]);assert '01001' in t.CVEGEO.tolist()
    p=time_panel(t,['11017','11020'],2020,2023,'Accidentes');a=p[p.CVEGEO.eq('11017')];assert pd.isna(a.loc[a.ANIO.eq(2021),'Accidentes'].iloc[0]);assert pd.isna(a.loc[a.ANIO.eq(2022),'Variación anual %'].iloc[0]);assert a.loc[a.ANIO.eq(2023),'Variación anual %'].iloc[0]==-100
    c=endpoints(p,2020,2023,'Accidentes');assert c.loc[c.CVEGEO.eq('11017'),'Cambio %'].iloc[0]==-100;assert pd.isna(c.loc[c.CVEGEO.eq('11020'),'Cambio %'].iloc[0])
    r=benchmark(t,METRICS[1],['11']);assert r.loc[r.ANIO.eq(2020),'Valor'].iloc[0]==40;assert r.loc[r.ANIO.eq(2022),'Municipios con dato'].iloc[0]==1;assert r.loc[r.ANIO.eq(2022),'Valor'].iloc[0]==100

def test_comparison_rejects_duplicates_and_mixed_sources():
    d=pd.DataFrame({'CVEGEO':['11017','11017'],'ANIO':[2020,2020],'Accidentes':[5,10]})
    with pytest.raises(ValueError):normalize_annual(d)
    d['ANIO']=[2020,2021];d['FUENTE']=['ATUS','Transparencia']
    with pytest.raises(ValueError):normalize_annual(d)
    d=d.drop(columns='FUENTE');d.loc[1,'Accidentes']=-1
    with pytest.raises(ValueError):normalize_annual(d)

def test_kde_common_support_and_exports():
    g=mapping(Polygon([(-101.4,20.60),(-101.35,20.60),(-101.35,20.65),(-101.4,20.65)],holes=[[(-101.39,20.635),(-101.38,20.635),(-101.38,20.645),(-101.39,20.645)]]))
    geo=pd.DataFrame({'lon':[-101.375]*10+[-101.36]*4,'lat':[20.61]*10+[20.64]*4})
    a=raster_kde(geo,g,100,500);b=raster_kde(geo.iloc[:4],g,100,500);c=raster_kde(geo,g,100,1000)
    assert a['hist'].sum()==14 and b['hist'].sum()==4;assert a['maximum']>c['maximum'];assert a['extent']==b['extent']==c['extent'];assert np.array_equal(a['mask'],b['mask']);assert shape(g).covers(Point(a['peak'][1],a['peak'][0]));assert not a['mask'].all()
    img,bounds=geographic_rgba(a,a['maximum']);assert img.dtype==np.uint8 and img.shape[-1]==4 and (img[...,3]==0).any()
    import folium
    m=folium.Map();folium.raster_layers.ImageOverlay(img,bounds=bounds,origin='upper',mercator_project=True).add_to(m);assert 'imageOverlay' in m.get_root().render()
    t=raster_table(a);assert len(t)==a['mask'].sum();assert t.densidad_eventos_km2.max()==a['maximum'];assert len(raster_geojson(a)['features'])==len(t)
    from PIL import Image
    j=figure_bytes([a,b],['2020','2021'],a['maximum'],'jpg',[geo,geo.iloc[:4]]);im=Image.open(io.BytesIO(j));assert im.info['dpi']==(300,300)
    svg=figure_bytes([a],['Periodo'],a['maximum'],'svg');assert b'<svg' in svg
    with pytest.raises(ValueError):raster_kde(geo,g,1,100)
    with pytest.raises(ValueError):raster_kde(geo,g,500,100)
