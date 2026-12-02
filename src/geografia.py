"""Configuración geográfica independiente del motor y de Streamlit."""
from __future__ import annotations

import json
import math
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
from pyproj import Geod

CENTRO_DEMO = (20.6838673, -101.3526233)
RADIO_DEMO_KM = 6.0
RADIO_MAX_KM = 40.0
GEOCODER = 'https://geocoding-api.open-meteo.com/v1/search'
_GEOD = Geod(ellps='WGS84')


def centro_datos(df):
    """Mediana latitudinal y mediana de longitudes desenrolladas localmente."""
    lat = np.asarray(df.latitud, dtype=float)
    lon = np.asarray(df.longitud, dtype=float)
    if not len(lat) or not np.isfinite(lat).all() or not np.isfinite(lon).all():
        raise ValueError('No hay coordenadas finitas para determinar el centro.')
    anchor = float(lon[0])
    unwrapped = anchor + (lon - anchor + 180) % 360 - 180
    return float(np.median(lat)), float((np.median(unwrapped) + 180) % 360 - 180)


def distancias_km(df, centro):
    """Distancias geodésicas WGS84 (solo para sugerencias y avisos)."""
    lat, lon = centro
    _, _, dist = _GEOD.inv(np.full(len(df), lon), np.full(len(df), lat),
                          np.asarray(df.longitud, float), np.asarray(df.latitud, float))
    return np.asarray(dist) / 1000


def radio_sugerido(df, centro):
    dist = float(np.max(distancias_km(df, centro)))
    return min(RADIO_MAX_KM, max(1.0, math.ceil(dist * 2) / 2)), dist


def nombre_red_osm(radio_m):
    return f'riskzones_osm_drive_{int(radio_m)}m.geojson'


def buscar_ciudad(nombre, pais=''):
    """Consulta explícita (no autocompletado) de GeoNames vía Open-Meteo.

    Solo envía nombre de localidad y código de país, jamás registros de riesgos.
    Servicio gratuito para uso no comercial; requiere Internet.
    """
    nombre = nombre.strip()
    if len(nombre) < 2:
        raise ValueError('Escribe al menos dos caracteres del nombre de la ciudad.')
    params = {'name': nombre, 'count': 100, 'language': 'es', 'format': 'json'}
    if pais:
        params['countryCode'] = pais.upper()
    req = Request(GEOCODER + '?' + urlencode(params), headers={'User-Agent': 'RiskZones-academico/1.4'})
    with urlopen(req, timeout=15) as response:
        obj = json.load(response)
    if obj.get('error'):
        raise ValueError(obj.get('reason', 'Error del servicio de búsqueda.'))
    results = []
    for row in obj.get('results', []):
        try:
            lat, lon = float(row['latitude']), float(row['longitude'])
            if not (-80 <= lat <= 84 and -180 <= lon <= 180):
                continue
            if pais and row.get('country_code', '').upper() != pais.upper():
                continue
            results.append({'id': int(row['id']), 'nombre': str(row['name']),
                'pais': str(row.get('country', '')), 'codigo_pais': str(row.get('country_code','')),
                'region': str(row.get('admin1', '')), 'subregion': str(row.get('admin2', '')),
                'latitud': lat, 'longitud': lon})
        except (KeyError, TypeError, ValueError):
            continue
    return results


def etiqueta_ciudad(row):
    parts = list(dict.fromkeys(v for v in (row['nombre'], row['subregion'], row['region'], row['pais']) if v))
    return ', '.join(parts) + f" ({row['latitud']:.4f}, {row['longitud']:.4f})"
