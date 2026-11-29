import io,json,hashlib
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import folium
from streamlit_folium import st_folium
from shapely.geometry import shape
from espacial import grid_data,kde_grid,spatial_stats,clusters,grid_geojson

def download_figure(fig,name):
    # Kaleido/Chrome no necesarios: HTML interactivo y datos; figura raster vía matplotlib aparte.
    st.download_button('Descargar gráfica HTML',fig.to_html(include_plotlyjs=True).encode(),name+'.html',key='html_'+name)

def scientific(sub,geo,geometry,manifest):
    st.header('Laboratorio científico')
    st.caption('Los métodos operan sobre el subconjunto filtrado y georreferenciado. Los conteos no equivalen a riesgo por viaje.')
    tabs=st.tabs(['Matriz temporal','Densidad y agrupamientos','Autocorrelación espacial','Exportación reproducible'])
    with tabs[0]:
        m=pd.crosstab(sub.Hora,sub['Día']).reindex(index=range(24),columns=range(7),fill_value=0);m.columns=['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'];m.index.name='Hora'
        fig=px.imshow(m,labels={'x':'Día','y':'Hora','color':'Accidentes'},aspect='auto',color_continuous_scale='Blues',title='Hora × día de semana');st.plotly_chart(fig,use_container_width=True)
        st.caption(f'Excluidos por hora desconocida: {sub.Hora.isna().sum():,}.');st.download_button('Matriz CSV',m.to_csv().encode('utf-8-sig'),'matriz_temporal.csv');download_figure(fig,'matriz_temporal')
        import matplotlib
        matplotlib.use('Agg');import matplotlib.pyplot as plt
        fig2,ax=plt.subplots(figsize=(6,7));im=ax.imshow(m,aspect='auto',cmap='Blues');ax.set_xticks(range(7),m.columns);ax.set_yticks(range(24));ax.set_ylabel('Hora');fig2.colorbar(im,ax=ax,label='Accidentes');fig2.tight_layout();buf=io.BytesIO();fig2.savefig(buf,format='jpg',dpi=300);plt.close(fig2);st.download_button('Matriz JPG (300 dpi)',buf.getvalue(),'matriz_temporal.jpg',mime='image/jpeg')
    # Botones optativos evitan cálculos costosos en cada cambio de filtro; hash invalida resultados previos.
    sig=hashlib.sha256(pd.util.hash_pandas_object(geo[['lat','lon']],index=True).values.tobytes()+json.dumps(geometry,sort_keys=True).encode()).hexdigest()
    with tabs[1]:
        if geometry is None or geo.empty:st.info('Se requieren coordenadas verificadas y límite municipal.')
        else:
            st.markdown('**Densidad Kernel sobre malla métrica**')
            c1,c2=st.columns(2);cell=c1.number_input('Resolución KDE (m)',100,10000,500,100);bw=c2.number_input('Ancho de banda gaussiano (m)',100,15000,1000,100)
            st.caption('KDE aproximada por convolución gaussiana de conteos; densidad en eventos/km². No corrige efectos de borde ni exposición. Aumenta resolución de celda si el municipio es muy extenso.')
            if st.button('Calcular KDE'):
                try:
                    if bw<cell:raise ValueError('Usa ancho de banda igual o mayor que la resolución.')
                    hist,cs,origin,inv=grid_data(geo,geometry,cell);density=kde_grid(hist,cell,bw);table=pd.DataFrame({'densidad': [float(density[j,i]) for i,j,*_ in cs]});g=grid_geojson(cs,inv,table);st.session_state['kde_result']=(sig,cell,bw,g,density,origin)
                except Exception as e:st.error(str(e))
            r=st.session_state.get('kde_result')
            if r and r[:3]==(sig,cell,bw):
                _,_,_,g,density,origin=r;render_grid(g,geometry,'densidad','kde_map');st.download_button('KDE GeoJSON',json.dumps(g).encode(),'kde.geojson');manifest['KDE']={'celda_m':cell,'ancho_banda_m':bw}
            st.markdown('**DBSCAN**');a,b=st.columns(2);eps=a.number_input('Radio de vecindad (m)',25,5000,150,25);mins=b.number_input('Mínimo de eventos',2,100,5)
            if st.button('Calcular DBSCAN'):
                try:st.session_state['dbscan_result']=(sig,eps,mins,clusters(geo,geometry,eps,mins))
                except Exception as e:st.error(str(e))
            r=st.session_state.get('dbscan_result')
            if r and r[:3]==(sig,eps,mins):
                labels=r[3];g=geo[['lat','lon']].copy();g['Grupo']=labels.astype(str);st.metric('Grupos',len(set(labels)-{-1}));st.caption(f'Ruido (-1): {(labels==-1).sum():,}. Agrupación exploratoria, no prueba de significación.')
                fig=px.scatter_mapbox(g,lat='lat',lon='lon',color='Grupo',zoom=10,mapbox_style='open-street-map',height=500);st.plotly_chart(fig,use_container_width=True);st.download_button('Grupos CSV',g.to_csv(index=False).encode('utf-8-sig'),'dbscan.csv');manifest['DBSCAN']={'eps_m':eps,'min_samples':mins}
    with tabs[2]:
        if geometry is None or geo.empty:st.info('Sin eventos georreferenciados.')
        else:
            a,b=st.columns(2);cell2=a.number_input('Tamaño de cuadrícula (m)',250,20000,1000,250);perms=b.selectbox('Permutaciones',[199,499,999],index=1)
            st.caption('Celdas que intersectan el municipio, incluso sin registros; pesos reina, Moran con pesos estandarizados por fila, Gi* binario con celda focal. Permutación global bilateral; ajuste Benjamini–Hochberg para pruebas locales. Los bordes tienen áreas diferentes; resultados sensibles a la escala y no ajustados por tráfico.')
            if st.button('Calcular Moran y Gi*'):
                try:
                    hist,cs,origin,inv=grid_data(geo,geometry,cell2);I,p,t=spatial_stats(cs,perms);g=grid_geojson(cs,inv,t);st.session_state['spatial_result']=(sig,cell2,perms,I,p,t,g)
                except Exception as e:st.error(str(e))
            r=st.session_state.get('spatial_result')
            if r and r[:3]==(sig,cell2,perms):
                _,_,_,I,p,t,g=r;a,b=st.columns(2);a.metric('Moran global I',f'{I:.4f}');b.metric('p de permutación',f'{p:.4f}');kind=st.radio('Capa',['Gi_clase','LISA'],horizontal=True);render_grid(g,geometry,kind,'spatial_map');st.dataframe(t,use_container_width=True);st.download_button('Resultados espaciales GeoJSON',json.dumps(g).encode(),'moran_gi.geojson');st.download_button('Estadísticas locales CSV',t.to_csv(index=False).encode('utf-8-sig'),'moran_gi.csv');manifest['Moran_Gi']={'celda_m':cell2,'permutaciones':perms,'semilla':42,'I':I,'p':p}
    with tabs[3]:
        st.json(manifest,expanded=False);st.download_button('Manifiesto JSON',json.dumps(manifest,ensure_ascii=False,indent=2,default=str).encode(),'manifiesto.json')
        # Solo agregados, no columnas desconocidas de la fuente.
        buf=io.BytesIO()
        with pd.ExcelWriter(buf,engine='openpyxl') as w:
            sub.groupby('Año').size().rename('Accidentes').to_excel(w,sheet_name='Anual');sub.groupby(['Año','Mes']).size().rename('Accidentes').to_excel(w,sheet_name='Mensual');m.to_excel(w,sheet_name='Hora_dia');sub['TIPO DE ACCIDENTE limpio'].value_counts().to_excel(w,sheet_name='Tipos');sub['CAUSA limpio'].value_counts().to_excel(w,sheet_name='Causas')
        st.download_button('Tablas estadísticas XLSX',buf.getvalue(),'resultados.xlsx')
        if st.button('Preparar figuras científicas (JPG 300 dpi y SVG)'):
            import zipfile
            import matplotlib.pyplot as plt
            out=io.BytesIO()
            with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
                for name,series in [('anual',sub.groupby('Año').size()),('mensual',sub.groupby('Mes').size().reindex(range(1,13),fill_value=0)),('hora',sub.Hora.value_counts().reindex(range(24),fill_value=0)),('tipos',sub['TIPO DE ACCIDENTE limpio'].value_counts().head(12).sort_values())]:
                    f,ax=plt.subplots(figsize=(7,5));series.plot(kind='barh' if name=='tipos' else 'bar',ax=ax,color='#286fa8');ax.set_title('Accidentes registrados · '+name);f.tight_layout()
                    for ext in ['jpg','svg']:
                        b=io.BytesIO();f.savefig(b,format=ext,dpi=300);z.writestr(name+'.'+ext,b.getvalue())
                    plt.close(f)
            st.session_state['fig_export']=(hashlib.sha256(pd.util.hash_pandas_object(sub[['FECHA','Hora','TIPO DE ACCIDENTE limpio']],index=True).values.tobytes()).hexdigest(),out.getvalue())
        result=st.session_state.get('fig_export');signature=hashlib.sha256(pd.util.hash_pandas_object(sub[['FECHA','Hora','TIPO DE ACCIDENTE limpio']],index=True).values.tobytes()).hexdigest()
        if result and result[0]==signature:st.download_button('Descargar figuras ZIP',result[1],'figuras_cientificas.zip')
        if geometry is not None:st.download_button('Límite GeoJSON',json.dumps({'type':'Feature','properties':{'cvegeo':manifest['municipio']},'geometry':geometry}).encode(),'limite.geojson')

def render_grid(g,geometry,field,key):
    p=shape(geometry);a,b,c,d=p.bounds;m=folium.Map(location=[p.centroid.y,p.centroid.x],tiles='OpenStreetMap',prefer_canvas=True);m.fit_bounds([[b,a],[d,c]])
    maxv=max((f['properties'].get(field) or 0 for f in g['features']),default=1) if field=='densidad' else 1
    colors={'Caliente':'#b2182b','Frío':'#2166ac','Alto-alto':'#b2182b','Bajo-bajo':'#2166ac','Alto-bajo':'#ef8a62','Bajo-alto':'#67a9cf','No significativo':'#d9d9d9'}
    def style(f):
        v=f['properties'].get(field)
        return {'color':'#777','weight':.4,'fillColor':('#b2182b' if field=='densidad' else colors.get(v,'#ddd')),'fillOpacity':float(.08+.8*(v or 0)/max(maxv,1e-12)) if field=='densidad' else .65}
    folium.GeoJson(g,style_function=style,tooltip=folium.GeoJsonTooltip(fields=['celda','accidentes',field])).add_to(m);folium.GeoJson(geometry,style_function=lambda _:dict(color='#164e63',weight=2,fill=False)).add_to(m);st_folium(m,key=key,height=480,use_container_width=True,returned_objects=[])
