"""Every moment a rule began to apply, what the player did in the next 4 s, and what came of it after that."""
import sys,time,pickle,json,numpy as np
from concurrent.futures import ProcessPoolExecutor
from threadpoolctl import threadpool_limits
from futures import recordings
from futures.movement import Movement
from futures.matches import from_api
from futures.risk import read_moments,NAMES
from futures.cli import RECORDINGS,PEER_RECORDINGS,PLAYED,_model
A={n:i for i,n in enumerate(NAMES)}
ACT=4; AFTER=30; MOVED=300
RULES=['second enemy comes, outnumbered: back off','health under 40%, enemy near: back off','outnumbered by 2+: back off','alone on enemy side after 10 min: turn back','alone, no enemy near, on enemy side: go to a teammate','health under 40%, no enemy near: do not walk into one']
def one(a):
    path,acc=a
    try: info=recordings.read(path)
    except Exception: return None
    if not info.get('match_paths') or len(info['players'])!=12 or info.get('not_scored'): return None
    mv=Movement(info); T=info['duration_s']; slots,F,al=read_moments(mv,T); m=from_api(info); mod=_model(); ch=np.append(mod.chance(mod.states(m)),1-m.winner)
    xy=np.stack([mv.timeline(s,T)[0] for s in slots],1).astype(float); team=np.array([mv.players[s]['team'] for s in slots])
    D=[sorted(d['game_time_s'] for d in mv.players[s]['death_details']) for s in slots]
    dp=[(d['game_time_s'],d['death_pos']['x'],d['death_pos']['y'],mv.players[s]['team'],d['killer_player_slot']) for s in slots for d in mv.players[s]['death_details']]
    dp=np.array(dp,float).reshape(-1,5); out=[]
    for i,s in enumerate(slots):
        f=lambda n:F[:,i,A[n]]
        side=f('own_side'); t=np.arange(T); ok=al[:,i]&(t>120)
        more=f('foes_near')-f('mates_near')-1
        prev=np.r_[np.zeros(3),f('foes_near')[:-3]]
        C=[ok&(f('foes_near')>=2)&(prev<f('foes_near'))&(more>=1),
           ok&(f('health')<.4)&(f('foes_near')>=1),
           ok&(more>=2),
           ok&(t>600)&(side>1500)&(f('mates_wide')==0),
           ok&(t>600)&(side>1500)&(f('mates_wide')==0)&(f('foes_near')==0),
           ok&(f('health')<.4)&(f('foes_near')==0)&(f('foe_1')<8000)]
        foes=np.flatnonzero(team!=team[i]); mates=np.flatnonzero((team==team[i])&(np.arange(12)!=i))
        for r,c in enumerate(C):
            last=-99
            for k in np.flatnonzero(c):
                if k-last<=12: last=k; continue   # still the same situation
                last=k
                if k<130 or k+ACT+AFTER>=T-5 or not al[k-8:k+ACT+1,i].all(): continue
                me=xy[k,i]; step=xy[k+ACT,i]-me
                if r in(0,1,2):
                    d=np.where(al[k,foes],np.linalg.norm(xy[k,foes]-me,axis=1),9e9); w=foes[d<2500]
                    if not len(w): continue
                    v=me-xy[k,w].mean(0); n=np.linalg.norm(v)
                    if n<50: continue
                    did=float(step@v/n)>=MOVED
                elif r==3: did=float(step[1]*(1 if team[i]==0 else -1))<=-MOVED
                elif r==4:
                    d=np.where(al[k,mates],np.linalg.norm(xy[k,mates]-me,axis=1),9e9); w=mates[d.argmin()]
                    if d.min()>1e9: continue
                    did=float(d.min()-np.linalg.norm(xy[k+ACT,i]-xy[k,w]))>=MOVED
                else:
                    d=np.where(al[k,foes],np.linalg.norm(xy[k,foes]-me,axis=1),9e9); w=foes[d.argmin()]
                    did=not float(d.min()-np.linalg.norm(xy[k+ACT,i]-xy[k,w]))>=MOVED
                a0,b0=k+ACT,k+ACT+AFTER
                died=any(a0<x<=b0 for x in D[i])
                q=(dp[:,0]>a0)&(dp[:,0]<=b0)
                near=np.hypot(dp[:,1]-me[0],dp[:,2]-me[1])<5000
                mk=(q&near&(dp[:,3]==team[i])).sum(); fk=(q&near&(dp[:,3]!=team[i])).sum()
                own=(q&(dp[:,4]==s)).sum()
                tk=k//30; w0,w1=ch[tk],ch[min(tk+4,len(ch)-1)]
                sg=1 if team[i]==0 else -1
                out.append((r,s,k,did,died,mk,fk,own,sg*(w1-w0),(m.winner==team[i]),w0 if sg==1 else 1-w0,*F[k,i]))
    acct=None
    if acc: acct=next(p['player_slot'] for p in info['players'] if p['account_id']==acc)
    return info['match_id'],acct,np.array(out,np.float32)
if __name__=='__main__':
    t0=time.time(); J=lambda L:[r for r in L if r]
    with ProcessPoolExecutor(8,initializer=threadpool_limits,initargs=(1,)) as pool:
        hi=J(pool.map(one,[(p,0) for p in recordings.paths(RECORDINGS)],chunksize=8))
        lo=J(pool.map(one,[(p,0) for r in(2,3,4,5,6,7) for p in recordings.paths(PEER_RECORDINGS/str(r))[:100]],chunksize=8))
        fr={}
        for acc in FRIENDS:
            ids=[x['match_id'] for x in json.load(open(f'data/processed/players/{acc}.json'))['matches']]
            fr[acc]=J(pool.map(one,[(PLAYED/f'{i}.json.gz',acc) for i in ids],chunksize=4))
    pickle.dump((hi,lo,fr),open(sys.argv[1],'wb')); print(len(hi),len(lo),time.time()-t0)
    X=np.vstack([r[2] for r in hi])
    for r,n in enumerate(RULES):
        q=X[X[:,0]==r]; f=q[:,3]==1; print(f'{n:55} n {len(q):6} per player/match {len(q)/len(hi)/12:.1f} followed {f.mean():.2f} | died {q[f,4].mean():.3f} vs {q[~f,4].mean():.3f}')
