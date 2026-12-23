"""Which facts, all known as a fight begins, make its odds better? Learned on older, judged on newer matches."""
import json,sys,time,pickle
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import numpy as np
from futures import recordings
from futures.cli import _model,_item_costs
from futures.fight import MIN_DEATHS,NEAR,fighters,first_contact,group_deaths
from futures.fight_odds import WARM_UP,CLEAR_MARGIN,ON_THE_WAY,carried
from futures.matches import TICK_SECONDS,from_api
from futures.movement import Movement
from futures.state import concat
S='scratch/'  # where the experiment kept its files
IT=json.load(open(S+'items_all.json'))
ULT={x['id'] for x in IT if x.get('type')=='ability' and x.get('ability_type')=='ultimate'}
ACT={x['id'] for x in IT if x.get('type')=='upgrade' and x.get('is_active_item')}
def one(path,costs):
    try:
        info=recordings.read(path)
        if not info.get('match_paths'): return None
        if not all(len(p['combat_type']) for p in info['match_paths']['paths']): return None
        mv=Movement(info)
    except Exception as e: return None
    teams=[[s for s,p in mv.players.items() if p['team']==t] for t in (0,1)]
    types={p['player_slot']:np.array(p['move_type']) for p in info['match_paths']['paths']}
    base=[np.mean([mv.position(s,3)[0] for s in t],axis=0) for t in teams]
    axis=(base[1]-base[0]); L=axis@axis
    deaths=sorted((d['game_time_s'],d['death_pos']['x'],d['death_pos']['y'],p['team']) for p in info['players'] for d in p['death_details'] if d['game_time_s']>=WARM_UP)
    out=[]
    for f in group_deaths(deaths):
        fallen=[sum(d[3]==t for d in f) for t in (0,1)]
        if len(f)<MIN_DEATHS or abs(fallen[0]-fallen[1])<CLEAR_MARGIN: continue
        place=np.median([d[1:3] for d in f[:MIN_DEATHS]],axis=0)
        sec=first_contact(mv,teams,f[0][0],place)
        eng=[s for t in fighters(mv,teams,sec,place) for s in t]
        if eng: place=np.mean([mv.position(s,sec)[0] for s in eng],axis=0)
        away={s:float(np.linalg.norm(mv.position(s,sec)[0]-place)) for t in teams for s in t if mv.alive(s,sec)}
        near=[[s for s in t if away.get(s,1e9)<NEAR] for t in teams]
        if not all(near): continue
        row={}
        P=mv.players
        def each(fn): return [float(sum(fn(s) for s in t)) for t in near]
        row['near']=[len(t) for t in near]
        come=[[s for s in t if NEAR<=away.get(s,1e9)<ON_THE_WAY] for t in teams]
        row['coming']=[len(t) for t in come]
        row['lost']=each(lambda s:1-mv.health(s,sec))
        row['items']=[float(np.log(max(np.mean([carried(P[s],costs,sec) for s in t])/1000,.5))) for t in near]
        row['ult']=each(lambda s:any(i['item_id'] in ULT and i['game_time_s']<=sec for i in P[s]['items']))
        row['ultups']=each(lambda s:sum(i['item_id'] in ULT and i['game_time_s']<=sec for i in P[s]['items']))
        row['ups']=each(lambda s:sum(i['upgrade_id']>1 and i['game_time_s']<=sec for i in P[s]['items'])/len(near[0 if s in near[0] else 1]))
        row['actives']=each(lambda s:sum(i['item_id'] in ACT and i['game_time_s']<=sec and not 0<i['sold_time_s']<=sec for i in P[s]['items']))
        row['buffs']=each(lambda s:sum(sum(t<=sec for t in b['pickup_times_s']) for b in P[s]['power_up_buffs'])/len(near[0 if s in near[0] else 1]))
        def zipping(s):
            k=min(sec+mv._shifts(s,sec)[0],len(types[s])-1); return bool((types[s][max(k-3,0):k+1]==6).any())
        row['zip']=[float(sum(zipping(s) for s in t)) for t in come]
        row['far']=[float(sum(away[s] for s in t)/1000) for t in come]
        row['spread']=[float(np.mean([away[s] for s in t]))/1000 for t in near]
        # who comes back to life soon
        row['back']=[float(sum(any(d['game_time_s']<sec<d['game_time_s']+d['death_duration_s']<=sec+15 for d in P[s]['death_details']) for s in t)) for t in teams]
        rej=[0.,0.]
        for b in info['mid_boss']:
            if 0<=sec-b['destroyed_time_s']<=180 and b['team_claimed'] in (0,1): rej[b['team_claimed']]=1.
        row['rejuv']=rej
        q=float((place-base[0])@axis/L); row['place']=q
        row['left']=[sum(1 for o in info['objectives'] if o['team']==t and not 0<o['destroyed_time_s']<=sec) for t in (0,1)]
        row['heroes']=[[P[s]['hero_id'] for s in t] for t in near]
        row['sec']=sec; row['win']=int(fallen[0]>fallen[1]); row['final']=info['winning_team']; row['path']=path.name
        out.append(row)
    return from_api(info),out
if __name__=='__main__':
    t=time.time(); src=sys.argv[1]; paths=recordings.paths(Path('data/raw/'+src)); costs=_item_costs(); model=_model()
    with ProcessPoolExecutor(7) as pool: res=[r for r in pool.map(partial(one,costs=costs),paths,chunksize=10) if r]
    st=[]
    print('matches without a fight',sum(not r for _,r in res)); res=[x for x in res if x[1] and x[0].ticks>0]
    for m,rows in res:
        k=[min(r['sec']//TICK_SECONDS,m.ticks-1) for r in rows]; st.append(model.states(m).take(np.array(k,int)))
        k2=[min(r['sec']//TICK_SECONDS+4,m.ticks-1) for r in rows]; st.append(model.states(m).take(np.array(k2,int)))
    c=iter(np.clip(model.chance(concat(st)),.01,.99))
    for m,rows in res:
        for r in rows: r['match']=float(next(c))
        for r in rows: r['after']=float(next(c))
    pickle.dump([r for _,r in res],open(S+f'more_{src}.pkl','wb')); print(src,len(res),sum(len(r) for _,r in res),time.time()-t)
