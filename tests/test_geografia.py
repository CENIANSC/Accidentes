import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Polygon,mapping,box
from datos import classify_coordinates
from territorio import parse_catalog,parse_geometry,ESTADOS

def test_classification():
    g=mapping(Polygon([(-102,20),(-101,20),(-101,21),(-102,21)]));d=pd.DataFrame({'lat':[20.5,21.5,np.nan,200,0,20], 'lon':[-101.5,-101.5,-101.5,-101.5,0,-102]});out=classify_coordinates(d,g)
    assert out.geo_ok.tolist()==[True,False,False,False,False,True]
    assert out.coord_estado.tolist()==['Dentro del municipio','Fuera del municipio (revisar)','Sin coordenadas / no numéricas','Coordenadas inválidas','Coordenadas inválidas','Dentro del municipio']
    assert not classify_coordinates(d,None).geo_ok.any()

def test_catalog_and_national_geometry():
    import json
    assert len(ESTADOS)==32
    assert parse_catalog(json.dumps({'datos':[{'cve_ent':'14','cve_mun':'039','nomgeo':'Guadalajara'},{'cvegeo':'11017','nomgeo':'Irapuato'}]}),'14')=={'14039':'Guadalajara'}
    g={'type':'Feature','properties':{'cvegeo':'02004'},'geometry':mapping(box(-117,31,-116,32))}
    assert parse_geometry({'type':'FeatureCollection','features':[g]},'02004')==g['geometry']
    with pytest.raises(ValueError):parse_geometry(g,'11017')
    with pytest.raises(ValueError):parse_geometry(mapping(box(1,1,2,2)),'02004',True)
