import duckdb,collections
S='scratch/'  # where the experiment kept its files
q=lambda s:duckdb.sql(s).fetchall()
pawn=collections.defaultdict(dict)
for t,p,h,tm,hp in q(f"select tick,pawn,hero,team,health from '{S}ans1.parquet' where hero>0"): pawn[t][p&0x3fff]=(h,tm,hp)
rows=[r for r in q(f"select tick,team,ent,ent_team,visible,class from '{S}ans2.parquet' where team in (2,3) and tick>64*120") if r[2]]
print(len(rows),[(e,x,v,bytes(c) if c is not None else None) for e,x,v,c in list(zip(*rows[500][2:]))[:20]],'pawns',sorted(pawn[rows[500][0]]))
print('classes',collections.Counter(bytes(c) for r in rows for c in r[5] if c is not None).most_common(6))
for name,f in (('same',lambda e:e),('half',lambda e:e>>1),('half-1',lambda e:(e>>1)-1),('minus1',lambda e:e-1)):
    C=collections.Counter(); H=collections.defaultdict(lambda:[0,0])
    for t,tm,*L in rows:
        n=0
        for e,x,v,c in zip(*L):
            k=pawn[t].get(f(e)&0x3fff)
            if k and k[1]!=tm and x==k[1]:
                n+=1
                if k[2]>0: H[(tm,k[0])][0]+=v; H[(tm,k[0])][1]+=1
        C[n]+=1
    print(name,dict(C),{k:round(a/b,2) for k,(a,b) in H.items()})
