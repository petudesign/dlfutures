"""Before being alone on the enemy side: a player there WITH a teammate. Do the two part in 8 s, who leaves, what follows?"""
import sys,json,numpy as np,time
from concurrent.futures import ProcessPoolExecutor
from threadpoolctl import threadpool_limits
sys.path.insert(0,'./')
from rules import *
from rules import _model
from rules_fit import K,G,Q
GO=8;AFTER=40
def part(a):
    path,acc=a
    try: info=recordings.read(path)
    except Exception: return None
    if not info.get('match_paths') or len(info['players'])!=12 or info.get('not_scored'): return None
    mv=Movement(info);T=info['duration_s'];slots,F,al=read_moments(mv,T);m=from_api(info);mod=_model();ch=np.append(mod.chance(mod.states(m)),1-m.winner)
    xy=np.stack([mv.timeline(s,T)[0] for s in slots],1).astype(float);team=np.array([mv.players[s]['team'] for s in slots])
    ds=np.array([(d['game_time_s'],i,d['death_pos']['x'],d['death_pos']['y']) for i,s in enumerate(slots) for d in mv.players[s]['death_details']],float).reshape(-1,4)
    out=[]
    for i,s in enumerate(slots):
        f=lambda n:F[:,i,A[n]]; mates=np.flatnonzero((team==team[i])&(np.arange(12)!=i))
        ok=al[:,i]&(np.arange(T)>600)&(f('own_side')>1500)&(f('mates_near')>=1)&(f('foes_near')==0)&(f('fights')==0)
        last=-99
        for k in np.flatnonzero(ok):
            if k-last<20 or k+GO+AFTER>=T-5 or not al[k:k+GO+1,i].all(): continue
            last=k; d=np.where(al[k,mates],np.linalg.norm(xy[k,mates]-xy[k,i],axis=1),9e9); w=mates[d.argmin()]
            if not al[k+GO,w]: continue
            me=xy[k+GO,i]; parted=F[k+GO,i,A['mates_wide']]==0
            mine=np.linalg.norm(me-xy[k,w]); his=np.linalg.norm(xy[k+GO,w]-xy[k,i])
            q=(ds[:,0]>k+GO)&(ds[:,0]<=k+GO+AFTER); near=np.hypot(ds[:,2]-me[0],ds[:,3]-me[1])<5000
            foe=team[ds[:,1].astype(int)]!=team[i]; t0=k//30; sg=1 if team[i]==0 else -1; w0=ch[t0]
            out.append((s,k,parted,mine>his,(q&(ds[:,1]==i)).any(),(q&near&foe).sum(),sg*(ch[min(t0+4,len(ch)-1)]-w0),m.winner==team[i],w0 if sg==1 else 1-w0,*F[k,i]))
    acct=next((p['player_slot'] for p in info['players'] if p['account_id']==acc),None) if acc else None
    return acct,np.array(out,np.float32).reshape(-1,9+len(NAMES))
def fit(a):
    n,X,g=a; f=X[:,2]==1; Z=np.c_[X[:,8:],X[:,1]]; P=g%4; e=np.zeros(len(X))
    for k in range(4): tr=P!=k; e[~tr]=G(**K).fit(Z[tr],f[tr]).predict_proba(Z[~tr])[:,1]
    use=(e>.03)&(e<.97); e=e.clip(.03,.97); r=[n,len(X),float(f.mean()),float(X[f,3].mean())]
    for name,c in(('died',4),('enemies died near',5),('odds',6),('won',7)):
        y=X[:,c].astype(float);mu=np.zeros((2,len(X)))
        for k in range(4):
            tr=P!=k
            for v in(0,1): b=tr&(f==v); mu[v,~tr]=Q(**K).fit(Z[b],y[b]).predict(Z[~tr])
        a1=mu[1]+f*(y-mu[1])/e;a0=mu[0]+(~f)*(y-mu[0])/(1-e);d=(a1-a0)[use];M=np.bincount(g[use],d-d.mean())
        r.append((name,'together',round(a0[use].mean(),4),'parted',round(a1[use].mean(),4),'diff',round(d.mean(),4),'±',round(1.96*np.sqrt((M**2).sum())/len(d),4)))
    return r
if __name__=='__main__':
    J=lambda L:[r for r in L if r]
    with ProcessPoolExecutor(6,initializer=threadpool_limits,initargs=(1,)) as pool:
        saved=json.loads(open('data/raw/ids900.json').read()) if False else None
        hi=J(pool.map(part,[(p,0) for p in recordings.paths(RECORDINGS)[:900]],chunksize=8))
        lo=J(pool.map(part,[(p,0) for r in(2,3,4,5,6,7) for p in recordings.paths(PEER_RECORDINGS/str(r))[:100]],chunksize=8))
        S=lambda R:(np.vstack([r[1] for r in R]),np.concatenate([np.full(len(r[1]),i) for i,r in enumerate(R)]))
        for r in pool.map(fit,[('high',*S(hi)),('other',*S(lo))]): print(len(hi),len(lo),*r,sep='\n  ')
        for acc in FRIENDS:
            ids=[x['match_id'] for x in json.load(open(f'data/processed/players/{acc}.json'))['matches']]
            R=J(pool.map(part,[(PLAYED/f'{i}.json.gz',acc) for i in ids],chunksize=4))
            a=np.vstack([r[1][r[1][:,0]==r[0]] for r in R]);b=np.vstack([r[1][r[1][:,0]!=r[0]] for r in R])
            for n,x in(('own',a),('others',b)): print(acc,n,'per match',round(len(x)/len(R)/(1 if n=='own' else 11),1),'parted',round(x[:,2].mean(),3),'± %.3f'%(1.96*np.sqrt(x[:,2].var()/len(x))),'self left when parted',round(x[x[:,2]==1,3].mean(),2))
