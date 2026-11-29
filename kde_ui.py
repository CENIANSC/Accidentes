"""Interfaz KDE: resolución, comparación temporal y sensibilidad en escala compartida."""
import hashlib,io,json,zipfile
import numpy as np
import pandas as pd
import streamlit as st
import folium
from folium.plugins import FastMarkerCluster
from branca.colormap import LinearColormap
from streamlit_folium import st_folium
from shapely.geometry import shape
from matplotlib import colormaps
from densidad import raster_kde,geographic_rgba,raster_table,raster_geojson,figure_bytes


def render_kde(r,geo,maximum,key,show_points=False):
    p=shape(r['geometry']);a,b,c,d=p.bounds
    m=folium.Map(location=[p.centroid.y,p.centroid.x],tiles='OpenStreetMap',control_scale=True,prefer_canvas=True)
    rgba,bounds=geographic_rgba(r,maximum)
    folium.raster_layers.ImageOverlay(rgba,bounds=bounds,origin='upper',mercator_project=True,name='Densidad estimada',opacity=.9,interactive=False).add_to(m)
    folium.GeoJson(r['geometry'],name='Área analizada',style_function=lambda _:dict(color='#164e63',weight=2,fill=False)).add_to(m)
    folium.Marker(list(r['peak']),tooltip=f'Máximo de malla: {r["maximum"]:.3f} eventos/km²',icon=folium.Icon(color='red',icon='info-sign')).add_to(m)
    if show_points:
        if len(geo)<=20000:
            fc={'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[float(x),float(y)]},'properties':{}} for x,y in zip(geo.lon,geo.lat)]}
            folium.GeoJson(fc,name='Eventos originales',marker=folium.CircleMarker(radius=2,color='#25334a',fill=True,fill_opacity=.65,weight=.5)).add_to(m)
        else:FastMarkerCluster(geo[['lat','lon']].values.tolist(),name='Eventos originales agrupados').add_to(m)
    LinearColormap([colormaps['YlOrRd'](x)[:3] for x in np.linspace(0,1,12)],vmin=0,vmax=max(maximum,1e-12),caption='Densidad estimada (eventos/km²)').add_to(m)
    folium.LayerControl().add_to(m);m.fit_bounds([[b,a],[d,c]]);st_folium(m,key=key,height=500,use_container_width=True,returned_objects=[])

@st.cache_data(max_entries=12,show_spinner=False)
def cached_kde(geo,geometry,cell,bw):return raster_kde(geo,geometry,cell,bw)

def exports(results,labels,maximum,points,key):
    if st.button('Preparar mapas científicos JPG 300 dpi, SVG y CSV',key=key+'_prep'):
        try:
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
                for ext in ['jpg','svg']:z.writestr('mapa.'+ext,figure_bytes(results,labels,maximum,ext,points))
                for i,(r,label) in enumerate(zip(results,labels)):
                    z.writestr(f'{i+1}_densidad.csv',raster_table(r).to_csv(index=False).encode('utf-8-sig'))
                    if r['mask'].sum()<=20000:z.writestr(f'{i+1}_densidad.geojson',json.dumps(raster_geojson(r)))
                z.writestr('parametros.json',json.dumps({'escala_max_eventos_km2':maximum,'escenarios':[{'nombre':l,'celda_m':r['cell'],'ancho_banda_m':r['bw'],'n':r['n'],'maximo':r['maximum'],'maximo_lat_lon':r['peak'],'origen_m':r['origin'],'extension_m':r['extent'],'geometria':r['geometry']} for r,l in zip(results,labels)],'metodo':'Convolución gaussiana de conteos, proyección azimutal equidistante local; recorte por centro de píxel; sin corrección de borde ni exposición'},ensure_ascii=False))
            st.session_state[key+'_export']=buf.getvalue()
        except Exception as e:st.error(f'Exportación: {e}')
    if key+'_export' in st.session_state:st.download_button('Descargar mapas y resultados ZIP',st.session_state[key+'_export'],'mapas_kde.zip',key=key+'_download')

def kde_section(geo,geometry,manifest):
    st.markdown('**Densidad Kernel sobre malla métrica**')
    st.caption('La intensidad es densidad estimada de eventos registrados por km² en el periodo seleccionado, no riesgo ni significación. El ancho de banda es la desviación estándar gaussiana. Recorte ráster por centro de píxel; sin corrección de borde. El mapa se ajusta al territorio o zona activa.')
    a,b,c=st.columns(3);preset=a.selectbox('Escala orientativa',['Cabecera / colonias','Intersecciones','Cabecera general','Municipio completo','Personalizada'])
    defaults={'Cabecera / colonias':(100,500),'Intersecciones':(50,200),'Cabecera general':(200,1000),'Municipio completo':(500,2000),'Personalizada':(100,500)};dc,db=defaults[preset]
    cell=b.number_input('Resolución KDE (m)',min_value=50,max_value=10000,value=dc,step=50,key='kde_cell_'+preset);bw=c.number_input('Ancho de banda gaussiano (m)',min_value=50,max_value=15000,value=db,step=50,key='kde_bw_'+preset)
    show=st.checkbox('Superponer accidentes originales',key='kde_show_points');mode=st.radio('Modalidad KDE',['Periodo filtrado','Comparar dos años','Sensibilidad al ancho de banda'],horizontal=True)
    points=[geo];labels=['Periodo filtrado'];bands=[bw]
    if mode=='Comparar dos años':
        years=sorted(geo['Año'].dropna().astype(int).unique())
        if len(years)<2:st.info('Selecciona al menos dos años con eventos georreferenciados en los filtros principales.');return
        a,b=st.columns(2);y1=a.selectbox('Primer año KDE',years,key='kde_y1');y2=b.selectbox('Segundo año KDE',years,index=len(years)-1,key='kde_y2')
        if y1==y2:st.info('Selecciona años diferentes.');return
        points=[geo[geo['Año']==y] for y in (y1,y2)];labels=[str(y1),str(y2)];bands=[bw,bw]
        st.warning('Se mantienen la misma malla, área, filtros, ancho de banda y escala cromática. Verifica que los periodos de observación tengan duración y cobertura comparables: la densidad no se anualiza.')
    elif mode=='Sensibilidad al ancho de banda':
        a,b=st.columns(2);lo=a.number_input('Ancho alternativo menor (m)',50,15000,max(cell,int(bw/2)),50,key='kde_low');hi=b.number_input('Ancho alternativo mayor (m)',50,15000,min(15000,max(bw+50,bw*2)),50,key='kde_high')
        if not lo<bw<hi:st.info('Para sensibilidad, selecciona un ancho menor y uno mayor que el principal.');return
        bands=[lo,bw,hi];points=[geo]*3;labels=[f'h = {x} m' for x in bands];st.caption('Mismos eventos, malla y escala cromática. Los cambios de máximo muestran sensibilidad a suavización, no cambios de siniestralidad.')
    # Incluye años, parámetros y geometría para evitar resultados obsoletos.
    h=hashlib.sha256(json.dumps([geometry,cell,bands,labels,manifest.get('filtros')],sort_keys=True,default=str).encode())
    for p in points:h.update(pd.util.hash_pandas_object(p[['lat','lon','Año']],index=True).values.tobytes())
    sig=h.hexdigest();state='kde_v11_result'
    if st.button('Calcular KDE',key='kde_calculate'):
        try:
            with st.spinner('Calculando superficies de densidad…'):
                results=[cached_kde(p[['lat','lon']],geometry,int(cell),int(band)) for p,band in zip(points,bands)]
            st.session_state[state]=(sig,results)
            for k in list(st.session_state):
                if k.startswith('kde_export_'):del st.session_state[k]
        except Exception as e:st.error(str(e));return
    result=st.session_state.get(state)
    if not result or result[0]!=sig:return
    results=result[1];maximum=max(r['maximum'] for r in results);cols=st.columns(len(results));rows=[]
    for i,(col,r,p,label) in enumerate(zip(cols,results,points,labels)):
        with col:
            st.markdown('**'+label+'**');st.metric('Máximo estimado (eventos/km²)',f'{r["maximum"]:,.3f}');st.caption(f'{r["n"]:,} eventos · lat {r["peak"][0]:.6f}, lon {r["peak"][1]:.6f} (centro de celda, no sitio exacto de accidente)');render_kde(r,p,maximum,'kde_map_'+str(i)+'_'+sig[:10]+str(show),show)
        rows.append({'Escenario':label,'Eventos':r['n'],'Celda (m)':r['cell'],'Ancho (m)':r['bw'],'Máximo (eventos/km²)':r['maximum'],'Latitud máxima':r['peak'][0],'Longitud máxima':r['peak'][1]})
    st.dataframe(pd.DataFrame(rows),hide_index=True);st.caption(f'Escala común: 0–{maximum:,.3f} eventos/km². La superficie suavizada puede incluir zonas sin eventos registrados. Exportación cartográfica sin teselas externas, con límite, leyenda, escala, norte de cuadrícula y puntos opcionales.')
    exports(results,labels,maximum,points if show else None,'kde_export_'+sig[:14]+str(show))
    manifest['KDE']={'modo':mode,'celda_m':int(cell),'escenarios':rows,'escala_max':maximum,'recorte':'centro de píxel','proyeccion':'AEQD local','correccion_borde':False,'exposicion':False}
