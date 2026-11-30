import sqlite3, json
from pathlib import Path
from contextlib import closing
import numpy as np
from ingredient_refinement import refine_ingredient
import enhanced_ranker as v1
from dietary import make_filter
ROOT=Path(__file__).resolve().parent.parent
DB=ROOT/'data'/'foodcom.db'
def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def prepare(semantic):
    ids=[]; vectors=[]; known=total=0
    with closing(connect()) as c:
        c.execute('DROP TABLE IF EXISTS foodcom_canonical')
        c.execute('CREATE TABLE foodcom_canonical(recipe_id INTEGER, ingredient TEXT, PRIMARY KEY(ingredient,recipe_id)) WITHOUT ROWID')
        for r in c.execute('SELECT recipe_id,ingredients FROM recipes ORDER BY recipe_id'):
            items=json.loads(r['ingredients']); vector,canonical,k,u=semantic.encode_query(items)
            known+=len(k); total+=len(k)+len(u)
            c.executemany('INSERT OR IGNORE INTO foodcom_canonical VALUES (?,?)',[(r['recipe_id'],x) for x in canonical])
            if vector is not None and np.isfinite(vector).all() and np.linalg.norm(vector)>0.99:
                ids.append(r['recipe_id']); vectors.append(vector)
        c.commit()
    np.savez(ROOT/'models'/'foodcom_embeddings.npz',ids=np.asarray(ids,dtype=np.int64),vectors=np.asarray(vectors,dtype=np.float32))
    print('Indexed recipes:',len(ids),'Vocabulary coverage:',round(100*known/max(total,1),2),'%')

class FoodCom:
    def __init__(self,engine):
        self.engine=engine
        with np.load(ROOT/'models'/'foodcom_embeddings.npz',allow_pickle=False) as f:
            self.ids=f['ids']; self.vectors=f['vectors']
        self.lookup={int(x):i for i,x in enumerate(self.ids)}
    def recommend(self,items,maximum,allergens=(),avoid=(),vegetarian=False, options=None):
        options=options or {}
        vegan=options.get("vegan",False)
        vegetarian=vegetarian or vegan
        if vegan: allergens=list(set(allergens)|{"dairy","eggs"}); avoid=list(avoid)+["honey","beeswax"]
        blocked=make_filter(allergens,avoid,vegetarian)
        restricted=bool(allergens or avoid or vegetarian)
        items=[x for x in items if not blocked(x)]
        vector,canonical,known,unknown=self.engine.semantic.encode_query(items)
        query=set(canonical); expanded=sorted(set(v1.expand_query(query))|query) if query else []
        if not expanded:return [],{}
        p=','.join('?' for _ in expanded)
        with closing(connect()) as c:
            rows=c.execute(f'''SELECT r.recipe_id,r.ingredients,r.title,r.instructions,r.tags,r.minutes,r.average_rating,r.protein_dv,r.carbohydrates_dv,r.fat_dv,r.sodium_dv,r.sugar_dv,COUNT(DISTINCT i.ingredient) AS hits FROM foodcom_canonical i JOIN recipes r ON r.recipe_id=i.recipe_id WHERE i.ingredient IN ({p}) AND (? IS NULL OR r.calories<=?) GROUP BY r.recipe_id ORDER BY hits DESC,r.recipe_id''',(*expanded,maximum,maximum)).fetchall()
            if restricted:
                rows=[r for r in rows if (not vegetarian or 'vegetarian' in json.loads(r['tags'] or '[]') or 'vegan' in json.loads(r['tags'] or '[]')) and not blocked(' '.join([r['title'],r['instructions'],*json.loads(r['ingredients'])]))]
            from advanced import eligible, enrich
            rows=[r for r in rows if eligible(r,options,query)]
            exact=[r['recipe_id'] for r in rows[:300]]
            eligible={r['recipe_id'] for r in rows}
            sims=self.vectors@vector if vector is not None else None
            semantic=[]
            if sims is not None:
                indices=np.asarray([self.lookup[x] for x in eligible if x in self.lookup],dtype=int)
                ranked=indices[np.lexsort((self.ids[indices],-sims[indices]))[:300]]
                semantic=self.ids[ranked].tolist()
            ids=list(dict.fromkeys(exact+semantic)); results=[]
            if ids:
                for row in c.execute('SELECT * FROM recipes WHERE recipe_id IN ('+','.join('?' for _ in ids)+')',ids):
                    r=dict(row); r['ingredients']=json.loads(r['ingredients']); idx=self.lookup.get(r['recipe_id']); r['semantic_similarity']=float(sims[idx]) if sims is not None and idx is not None else None
                    r.update(self.engine.calculate_score(r,query))
                    if not any(blocked(x.get("alternative","")) for x in r.get("substitutions",[])):
                        enrich(r,options,query)
                        results.append(r)
            results.sort(key=lambda r:(-r['personal_score'],-r['exact_coverage'],-r['query_match_ratio'],-(r['average_rating'] or 0),r['recipe_id']))
        return results,{'eligible_ingredient_candidates':len(eligible),'combined_candidates':len(results),'known_ingredients':known,'unknown_ingredients':unknown}
if __name__=='__main__':
    from semantic_engine import SemanticEngine
    prepare(SemanticEngine())
