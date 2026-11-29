"""Catálogo y geometrías oficiales; sin aproximaciones rectangulares."""
import json,re
from pathlib import Path
import requests
from shapely.geometry import shape,mapping
BASE='https://gaia.inegi.org.mx/wscatgeo/v2/'
ROOT=Path(__file__).parent/'data'
ESTADOS=dict(zip([f'{i:02}' for i in range(1,33)],['Aguascalientes','Baja California','Baja California Sur','Campeche','Coahuila de Zaragoza','Colima','Chiapas','Chihuahua','Ciudad de México','Durango','Guanajuato','Guerrero','Hidalgo','Jalisco','México','Michoacán de Ocampo','Morelos','Nayarit','Nuevo León','Oaxaca','Puebla','Querétaro','Quintana Roo','San Luis Potosí','Sinaloa','Sonora','Tabasco','Tamaulipas','Tlaxcala','Veracruz de Ignacio de la Llave','Yucatán','Zacatecas']))
GTO=['Abasolo','Acámbaro','San Miguel de Allende','Apaseo el Alto','Apaseo el Grande','Atarjea','Celaya','Manuel Doblado','Comonfort','Coroneo','Cortazar','Cuerámaro','Doctor Mora','Dolores Hidalgo Cuna de la Independencia Nacional','Guanajuato','Huanímaro','Irapuato','Jaral del Progreso','Jerécuaro','León','Moroleón','Ocampo','Pénjamo','Pueblo Nuevo','Purísima del Rincón','Romita','Salamanca','Salvatierra','San Diego de la Unión','San Felipe','San Francisco del Rincón','San José Iturbide','San Luis de la Paz','Santa Catarina','Santa Cruz de Juventino Rosas','Santiago Maravatío','Silao de la Victoria','Tarandacuao','Tarimoro','Tierra Blanca','Uriangato','Valle de Santiago','Victoria','Villagrán','Xichú','Yuriria']
def fetch(path):
    r=requests.get(BASE+path,timeout=(5,18),headers={'Accept':'application/json','User-Agent':'LaboratorioVial/11.0'});r.raise_for_status();return r.json()
def records(obj):
    if isinstance(obj,str):
        yield from records(json.loads(obj));return
    if isinstance(obj,list):
        for x in obj: yield from records(x)
    elif isinstance(obj,dict):
        if obj.get('type')=='Feature' or 'cvegeo' in obj or 'CVEGEO' in obj or 'cve_mun' in obj or obj.get('type') in ('Polygon','MultiPolygon'): yield obj
        else:
            for v in obj.values():
                if isinstance(v,(list,dict)): yield from records(v)
def code_of(p):
    p={str(k).lower():v for k,v in p.items()}
    code=str(p.get('cvegeo') or '').strip()
    if re.fullmatch(r'\d{5}',code):return code
    ent=str(p.get('cve_ent') or '');mun=str(p.get('cve_mun') or '')
    return ent.zfill(2)+mun.zfill(3) if ent.isdigit() and mun.isdigit() else ''
def parse_catalog(obj,state):
    out={}
    for x in records(obj):
        p=x.get('properties') or x; p={str(k).lower():v for k,v in p.items()};c=code_of(p); n=p.get('nomgeo') or p.get('nombre')
        if c.startswith(state) and len(c)==5 and n:out[c]=str(n)
    if not out:raise ValueError('Catálogo municipal vacío o incompatible')
    return out
def catalog(state):
    if state not in ESTADOS:raise ValueError('Entidad inválida')
    local=ROOT/'catalogos'/f'{state}.json'
    try:
        return parse_catalog(fetch('mgem/'+state),state),'INEGI (consulta en línea)'
    except Exception as exc:
        if local.exists():return parse_catalog(json.loads(local.read_text(encoding='utf-8')),state),'Respaldo local del catálogo'
        if state=='11':return {f'11{i:03}':n for i,n in enumerate(GTO,1)},'Catálogo Guanajuato del repositorio original (respaldo)'
        raise ValueError(f'Catálogo no disponible: {exc}') from exc
def parse_geometry(obj,code,allow_unlabelled=False):
    geoms=[]
    for x in records(obj):
        p=x.get('properties') or x; c=code_of(p)
        if c and c!=code:continue
        if not c and not allow_unlabelled:continue
        g=x.get('geometry') or x.get('geojson') or x.get('geometria') or (x if x.get('type') in ('Polygon','MultiPolygon') else None)
        if isinstance(g,str):g=json.loads(g)
        if isinstance(g,dict) and g.get('type')=='Feature':g=g.get('geometry')
        if not isinstance(g,dict) or g.get('type') not in ('Polygon','MultiPolygon'):continue
        poly=shape(g)
        if poly.is_valid and not poly.is_empty:
            a,b,c,d=poly.bounds
            if -119<=a<c<=-85 and 13<=b<d<=34:geoms.append(poly)
    if len(geoms)!=1:raise ValueError('Se requiere un polígono municipal único, válido, con clave correcta y coordenadas WGS84 de México')
    return mapping(geoms[0])
def boundary(code):
    if not re.fullmatch(r'\d{5}',code) or code[:2] not in ESTADOS:raise ValueError('Clave municipal inválida')
    local=ROOT/'limites'/f'{code}.geojson'
    try:return parse_geometry(fetch('geo/mgem/'+code),code,True),'INEGI, servicio vectorial en línea'
    except Exception as exc:
        if local.exists():return parse_geometry(json.loads(local.read_text(encoding='utf-8')),code),f'Respaldo local {local.name}'
        raise ValueError(f'Límite no disponible: {exc}') from exc
