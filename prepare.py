"""Import OFF par lecture progressive du Parquet officiel, ou export local TSV/CSV."""
import argparse,csv,json,math,datetime,collections,gzip,os
from pathlib import Path
ROOT=Path(__file__).parent
URL='https://huggingface.co/datasets/openfoodfacts/product-database/resolve/main/food.parquet'
NUTRI={'sucres':'sugars','fibres':'fiber','proteines':'proteins','sel':'salt','calories':'energy-kcal','graisses':'fat','glucides':'carbohydrates','satures':'saturated-fat'}
CATEGORIES={'breakfast-cereals':'Céréales','breads':'Pains','pastas':'Pâtes','rices':'Riz','legumes':'Légumineuses','yogurts':'Yaourts','plant-based-beverages':'Boissons végétales','fruits':'Fruits','vegetables':'Légumes','meats':'Viandes','fish':'Poissons','eggs':'Œufs','nuts':'Oléagineux','oils':'Huiles','biscuits':'Biscuits','beverages':'Boissons','meals':'Plats préparés'}
def number(v):
    try:
        v=float(str(v).replace(',','.'));return v if math.isfinite(v) and v>=0 else None
    except (ValueError,TypeError):return None
def localized(v):
    if isinstance(v,str):return v
    if isinstance(v,list):
        for lang in ('fr','main','en'):
            for x in v:
                if isinstance(x,dict) and x.get('lang')==lang and x.get('text'):return x['text']
        return next((x.get('text') for x in v if isinstance(x,dict) and x.get('text')), '')
    return ''
def tags(v):return v.split(',') if isinstance(v,str) else (v or [])
def normalize(p):
    if 'en:france' not in tags(p.get('countries_tags')):return None
    if str(p.get('obsolete','')).lower() in ('true','1'):return None
    cats=tags(p.get('categories_tags')); cat=next((c for c in CATEGORIES if 'en:'+c in cats),None)
    code=str(p.get('code') or ''); name=localized(p.get('product_name'))
    if not cat or not code or not name:return None
    n=p.get('nutriments') or {}; vals={}
    if isinstance(n,list):n={str(x.get('name') or x.get('id'))+'_100g':x.get('100g',x.get('value_100g')) for x in n if isinstance(x,dict)}
    for key,field in NUTRI.items():
        val=number(n.get(field+'_100g',p.get(field+'_100g'))); vals[key]=val if val is None or val<=(1000 if key=='calories' else 100) else None
    if vals['sucres'] is None:return None
    return dict(id='P'+code,nom=name,marque=p.get('brands') or '',categorie=cat,nutriscore=p.get('nutriscore_grade'),nova=number(p.get('nova_group')),ingredients=localized(p.get('ingredients_text')),source='https://world.openfoodfacts.org/product/'+code,base='100ml' if cat in ('beverages','plant-based-beverages') else '100g',**vals)
def rows(path):
    if path.endswith(('.csv','.tsv','.gz')):
        op=gzip.open if path.endswith('.gz') else open
        with op(path,'rt',encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f,delimiter='\t' if path.endswith(('.tsv','.gz')) or 'openfoodfacts' in path else ',')
    else:
        import pyarrow.parquet as pq
        import fsspec
        with fsspec.open(path,'rb',block_size=8*1024*1024) as f:
            pf=pq.ParquetFile(f); cols=[x for x in ['code','product_name','brands','categories_tags','countries_tags','nutriments','nutriscore_grade','nova_group','ingredients_text','obsolete'] if x in pf.schema_arrow.names]
            print('Schéma nutriments :',pf.schema_arrow.field('nutriments').type,flush=True)
            for batch in pf.iter_batches(batch_size=2048,columns=cols):yield from batch.to_pylist()
def demo():
    return [dict(id=f'PDEMO{i}',nom=f'Produit fictif {i}',marque='DEMO',categorie='breakfast-cereals',nutriscore='b',nova=3,ingredients='fictif',source='Données synthétiques',base='100g',sucres=i+2,fibres=10-i/2,proteines=8,sel=.2,calories=350,graisses=3,glucides=50,satures=1) for i in range(1,21)]
def fetch(path,target,max_scan):
    groups=collections.defaultdict(list); seen=set(); quota=math.ceil(target/len(CATEGORIES)); scanned=0
    for p in rows(path):
        scanned+=1; x=normalize(p)
        if x and x['id'] not in seen and len(groups[x['categorie']])<quota:
            groups[x['categorie']].append(x);seen.add(x['id'])
        if scanned%10000==0:print(f'{scanned} lignes lues ; {len(seen)} produits retenus',flush=True)
        if len(seen)>=target or scanned>=max_scan:break
    print({k:len(v) for k,v in groups.items()});return [x for g in groups.values() for x in g][:target]
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--demo',action='store_true');p.add_argument('--source',default=URL);p.add_argument('--target',type=int,default=10000);p.add_argument('--max-scan',type=int,default=1000000);a=p.parse_args()
    if (ROOT/'evaluation/freeze.json').exists():raise SystemExit('Corpus gelé : utilisez un nouveau dossier pour une nouvelle expérience.')
    data=demo() if a.demo else fetch(a.source,a.target,a.max_scan)
    if len(data)<20:raise RuntimeError('Moins de 20 produits valides. Vérifiez le schéma/source ou augmentez --max-scan.')
    import pandas as pd
    d=ROOT/'data';pd.DataFrame(data).to_parquet(d/'products.parquet',index=False);pd.DataFrame(data).to_csv(d/'products.csv',index=False);(d/'products.json').write_text(json.dumps(data,ensure_ascii=False,indent=2));(d/'mode.txt').write_text('demo' if a.demo else 'real');(d/'manifest.json').write_text(json.dumps(dict(source='synthetic' if a.demo else a.source,license='synthetic' if a.demo else 'ODbL',date=datetime.datetime.now().isoformat(),target=a.target,actual=len(data),categories=dict(collections.Counter(x['categorie'] for x in data))),ensure_ascii=False,indent=2));print(len(data),'produits enregistrés (objectif',a.target,')')
