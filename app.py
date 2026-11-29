from pathlib import Path
import datetime, hashlib, io, json
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
import folium
from folium.plugins import HeatMap, FastMarkerCluster, Draw
from streamlit_folium import st_folium
from shapely.geometry import shape, Point
from shapely.prepared import prep
from territorio import ESTADOS, catalog, boundary, parse_geometry, parse_catalog
from datos import DAYS, MONTHS, TEXT, DEFAULT_EQ, clean_text, read_table, normalize, classify_coordinates as classify_impl, atus_import
from avanzado import scientific
from indicadores import rates, comparison
BASE_DIR=Path(__file__).parent
DATA=BASE_DIR/'data'/'accidentes.xlsx'
VERSION='11.0'
st.set_page_config(page_title='Laboratorio Nacional de Siniestralidad Vial',page_icon='🗺️',layout='wide')
st.markdown("""<style>.block-container{padding-top:1.1rem;max-width:1550px}h1,h2,h3{letter-spacing:-.025em}</style>""",unsafe_allow_html=True)
st.title('Laboratorio Nacional de Siniestralidad Vial')
st.markdown('**Exploración geográfica y estadística para municipios y alcaldías de las 32 entidades federativas de México.**')
get_catalog=st.cache_data(ttl=3600,show_spinner='Consultando catálogo municipal…')(catalog)
get_boundary=st.cache_data(ttl=3600,show_spinner='Consultando límite municipal…')(boundary)
classify_coordinates=st.cache_data(show_spinner='Validando coordenadas…')(classify_impl)
load_table=st.cache_data(show_spinner='Leyendo archivo…')(read_table)
load_atus=st.cache_data(show_spinner='Filtrando microdatos ATUS…',max_entries=3)(atus_import)
prepare=st.cache_data(show_spinner=False)(normalize)

def draw_boundary(geometry,name):
    p=shape(geometry);a,b,c,d=p.bounds;m=folium.Map(location=[p.centroid.y,p.centroid.x],tiles='OpenStreetMap',control_scale=True,prefer_canvas=True)
    folium.GeoJson(geometry,name='Límite municipal',style_function=lambda _: {'color':'#164e63','weight':3,'fillColor':'#38bdf8','fillOpacity':0.035},tooltip=name).add_to(m);m.fit_bounds([[b,a],[d,c]]);return m

st.header('00 / Territorio y fuente de datos')
with st.expander('Instrucciones y plantillas'):
    st.markdown('Selecciona estado y municipio. Carga una base municipal Excel/CSV (una fila por accidente) o microdatos ATUS oficiales CSV/ZIP. Conserva la fuente, año, criterios de captura y cobertura. Coordenadas WGS84 en grados decimales. N/E o vacío = información faltante. No incluyas nombres, teléfonos, placas, domicilios privados ni otros datos personales. Las cargas son temporales. Las tasas requieren denominadores anuales compatibles. El catálogo y los límites se consultan al INEGI; los mapas de accidentes solo se habilitan con geometría válida.')
    for file,label in [('plantilla_municipal.xlsx','Plantilla básica Excel'),('plantilla_avanzada.xlsx','Plantilla avanzada Excel')]:
        path=BASE_DIR/'data'/file
        if path.exists():st.download_button(label,path.read_bytes(),file_name=file)
    st.markdown('[Microdatos ATUS](https://www.inegi.org.mx/programas/accidentes/) · [VMRC](https://www.inegi.org.mx/programas/vehiculosmotor/) · [Catálogo INEGI](https://www.inegi.org.mx/servicios/catalogounico/)')
c1,c2=st.columns(2)
with c1:estado=st.selectbox('Entidad federativa',list(ESTADOS),index=10,format_func=lambda k:f'{ESTADOS[k]} · {k}')
try:MUNICIPIOS_POR_CLAVE,catalog_source=get_catalog(estado)
except Exception as e:
    st.warning(str(e));st.info('Puedes cargar un respaldo JSON del catálogo oficial del estado.');cat=st.file_uploader('Catálogo JSON INEGI',type=['json'],key='cat_'+estado)
    if not cat:st.stop()
    try:MUNICIPIOS_POR_CLAVE=parse_catalog(json.loads(cat.getvalue()),estado);catalog_source='Catálogo aportado por usuario'
    except Exception as e:st.error(str(e));st.stop()
keys=sorted(MUNICIPIOS_POR_CLAVE,key=lambda k:MUNICIPIOS_POR_CLAVE[k])
with c2:municipio=st.selectbox('Municipio o alcaldía',keys,index=keys.index('11017') if '11017' in keys else 0,format_func=lambda k:f'{MUNICIPIOS_POR_CLAVE[k]} · {k}',key='municipio_'+estado)
st.caption(catalog_source)
if st.session_state.get('municipio_activo')!=municipio:
    st.session_state.municipio_activo=municipio;st.session_state.active_geometry=None;st.session_state.spatial_drawing=None
municipal_geometry=None;geometry_source='No disponible'
try:municipal_geometry,geometry_source=get_boundary(municipio)
except Exception as e:
    st.warning(f'No se pudo cargar el límite: {e}. Las estadísticas tabulares pueden continuar, pero no los análisis espaciales.')
    gu=st.file_uploader('Respaldo GeoJSON oficial WGS84 (con CVEGEO)',type=['geojson','json'],key='geo_'+municipio)
    if gu:
        try:municipal_geometry=parse_geometry(json.loads(gu.getvalue()),municipio);geometry_source='GeoJSON aportado por usuario; verificar procedencia'
        except Exception as e:st.error(str(e))
st.caption('Límite: '+geometry_source)
source_type=st.radio('Fuente de accidentes',['Base municipal / transparencia','Microdatos INEGI ATUS'],horizontal=True)
local_path=BASE_DIR/'data'/'municipios'/f'{municipio}.xlsx';default=local_path if local_path.exists() else (DATA if municipio=='11017' else None)
atus_summary=None
if source_type.startswith('Microdatos'):
    uploaded=st.file_uploader('CSV o ZIP oficial ATUS (un archivo anual o multianual)',type=['csv','zip'],key='atus_upload')
    default=None
else:
    uploaded=st.file_uploader('Base de accidentes municipal (.xlsx o .csv)',type=['xlsx','csv'],key='upload_'+municipio)
    if default and not uploaded:st.caption('Base predeterminada: '+str(default.relative_to(BASE_DIR)))
    if uploaded and not st.checkbox('Confirmo que la base corresponde al municipio seleccionado',key='confirm_'+municipio+'_'+hashlib.sha256(uploaded.getvalue()).hexdigest()[:12]):st.stop()
if not uploaded and not default:
    if municipal_geometry:st_folium(draw_boundary(municipal_geometry,MUNICIPIOS_POR_CLAVE[municipio]),height=550,use_container_width=True,returned_objects=[],key='empty_'+municipio)
    st.info('No hay una base cargada para este territorio. Esto no significa cero accidentes.');denom=rates(None,municipio,source_type,{});comparison(None,denom,municipio,MUNICIPIOS_POR_CLAVE);st.stop()
raw=uploaded.getvalue() if uploaded else default.read_bytes();filename=uploaded.name if uploaded else default.name
try:
    if source_type.startswith('Microdatos'):
        table,atus_summary=load_atus(raw,filename,municipio)
    else:table=load_table(raw,filename)
except Exception as e:st.error(f'No se pudo leer la base: {e}');st.stop()
if table.empty:
    if municipal_geometry:st_folium(draw_boundary(municipal_geometry,MUNICIPIOS_POR_CLAVE[municipio]),height=550,use_container_width=True,returned_objects=[],key='empty_data_'+municipio)
    st.info('El archivo no contiene filas de accidentes para esta clave. No se acredita un cero oficial.');denom=rates(None,municipio,source_type,{});comparison(atus_summary,denom,municipio,MUNICIPIOS_POR_CLAVE);st.stop()
with st.expander('Homologación y diccionario de categorías'):
    hom=st.checkbox('Aplicar equivalencias conservadoras',value=True)
    eq={k:v.copy() for k,v in DEFAULT_EQ.items()} if hom else {}
    if hom:
        entries=pd.DataFrame([(k,a,b) for k,v in eq.items() for a,b in v.items()],columns=['CAMPO','ORIGINAL','HOMOLOGADO']);st.dataframe(entries,hide_index=True);st.download_button('Diccionario CSV',entries.to_csv(index=False).encode('utf-8-sig'),'homologacion.csv')
        custom=st.file_uploader('Diccionario adicional CSV (CAMPO, ORIGINAL, HOMOLOGADO)',type=['csv'],key='dict')
        if custom:
            try:
                dct=read_table(custom.getvalue(),custom.name)
                for _,r in dct.iterrows():
                    if r.CAMPO not in TEXT or clean_text(r.ORIGINAL)=='Sin dato':raise ValueError('Campo no admitido o valor original faltante')
                    eq.setdefault(r.CAMPO,{})[clean_text(r.ORIGINAL)]=clean_text(r.HOMOLOGADO)
            except Exception as e:st.error(str(e));st.stop()
    st.caption('No se modifica el Excel original. No se deducen categorías ambiguas ni se separan automáticamente múltiples vehículos.')
try:full=prepare(table,eq)
except Exception as e:st.error(str(e));st.stop()
if not source_type.startswith('Microdatos') and 'CVEGEO' in full:
    from datos import key_series
    supplied=full.CVEGEO.notna() & full.CVEGEO.astype(str).str.strip().ne('')
    mismatches=supplied & key_series(full).ne(municipio)
    if mismatches.any():st.error(f'{int(mismatches.sum())} filas tienen clave municipal distinta. Corrige o separa el archivo antes de analizar.');st.stop()
# La clave municipal de ATUS es explícita; un archivo municipal se acepta por procedencia declarada.
classified=classify_coordinates(full[full.FECHA.notna()],municipal_geometry)
excluded=classified[~classified.geo_ok]
st.header('Auditoría de información')
a,b,c,d,e=st.columns(5);a.metric('Filas de entrada',f'{len(full):,}');b.metric('Fecha inválida',f'{full.FECHA.isna().sum():,}');c.metric('Dentro del municipio',f'{classified.geo_ok.sum():,}');d.metric('Sin coordenadas / inválidas',f'{classified.coord_estado.isin(["Sin coordenadas / no numéricas","Coordenadas inválidas"]).sum():,}');e.metric('Fuera del municipio',f'{classified.coord_estado.eq("Fuera del municipio (revisar)").sum():,}')
with st.expander('Detalle de auditoría y calidad'):
    st.dataframe(classified.coord_estado.value_counts().rename_axis('Clasificación').reset_index(name='Registros'),hide_index=True)
    quality=pd.DataFrame({'Campo':TEXT+['Fecha','Hora','Coordenadas verificadas'],'Disponibles':[int(full[k+' limpio'].ne('Sin dato').sum()) for k in TEXT]+[int(full.FECHA.notna().sum()),int(full.Hora.notna().sum()),int(classified.geo_ok.sum())]});quality['%']=quality.Disponibles/len(full)*100
    st.plotly_chart(px.bar(quality,x='%',y='Campo',orientation='h',range_x=[0,100]),use_container_width=True);st.caption(f'Filas candidatas a duplicado exacto: {full.duplicado_candidato.sum():,}; no se eliminan automáticamente. Los candidatos pueden representar eventos distintos.')
    audit_cols=['fila_excel','FECHA','LATITUD','LONGITUD','coord_estado'];st.download_button('Auditoría geográfica CSV',excluded[audit_cols].to_csv(index=False).encode('utf-8-sig'),'auditoria_geo.csv');st.download_button('Fechas inválidas y duplicados CSV',full.loc[full.FECHA.isna()|full.duplicado_candidato,['fila_excel','fecha_original','duplicado_candidato']].to_csv(index=False).encode('utf-8-sig'),'auditoria_fechas.csv');st.download_button('Completitud CSV',quality.to_csv(index=False).encode('utf-8-sig'),'completitud.csv')
if classified.empty:st.warning('No hay fechas válidas');denom=rates(None,municipio,source_type,{});comparison(atus_summary,denom,municipio,MUNICIPIOS_POR_CLAVE);st.stop()
mode=st.radio('Universo estadístico',['Municipal: fechas válidas, incluye ubicación no verificable','Solo coordenadas dentro del municipio (compatible V8)'],horizontal=False)
if mode.startswith('Solo'):df=classified[classified.geo_ok].copy()
else:df=classified[~classified.coord_estado.eq('Fuera del municipio (revisar)')].copy()
st.caption('Las coordenadas fuera del límite se excluyen por precaución. Los registros sin ubicación verificable conservan su pertenencia municipal declarada en modo municipal. Sin límite no se puede verificar la pertenencia espacial.')
if df.empty:
    if municipal_geometry:st_folium(draw_boundary(municipal_geometry,MUNICIPIOS_POR_CLAVE[municipio]),height=450,key='no_eligible',returned_objects=[],use_container_width=True)
    st.warning('No hay filas elegibles para este universo.');denom=rates(classified,municipio,source_type,{});comparison(atus_summary,denom,municipio,MUNICIPIOS_POR_CLAVE);st.stop()
st.header('01 / Explorador espacial y estadístico')
with st.expander('⚙ Filtros de investigación · abrir / cerrar',expanded=True):
    min_date,max_date=df['FECHA'].min().date(),df['FECHA'].max().date()
    r1,r2,r3=st.columns([1.4,1,1])
    with r1:period=st.date_input('Intervalo de fechas',(min_date,max_date),min_value=min_date,max_value=max_date)
    with r2:years=st.multiselect('Años',sorted(df['Año'].unique()))
    with r3:months=st.multiselect('Meses',list(range(1,13)),format_func=lambda x:MONTHS[x-1])
    r4,r5,r6=st.columns(3)
    with r4:days=st.multiselect('Días de la semana',list(range(7)),format_func=lambda x:DAYS[x])
    with r5:franjas=st.multiselect('Periodo del día',['Madrugada','Mañana','Tarde','Noche'],help='Madrugada 00:00–05:59; Mañana 06:00–11:59; Tarde 12:00–17:59; Noche 18:00–23:59. Sin selección: todos.')
    with r6:include_unknown_hours=st.checkbox('Incluir accidentes sin hora',value=True)
    r7,r8,r9=st.columns(3)
    with r7:colonies=st.multiselect('Colonias',sorted(df['COLONIA limpio'].unique()))
    with r8:types=st.multiselect('Tipo de accidente',sorted(df['TIPO DE ACCIDENTE limpio'].unique()))
    with r9:causes=st.multiselect('Causas',sorted(df['CAUSA limpio'].unique()))
    vehicles=st.multiselect('Vehículos participantes',sorted(df['VEHÍCULOS PARTICIPANTES limpio'].unique()))
if not isinstance(period,(tuple,list)) or len(period)!=2:
    st.info('Selecciona las dos fechas del intervalo.');st.stop()
start,end=period
sub=df.copy()
for col,selection in [('Año',years),('Mes',months),('Día',days),('COLONIA limpio',colonies),('TIPO DE ACCIDENTE limpio',types),('CAUSA limpio',causes),('VEHÍCULOS PARTICIPANTES limpio',vehicles)]:
    if selection:sub=sub[sub[col].isin(selection)]
sub=sub[(sub['Franja horaria'].isin(franjas) if franjas else sub['Hora'].notna()) | (sub['Hora'].isna() if include_unknown_hours else False)]

# Conservar la población filtrada SIN recorte temporal para comparaciones coherentes.
filtered_all_dates = sub.copy()
sub=sub[sub['FECHA'].dt.date.between(start,end)].copy()

st.markdown('#### Cartografía · capas y selección espacial')
if municipal_geometry and st.session_state.get('active_geometry'):
    p=prep(shape(st.session_state.active_geometry))
    def within_zone(x):
        return x[x.geo_ok & pd.Series([p.covers(Point(lon,lat)) if ok else False for lon,lat,ok in zip(x.lon,x.lat,x.geo_ok)],index=x.index)]
    sub=within_zone(sub).copy();filtered_all_dates=within_zone(filtered_all_dates).copy()
    st.info(f'Zona activa: {len(sub):,} eventos; los puntos sin coordenadas no pueden participar.')
geo=sub[sub.geo_ok].copy()
if municipal_geometry:
    m=draw_boundary(municipal_geometry,MUNICIPIOS_POR_CLAVE[municipio]);
    if st.session_state.get('active_geometry'):folium.GeoJson(st.session_state.active_geometry,style_function=lambda _:dict(color='#e69500',weight=3,fillOpacity=.1)).add_to(m)
    if not geo.empty:
        heat=folium.FeatureGroup(name='Densidad visual (todos)',show=True);HeatMap(geo[['lat','lon']].values.tolist(),radius=17,blur=14).add_to(heat);heat.add_to(m)
        # FastMarkerCluster utiliza todos los puntos, sin miles de objetos Python.
        FastMarkerCluster(geo[['lat','lon']].values.tolist(),name='Agrupamientos (todos)',show=False).add_to(m)
        if len(geo)<=20000:
            fc={'type':'FeatureCollection','features':[{'type':'Feature','properties':{},'geometry':{'type':'Point','coordinates':[float(x),float(y)]}} for x,y in zip(geo.lon,geo.lat)]}
            folium.GeoJson(fc,name='Puntos individuales (todos)',show=False,marker=folium.CircleMarker(radius=3,color='#be3344',fill=True,fill_opacity=.65,weight=1)).add_to(m)
        else:st.caption('La capa individual se deshabilita por encima de 20,000 puntos; agrupamientos y calor incluyen todos.')
    Draw(export=False,draw_options={'polyline':False,'circle':False,'circlemarker':False,'marker':False},edit_options={'edit':True}).add_to(m);folium.LayerControl(collapsed=False).add_to(m)
    res=st_folium(m,height=580,key='mapa_'+municipio,returned_objects=['all_drawings','last_active_drawing'],use_container_width=True) or {};drawings=res.get('all_drawings') or []
    if drawings:st.session_state.spatial_drawing=drawings[-1].get('geometry')
    a,b=st.columns(2)
    if a.button('Aplicar zona dibujada'):
        g=st.session_state.get('spatial_drawing')
        if g and g.get('type') in ('Polygon','MultiPolygon') and shape(g).is_valid and not shape(g).is_empty:st.session_state.active_geometry=g;st.rerun()
        else:st.warning('Dibuja un polígono válido.')
    if b.button('Quitar selección geográfica'):
        st.session_state.active_geometry=None;st.session_state.spatial_drawing=None;st.rerun()
else:st.info('Cartografía deshabilitada: límite no disponible.')
if sub.empty:
    st.warning('Sin eventos para los filtros activos. Cambia filtros o quita la zona.');denom=rates(classified,municipio,source_type,{});comparison(atus_summary,denom,municipio,MUNICIPIOS_POR_CLAVE);st.stop()
st.subheader(f'Indicadores · {MUNICIPIOS_POR_CLAVE[municipio]}')
a,b,c,d=st.columns(4)
a.metric('Accidentes',f'{len(sub):,}')
b.metric('Georreferenciados',f'{len(geo):,}')
c.metric('Municipio seleccionado',MUNICIPIOS_POR_CLAVE[municipio])
d.metric('Sin tipo especificado',f'{sub["TIPO DE ACCIDENTE limpio"].eq("Sin dato").sum():,}')
st.caption(f'Cartografía: OpenStreetMap · Clave {municipio} · {geometry_source}. Los indicadores utilizan el universo seleccionado; la cartografía solo puntos validados.')
st.subheader('Análisis estadístico')
left,right=st.columns(2)
with left:
    byyear=sub.groupby('Año').size().reset_index(name='Accidentes')
    st.plotly_chart(px.bar(byyear,x='Año',y='Accidentes',text_auto=True,title='Accidentes por año'),use_container_width=True)
    month=sub.groupby('Mes').size().reindex(range(1,13),fill_value=0).reset_index(name='Accidentes')
    month['Mes']=month['Mes'].map(dict(enumerate(MONTHS,1)))
    st.plotly_chart(px.bar(month,x='Mes',y='Accidentes',category_orders={'Mes':MONTHS},title='Por mes'),use_container_width=True)
    franjas_df=sub['Franja horaria'].value_counts().reindex(['Madrugada','Mañana','Tarde','Noche','Sin hora'],fill_value=0).rename_axis('Periodo').reset_index(name='Accidentes')
    st.plotly_chart(px.bar(franjas_df,x='Periodo',y='Accidentes',title='Por periodo del día'),use_container_width=True)
with right:
    trend=sub.groupby(sub.FECHA.dt.to_period('M')).size().reset_index(name='Accidentes');trend['FECHA']=trend['FECHA'].dt.to_timestamp()
    st.plotly_chart(px.line(trend,x='FECHA',y='Accidentes',markers=True,title='Evolución mensual (meses con registros)'),use_container_width=True)
    dow=sub.groupby('Día').size().reindex(range(7),fill_value=0).reset_index(name='Accidentes');dow['Día']=dow['Día'].map(dict(enumerate(DAYS)))
    st.plotly_chart(px.bar(dow,x='Día',y='Accidentes',category_orders={'Día':DAYS},title='Por día de semana'),use_container_width=True)
    typ=sub['TIPO DE ACCIDENTE limpio'].value_counts().head(12).sort_values().reset_index();typ.columns=['Tipo','Accidentes']
    st.plotly_chart(px.bar(typ,x='Accidentes',y='Tipo',orientation='h',title='Tipos (incluye Sin dato)'),use_container_width=True)
for col,title in [('COLONIA limpio','Colonias'),('CAUSA limpio','Causas'),('VEHÍCULOS PARTICIPANTES limpio','Participantes'),('CALLE1 limpio','Calles principales')]:
    values=sub.loc[sub[col]!='Sin dato',col].value_counts().head(15).sort_values().reset_index();values.columns=['Categoría','Accidentes']
    st.plotly_chart(px.bar(values,x='Accidentes',y='Categoría',orientation='h',title=title+' (con información)'),use_container_width=True)
st.subheader('Intersecciones con más accidentes registrados')
st.caption('Ranking basado en los nombres de CALLE1 y CALLE2, sin importar el orden. Una intersección se cuenta por registro, no por vehículos. Los nombres de calles pueden tener variantes ortográficas; el ranking es exploratorio y no sustituye una geocodificación de cruces.')
inter=sub[(sub['CALLE1 limpio']!='Sin dato') & (sub['CALLE2 limpio']!='Sin dato')].copy()
inter=inter[inter['CALLE1 limpio']!=inter['CALLE2 limpio']].copy()
if not inter.empty:
    inter['Cruce']=inter.apply(lambda r:' / '.join(sorted([r['CALLE1 limpio'],r['CALLE2 limpio']])),axis=1)
    ranking=inter.groupby('Cruce',as_index=False).size().rename(columns={'size':'Accidentes'}).sort_values(['Accidentes','Cruce'],ascending=[False,True])
    top_n=st.slider('Número de intersecciones a mostrar',5,30,15,5)
    top=ranking.head(top_n)
    st.plotly_chart(px.bar(top.sort_values('Accidentes'),x='Accidentes',y='Cruce',orientation='h',title='Intersecciones con más registros'),use_container_width=True)
    st.dataframe(ranking,hide_index=True,use_container_width=True)
    st.download_button('Descargar ranking de intersecciones',ranking.to_csv(index=False).encode('utf-8-sig'),file_name='intersecciones_v3.csv',mime='text/csv')
    st.caption(f'Cruces analizables: {len(inter):,} de {len(sub):,} registros filtrados. El resto tiene calles no especificadas o iguales.')
else:st.info('No hay intersecciones con ambas calles identificadas en esta selección.')

st.subheader('Puntos críticos · evolución anual de intersecciones')
st.caption('Las intersecciones se agrupan por pares de nombres de calles normalizados. No se infiere una localización exacta del cruce ni una tasa de riesgo. El análisis respeta los filtros de investigación y la zona geográfica activa, pero no el rango principal de fechas. Los años ausentes no se interpretan como cero a nivel municipal.')

def build_intersections(data):
    valid=data[(data['CALLE1 limpio']!='Sin dato') & (data['CALLE2 limpio']!='Sin dato') & (data['CALLE1 limpio']!=data['CALLE2 limpio'])].copy()
    if not valid.empty:
        valid['Cruce']=[' / '.join(sorted((a,b))) for a,b in zip(valid['CALLE1 limpio'],valid['CALLE2 limpio'])]
    return valid

all_inter=build_intersections(filtered_all_dates)
year_list=sorted(filtered_all_dates['Año'].unique().tolist())
if len(year_list)>=2 and not all_inter.empty:
    y1,y2=st.columns(2)
    base_year=y1.selectbox('Año base',year_list,index=max(0,len(year_list)-2),key='v4_base')
    target_year=y2.selectbox('Año de comparación',year_list,index=len(year_list)-1,key='v4_target')
    min_events=st.slider('Mínimo de accidentes en alguno de los dos años',1,20,3,key='v4_min_events')
    if base_year==target_year:
        st.info('Selecciona dos años diferentes para calcular variaciones.')
    else:
        year_counts=all_inter[all_inter['Año'].isin([base_year,target_year])].groupby(['Cruce','Año']).size().unstack(fill_value=0)
        for yr in (base_year,target_year):
            if yr not in year_counts:year_counts[yr]=0
        summary=year_counts[[base_year,target_year]].rename(columns={base_year:'Base',target_year:'Comparado'}).reset_index()
        summary=summary[summary[['Base','Comparado']].max(axis=1)>=min_events].copy()
        summary['Cambio absoluto']=summary['Comparado']-summary['Base']
        summary['Cambio %']=np.where(summary['Base']>0,100*summary['Cambio absoluto']/summary['Base'],np.nan)
        summary['Tendencia']=np.select([summary['Cambio absoluto']>0,summary['Cambio absoluto']<0],['Aumentó','Disminuyó'],default='Sin cambio')
        summary['Cambio %']=summary['Cambio %'].round(1)
        st.caption('Un cambio de 0 a un valor positivo se muestra como porcentaje no calculable, no como crecimiento infinito. El umbral se aplica al mayor conteo entre los dos años.')
        k1,k2,k3=st.columns(3)
        k1.metric('Cruces analizados',f'{len(summary):,}')
        k2.metric('Con aumento',f'{(summary["Tendencia"]=="Aumentó").sum():,}')
        k3.metric('Con disminución',f'{(summary["Tendencia"]=="Disminuyó").sum():,}')
        if not summary.empty:
            sort_mode=st.selectbox('Ordenar ranking',['Mayor aumento','Mayor disminución','Mayor número en año comparado'],key='v4_sort')
            if sort_mode=='Mayor aumento':ordered=summary.sort_values(['Cambio absoluto','Comparado'],ascending=[False,False])
            elif sort_mode=='Mayor disminución':ordered=summary.sort_values(['Cambio absoluto','Base'],ascending=[True,False])
            else:ordered=summary.sort_values(['Comparado','Cambio absoluto'],ascending=[False,False])
            top=ordered.head(15).copy()
            fig=px.bar(top.sort_values('Cambio absoluto'),x='Cambio absoluto',y='Cruce',orientation='h',color='Tendencia',color_discrete_map={'Aumentó':'#c0392b','Disminuyó':'#16806b','Sin cambio':'#7f8c8d'},title=f'Cambio de accidentes: {base_year} → {target_year}')
            st.plotly_chart(fig,use_container_width=True)
            st.dataframe(ordered.rename(columns={'Base':str(base_year),'Comparado':str(target_year)}),hide_index=True,use_container_width=True)
            st.download_button('Descargar comparativo de intersecciones',ordered.to_csv(index=False).encode('utf-8-sig'),file_name=f'cruces_{base_year}_{target_year}.csv',mime='text/csv')
            selected=st.selectbox('Explorar evolución de una intersección',ordered['Cruce'].tolist(),key='v4_cross')
            evolution=all_inter[all_inter['Cruce']==selected].groupby('Año').size().reindex(year_list,fill_value=0).rename_axis('Año').reset_index(name='Accidentes')
            st.plotly_chart(px.line(evolution,x='Año',y='Accidentes',markers=True,title=f'Evolución anual · {selected}'),use_container_width=True)
            # Sostenida = al menos 3 años consecutivos con incrementos estrictos; solo describe conteos.
            if len(evolution)>=3:
                vals=evolution['Accidentes'].tolist()
                rising=any(year_list[i+2]-year_list[i]==2 and vals[i]<vals[i+1]<vals[i+2] for i in range(len(vals)-2))
                falling=any(year_list[i+2]-year_list[i]==2 and vals[i]>vals[i+1]>vals[i+2] for i in range(len(vals)-2))
                st.caption(('Hay al menos tres años consecutivos con aumentos de registros. ' if rising else '')+('Hay al menos tres años consecutivos con disminuciones de registros. ' if falling else '')+('Estas tendencias descriptivas no implican causalidad ni riesgo ajustado por tránsito.'))
        else:st.info('No hay intersecciones que alcancen el umbral seleccionado.')
else:st.info('Se requieren al menos dos años y cruces con ambas calles identificadas para el análisis.')


manifest={'version':VERSION,'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'municipio':municipio,'entidad':estado,'nombre':MUNICIPIOS_POR_CLAVE[municipio],'fuente':source_type,'archivo':filename,'sha256':hashlib.sha256(raw).hexdigest(),'limite_fuente':geometry_source,'limite_sha256':hashlib.sha256(json.dumps(municipal_geometry,sort_keys=True).encode()).hexdigest() if municipal_geometry else None,'filas_entrada':len(full),'fechas_invalidas':int(full.FECHA.isna().sum()),'duplicados_candidatos':int(full.duplicado_candidato.sum()),'auditoria':classified.coord_estado.value_counts().to_dict(),'universo':mode,'filtros':{'inicio':str(start),'fin':str(end),'años':list(years),'meses':list(months),'dias':list(days),'franjas':franjas,'incluir_sin_hora':include_unknown_hours,'colonias':colonies,'tipos':types,'causas':causes,'vehiculos':vehicles,'zona':st.session_state.get('active_geometry')},'equivalencias':eq,'filtrados':len(sub),'geo_filtrados':len(geo)}
if any(k in sub for k in ['SEVERIDAD','LESIONADOS','FALLECIDOS']):
    st.subheader('Severidad y víctimas (cuando están disponibles)')
    if 'SEVERIDAD' in sub:st.dataframe(sub.SEVERIDAD.map(clean_text).value_counts().rename_axis('Severidad').reset_index(name='Accidentes'),hide_index=True)
    for k in ['LESIONADOS','FALLECIDOS']:
        if k in sub:
            v=pd.to_numeric(sub[k],errors='coerce').where(lambda x:x>=0);st.metric(k.title()+' reportados',f'{v.sum():,.0f}' if v.notna().any() else 'Sin dato');st.caption(f'Registros con información: {v.notna().sum():,}/{len(v):,}; no se imputan faltantes.')
denom=rates(classified,municipio,source_type,manifest);comparison(atus_summary,denom,municipio,MUNICIPIOS_POR_CLAVE,manifest)
analysis_geometry=municipal_geometry
if municipal_geometry and st.session_state.get('active_geometry'):
    from shapely.geometry import mapping
    intersect=shape(municipal_geometry).intersection(shape(st.session_state.active_geometry));analysis_geometry=mapping(intersect) if not intersect.is_empty and intersect.geom_type in ('Polygon','MultiPolygon') else None
from importlib.metadata import version as package_version
manifest['librerias']={p:package_version(p) for p in ['pandas','numpy','scipy','scikit-learn','pyproj','shapely','streamlit','folium']}
scientific(sub,geo,analysis_geometry,manifest)
