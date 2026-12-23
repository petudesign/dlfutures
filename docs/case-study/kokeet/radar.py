"""Samples: every player alive, every STEP seconds. Label: dies within 10 s."""
import sys,time,pickle,numpy as np
from concurrent.futures import ProcessPoolExecutor
from threadpoolctl import threadpool_limits
from futures import recordings
from futures.movement import Movement
from futures.cli import RECORDINGS,PEER_RECORDINGS,PLAYED
H=10
NAMES=['second','health','fell3','fell8','fights','neutral','speed','foes1000','foes2000','foes3500','mates1000','mates2000','mates3500','foe1','foe2','foe3','mate1','mate2','closing','foe_health','mate_health','foes_alive','mates_alive','own_side','foes_fighting','mates_fighting']
OWN=[0,1,2,3,4,5,6,21,22,23]           # nothing about where the enemies are
def features(info,step=5,phase=0):
    mv=Movement(info); slots=list(mv.players); T=info['duration_s']
    A=[mv.timeline(s,T) for s in slots]
    xy=np.stack([a[0] for a in A],1).astype(float); co=np.stack([a[1] for a in A],1); hp=np.stack([a[2] for a in A],1)/100.
    team=np.array([mv.players[s]['team'] for s in slots]); alive=np.ones((T,12),bool); nxt=np.full((T,12),np.inf)
    for j,s in enumerate(slots):
        for d in sorted(mv.players[s]['death_details'],key=lambda d:-d['game_time_s']):
            a=d['game_time_s']; alive[a:a+d['death_duration_s']+1,j]=False; nxt[:a,j]=a-np.arange(min(a,T))[:T]
    t=np.arange(60+phase,T-H,step); X=[];Y=[];W=[]
    al=alive[t]; P=xy[t]; P3=xy[t-3]
    D=np.linalg.norm(P[:,:,None]-P[:,None],axis=-1); D3=np.linalg.norm(P3[:,:,None]-P3[:,None],axis=-1)
    for j in range(12):
        foe=team!=team[j]; mate=(team==team[j])&(np.arange(12)!=j)
        def near(m):
            d=np.where(al[:,m],D[:,j][:,m],2e4); return d,np.sort(d,1)
        fd,fs=near(foe); md,ms=near(mate)
        i=fd.argmin(1); r=np.arange(len(t)); clos=np.where(fs[:,0]<2e4,D3[:,j][:,foe][r,i]-fd[r,i],0).clip(-3000,3000)
        fh=np.where((fd<2500),hp[t][:,foe],0).sum(1); mh=np.where((md<2500),hp[t][:,mate],0).sum(1)
        F=np.c_[t,hp[t,j],hp[t-3,j]-hp[t,j],hp[t-8,j]-hp[t,j],co[t,j]==1,co[t,j]==3,np.linalg.norm(P[:,j]-P3[:,j],axis=1).clip(0,4000),
          *[(fd<k).sum(1) for k in(1000,2000,3500)],*[(md<k).sum(1) for k in(1000,2000,3500)],fs[:,0],fs[:,1],fs[:,2],ms[:,0],ms[:,1],clos,fh,mh,
          (al[:,foe]).sum(1),(al[:,mate]).sum(1),P[:,j,1]*(1 if team[j]==0 else -1),((fd<2500)&(co[t][:,foe]==1)).sum(1),((md<2500)&(co[t][:,mate]==1)).sum(1)]
        ok=al[:,j]&al[:,j]&alive[t-8,j]
        X.append(F[ok]);Y.append(nxt[t[ok],j]);W.append(np.c_[np.full(ok.sum(),slots[j]),t[ok]])
    return np.vstack(X).astype(np.float32),np.concatenate(Y),np.vstack(W)
def one(a):
    p,step=a
    try: info=recordings.read(p)
    except Exception: return None
    if not info.get('match_paths') or len(info['players'])!=12: return None
    return (info['start_time'],info['match_id'],info['duration_s'],*features(info,step,info['match_id']%step))
if __name__=='__main__':
    t0=time.time(); rec=recordings.paths(RECORDINGS)
    low=[p for r in (2,3,4,5,6) for p in recordings.paths(PEER_RECORDINGS/str(r))[:20]]
    with ProcessPoolExecutor(8,initializer=threadpool_limits,initargs=(1,)) as pool:
        R=sorted([r for r in pool.map(one,[(p,6) for p in rec[::2]],chunksize=8) if r],key=lambda r:r[0])
        cut=int(len(R)*.67); tr,te=R[:cut],R[cut:]
        ids={r[1] for r in te}; 
        # every second for the alarm test
        dense=[r for r in pool.map(one,[(p,1) for p in rec[::2] if int(p.name.split('.')[0]) in set(sorted(ids)[:60])],chunksize=4) if r]
        lo=[r for r in pool.map(one,[(p,6) for p in low],chunksize=4) if r]
    pickle.dump((tr,te,dense,lo),open(S:=sys.argv[1],'wb')); print(len(tr),len(te),len(dense),len(lo),sum(len(r[3]) for r in tr),'samples',time.time()-t0)
