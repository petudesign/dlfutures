import pickle,sys,numpy as np,time
from concurrent.futures import ProcessPoolExecutor
from threadpoolctl import threadpool_limits
S='./'; sys.path.insert(0,S)
from rules import RULES
from sklearn.ensemble import HistGradientBoostingClassifier as G, HistGradientBoostingRegressor as Q
K=dict(max_iter=80,learning_rate=.08,min_samples_leaf=100,l2_regularization=1)
OUT={'died':4,'mates died near':5,'enemies died near':6,'own kills':7,'match odds +2min':8,'won match':9}
def est(a):
    r,X,g=a
    f=X[:,3]==1; Z=np.c_[X[:,10:],X[:,2]]; part=g%4; e=np.zeros(len(X))
    for k in range(4): tr=part!=k; e[~tr]=G(**K).fit(Z[tr],f[tr]).predict_proba(Z[~tr])[:,1]
    keep=(e>.05)&(e<.95); e=e.clip(.05,.95); res={'n':len(X),'kept':keep.mean(),'n_fol':f.mean()}
    # balance on health & foes after weighting
    for o,c in OUT.items():
        y=X[:,c].astype(float); mu=np.zeros((2,len(X)))
        for k in range(4):
            tr=part!=k
            for v in(0,1): b=tr&(f==v); mu[v,~tr]=Q(**K).fit(Z[b],y[b]).predict(Z[~tr])
        psi=[mu[1]+f*(y-mu[1])/e, mu[0]+(~f)*(y-mu[0])/(1-e)]
        d=(psi[1-1]-psi[1])[keep]; gg=g[keep]; N=len(d); M=np.bincount(gg,d-d.mean()); se=np.sqrt((M**2).sum())/N
        res[o]=(psi[1][keep].mean(),psi[0][keep].mean(),d.mean(),1.96*se)
    return r,res
def table(R,pool,name):
    X=np.vstack([m[2] for m in R]); g=np.concatenate([np.full(len(m[2]),i) for i,m in enumerate(R)])
    J=[(r,X[X[:,0]==r],g[X[:,0]==r]) for r in range(len(RULES))]
    print('=====',name)
    for r,s in pool.map(est,J):
        print(f"{RULES[r]}  n {s['n']} followed {s['n_fol']:.2f} comparable {s['kept']:.2f}")
        for o in OUT: a,b,d,c=s[o]; print(f'     {o:18} not {a:.3f} followed {b:.3f}  diff {d:+.4f} ±{c:.4f}{"  *" if abs(d)>c else ""}')
if __name__=='__main__':
    t=time.time(); hi,lo,fr=pickle.load(open(S+'rules.pkl','rb'))
    with ProcessPoolExecutor(6,initializer=threadpool_limits,initargs=(1,)) as pool: table(hi,pool,'high rank'); table(lo,pool,'other ranks')
    print(time.time()-t)
