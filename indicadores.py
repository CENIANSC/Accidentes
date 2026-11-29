import io
import pandas as pd
import streamlit as st
import plotly.express as px
from datos import read_table,key_series

def rates(classified,code,source_type,manifest):
    st.header('Indicadores anuales y comparación territorial')
    st.caption('Se usa la base completa del municipio, antes de los filtros del mapa; se excluyen fechas inválidas y, en bases municipales, puntos fuera del municipio. La tasa no mide kilómetros recorridos ni riesgo individual.')
    raw=classified[classified.FECHA.notna() & ~classified.coord_estado.eq('Fuera del municipio (revisar)')];n=raw.groupby('Año').size().rename('Accidentes').reset_index();n['Año']=n['Año'].astype(int)
    if n.empty:return
    st.dataframe(n,hide_index=True)
    st.markdown('**Denominadores por año** · CSV/XLSX con CVEGEO, ANIO, VEHICULOS, POBLACION y opcional FUENTE. Usa un solo registro por municipio y año. No extrapola valores faltantes.')
    st.download_button('Plantilla de denominadores CSV',b'CVEGEO,ANIO,VEHICULOS,POBLACION,FUENTE\n','denominadores.csv')
    up=st.file_uploader('Parque vehicular y/o población anual',type=['csv','xlsx'],key='denoms')
    if up:
        try:
            d=read_table(up.getvalue(),up.name);d.columns=d.columns.str.strip().str.upper();d['CVEGEO']=key_series(d);d=d[d.CVEGEO==code].copy();d['Año']=pd.to_numeric(d.ANIO,errors='coerce');d=d[d['Año'].notna()];assert not d['Año'].duplicated().any(),'Hay denominadores repetidos por año'
            for k in ['VEHICULOS','POBLACION']:
                if k not in d:d[k]=float('nan')
                d[k]=pd.to_numeric(d[k],errors='coerce').where(lambda x:x>0)
            t=n.merge(d[['Año','VEHICULOS','POBLACION']+(['FUENTE'] if 'FUENTE' in d else [])],on='Año',how='left');t['Por 100 mil vehículos']=100000*t.Accidentes/t.VEHICULOS;t['Por 100 mil habitantes']=100000*t.Accidentes/t.POBLACION
            st.warning('Verifica que cada año tenga cobertura completa y que el denominador corresponda al mismo municipio y año. No se certifica automáticamente la cobertura.');st.dataframe(t,hide_index=True);st.plotly_chart(px.line(t,x='Año',y=['Por 100 mil vehículos','Por 100 mil habitantes'],markers=True),use_container_width=True);st.download_button('Tasas CSV',t.to_csv(index=False).encode('utf-8-sig'),'tasas.csv');import hashlib;manifest['denominadores_sha256']=hashlib.sha256(up.getvalue()).hexdigest()
        except Exception as e:st.error(f'Denominadores: {e}')
    else:st.info('Carga datos VMRC o población oficiales para calcular tasas. No se inventan denominadores.')

def comparison(summary):
    st.markdown('**Comparación municipal** · usa una fuente homogénea, sin sumar ATUS y transparencia.')
    up=st.file_uploader('Resumen municipal anual (CVEGEO, ANIO, Accidentes)',type=['csv','xlsx'],key='comparison')
    try:
        if up:
            summary=read_table(up.getvalue(),up.name);summary.columns=summary.columns.str.strip().str.upper();summary['CVEGEO']=key_series(summary);summary=summary.rename(columns={'ACCIDENTES':'Accidentes'})
        if summary is None or summary.empty:st.info('Importa microdatos ATUS o un resumen municipal compatible para comparar.');return
        summary=summary.copy();summary['ANIO']=pd.to_numeric(summary.ANIO,errors='coerce');summary['Accidentes']=pd.to_numeric(summary.Accidentes,errors='coerce');summary=summary[summary.ANIO.notna()&summary.Accidentes.ge(0)&summary.CVEGEO.str.fullmatch(r'\d{5}')];
        if summary.duplicated(['CVEGEO','ANIO']).any():raise ValueError('Una fila por municipio y año; hay duplicados.')
        opts=sorted(summary.CVEGEO.unique());sel=st.multiselect('Claves municipales para comparar',opts,default=opts[:min(2,len(opts))],max_selections=12);t=summary[summary.CVEGEO.isin(sel)].sort_values(['CVEGEO','ANIO']);st.plotly_chart(px.line(t,x='ANIO',y='Accidentes',color='CVEGEO',markers=True),use_container_width=True);st.dataframe(t,hide_index=True);st.download_button('Comparación CSV',t.to_csv(index=False).encode('utf-8-sig'),'comparacion.csv');st.caption('Sin fila no equivale a cero accidentes. Revisa cobertura y comparabilidad de los años.')
    except Exception as e:st.error(f'Comparación: {e}')
