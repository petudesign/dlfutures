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
ALL=['ult','ultups','ups','actives','buffs','zip','far','spread','back','rejuv','place','left']
for e in ALL: ps,c=run((e,)); show(e,ps,c[5:])
ps,c=run((),True,.05); show('heroes',ps)
ps,c=run(ALL); show('all',ps,c)
ps,c=run(ALL,True,.05); show('all+heroes',ps)
show('tree base',tree(())); show('tree all',tree(ALL))
