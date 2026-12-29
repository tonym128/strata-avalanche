import json,re,time,urllib.request,base64,zlib,struct
key=re.search(r'^API_KEY=["\']?([^"\'\n]+)',open('/home/tonym/Projects/strata-avalanche/.env').read(),re.M).group(1)
def ask(**b):
    r=urllib.request.Request('http://127.0.0.1:8090/v1/chat/completions',json.dumps({'model':'qwen4-35b-a3b','temperature':0,**b}).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+key})
    t=time.time(); d=json.load(urllib.request.urlopen(r,timeout=600)); return d,round(time.time()-t,1)
for i in range(60):
    try: urllib.request.urlopen('http://127.0.0.1:8090/health',timeout=3).read(); break
    except OSError: time.sleep(2)
off={'chat_template_kwargs':{'enable_thinking':False}}
d,s=ask(messages=[{'role':'user','content':'What is 17*23? Then explain in about 200 words how a B-tree splits a node.'}],max_tokens=900,**off); print('CHAT',s,'s',d['usage']['completion_tokens'],'tok',d['choices'][0]['message']['content'][:160].replace('\n',' '))
d,s=ask(messages=[{'role':'user','content':'Is 1009 prime? Answer briefly.'}],max_tokens=2000); m=d['choices'][0]['message']; print('THINK',s,'s',d['choices'][0]['finish_reason'],(m.get('content') or '')[:120])
tool=[{'type':'function','function':{'name':'read_file','description':'Read a file','parameters':{'type':'object','properties':{'path':{'type':'string'}},'required':['path']}}}]
d,s=ask(messages=[{'role':'user','content':'Show me what is in /etc/hostname'}],tools=tool,max_tokens=1000); print('TOOL',s,'s',d['choices'][0]['finish_reason'],[c['function'] for c in d['choices'][0]['message'].get('tool_calls') or []])
W=256; row=lambda y:b'\0'+b''.join((b'\xff\0\0' if x<W//2 else b'\0\0\xff') for x in range(W))
raw=b''.join(row(y) for y in range(W)); ch=lambda t,c:struct.pack('>I',len(c))+t+c+struct.pack('>I',zlib.crc32(t+c))
png=b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',W,W,8,2,0,0,0))+ch(b'IDAT',zlib.compress(raw))+ch(b'IEND',b'')
d,s=ask(messages=[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(png).decode()}},{'type':'text','text':'Which colour is on the left half and which on the right?'}]}],max_tokens=200,**off); print('IMAGE',s,'s',d['choices'][0]['message']['content'][:200])
