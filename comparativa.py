"""Tablas comparables: no imputa ceros ni agrega fuentes distintas."""
import numpy as np
import pandas as pd
from datos import key_series

METRICS=['Accidentes','Por 100 mil vehículos','Por 100 mil habitantes']

def normalize_annual(data, denominators=False):
    d=data.copy();d.columns=d.columns.astype(str).str.strip().str.upper()
    d['CVEGEO']=key_series(d)
    if 'ANIO' not in d:raise ValueError('Falta ANIO')
    y=pd.to_numeric(d.ANIO,errors='coerce')
    if not (y.between(1900,2100)&y.eq(y.round())&d.CVEGEO.str.fullmatch(r'(0[1-9]|[12][0-9]|3[012])(?!000)\d{3}')).all():raise ValueError('Clave municipal o año inválido')
    d['ANIO']=y.astype(int)
    if d.duplicated(['CVEGEO','ANIO']).any():raise ValueError('Una sola fila por CVEGEO y ANIO; se detectaron duplicados')
    if denominators:
        if not {'VEHICULOS','POBLACION'}.intersection(d.columns):raise ValueError('Falta VEHICULOS o POBLACION')
        for k in ['VEHICULOS','POBLACION']:
            d[k]=pd.to_numeric(d[k],errors='coerce') if k in d else np.nan
            d[k]=d[k].where(np.isfinite(d[k]) & (d[k]>0))
        return d
    if 'ACCIDENTES' not in d:raise ValueError('Falta ACCIDENTES')
    n=pd.to_numeric(d.ACCIDENTES,errors='coerce');blank=d.ACCIDENTES.isna()|d.ACCIDENTES.astype(str).str.strip().eq('')
    if (~blank & ~(np.isfinite(n)&n.ge(0)&n.eq(n.round()))).any():raise ValueError('ACCIDENTES debe ser entero no negativo o estar vacío')
    d['Accidentes']=n;d=d.drop(columns='ACCIDENTES')
    if 'FUENTE' in d and d.FUENTE.dropna().astype(str).str.strip().replace('',np.nan).dropna().nunique()>1:raise ValueError('El resumen contiene varias fuentes; utiliza una fuente homogénea por análisis')
    return d

def with_rates(summary,denom=None):
    t=summary.drop(columns=['VEHICULOS','POBLACION'],errors='ignore').copy()
    if denom is not None:
        cols=['CVEGEO','ANIO','VEHICULOS','POBLACION']+(['FUENTE'] if 'FUENTE' in denom else [])
        t=t.merge(denom[cols].rename(columns={'FUENTE':'FUENTE_DENOMINADOR'}),on=['CVEGEO','ANIO'],how='left',validate='one_to_one')
    else:t['VEHICULOS']=np.nan;t['POBLACION']=np.nan
    t[METRICS[1]]=1e5*t.Accidentes/t.VEHICULOS;t[METRICS[2]]=1e5*t.Accidentes/t.POBLACION
    return t

def time_panel(t,keys,start,end,metric):
    panel=t[t.CVEGEO.isin(keys)&t.ANIO.between(start,end)].set_index(['CVEGEO','ANIO']).reindex(pd.MultiIndex.from_product([keys,range(start,end+1)],names=['CVEGEO','ANIO'])).reset_index()
    panel['Variación anual %']=panel.groupby('CVEGEO')[metric].transform(lambda x:(x/x.shift(1).where(x.shift(1)>0)-1)*100)
    return panel

def endpoints(panel,start,end,metric):
    a=panel[panel.ANIO.eq(start)].set_index('CVEGEO')[metric];b=panel[panel.ANIO.eq(end)].set_index('CVEGEO')[metric]
    return pd.DataFrame({'Inicio':a,'Fin':b,'Cambio absoluto':b-a,'Cambio %':100*(b/a.where(a>0)-1)}).reset_index()

def benchmark(t,metric,states=None):
    """Promedio de conteos; tasas agrupadas con pares válidos. No es estimación nacional si hay faltantes."""
    if states is not None:t=t[t.CVEGEO.str[:2].isin(states)]
    rows=[]
    for y,x in t.groupby('ANIO'):
        ok=x[metric].notna();s=x[ok];den={'Por 100 mil vehículos':'VEHICULOS','Por 100 mil habitantes':'POBLACION'}.get(metric)
        val=s.Accidentes.mean() if den is None else (1e5*s.Accidentes.sum()/s[den].sum() if len(s) else np.nan)
        rows.append({'ANIO':y,'Valor':val,'Municipios con dato':len(s),'Municipios con fila':len(x)})
    return pd.DataFrame(rows,columns=['ANIO','Valor','Municipios con dato','Municipios con fila'])
