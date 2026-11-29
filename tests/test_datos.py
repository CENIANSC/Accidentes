from pathlib import Path
import io,zipfile
import pandas as pd
from datos import read_table,normalize,DEFAULT_EQ,atus_import,parse_hour,key_series
ROOT=Path(__file__).resolve().parents[1]
def test_original():
    d=read_table((ROOT/'data/accidentes.xlsx').read_bytes(),'accidentes.xlsx');x=normalize(d,DEFAULT_EQ);assert len(x)==8140;assert x.FECHA.notna().sum()==8139;assert len(x[x.duplicado_candidato])==4;assert 'ATROPELLAMIENTO' not in x['TIPO DE ACCIDENTE limpio'].values
    assert x.loc[x['TIPO DE ACCIDENTE normalizado'].eq('ATROPELLAMIENTO'),'TIPO DE ACCIDENTE limpio'].eq('ATROPELLO').all()
def test_hours_and_dates():
    import numpy as np
    assert parse_hour('23:59')==23 and parse_hour(.5)==12 and np.isnan(parse_hour('99'))
    d=read_table((ROOT/'data/accidentes.xlsx').read_bytes(),'accidentes.xlsx').head(3).copy();d['FECHA']=[0,46000,'2025-02-30'];x=normalize(d);assert x.FECHA.notna().tolist()==[False,True,False]
def test_atus_import_zip():
    d=pd.DataFrame({'ANIO':[2025]*4,'MES':[1]*4,'DIA':[1,2,3,4],'CVE_ENT':[11,14,11,11],'CVE_MUN':[17,39,17,17],'TIPACCID':['Colisión','Colisión','Certificado cero','Otro'],'HORA':[0,9,3,99],'CAUSAACCI':['Conductor']*4,'MOTOCICLET':[1,0,0,2],'CLASACC':['Fatal','No fatal','Certificado cero','Solo daños']})
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:z.writestr('conjunto_de_datos/atus_anual_2025.csv',d.to_csv(index=False));z.writestr('diccionario.csv','ANIO,MES,DIA,TIPACCID\n2025,1,1,x')
    t,s=atus_import(buf.getvalue(),'atus.zip','11017');assert len(t)==2 and s.Accidentes.sum()==3;assert t['VEHÍCULOS PARTICIPANTES'].eq('MOTOCICLETA').all();assert normalize(t).Hora.isna().sum()==1
    assert key_series(pd.DataFrame({'ID_ENTIDAD':[1],'ID_MUNICIPIO':[2]})).tolist()==['01002']
