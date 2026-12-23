import numpy as np,time
from futures import recordings
from futures.cli import RECORDINGS,_model,_costs,_items
from futures.fight_odds import collect_fights,FightOdds
if __name__=='__main__':
    t=time.time();P=recordings.paths(RECORDINGS);F=collect_fights(_model(),P,_costs(_items()));c=len(F)*3//4
    te=F[c:];tr=F[:c];X=[o for m in te for o,_ in m];y=np.array([w==0 for m in te for _,w in m]);g=np.concatenate([np.full(len(m),i) for i,m in enumerate(te)]);r=np.random.default_rng(1).permutation(len(tr));b=None
    print('fights',sum(map(len,F)),'test',len(y))
    for k in(150,300,600,1200,len(tr)):
        p=FightOdds().fit([f for i in r[:k] for f in tr[i]]).chance(X);e=(p-y)**2
        if b is None:b=e
        d=b-e;s=np.bincount(g,d-d.mean());print('fight',k,'brier %.4f'%e.mean(),'better than first %.4f ± %.4f'%(d.mean(),1.96*(s**2).sum()**.5/len(d)),round(time.time()-t),flush=True)
