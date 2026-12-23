"""Asks one tournament match's full replay for a few columns, sampled once a second."""
import json,sys,time,urllib.request as u,urllib.error
S='scratch/'  # where the experiment kept its files
A='https://api.deadlock-api.com/v1/matches/demo/query'; H={'User-Agent':'futures/0.1','Content-Type':'application/json'}
def call(url,body=None):
    try:
        with u.urlopen(u.Request(url,headers=H,data=body and json.dumps(body).encode()),timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e: print(e.code,e.read()[:900]); sys.exit()
G='m_pGameRules__m_'; P='m_PlayerDataGlobal__m_'
Q=[f'''select tick,{G}flGameStartTime as start,{G}iAmberRejuvCount as amber,{G}iSapphireRejuvCount as sapphire,{G}tAmberRejuvExpireTime as amber_end,{G}tSapphireRejuvExpireTime as sapphire_end from CCitadelGameRulesProxy where tick%64=0''',
f'''select tick,entity_index,"m_iTeamNum" as team,"m_hHeroPawn" as pawn,"{P}nHeroID" as hero,"{P}bUltimateTrained" as trained,"{P}flUltimateCooldownStart" as cd_start,"{P}flUltimateCooldownEnd" as cd_end,"{P}iHealth" as health from "CCitadelPlayerController" where tick%64=0''',
f'''select tick,"m_iTeamNum" as team,"m_vecFOWEntities__m_nEntIndex" as ent,"m_vecFOWEntities__m_nTeam" as ent_team,"m_vecFOWEntities__m_bVisibleOnMap" as visible,"m_vecFOWEntities__m_eClass" as class from "CCitadelTeam" where tick%64=0''',
'''select tick,entity_index,"m_hOwnerEntity" as owner,"m_flCooldownStart" as cd_start,"m_flCooldownEnd" as cd_end from "CCitadel_Ability_Hook" where tick%64=0''']
Q[0]=Q[0].replace('CCitadelGameRulesProxy','"CCitadelGameRulesProxy"')
for g in ('flGameStartTime','iAmberRejuvCount','iSapphireRejuvCount','tAmberRejuvExpireTime','tSapphireRejuvExpireTime'): Q[0]=Q[0].replace(G+g,f'"{G}{g}"')
import re; Q=[re.sub(r'from "(\w+)"',r'from \1',q) for q in Q]
t=time.time(); j=call(A,{'match_id':int(sys.argv[1]),'queries':Q,'format':'parquet'}); print(j)
while j.get('status') not in ('done','failed') and time.time()-t<240: time.sleep(4); j=call(f"{A}/{j['job_id']}")
print(round(time.time()-t),'s',{k:v for k,v in j.items() if k!='result_urls'})
for i,x in enumerate(j.get('result_urls') or []):
    b=u.urlopen(u.Request(x,headers={'User-Agent':'futures/0.1'}),timeout=60).read(); open(f'{S}ans{i}.parquet','wb').write(b); print(i,round(len(b)/1000),'kB')
