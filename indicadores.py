"""Indicadores anuales, comparación municipal y referencias territoriales."""
import hashlib,json
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import folium
from branca.colormap import LinearColormap
from streamlit_folium import st_folium
from datos import read_table
from territorio import ESTADOS,catalog,boundary
from comparativa import METRICS,normalize_annual,with_rates,time_panel,endpoints,benchmark

@st.cache_data(ttl=3600,show_spinner=False)
def names_for(state):return catalog(state)[0]
@st.cache_data(ttl=3600,show_spinner=False)
def polygon_for(code):return boundary(code)[0]

def rates(classified,code,source_type,manifest):
    st.header('Indicadores anuales y comparación territorial')
    st.caption('Indicadores del municipio antes de filtros del mapa; los accidentes sin fecha y, para bases municipales, fuera del límite se excluyen. No se mide exposición por viaje.')
    st.markdown('**Denominadores por año** · CSV/XLSX con CVEGEO, ANIO, VEHICULOS, POBLACION y opcional FUENTE. Una fila por municipio y año. No se extrapolan faltantes.')
    st.download_button('Plantilla de denominadores CSV',b'CVEGEO,ANIO,VEHICULOS,POBLACION,FUENTE\n','denominadores.csv')
    up=st.file_uploader('Parque vehicular y/o población anual',type=['csv','xlsx'],key='denoms')
    d=None
    if up:
        try:
            d=normalize_annual(read_table(up.getvalue(),up.name),True);manifest['denominadores_sha256']=hashlib.sha256(up.getvalue()).hexdigest();st.caption(f'Denominadores disponibles: {d.CVEGEO.nunique():,} municipios y {len(d):,} filas municipio-año. Se reutilizan en la comparación.')
        except Exception as e:st.error(f'Denominadores: {e}')
    else:st.info('Carga datos VMRC o población oficiales para calcular tasas. No se inventan denominadores.')
    if classified is not None:
        raw=classified[classified.FECHA.notna()];raw=raw if source_type.startswith('Microdatos') else raw[~raw.coord_estado.eq('Fuera del municipio (revisar)')];n=raw.groupby('Año').size().rename('Accidentes').reset_index().rename(columns={'Año':'ANIO'});n['ANIO']=n.ANIO.astype(int);n['CVEGEO']=code
        if not n.empty:
            t=with_rates(n,d);st.dataframe(t,hide_index=True)
            if d is not None:
                st.warning('Verifica cobertura anual completa y que el denominador corresponda al municipio y año. No se certifica automáticamente.')
                st.plotly_chart(px.line(t,x='ANIO',y=METRICS[1:],markers=True),use_container_width=True);st.download_button('Tasas CSV',t.to_csv(index=False).encode('utf-8-sig'),'tasas.csv')
    return d

def choropleth(table,metric,geometries,labels):
    t=table.set_index('CVEGEO');vals=t[metric].dropna();vmin=0.;vmax=max(1e-12,float(vals.max())) if len(vals) else 1.
    cmap=LinearColormap(['#ffffcc','#feb24c','#f03b20','#800026'],vmin=vmin,vmax=vmax,caption=metric)
    fs=[]
    for code,g in geometries.items():
        v=t.loc[code,metric] if code in t.index else np.nan;fs.append({'type':'Feature','geometry':g,'properties':{'Municipio':labels.get(code,code),'Valor':float(v) if pd.notna(v) else None,'Indicador':metric}})
    if not fs:return None
    m=folium.Map(tiles='OpenStreetMap',control_scale=True,prefer_canvas=True)
    layer=folium.GeoJson({'type':'FeatureCollection','features':fs},style_function=lambda f:dict(color='#475569',weight=1,fillOpacity=.75,fillColor='#d1d5db' if f['properties']['Valor'] is None else cmap(f['properties']['Valor'])),tooltip=folium.GeoJsonTooltip(fields=['Municipio','Indicador','Valor'])).add_to(m)
    m.fit_bounds(layer.get_bounds());cmap.add_to(m);return m

def comparison(summary,denom=None,active_code='11017',active_names=None,manifest=None):
    st.subheader('Comparación municipal')
    st.caption('Usa una fuente homogénea, sin sumar ATUS y transparencia. La comparación es independiente de los filtros de accidentes del mapa principal.')
    st.download_button('Plantilla comparación CSV',b'CVEGEO,ANIO,ACCIDENTES,NOM_MUN,FUENTE\n','comparacion_plantilla.csv')
    up=st.file_uploader('Resumen municipal anual (CVEGEO, ANIO, Accidentes)',type=['csv','xlsx'],key='comparison')
    try:
        if up:summary=read_table(up.getvalue(),up.name)
        if summary is None or summary.empty:st.info('Importa microdatos ATUS o un resumen municipal compatible para comparar.');return
        summary=normalize_annual(summary);t=with_rates(summary,denom)
        if up and manifest is not None:manifest['comparacion_sha256']=hashlib.sha256(up.getvalue()).hexdigest()
        st.caption('Fuente: '+('Resumen cargado (sustituye el resumen ATUS, no lo suma)' if up else 'Microdatos ATUS importados; conteos de eventos con fecha válida'))
        if up and not st.checkbox('Confirmo que los municipios tienen criterios de registro comparables y una fuente homogénea',key='comparison_confirm_'+hashlib.sha256(up.getvalue()).hexdigest()[:12]):return
        states=sorted(t.CVEGEO.str[:2].unique());a,b=st.columns(2);state_sel=a.multiselect('Entidades para comparar',states,default=[active_code[:2]] if active_code[:2] in states else states[:1],format_func=lambda s:ESTADOS.get(s,s),key='comp_states')
        if not state_sel:return
        labels={}
        if 'NOM_MUN' in summary:
            for code,x in summary.groupby('CVEGEO'):
                v=x.NOM_MUN.dropna().astype(str).str.strip();v=v[v.ne('')]
                if len(v):labels[code]=v.iloc[0]
        if active_names:labels.update(active_names)
        # No bloquea comparación si falla el catálogo; claves y estado permanecen visibles.
        if b.checkbox('Resolver nombres con el catálogo INEGI',value=True,key='comp_names'):
            missing=[]
            for s in state_sel:
                codes=t.loc[t.CVEGEO.str.startswith(s),'CVEGEO'].unique()
                if any(c not in labels for c in codes):
                    try:labels.update(names_for(s))
                    except Exception:missing.append(ESTADOS[s])
            if missing:st.caption('Catálogo no disponible para '+', '.join(missing)+'. Se usan nombres aportados o claves.')
        def label(c):return f'{labels.get(c,"Municipio "+c)} · {ESTADOS.get(c[:2],c[:2])} ({c})'
        opts=sorted(t.loc[t.CVEGEO.str[:2].isin(state_sel),'CVEGEO'].unique(),key=label);sel=st.multiselect('Municipios para comparar (hasta 12)',opts,default=([active_code]+[c for c in opts if c!=active_code][:1]) if active_code in opts else opts[:2],format_func=label,max_selections=12,key='comp_municipios')
        if not sel:return
        a,b=st.columns(2);metric=a.selectbox('Indicador de comparación',METRICS,key='comp_metric');years=sorted(t.ANIO.unique());start,end=(years[0],years[-1]) if len(years)==1 else b.select_slider('Periodo de comparación',options=list(range(years[0],years[-1]+1)),value=(years[0],years[-1]),key='comp_period')
        if metric!=METRICS[0] and not t.loc[t.CVEGEO.isin(sel),metric].notna().any():st.warning('No hay denominadores compatibles para los municipios y años seleccionados. Carga la tabla anual de población o vehículos.')
        panel=time_panel(t,sel,start,end,metric);panel['Municipio']=panel.CVEGEO.map(label);panel['Estado']=panel.CVEGEO.str[:2].map(ESTADOS)
        fig=px.line(panel,x='ANIO',y=metric,color='Municipio',markers=True,title=metric+' · evolución anual');fig.update_traces(connectgaps=False)
        st.markdown('**Referencias territoriales**')
        st.caption('Promedio de conteos por municipio o tasa agrupada (suma de eventos / suma de denominadores de los mismos registros). Solo municipios presentes con valores válidos; no es un promedio oficial estatal/nacional si la cobertura es parcial. No se sustituye un dato ausente por cero.')
        refopts=st.multiselect('Mostrar referencias de la base',['Estatal','Nacional'],default=[],key='comp_refs');refs=[]
        specs=[(f'Referencia estatal · {ESTADOS[s]}',[s]) for s in sorted(set(c[:2] for c in sel)) if 'Estatal' in refopts]+([('Referencia nacional · base cargada',None)] if 'Nacional' in refopts else [])
        for name,states_ in specs:
            r=benchmark(t[t.ANIO.between(start,end)],metric,states_).set_index('ANIO').reindex(range(start,end+1)).rename_axis('ANIO').reset_index();r['Referencia']=name;refs.append(r);fig.add_trace(go.Scatter(x=r.ANIO,y=r.Valor,name=name,mode='lines+markers',line={'dash':'dash'},connectgaps=False,customdata=r[['Municipios con dato','Municipios con fila']],hovertemplate='%{y:.2f}<br>Municipios con dato: %{customdata[0]} / %{customdata[1]}<extra></extra>'))
        st.plotly_chart(fig,use_container_width=True)
        if refs:st.dataframe(pd.concat(refs,ignore_index=True),hide_index=True)
        st.markdown('**Variación anual y del periodo**');st.caption('La variación porcentual requiere dato del año anterior o inicial, mayor que cero. Si falta un año no se interpola. Los cambios son descriptivos.')
        st.plotly_chart(px.bar(panel,x='ANIO',y='Variación anual %',color='Municipio',barmode='group'),use_container_width=True)
        changes=endpoints(panel,start,end,metric);changes.insert(1,'Municipio',changes.CVEGEO.map(label));st.dataframe(changes,hide_index=True)
        rank_year=st.selectbox('Año para ranking y mapa',list(range(start,end+1)),index=end-start,key='comp_rank_year');rank=panel[panel.ANIO.eq(rank_year)].copy()
        scope=st.radio('Alcance del ranking',['Municipios seleccionados','Todos los municipios de las entidades elegidas'],horizontal=True,key='comp_rank_scope')
        ranking=rank.copy() if scope.startswith('Municipios seleccionados') else t[t.CVEGEO.str[:2].isin(state_sel)&t.ANIO.eq(rank_year)].copy()
        ranking['Municipio']=ranking.CVEGEO.map(label);ranking=ranking.sort_values(metric,ascending=False,na_position='last');ranking['Posición']=ranking[metric].rank(method='min',ascending=False).astype('Int64');st.markdown('**Ranking por '+metric.lower()+'**');st.dataframe(ranking[['Posición','Municipio',metric]],hide_index=True);st.caption('Los valores faltantes no reciben posición; los municipios sin fila para el año no se incluyen. Mayor tasa observada no equivale a mayor riesgo individual. El mapa se limita a la selección de hasta 12 municipios.')
        valid=ranking[ranking[metric].notna()].head(25);st.plotly_chart(px.bar(valid.sort_values(metric),x=metric,y='Municipio',orientation='h',title='Hasta 25 primeros municipios'),use_container_width=True);st.download_button('Ranking CSV',ranking.to_csv(index=False).encode('utf-8-sig'),'ranking_municipal.csv')
        sig=hashlib.sha256(json.dumps([sorted(sel),rank_year,metric],ensure_ascii=False).encode()+pd.util.hash_pandas_object(rank[['CVEGEO',metric]],index=False).values.tobytes()).hexdigest()
        if st.button('Cargar mapa coroplético de municipios seleccionados',key='comp_map_button'):
            gs={};failed=[]
            with st.spinner('Consultando límites oficiales de los municipios seleccionados…'):
                for c in sel:
                    try:gs[c]=polygon_for(c)
                    except Exception:failed.append(label(c))
            st.session_state['comp_map']=(sig,gs,failed)
        r=st.session_state.get('comp_map')
        if r and r[0]==sig:
            if r[2]:st.warning('Sin límite disponible: '+', '.join(r[2]))
            m=choropleth(rank,metric,r[1],{c:label(c) for c in sel})
            if m:st_folium(m,key='comp_map_'+sig[:12],height=500,use_container_width=True,returned_objects=[]);st.caption('Gris: sin dato para el año e indicador. El mapa solo representa los municipios seleccionados con límites disponibles.')
        st.dataframe(panel,hide_index=True);st.download_button('Comparación CSV',panel.to_csv(index=False).encode('utf-8-sig'),'comparacion.csv');st.download_button('Variación del periodo CSV',changes.to_csv(index=False).encode('utf-8-sig'),'variacion_periodo.csv')
        if refs:st.download_button('Referencias territoriales CSV',pd.concat(refs,ignore_index=True).to_csv(index=False).encode('utf-8-sig'),'referencias.csv')
        if manifest is not None:manifest['comparacion']={'fuente':'resumen cargado' if up else 'ATUS','municipios':sel,'indicador':metric,'periodo':[int(start),int(end)],'ranking_anio':int(rank_year),'ranking_alcance':scope,'referencias':refopts,'faltantes':'no imputados'}
    except Exception as e:st.error(f'Comparación: {e}')
