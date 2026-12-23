import pickle,sys,numpy as np
S='./'; sys.path.insert(0,S)
from radar import NAMES,OWN
from sklearn.ensemble import HistGradientBoostingClassifier as G
from sklearn.metrics import roc_auc_score
tr,te,dense,lo=pickle.load(open(S+'radar.pkl','rb'))
def st(R,H):
    X=np.vstack([r[3] for r in R]); n=np.concatenate([r[4] for r in R]); left=np.concatenate([r[2]-r[5][:,1] for r in R])
    calm=(X[:,1]>=.7)&(X[:,NAMES.index('foes1000')]==0)&(X[:,4]==0)&(left>H); return X[calm],n[calm]<=H
for H in(10,30):
    X,y=st(tr,H);Xt,yt=st(te,H)
    for n,c in(('own state',OWN),('everything',list(range(len(NAMES))))):
        m=G(max_iter=150,learning_rate=.08,min_samples_leaf=300,l2_regularization=1).fit(X[:,c],y); p=m.predict_proba(Xt[:,c])[:,1]
        o=np.argsort(-p); k=len(p)//20
        print(f'{H}s calm {len(p)} base {yt.mean():.3f} {n:10} AUC {roc_auc_score(yt,p):.3f} riskiest 5%: said {p[o[:k]].mean():.3f} died {yt[o[:k]].mean():.3f}, holds {yt[o[:k]].sum()/yt.sum():.2f} of deaths; safest half died {yt[o[len(p)//2:]].mean():.3f}')
