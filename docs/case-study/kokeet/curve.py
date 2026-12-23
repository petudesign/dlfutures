"""Does more data help? Same newest test matches, more and more older ones to learn from."""
import sys,time,numpy as np
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from threadpoolctl import threadpool_limits
from futures import recordings
from futures.cli import RECORDINGS,_model,_costs,_items
from futures.risk import DeathRisk,_learn_from
from futures.fight_odds import collect_fights,FightOdds
import inspect
if __name__=='__main__':
    t=time.time(); P=recordings.paths(RECORDINGS); n=len(P); test=P[-n//4:]; old=P[:n-len(test)]; print(n,'test',len(test))
    with ProcessPoolExecutor(8,initializer=threadpool_limits,initargs=(1,)) as pool:
        rd=lambda L:[r for r in pool.map(partial(_learn_from,every=27),L,chunksize=8) if r]
        te=rd(test); tr=rd(old)
    j=lambda M:(np.vstack([m[1] for m in M]),np.concatenate([m[2] for m in M]))
    X,y=j(te); rng=np.random.default_rng(1); order=rng.permutation(len(tr)); g=np.concatenate([np.full(len(m[2]),i) for i,m in enumerate(te)]); base=None
    for k in(150,300,600,1200,len(tr)):
        if k>len(tr): continue
        p=DeathRisk().fit(*j([tr[i] for i in order[:k]])).chance(X); e=np.bincount(g,(p-y)**2)/np.bincount(g)
        if base is None: base=e
        d=base-e; print('risk',k,'brier %.5f'%np.mean((p-y)**2),'better than first %.5f ± %.5f'%(d.mean(),1.96*d.std()/len(d)**.5),round(time.time()-t),flush=True)
    print(inspect.signature(collect_fights))
