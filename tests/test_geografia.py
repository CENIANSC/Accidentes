import io
import json
import pandas as pd
import pytest
from src import geografia as g
from src.analysis import proyeccion, filtrar_area, leer_limite_geojson

@pytest.mark.parametrize('lat,lon,epsg',[(40.4168,-3.7038,32630),(-34.6037,-58.3816,32721),(35.6762,139.6503,32654)])
def test_ciudades_internacionales(lat,lon,epsg):
    df=pd.DataFrame({'latitud':[lat-.005,lat,lat+.005], 'longitud':[lon-.005,lon,lon+.005], 'tipo_riesgo':['A','A','B']})
    centro=g.centro_datos(df)
    assert centro==pytest.approx((lat,lon))
    radio,_=g.radio_sugerido(df,centro)
    filtrado,fuera=filtrar_area(df,'Radio urbano',centro_lat=centro[0],centro_lon=centro[1],radio_km=radio)
    assert len(filtrado)==3 and fuera==0
    assert proyeccion(filtrado)[1]==epsg

def test_limite_y_nombre():
    polygon={'type':'Polygon','coordinates':[[[-4,40],[-3,40],[-3,41],[-4,41],[-4,40]]]}
    df=pd.DataFrame({'latitud':[40.5,42], 'longitud':[-3.5,-3.5]})
    out,fuera=filtrar_area(df,'Límite municipal (GeoJSON)',limite_geojson=leer_limite_geojson(json.dumps(polygon).encode()))
    assert len(out)==fuera==1
    assert g.nombre_red_osm(2500)=='riskzones_osm_drive_2500m.geojson'

def test_antimeridiano():
    df=pd.DataFrame({'latitud':[1,1], 'longitud':[179.99,-179.99]})
    assert abs(g.centro_datos(df)[1])==pytest.approx(180)

def test_busqueda_catalogo_simulada(monkeypatch):
    payload={'results':[{'id':1,'name':'Madrid','latitude':40.4168,'longitude':-3.7038,'country':'España','country_code':'ES','admin1':'Madrid'}, {'id':2,'name':'Madrid','latitude':40,'longitude':-100,'country_code':'US'}]}
    def fake(req,timeout):
        assert 'countryCode=ES' in req.full_url and 'name=Madrid' in req.full_url
        return io.BytesIO(json.dumps(payload).encode())
    monkeypatch.setattr(g,'urlopen',fake)
    rows=g.buscar_ciudad('Madrid','ES')
    assert len(rows)==1 and rows[0]['pais']=='España'
    assert 'Madrid' in g.etiqueta_ciudad(rows[0])
