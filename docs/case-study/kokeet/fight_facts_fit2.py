import pickle,numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
S='scratch/'  # where the experiment kept its files
P=pickle.load(open(S+'more_recordings.pkl','rb')); T=pickle.load(open(S+'more_tournament.pkl','rb'))
cut=round(len(P)*2/3); tr=[r for m in P[:cut] for r in m]; te=[r for m in P[cut:] for r in m]; to=[r for m in T for r in m]
gid=np.array([i for i,m in enumerate(P[cut:]) for _ in m]); gto=np.array([i for i,m in enumerate(T) for _ in m])
d=lambda r,k:float(r[k][0]-r[k][1])
H=sorted({h for r in tr for t in r['heroes'] for h in t}); hi={h:i for i,h in enumerate(H)}
def heroes(r):
    v=np.zeros(len(H))
    for s,t in zip((1,-1),r['heroes']):
        for h in t:
            if h in hi: v[hi[h]]+=s
    return v
BASE=['near','coming','lost','items']
def rows(R,extra=(),her=False):
    out=[]
    for r in R:
        v=[d(r,k) for k in BASE]+[np.log(r['match']/(1-r['match']))]
        for e in extra:
            v.append(1-2*r['place'] if e=='place' else d(r,e))
        out.append(np.concatenate([v,heroes(r)]) if her else v)
    return np.array(out,float)
y=lambda R:np.array([r['win']==0 for r in R])
def run(extra=(),her=False,C=1.):
    X=rows(tr,extra,her); sc=X.std(0)+1e-9; X=X/sc; Y=y(tr)
    m=LogisticRegression(fit_intercept=False,C=C,max_iter=2000).fit(np.vstack([X,-X]),np.r_[Y,~Y])
    return [m.predict_proba(rows(R,extra,her)/sc)[:,1] for R in (te,to)],m.coef_[0]
def tree(extra):
    X=rows(tr,extra);Y=y(tr); m=HistGradientBoostingClassifier(max_depth=4,learning_rate=.05,max_iter=150,l2_regularization=5).fit(np.vstack([X,-X]),np.r_[Y,~Y])
    return [(m.predict_proba(rows(R,extra))[:,1]+1-m.predict_proba(-rows(R,extra))[:,1])/2 for R in (te,to)]
b=lambda p,R:(p-y(R))**2
rng=np.random.default_rng(0)
def ci(diff,g):
    n=g.max()+1; s=np.bincount(g,diff,n); c=np.bincount(g,minlength=n); k=rng.integers(0,n,(1000,n)); v=s[k].sum(1)/c[k].sum(1); return np.percentile(v,[2.5,97.5])
base,_=run(); print(len(tr),len(te),len(to),'base',[round(b(p,R).mean(),4) for p,R in zip(base,(te,to))])
def show(name,ps,coef=None):
    o=[]
    for p,q,R,g in zip(ps,base,(te,to),(gid,gto)):
        x=b(p,R)-b(q,R); lo,h=ci(x,g); o.append(f'{b(p,R).mean():.4f} {x.mean()*1e4:+.1f} [{lo*1e4:+.1f},{h*1e4:+.1f}]')
    print(f'{name:26}',' | '.join(o),'' if coef is None else np.round(coef,2))

import gzip,json
from pathlib import Path
info={}
for src in ('recordings','tournament'):
    for m in (P if src=='recordings' else T):
        if not m: continue
        x=json.loads(gzip.decompress((Path('data/raw')/src/m[0]['path']).read_bytes()))['match_info']
        info[m[0]['path']]=([(o['team'],o['destroyed_time_s']) for o in x['objectives'] if o['destroyed_time_s']],[(b['team_claimed'],b['team_killed'],b['destroyed_time_s']) for b in x['mid_boss']])
for R in (tr,te,to):
    for r in R:
        ob,bo=info[r['path']]
        r['felled']=[sum(t==k and s<=r['sec'] for t,s in ob) for k in (0,1)]
        for w in (120,180,240,300):
            v=[0.,0.]
            for c,_,s in bo:
                if 0<=r['sec']-s<=w and c in(0,1): v[c]=1.
            r[f'rejuv{w}']=v
        v=[0.,0.]
        for c,_,s in bo:
            if 25<=r['sec']-s<=240 and c in(0,1): v[c]=1.
        r['rejuv_late']=v
        v=[0.,0.]
        for c,_,s in bo:
            if 240<r['sec']-s<=480 and c in(0,1): v[c]=1.
        r['rejuv_gone']=v
        r['bosses']=[float(sum(c==k and s<=r['sec'] for c,_,s in bo)) for k in (0,1)]
for e in ['felled','rejuv120','rejuv180','rejuv240','rejuv300','rejuv_late','rejuv_gone','bosses','buffs','ups']:
    ps,c=run((e,)); show(e,ps,c[5:])
GOOD=['rejuv240','ups','felled','buffs','back','spread']
ps,c=run(GOOD); show('six',ps,c)
ps,c=run(['rejuv240','bosses']); show('rejuv+bosses',ps,c)
for R,name in ((te,'public'),(to,'tournament')):
    k=np.array([d(r,'rejuv240')!=0 for r in R]); s=np.array([d(r,'rejuv240')>0 for r in R])
    bp=base[0 if R is te else 1]; q=run(['rejuv240'])[0][0 if R is te else 1]
    side=lambda p:np.where(s,p,1-p)[k].mean().round(3)
    print(name,'fights with a buff',k.sum(),'of',len(k),'| holder: old said',side(bp),'new says',side(q),'won',np.where(s,y(R),~y(R))[k].mean().round(3))
