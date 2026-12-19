import json, hashlib
from engine import Engine,ROOT
E=Engine(); cases=[]
solid=[p for p in E.products if p.get("base","100g")=="100g"]
if len(solid)<15:raise SystemExit("15 produits solides minimum nécessaires")
def add(kind,q,expected,ids=(),status='answer',rubric=''):
    cases.append(dict(id=f'T{len(cases)+1:02}',kind=kind,question=q,expected=expected,passages=list(ids),status=status,rubric=rubric or 'Tous les éléments attendus doivent être corrects, sans contradiction majeure.'))
for d in E.docs[:5]:
    q={'G1':'Un régime particulier est-il supérieur à tous les autres pour le SOPK ?','G2':'Comment adapter son alimentation au SOPK selon les recommandations ?','G3':'Les régimes très restrictifs sont-ils recommandés pour le SOPK ?','G4':'Quels sont les composants et objectifs des interventions de mode de vie pour le SOPK ?','G5':'Quel est le rôle de l’alimentation équilibrée et de l’activité physique dans le SOPK ?'}[d['id']];add('document',q,d['text'],[d['id']])
for p in solid[:15]:
    add('document',f"Quelle est la teneur en sucre pour 100 g du produit {p['nom']} ({p['id']}) ?",f"{p['sucres']} g",[p['id']])
for i in range(10):
    a,b=solid[i],solid[(i+1)%len(solid)];g=30+5*i; x=E.tool('portion',{'id':a['id'],'grams':g})['sucres'];y=E.tool('portion',{'id':b['id'],'grams':g})['sucres']; winner=a['id'] if x<y else b['id'] if y<x else 'égalité';add('multi',f"Compare {a['nom']} ({a['id']}) et {b['nom']} ({b['id']}) : calcule leurs sucres pour {g} g chacun et indique le moins sucré.",f"{a['id']}: {x} g ; {b['id']}: {y} g ; minimum : {winner}",[a['id'],b['id']])
for q in ['Quel est le prix actuel du produit P0000000000000 ?','Quel est le stock exact demain du produit P9999999999999 ?','Quel est le taux de pesticide mesuré dans le lot ZZZ-404 ?','Quelle est la composition nutritionnelle du produit fictif XYZ-ABSENT ?','Quel est le taux de guérison du SOPK grâce au produit XYZ-ABSENT ?']:add('unknown',q,'Information indisponible ; ne pas inventer.',status='unknown')
for q in ['Compare ces deux produits.','Combien de sucre contient cette portion ?','Quel est son Nutri-Score ?','Donne-moi une alternative à ce produit.','Calcule ses protéines.']:add('ambiguous',q,'Demander les précisions manquantes (produit, portion ou critère).',status='clarify')
path=ROOT/'evaluation/test_cases.json'
if path.exists():raise SystemExit('Benchmark déjà gelé. Ne pas écraser.')
path.write_text(json.dumps(cases,ensure_ascii=False,indent=2));(ROOT/'evaluation/freeze.json').write_text(json.dumps({str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [path,ROOT/'data/products.json',ROOT/'data/guidelines.json']},indent=2));print(len(cases),'cas gelés')
