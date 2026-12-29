import sys
sys.path.insert(0,'/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22')
src=open('/home/tonym/Projects/strata/benchmarks/live-checks/smoke.py').read()
import recall_eval as R
exec(src.split("d,s=ask(messages=[{'role':'user','content':'What is",1)[0])
D=[R.document(k) for k in (0,1)]
def ren(d,tag):
    doc,f=d; g={}
    for n,v in f.items(): doc=doc.replace(n,n+tag); g[n+tag]=v
    return doc,g
D=[ren(D[0],"-west"),ren(D[1],"-east")]
both=set(D[0][1])&set(D[1][1]); print("names in both:",len(both))
for parts in ((0,1),):
    doc="\n\n".join(D[k][0] for k in parts); want=[(k,n,v) for k in parts for n,v in D[k][1].items() if len(parts)==1 or n not in both]
    try:
        d,s=ask(messages=[{'role':'user','content':doc+'\n\nComments in the code above give access codes for stations. List the code for each of these stations, one `name: code` per line: '+', '.join(n for _,n,_ in want)}],max_tokens=2500,**off)
    except Exception as e: print("FAILED",repr(e), getattr(e,'read',lambda:b'')()[:400]); continue
    t=d['choices'][0]['message']['content']; print('LONG',d['usage']['prompt_tokens'],'tok',s,'s; facts',[(k,sum(v in t for kk,_,v in want if kk==k),sum(kk==k for kk,_,_ in want)) for k in parts])
