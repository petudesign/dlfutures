import pickle,collections,numpy as np
from pathlib import Path
from futures import recordings
S='scratch/'  # where the experiment kept its files
for src in ('recordings','tournament'):
    P=[r for m in pickle.load(open(S+f'more_{src}.pkl','rb')) for r in m]
    L=np.array([r['left'][0]-r['left'][1] for r in P]); lm=np.array([np.log(r['match']/(1-r['match'])) for r in P]); w=np.array([r['win']==0 for r in P]); f=np.array([r['final']==0 for r in P])
    print(src,'corr left~match odds',np.corrcoef(L,lm)[0,1].round(3),'left~fight',np.corrcoef(L,w)[0,1].round(3),'left~final',np.corrcoef(L,f)[0,1].round(3))
    for early in ((300,600),(600,1200),(1200,5000)):
        k=np.array([early[0]<=r['sec']<early[1] for r in P]); print('  sec',early,k.sum(),'mean diff if team0 wins match',L[k&f].mean().round(2),'if loses',L[k&~f].mean().round(2))
    ps=recordings.paths(Path('data/raw/'+src)); c=collections.Counter(); ex=[]
    for p in ps[-400:]:
        i=recordings.read(p); o=i['objectives']; W=i['winning_team']
        n=[sum(x['team']==t for x in o) for t in (0,1)]; z=[sum(x['team']==t and not x['destroyed_time_s'] for x in o) for t in (0,1)]
        c[('listed winner/loser',n[W],n[1-W])]+=1; ex.append((z[W],z[1-W]))
    print('  ',c.most_common(6)); print('   never destroyed: winner, loser',np.mean(ex,axis=0).round(2))
i=recordings.read(recordings.paths(Path('data/raw/recordings'))[-1]); print(i['winning_team']); print([(x['team'],x['team_objective_id'],x['destroyed_time_s']) for x in i['objectives']])
