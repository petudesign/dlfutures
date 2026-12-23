import pickle,sys,time,numpy as np
sys.path.insert(0,'./')
from radar import NAMES,OWN,H
from sklearn.ensemble import HistGradientBoostingClassifier as G
from sklearn.metrics import roc_auc_score,average_precision_score
D='./'
tr,te,dense,lo=pickle.load(open(D+'radar.pkl','rb'))
st=lambda R:(np.vstack([r[3] for r in R]),np.concatenate([r[4] for r in R])<=H,np.concatenate([[k]*len(r[3]) for k,r in enumerate(R)]))
X,y,_=st(tr);Xt,yt,g=st(te);Xl,yl,_=st(lo)
t0=time.time()
def fit(c): return G(max_iter=200,learning_rate=.08,max_leaf_nodes=31,min_samples_leaf=300,l2_regularization=1).fit(X[:,c],y)
allc=list(range(len(NAMES))); m=fit(allc); own=fit(OWN); hp=fit([1])
P={'always the average':np.full(len(yt),y.mean()),'health only':hp.predict_proba(Xt[:,[1]])[:,1],'own state, no enemies':own.predict_proba(Xt[:,OWN])[:,1],'everything':m.predict_proba(Xt)[:,1]}
print('base rate',yt.mean().round(4),'fit s',round(time.time()-t0))
b0=np.mean((P['always the average']-yt)**2)
for n,p in P.items(): print(f'{n:24} brier {np.mean((p-yt)**2):.4f} skill {1-np.mean((p-yt)**2)/b0:.3f} AUC {roc_auc_score(yt,p):.3f} AP {average_precision_score(yt,p):.3f}')
rng=np.random.default_rng(0); d=(P['health only']-yt)**2-(P['everything']-yt)**2; pm=np.bincount(g,d)/np.bincount(g); print('gain over health per match CI',np.quantile([rng.choice(pm,len(pm)).mean() for _ in range(2000)],[.025,.975]).round(4))
def cal(p,y,name):
    print(name); 
    for a,b in zip([0,.02,.05,.1,.2,.3,.4,.5,.6,.7,.8],[.02,.05,.1,.2,.3,.4,.5,.6,.7,.8,1.01]):
        q=(p>=a)&(p<b); print(f'   {a:.2f}-{b:.2f} n {q.sum():7} said {p[q].mean():.3f} died {y[q].mean():.3f}')
cal(P['everything'],yt,'calibration, high rank'); pl=m.predict_proba(Xl)[:,1]; cal(pl,yl,'low ranks'); pass
pickle.dump((m,hp),open(D+'radar_model.pkl','wb'))
