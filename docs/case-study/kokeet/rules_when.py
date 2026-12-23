import pickle,sys,numpy as np,time
from concurrent.futures import ProcessPoolExecutor
from threadpoolctl import threadpool_limits
S='./'; sys.path.insert(0,S)
from rules import RULES,A
from sklearn.ensemble import HistGradientBoostingClassifier as G, HistGradientBoostingRegressor as Q
K=dict(max_iter=80,learning_rate=.08,min_samples_leaf=100,l2_regularization=1)
def psi(a):
    name,r,X,g=a; f=X[:,3]==1; Z=np.c_[X[:,10:],X[:,2]]; part=g%4; e=np.zeros(len(X)); D={}
    for k in range(4): tr=part!=k; e[~tr]=G(**K).fit(Z[tr],f[tr]).predict_proba(Z[~tr])[:,1]
    e=e.clip(.05,.95)
    for o,c in(('died',4),('odds',8),('won',9)):
        y=X[:,c].astype(float); mu=np.zeros((2,len(X)))
        for k in range(4):
            tr=part!=k
            for v in(0,1): b=tr&(f==v); mu[v,~tr]=Q(**K).fit(Z[b],y[b]).predict(Z[~tr])
        D[o]=mu[1]+f*(y-mu[1])/e-mu[0]-(~f)*(y-mu[0])/(1-e)
    return name,r,D,g,X
def m(d,g): 
    M=np.bincount(g,d-d.mean()); return d.mean(),1.96*np.sqrt((M**2).sum())/len(d)
if __name__=='__main__':
    hi,lo,fr=pickle.load(open(S+'rules.pkl','rb')); J=[]
    for n,R in(('hi',hi),('lo',lo)):
        X=np.vstack([q[2] for q in R]); g=np.concatenate([np.full(len(q[2]),i) for i,q in enumerate(R)])
        for r in(0,1,2,4): b=X[:,0]==r; J.append((n,r,X[b],g[b]))
    with ProcessPoolExecutor(8,initializer=threadpool_limits,initargs=(1,)) as pool: P={(n,r):(D,g,X) for n,r,D,g,X in pool.map(psi,J)}
    F=lambda X,n:X[:,11+A[n]]
    SUB={'nobody with you':lambda X:F(X,'mates_near')==0,'1 mate':lambda X:F(X,'mates_near')==1,'2+ mates':lambda X:F(X,'mates_near')>=2,'health<50%':lambda X:F(X,'health')<.5,'health>=50%':lambda X:F(X,'health')>=.5,
     'alone, 3+ enemies':lambda X:(F(X,'mates_near')==0)&(F(X,'foes_near')>=3),'team ahead >60%':lambda X:X[:,10]>.6,'team behind <40%':lambda X:X[:,10]<.4,'nobody fighting yet':lambda X:(F(X,'foes_fighting')==0)&(F(X,'fights')==0),'before 10 min':lambda X:X[:,2]<600,'after 10 min, alone':lambda X:(X[:,2]>=600)&(F(X,'mates_near')==0)}
    for r in(0,1,2,4):
        print(RULES[r])
        for s,w in SUB.items():
            t=''
            for n in('hi','lo'):
                D,g,X=P[n,r]; q=w(X)
                if q.sum()<1500: t+=f' | {n} few'; continue
                t+=f' | {n} n {q.sum():6} '+' '.join(f'{o} {m(D[o][q],g[q])[0]*100:+.1f}±{m(D[o][q],g[q])[1]*100:.1f}' for o in D)
            print(f'   {s:22}{t}')
    for acc,R in fr.items():
        print(acc,len(R))
        for r,n in enumerate(RULES):
            a=np.vstack([q[2][(q[2][:,0]==r)&(q[2][:,1]==q[1])] for q in R]); b=np.vstack([q[2][(q[2][:,0]==r)&(q[2][:,1]!=q[1])] for q in R])
            half=[np.concatenate([q[2][(q[2][:,0]==r)&(q[2][:,1]==q[1]),3] for q in R[h::2]]).mean() for h in(0,1)]
            print(f'   {n:55} per match {len(a)/len(R):4.1f} followed {a[:,3].mean():.2f}±{1.96*np.sqrt(.25/len(a)):.2f} halves {half[0]:.2f} {half[1]:.2f} others {b[:,3].mean():.2f} | died {a[:,4].mean():.2f} others {b[:,4].mean():.2f}')
