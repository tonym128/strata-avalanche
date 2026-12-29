import sys,re
sys.path.insert(0,'/home/tonym/Projects/strata/benchmarks/long-context-2026-12-22')
src=open('/home/tonym/Projects/strata/benchmarks/live-checks/smoke.py').read()
import recall_eval as R
pre,post=src.split("d,s=ask(messages=[{'role':'user','content':'What is",1)
exec(pre)
for k,cut in ((0,45000),(1,None)):
    doc,facts=R.document(k); doc=doc if cut is None else doc[:cut]
    want={n:v for n,v in facts.items() if v in doc}
    d,s=ask(messages=[{'role':'user','content':doc+'\n\nComments in the code above give access codes for stations. List the code for each of these stations, one `name: code` per line: '+', '.join(sorted(want))}],max_tokens=1500,**off)
    t=d['choices'][0]['message']['content']; print('LONG',d['usage']['prompt_tokens'],'tok',s,'s; facts',sum(v in t for v in want.values()),'of',len(want))
exec(src[src.index("W=256"):])
