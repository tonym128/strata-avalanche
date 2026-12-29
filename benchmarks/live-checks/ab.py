import re,sys,json,hashlib
src=open('/home/tonym/Projects/strata/benchmarks/live-checks/smoke.py').read()
exec(src.split("d,s=ask(messages=[{'role':'user','content':'What is",1)[0])
P=['Write a Python class for an LRU cache with tests.','Explain how TCP congestion control works, in about 500 words.','Write a bash script that backs up a folder with rotation, and explain it.','Refactor this into async code and explain: def f(urls):\n    return [requests.get(u).text for u in urls]']
L='/home/tonym/Projects/strata/docker/strata-qwen4/data/run/engine.log'
ask(messages=[{'role':'user','content':'hi'}],max_tokens=20,**off)
n=sum(1 for _ in open(L,errors='replace')); h=hashlib.sha256()
for r in range(2):
    for p in P:
        d,_=ask(messages=[{'role':'user','content':p}],max_tokens=900,**off); h.update(d['choices'][0]['message']['content'].encode())
import time; time.sleep(1)
t=''.join(open(L,errors='replace').readlines()[n:]); g=[(int(a),int(b)) for a,b in re.findall(r'tok/s\), (\d+) generated in (\d+) ms',t)]
print(sys.argv[1],'replies',len(g),'tokens',sum(a for a,_ in g),'ms',sum(b for _,b in g),'tok/s %.1f'%(sum(a for a,_ in g)/sum(b for _,b in g)*1e3),'text',h.hexdigest()[:12])
