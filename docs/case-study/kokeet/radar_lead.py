import pickle,sys,json,numpy as np
S='./'; sys.path.insert(0,S)
from radar import *
from concurrent.futures import ProcessPoolExecutor
def runs(R,score,thr,LOOK=30):
    """per death: seconds from last quiet moment to death, health then; alarms with no death within 15 s."""
    lead=[];hp=[];false=0;games=0;sec=0;alarms=0;reach=[]
    for r in R:
        X,n,W=r[3],r[4],r[5]; p=score(X)
        for s in np.unique(W[:,0]):
            q=W[:,0]==s; t=W[q,1].astype(int); pp=p[q]; h=X[q,1]; nn=n[q]; games+=1; sec+=len(t)
            on=pp>=thr
            # smooth: an alarm lasts until 4 quiet seconds
            starts=[];last=-99;cur=None
            for k in np.flatnonzero(on):
                if t[k]-last>4: cur=k; starts.append([k,k])
                starts[-1][1]=k; last=t[k]
            alarms+=len(starts)
            for a,b in starts: false+=not(nn[b]<=10)
            for d in np.unique((t+nn)[np.isfinite(nn)]):
                w=[a for a,b in starts if t[a]<d and d-t[b]<=4]
                if w: lead.append(d-t[w[-1]]);hp.append(h[w[-1]])
                else: lead.append(0);hp.append(np.nan)
    lead=np.array(lead);hp=np.array(hp)
    return lead,hp,false/games,alarms/games,games
def show(name,R,score,thr):
    l,h,f,a,g=runs(R,score,thr)
    print(f'{name:26} thr {thr:.2f} deaths {len(l)} seen {np.mean(l>0):.2f} median lead {np.median(l):.0f}s  >=5s {np.mean(l>=5):.2f} >=10s {np.mean(l>=10):.2f}  health at alarm {np.nanmedian(h):.2f}, >=5s ahead with health>=.6: {np.mean((l>=5)&(h>=.6)):.2f} | alarms/player/match {a:.1f}, no death {f:.1f}')
    return l
if __name__=='__main__':
    tr,te,dense,lo=pickle.load(open(S+'radar.pkl','rb')); m,hp=pickle.load(open(S+'radar_model.pkl','rb'))
    sc=lambda X:m.predict_proba(X)[:,1]; low=lambda X:1-X[:,1]
    for t in(.15,.25,.4,.5): show('radar',dense,sc,t)
    for t in(.5,.6,.7,.8): show('health under '+f'{1-t:.0%}',dense,low,t)
    # median risk by seconds before death
    b={k:[] for k in(20,15,10,8,6,5,4,3,2,1)}; hb={k:[] for k in b}
    for r in dense:
        p=sc(r[3])
        for k in b: q=r[4]==k; b[k]+=list(p[q]); hb[k]+=list(r[3][q,1])
    print('before death: median risk / quartiles / health'); 
    for k in b: print(f'  {k:2}s {np.median(b[k]):.2f} [{np.quantile(b[k],.25):.2f} {np.quantile(b[k],.75):.2f}] health {np.median(hb[k]):.2f}')
    # friends
    for acc in FRIENDS:
        rep=json.load(open(f'data/processed/players/{acc}.json')); ids=[x['match_id'] for x in rep['matches']]
        with ProcessPoolExecutor(8) as pool: R=[r for r in pool.map(one,[(PLAYED/f'{i}.json.gz',1) for i in ids],chunksize=4) if r]
        L=[];Oth=[];lb={k:[[],[]] for k in(20,15,10,5)}
        hero={x['match_id']:x['hero'] for x in rep['matches']}
        mine=[]
        for r in R:
            inf=recordings.read(PLAYED/f'{r[1]}.json.gz'); slot=next(p['player_slot'] for p in inf['players'] if p['account_id']==acc)
            q=r[5][:,0]==slot; mine.append((*r[:3],r[3][q],r[4][q],r[5][q]))
        print(rep['name']); show(' own',mine,sc,.25); show(' everyone in them',R[::4],sc,.25)
        X=np.vstack([r[3] for r in mine]); y=np.concatenate([r[4] for r in mine])<=10; p=sc(X)
        print('   calibration', [(a,int(((p>=a)&(p<b)).sum()),round(float(p[(p>=a)&(p<b)].mean()),2),round(float(y[(p>=a)&(p<b)].mean()),2)) for a,b in((0,.1),(.1,.25),(.25,.5),(.5,.75),(.75,1.01))],'share of time over 25%',round(float((p>=.25).mean()),3), 'others', round(float((sc(np.vstack([r[3] for r in R[::4]]))>=.25).mean()),3))
        ex=mine[0]; k=np.flatnonzero(ex[4]==1); 
        for e in k[:3]: 
            w=np.arange(max(e-19,0),e+1); print('   example',ex[1],int(ex[5][e,1]+1),[f'{v:.0%}' for v in sc(ex[3][w])][::2],'foes2000',ex[3][w,8][::2].astype(int).tolist(),'health',ex[3][w,1][::2].round(1).tolist())
