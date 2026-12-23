import numpy as np, json, time
from futures import cli
from futures.state import concat
from futures.matches import TICK_SECONDS
t0=time.time()
train,test=cli._data(); model=cli._model()
for n,ms in (('train',train),('test',test)):
    d=np.array([m.duration_s for m in ms])/60
    print(n,len(d),'min',d.min().round(1),{f'<{k}':f'{(d<k).mean():.3%} ({(d<k).sum()})' for k in (3,5,8,10,12,15,20)})
short=[m for m in train if m.duration_s<600][:400]
print('short: objectives taken by winner',np.bincount([int(m.objectives[:,m.winner].sum()) for m in short]) if short else None,'kills',np.median([m.kills.sum() for m in short]) if short else None)
# start chances
rng=np.random.default_rng(0)
pick=[test[i] for i in rng.choice(len(test),12000,replace=False)]
s0=concat([model.states(m).take(np.array([0])) for m in pick]); p=model.chance(s0); y=np.array([m.winner==0 for m in pick])
print('start chance',np.quantile(p,[0,.05,.25,.5,.75,.95,1]).round(3),'brier',((p-y)**2).mean().round(4),'coin .25; team0 wins',y.mean().round(3))
for a,b in ((0,.45),(.45,.48),(.48,.52),(.52,.55),(.55,1)):
    r=(p>=a)&(p<b); print('  said',a,b,r.sum(),p[r].mean().round(3) if r.any() else '',y[r].mean().round(3) if r.any() else '')
# simulated lengths from zero
sub=concat([model.states(m).take(np.zeros(6,int)) for m in pick[:1000]])
f=model.simulate(sub,np.random.default_rng(1)); mins=(f.end_tick-.5)*TICK_SECONDS/60
print('simulated',len(mins),{f'<{k}':f'{(mins<k).mean():.3%}' for k in (3,5,8,10,12,15,20)})
print(time.time()-t0)
