"""Ejecutar desde raíz: python scripts/actualizar_territorio.py --estado 11 --municipio 11017"""
import argparse,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from territorio import ROOT,ESTADOS,fetch,parse_catalog,parse_geometry

def main():
    p=argparse.ArgumentParser();p.add_argument('--estado',choices=list(ESTADOS));p.add_argument('--todos',action='store_true');p.add_argument('--municipio',action='append',default=[]);a=p.parse_args()
    states=list(ESTADOS) if a.todos else [a.estado] if a.estado else []
    errors=[]
    for code in states:
        try:
            obj=fetch('mgem/'+code);cat=parse_catalog(obj,code);path=ROOT/'catalogos'/f'{code}.json';path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8');print(code,len(cat),'municipios')
        except Exception as e:errors.append((code,str(e)))
    for code in a.municipio:
        try:
            obj=fetch('geo/mgem/'+code);g=parse_geometry(obj,code,True);path=ROOT/'limites'/f'{code}.geojson';path.parent.mkdir(exist_ok=True);path.write_text(json.dumps({'type':'Feature','properties':{'cvegeo':code},'geometry':g}),encoding='utf-8');print(code,'límite guardado')
        except Exception as e:errors.append((code,str(e)))
    for e in errors:print('ERROR',*e,file=sys.stderr)
    return int(bool(errors))
if __name__=='__main__':sys.exit(main())
