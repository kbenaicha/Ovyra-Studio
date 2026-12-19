"""Recherche SQL paramétrée : valeurs manquantes exclues seulement pour les critères demandés."""
import duckdb
from pathlib import Path
ROOT=Path(__file__).parent
FIELDS=('sucres','fibres','proteines','sel','calories','graisses','glucides','satures')
def filter_products(products, categorie=None, max_sucres=None,min_fibres=None,min_proteines=None, term='',limit=20,sort='sucres'):
    import pandas as pd
    df=pd.DataFrame(products); con=duckdb.connect(':memory:');con.register('catalogue',df)
    clauses=['1=1'];params=[]
    if categorie:clauses.append('categorie = ?');params.append(categorie)
    if term:clauses.append("contains(lower(coalesce(nom,'') || ' ' || coalesce(marque,'')), lower(?))");params.append(str(term))
    for field,v,op in [('sucres',max_sucres,'<='),('fibres',min_fibres,'>='),('proteines',min_proteines,'>=')]:
        if v is not None:clauses.append(f'{field} {op} ?');params.append(float(v))
    if sort not in FIELDS:raise ValueError('Tri invalide')
    direction='DESC' if sort in ('fibres','proteines') else 'ASC'
    try:return con.execute(f'SELECT * FROM catalogue WHERE {" AND ".join(clauses)} ORDER BY {sort} {direction} NULLS LAST, id LIMIT ?',params+[min(100,max(1,int(limit)))]).fetchdf().to_json(orient='records',force_ascii=False)
    finally:con.close()
