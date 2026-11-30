import sys, json, math, threading
from pathlib import Path
from contextlib import closing
from flask import Flask, render_template, request, jsonify
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'research'))
from optimized_hybrid import OptimizedHybridEngine
from foodcom_engine import FoodCom,connect
from dietary import ALLERGENS
app=Flask(__name__)
engine=FoodCom(OptimizedHybridEngine()); lock=threading.Lock()
@app.route('/')
def home():return render_template('index.html')
@app.route('/api/health')
def health():
    with closing(connect()) as c:
        return jsonify(total_recipes=c.execute('SELECT COUNT(*) FROM recipes').fetchone()[0],recipes_with_complete_calorie_estimates=c.execute('SELECT COUNT(calories) FROM recipes').fetchone()[0],status='running')
@app.post('/api/recommend')
def recommend():
    d=request.get_json(silent=True)
    if not isinstance(d,dict):return jsonify(error='Invalid request'),400
    items=d.get('ingredients',[])
    if not isinstance(items,list):return jsonify(error='Invalid ingredients'),400
    items=list(dict.fromkeys(x.strip() for x in items if isinstance(x,str) and x.strip()))
    if not 1<=len(items)<=50:return jsonify(error='Enter 1–50 ingredients'),400
    try:
        maximum=None if d.get('max_calories') in (None,'') else float(d['max_calories'])
        if maximum is not None and (not math.isfinite(maximum) or maximum<=0):raise ValueError
    except (ValueError,TypeError,OverflowError):return jsonify(error='Invalid calorie limit'),400
    allergens=d.get('allergens',[]); avoid=d.get('avoid',[]); vegetarian=d.get('vegetarian',False)
    if not isinstance(allergens,list) or any(not isinstance(x,str) or x not in ALLERGENS for x in allergens) or not isinstance(avoid,list) or len(avoid)>50 or any(not isinstance(x,str) or len(x)>100 for x in avoid) or not isinstance(vegetarian,bool):return jsonify(error='Invalid dietary restrictions'),400
    from advanced import validate
    try: options=validate(d.get('options',{}))
    except (ValueError,TypeError): return jsonify(error='Invalid advanced preferences'),400
    with lock: recipes,stats=engine.recommend(items,maximum,allergens,avoid,vegetarian,options)
    return jsonify(recipes=recipes,count=len(recipes),candidate_count=len(recipes),statistics=stats)
@app.get('/api/recipe/<int:recipe_id>')
def details(recipe_id):
    with closing(connect()) as c:
        row=c.execute('SELECT * FROM recipes WHERE recipe_id=?',(recipe_id,)).fetchone()
    if row is None:return jsonify(error='Recipe not found'),404
    r=dict(row);r['ingredients']=json.loads(r['ingredients']);return jsonify(r)
if __name__=='__main__':app.run(host='127.0.0.1',port=5000,debug=False,threaded=True)
