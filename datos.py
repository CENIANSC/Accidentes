"""Ingesta municipal y ATUS, conserva originales y separa universos."""
import io,zipfile,hashlib,unicodedata,re,datetime,json
import numpy as np
import pandas as pd
from shapely.geometry import shape,Point
from shapely.prepared import prep
DAYS=['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo']
MONTHS=['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']
TEXT=['COLONIA','CALLE1','CALLE2','TIPO DE ACCIDENTE','CAUSA','VEHÍCULOS PARTICIPANTES']
REQUIRED=['FECHA','HORA',*TEXT,'LATITUD','LONGITUD']
def clean_text(x):
    if pd.isna(x):return 'Sin dato'
    s=' '.join(str(x).strip().upper().split());s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode('ascii')
    return 'Sin dato' if s in ('','N/E','N. E.','N.E.','N/D','N/A','NAN','NONE','-','S/D','SIN DATO','NO ESPECIFICADO','NO ESPECIFICADA') else s
DEFAULT_EQ={'TIPO DE ACCIDENTE':{'ATROPELLAMIENTO':'ATROPELLO','ATROPELLO DE PEATON':'ATROPELLO','ATROPELLAMIENTO DE PEATON':'ATROPELLO','CONTRA VEHICULO ESTACIONADO':'ESTACIONADO','VEHICULO ESTACIONADO':'ESTACIONADO','CHOQUE CONTRA OBJETO FIJO':'OBJETO FIJO','CAIDA DE MOTOCICLISTA':'CAIDA DE MOTOCICLETA','CHOQUE POR ALCANCE':'ALCANCE','COLISION POR ALCANCE':'ALCANCE'},'CAUSA':{'NO GUARDO DISTANCIA':'NO GUARDAR DISTANCIA','NO CEDIO EL PASO':'NO CEDER EL PASO','CONDUCIR A EXCESO DE VELOCIDAD':'EXCESO DE VELOCIDAD','BRUSCO VIRAJE':'VIRAJE BRUSCO','FALTA DE PRECACUCION':'FALTA DE PRECAUCION'},'VEHÍCULOS PARTICIPANTES':{'MOTO':'MOTOCICLETA'}}
def parse_hour(v):
    if pd.isna(v):return np.nan
    if isinstance(v,(pd.Timestamp,datetime.datetime,datetime.time)):return v.hour
    if isinstance(v,datetime.timedelta):return int(v.total_seconds()//3600) if 0<=v.total_seconds()<86400 else np.nan
    if isinstance(v,(int,float,np.integer,np.floating)):
        f=float(v)
        if 0<=f<1:return int(f*24+1e-8)
        return int(f) if 0<=f<=23 and f.is_integer() else np.nan
    txt=str(v).strip()
    if re.fullmatch(r'\d{1,2}',txt):return int(txt) if int(txt)<=23 else np.nan
    for fmt in ('%H:%M:%S','%H:%M'):
        p=pd.to_datetime(txt,format=fmt,errors='coerce')
        if pd.notna(p):return p.hour
    return np.nan
def read_table(raw,name):
    if name.lower().endswith('.xlsx'):
        with pd.ExcelFile(io.BytesIO(raw),engine='openpyxl') as x:return pd.read_excel(x,sheet_name='2019-2025' if '2019-2025' in x.sheet_names else x.sheet_names[0])
    for enc in ('utf-8-sig','cp1252'):
        try:return pd.read_csv(io.BytesIO(raw),encoding=enc,low_memory=False)
        except UnicodeDecodeError:continue
    raise ValueError('Codificación CSV no reconocida')
def normalize(d,equiv=None):
    d=d.copy();d.columns=d.columns.astype(str).str.strip().str.upper(); missing=[x for x in REQUIRED if x not in d]
    if missing:raise ValueError('Columnas faltantes: '+', '.join(missing))
    d['fila_excel']=np.arange(len(d))+2
    # Duplicados exactos candidatos: no se eliminan automáticamente.
    d['duplicado_candidato']=d.drop(columns=['fila_excel']).duplicated(keep=False)
    d['fecha_original']=d['FECHA'];d['FECHA']=pd.to_datetime(d['FECHA'],errors='coerce',format='mixed')
    # Evitar fechas absurdas y números Excel interpretados como nanosegundos.
    numeric=pd.to_numeric(d['fecha_original'],errors='coerce'); mask=numeric.between(20000,80000)&d['fecha_original'].map(lambda x:isinstance(x,(int,float,np.number)))
    d.loc[mask,'FECHA']=pd.to_datetime(numeric[mask],unit='D',origin='1899-12-30',errors='coerce')
    d.loc[(~d['FECHA'].dt.year.between(1900,2100)) | (d['fecha_original'].map(lambda x:isinstance(x,(int,float,np.number))) & ~mask),'FECHA']=pd.NaT
    d['Año']=d.FECHA.dt.year;d['Mes']=d.FECHA.dt.month;d['Día']=d.FECHA.dt.dayofweek
    d['Hora']=d.HORA.map(parse_hour);d['Franja horaria']=np.select([d.Hora.between(0,5),d.Hora.between(6,11),d.Hora.between(12,17),d.Hora.between(18,23)],['Madrugada','Mañana','Tarde','Noche'],default='Sin hora')
    for c in TEXT:
        d[c+' normalizado']=d[c].map(clean_text);d[c+' limpio']=d[c+' normalizado'].replace((equiv or {}).get(c,{}))
    d['lat']=pd.to_numeric(d.LATITUD,errors='coerce');d['lon']=pd.to_numeric(d.LONGITUD,errors='coerce')
    d['Día semana']=d['Día'].map(dict(enumerate(DAYS)));d['Mes nombre']=d.Mes.map(dict(enumerate(MONTHS,1)))
    return d
def classify_coordinates(data,geometry):
    d=data.copy();missing=d.lat.isna()|d.lon.isna();world=d.lat.between(-90,90)&d.lon.between(-180,180);zero=(d.lat==0)&(d.lon==0);valid=~missing&world&~zero
    if geometry is None:
        d['geo_ok']=False;d['coord_estado']=np.select([missing,~world|zero],['Sin coordenadas / no numéricas','Coordenadas inválidas'],default='Límite no disponible');return d
    polygon=prep(shape(geometry));inside=np.array([polygon.covers(Point(float(x),float(y))) if ok else False for y,x,ok in zip(d.lat,d.lon,valid)],dtype=bool)
    d['geo_ok']=inside;d['coord_estado']=np.select([missing,~world|zero,~inside],['Sin coordenadas / no numéricas','Coordenadas inválidas','Fuera del municipio (revisar)'],default='Dentro del municipio');return d
def key_series(d):
    if 'CVEGEO' in d:
        return d.CVEGEO.astype(str).str.replace(r'\.0$','',regex=True).str.zfill(5)
    e=next((x for x in ['CVE_ENT','ID_ENTIDAD','EDO'] if x in d),None);m=next((x for x in ['CVE_MUN','ID_MUNICIPIO','MPIO'] if x in d),None)
    if not e or not m:raise ValueError('Faltan claves CVE_ENT/CVE_MUN (o ID_ENTIDAD/ID_MUNICIPIO)')
    return d[e].astype(str).str.replace(r'\.0$','',regex=True).str.zfill(2)+d[m].astype(str).str.replace(r'\.0$','',regex=True).str.zfill(3)
def atus_chunks(raw,name):
    # Lee únicamente CSV de microdatos, nunca catálogos ni diccionarios.
    def reader(b):
        for enc in ('utf-8-sig','cp1252'):
            try:
                b.decode(enc);break
            except UnicodeDecodeError:pass
        for chunk in pd.read_csv(io.BytesIO(b),encoding=enc,chunksize=80000,low_memory=False):
            chunk.columns=chunk.columns.str.strip().str.upper()
            if {'ANIO','MES','DIA','TIPACCID'}.issubset(chunk.columns):yield chunk
    if name.lower().endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            files=[i for i in z.infolist() if i.filename.lower().endswith('.csv') and ('conjunto' in i.filename.lower() or 'atus_an' in i.filename.lower()) and not any(x in i.filename.lower() for x in ['diccionario','catalogo','catálogo'])]
            if not files:raise ValueError('ZIP sin CSV de microdatos ATUS reconocibles; extrae el CSV oficial')
            if sum(i.file_size for i in files)>600_000_000:raise ValueError('ZIP demasiado grande; importa archivos anuales por separado')
            for i in files:yield from reader(z.read(i))
    else:yield from reader(raw)
def atus_import(raw,name,code):
    selected=[];summary=[];seen=False
    for c in atus_chunks(raw,name):
        seen=True;c=c.copy();c['CVEGEO']=key_series(c)
        # Certificados cero no son accidentes (en las series antiguas).
        if 'ESTATUS' in c:
            s=c.ESTATUS.astype(str).map(clean_text);c=c[~s.str.contains('CERTIFICADO CERO',regex=False,na=False)]
        c=c[~c.TIPACCID.map(clean_text).isin(['CERTIFICADO CERO','0','00'])]
        if 'CLASACC' in c:c=c[~c.CLASACC.map(clean_text).eq('CERTIFICADO CERO')]
        date=pd.to_datetime(pd.DataFrame({'year':pd.to_numeric(c.ANIO,errors='coerce'),'month':pd.to_numeric(c.MES,errors='coerce'),'day':pd.to_numeric(c.DIA,errors='coerce')}),errors='coerce');c['FECHA']=date
        summary.append(c[c.FECHA.notna()].groupby(['CVEGEO','ANIO']).size().reset_index(name='Accidentes'))
        x=c[c.CVEGEO==code].copy();selected.append(x)
    if not seen:raise ValueError('No se reconocieron las columnas del microdato ATUS')
    c=pd.concat(selected,ignore_index=True);s=pd.concat(summary,ignore_index=True).groupby(['CVEGEO','ANIO'],as_index=False).Accidentes.sum()
    for k in TEXT+['HORA','LATITUD','LONGITUD']:
        if k not in c:c[k]=np.nan
    for dst,src in [('TIPO DE ACCIDENTE','TIPACCID'),('CAUSA','CAUSAACCI'),('LATITUD','LAT'),('LONGITUD','LON')]:
        if src in c:c[dst]=c[src]
    if 'CLASACC' in c:c['SEVERIDAD']=c.CLASACC
    for dst,src in [('SUPERFICIE','CAPAROD'),('CINTURON','CINTURON'),('ALIENTO_ALCOHOLICO','ALIENTO')]:
        if src in c:c[dst]=c[src]
    vehicle_cols={'AUTOMOVIL':'AUTOMOVIL','CAMPASAJ':'CAMIONETA PASAJEROS','MICROBUS':'MICROBUS','PASCAMION':'CAMION PASAJEROS','OMNIBUS':'OMNIBUS','TRANVIA':'TRANVIA','CAMIONETA':'CAMIONETA CARGA','CAMION':'CAMION CARGA','TRACTOR':'TRACTOR','FERROCARRI':'FERROCARRIL','MOTOCICLET':'MOTOCICLETA','BICICLETA':'BICICLETA','OTROVEHIC':'OTRO'}
    existing=[k for k in vehicle_cols if k in c]
    if existing:
        values=c[existing].apply(pd.to_numeric,errors='coerce');c['VEHÍCULOS PARTICIPANTES']=[' + '.join(vehicle_cols[k] for k,v in zip(existing,row) if pd.notna(v) and 0<v<99) or np.nan for row in values.to_numpy()]
    for dst,cols in [('FALLECIDOS',['CONDMUERTO','PASAMUERTO','PEATMUERTO','CICLMUERTO','NEMUERTO']),('LESIONADOS',['CONDHERIDO','PASAHERIDO','PEATHERIDO','CICLHERIDO','NEHERIDO'])]:
        if not all(k in c for k in cols):cols=cols[:-1]+(['OTROMUERTO'] if dst=='FALLECIDOS' else ['OTROHERIDO'])
        if all(k in c for k in cols):
            v=c[cols].apply(pd.to_numeric,errors='coerce');v=v.where(v.ge(0)&v.lt(99));c[dst]=v.sum(axis=1,min_count=len(cols))
    return c,s
