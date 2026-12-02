"""Controles de selección territorial y centro; no altera K-Means ni CVRP."""
import hashlib
import json

import pycountry
import streamlit as st

from src.analysis import DatosError, leer_limite_geojson
from src.geografia import (CENTRO_DEMO, RADIO_DEMO_KM, RADIO_MAX_KM, buscar_ciudad,
                            centro_datos, distancias_km, etiqueta_ciudad, radio_sugerido)


@st.cache_data(ttl=86400, max_entries=256, show_spinner=False)
def _buscar(nombre, pais):
    return buscar_ciudad(nombre, pais)


def _token(*values):
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, default=str).encode()).hexdigest()[:18]


def _buscar_ui():
    st.caption('Localidades: [GeoNames vía Open-Meteo](https://open-meteo.com/en/docs/geocoding-api) · '
               '[condiciones de uso no comercial](https://open-meteo.com/en/terms). Solo se envía el nombre de la localidad y el país.')
    countries = {c.alpha_2: c.name for c in pycountry.countries}
    countries.update({'MX':'México','ES':'España','US':'Estados Unidos','BR':'Brasil','DE':'Alemania','FR':'Francia','GB':'Reino Unido'})
    codes = [''] + sorted(countries, key=lambda c: countries[c].casefold())
    with st.form('geo_ciudad_form'):
        pais = st.selectbox('País', codes, format_func=lambda c: f'{countries[c]} ({c})' if c else 'Todos los países')
        nombre = st.text_input('Ciudad o localidad', placeholder='Ej. Irapuato, Madrid, Bogotá')
        enviar = st.form_submit_button('Buscar localidad')
    if enviar:
        st.session_state.pop('geo_resultados', None)
        try:
            with st.spinner('Consultando catálogo internacional…'):
                rows = _buscar(nombre.strip(), pais)
            st.session_state['geo_resultados'] = {'query': [nombre.strip(), pais], 'rows': rows}
        except Exception as exc:
            st.warning(f'No se pudo consultar el catálogo ({type(exc).__name__}). '
                       'Usa el centro de los registros o las coordenadas manuales.')
    found = st.session_state.get('geo_resultados')
    if not found:
        return None
    rows = found['rows']
    if not rows:
        st.warning('No se encontraron localidades compatibles con UTM. Prueba otro nombre o país.')
        return None
    key = _token(found['query'], rows)
    regions = sorted({r['region'] for r in rows if r['region']})
    region = st.selectbox('Estado / región (de las coincidencias)', [''] + regions,
                          format_func=lambda r: r or 'Todas las regiones', key='geo_region_'+key)
    matches = [r for r in rows if not region or r['region'] == region]
    index = st.selectbox('Selecciona la ciudad', range(len(matches)),
                         format_func=lambda i: etiqueta_ciudad(matches[i]), key='geo_ciudad_'+_token(key, region))
    return matches[index]


def configurar_geografia(original, *, demo, hash_datos):
    """Devuelve modo, kwargs, límite, centro, metadatos y contexto de widgets."""
    with st.sidebar:
        st.header('Configuración geográfica')
        opciones = ['Ejemplo de Irapuato', 'Centro de los registros', 'Buscar ciudad', 'Coordenadas manuales'] if demo else ['Centro de los registros', 'Buscar ciudad', 'Coordenadas manuales']
        origen = st.radio('Origen del centro', opciones, key='geo_origen_'+('demo' if demo else 'propio'))
        centro_auto = centro_datos(original)
        lugar = None
        centro_ini = CENTRO_DEMO if origen == 'Ejemplo de Irapuato' else centro_auto
        if origen == 'Buscar ciudad':
            lugar = _buscar_ui()
            if lugar is None:
                st.info('Busca y selecciona una localidad, o cambia el origen del centro.')
                st.stop()
            centro_ini = (lugar['latitud'], lugar['longitud'])
        modo = st.radio('Filtro territorial', ['Radio urbano', 'Límite municipal (GeoJSON)'], key='geo_modo')
        limite = None
        limite_hash = None
        if modo == 'Límite municipal (GeoJSON)':
            limite_file = st.file_uploader('Límite municipal o área de estudio (GeoJSON WGS84)',
                                           type=['geojson','json'], key='geo_limite')
            st.caption('La búsqueda de ciudad no descarga límites oficiales.')
            if limite_file is None:
                st.info('Carga un polígono para ejecutar el filtro por límite.')
                st.stop()
            raw = limite_file.getvalue()
            limite = leer_limite_geojson(raw)
            limite_hash = hashlib.sha256(raw).hexdigest()
            if origen == 'Centro de los registros':
                # Centro dentro del territorio: no depende de los eventos externos.
                p = limite.representative_point()
                centro_ini = (p.y, p.x)
        contexto = _token(hash_datos, origen, lugar, modo, limite_hash)
        lat = st.number_input('Centro · latitud', min_value=-80., max_value=84.,
                              value=max(-80., min(84., float(centro_ini[0]))), format='%.7f', key='geo_lat_'+contexto)
        lon = st.number_input('Centro · longitud', min_value=-180., max_value=180.,
                              value=float(centro_ini[1]), format='%.7f', key='geo_lon_'+contexto)
        centro = (float(lat), float(lon))
        kwargs = {'centro_lat': centro[0], 'centro_lon': centro[1]}
        if modo == 'Radio urbano':
            radio_ini, dist_max = radio_sugerido(original, centro)
            if origen == 'Ejemplo de Irapuato':
                radio_ini = RADIO_DEMO_KM
            radio = st.slider('Radio de análisis (km)', 1.0, RADIO_MAX_KM, float(radio_ini), step=0.5,
                              key='geo_radio_'+contexto, help='Filtro circular; no equivale al límite municipal.')
            if dist_max > RADIO_MAX_KM:
                st.warning('Hay registros a más de 40 km del centro. Revisa el área y las exclusiones; '
                           'el modelo está diseñado para estudios urbanos locales.')
            kwargs['radio_km'] = radio
        else:
            kwargs['limite_geojson'] = limite
        if demo and origen != 'Ejemplo de Irapuato':
            st.warning('El Excel de demostración sigue conteniendo incidentes simulados de Irapuato. '
                       'Para otra ciudad carga tus propios registros.')
        metadata = {'origen_centro': origen, 'localidad_seleccionada': lugar,
                    'centro_latitud': centro[0], 'centro_longitud': centro[1],
                    'sha256_limite_geojson': limite_hash}
        # El cambio de centro/radio/archivo crea un contexto nuevo para los valores del CVRP.
        cvrp_context = _token(contexto, centro, kwargs.get('radio_km'))
        demo_clientes = demo and origen == 'Ejemplo de Irapuato' and centro == CENTRO_DEMO and modo == 'Radio urbano'
        return modo, kwargs, limite, centro, metadata, cvrp_context, demo_clientes
