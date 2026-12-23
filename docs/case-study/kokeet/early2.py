import numpy as np, time, copy, sys
from sklearn.ensemble import HistGradientBoostingClassifier as H
from futures import cli
from futures.state import concat
from futures.matches import TICK_SECONDS
from futures.model import training_rows, DRAW_MATCHES
t0=time.time()
train,test=cli._data(); model=cli._model()
X,O,W=training_rows(train[-DRAW_MATCHES:],model.heroes,np.random.default_rng(0))
A=np.column_stack([X,O[:,:5]]); y=O[:,5]
Xt,Ot,_=training_rows(test[:3000],model.heroes,np.random.default_rng(1)); At=np.column_stack([Xt,Ot[:,:5]]); yt=Ot[:,5]
tick=Xt[:,0]; print('rows',len(y),'end share',(y>0).mean(),time.time()-t0,flush=True)
edges=[0,6,10,16,20,24,30,40,60,90]
def haz(m,name):
    p=m.predict_proba(At); q=1-p[:,0]
    ll=-np.log(np.clip(p[np.arange(len(yt)),yt],1e-9,1)).mean()
    print(name,'logloss',round(ll,5),' '.join(f'{a*.5:.0f}-{b*.5:.0f}m {q[r].mean():.4%}/{(yt[r]>0).mean():.4%}' for a,b in zip(edges,edges[1:]) if (r:=(tick>=a)&(tick<b)).any()),flush=True)
haz(model._draws[5],'now')
rng=np.random.default_rng(3); pick=[test[i] for i in rng.choice(len(test),600,replace=False)]
start=concat([model.states(m).take(np.zeros(6,int)) for m in pick])
def sim(m,name):
    k=copy.copy(model); k._draws=[*model._draws[:5],m]
    f=k.simulate(start,np.random.default_rng(1)); mins=(f.end_tick-.5)*TICK_SECONDS/60
    print(name,{f'<{q}':f'{(mins<q).mean():.2%}' for q in (5,10,15,20)},np.percentile(mins,[10,50,90]).round(1),round(time.time()-t0),flush=True)
for name,o in (('300 iters',dict(max_iter=300,learning_rate=.1,min_samples_leaf=200)),('small leaf',dict(max_iter=150,learning_rate=.1,min_samples_leaf=50,max_leaf_nodes=63))):
    m=H(**o,early_stopping=False).fit(A,y); haz(m,name); sim(m,name)
