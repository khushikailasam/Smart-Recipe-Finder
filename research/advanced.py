import json, math
from ingredient_refinement import refine_ingredient

def validate(o):
    if not isinstance(o,dict): raise ValueError()
    out={}
    for k in ('minutes','rating','missing','protein','carbohydrates','fat','sodium','sugar'):
        if o.get(k) not in (None,''):
            v=float(o[k]);
            if not math.isfinite(v) or v<0: raise ValueError()
            out[k]=v
    for k in ('must','urgent','liked'):
        a=o.get(k,[])
        if not isinstance(a,list) or len(a)>100 or any(not isinstance(x,str) for x in a): raise ValueError()
        out[k]=set(filter(None,map(refine_ingredient,a)))
    for k in ('cuisine','meal','goal'):
        out[k]=str(o.get(k,''))[:100]
    out['vegan']=o.get('vegan') is True
    return out

def eligible(r,o,q):
    tags=set(json.loads(r['tags'] or '[]'))
    if o.get('vegan') and 'vegan' not in tags:return False
    if any(o.get(k) and o[k] not in tags for k in ('cuisine','meal')):return False
    for k,col,minimum in [('minutes','minutes',False),('rating','average_rating',True),('protein','protein_dv',True),('carbohydrates','carbohydrates_dv',False),('fat','fat_dv',False),('sodium','sodium_dv',False),('sugar','sugar_dv',False)]:
        if k in o and (r[col] is None or (r[col]<o[k] if minimum else r[col]>o[k])):return False
    required=set(filter(None,map(refine_ingredient,json.loads(r['ingredients']))))
    if not o.get('must',set())<=required:return False
    if 'missing' in o and len(required-q)>o['missing']:return False
    return True

def enrich(r,o,q):
    required=set(filter(None,map(refine_ingredient,r['ingredients'])))
    urgent=o.get('urgent',set())&q
    r['urgent_used']=sorted(required&urgent)
    r['pantry_utilisation']=len(required&q)/max(1,len(q))
    r['exact_missing']=sorted(required-q)
    r['difficulty']='Easy' if (r['minutes'] or 0)<=30 and r['step_count']<=8 else 'Moderate' if (r['minutes'] or 0)<=60 and r['step_count']<=15 else 'Involved'
    goal=o.get('goal',''); nutrient={'high protein':'protein','low carbohydrate':'carbohydrates','low fat':'fat','low sodium':'sodium','low sugar':'sugar'}.get(goal)
    bonus=0
    if nutrient and r.get(nutrient+'_dv') is not None:
        v=r[nutrient+'_dv']; bonus=.05*(v/(20+v) if goal=='high protein' else 20/(20+v))
    liked=o.get('liked',set()); preference=len(required&liked)/max(1,len(required))
    r['personal_score']=r['hybrid_score']+.10*len(required&urgent)/max(1,len(urgent))+.05*preference+bonus
