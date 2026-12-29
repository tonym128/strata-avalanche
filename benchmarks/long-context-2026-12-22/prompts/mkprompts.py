import sys, glob, os
sys.path.insert(0,'/opt/strata/src/terminal/tools')
from strata_tokenizer import Tokenizer
t=Tokenizer.from_gguf('/models/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf')
files=sorted(glob.glob('/src/src/*.cpp')+glob.glob('/src/src/*.h')+glob.glob('/src/ggml/src/*.c')+glob.glob('/src/ggml/src/ggml-cuda/*.cu')+glob.glob('/src/ggml/src/ggml-vulkan/*.cpp'))
head=t.encode('<|im_start|>user\nBelow are source files from a C++ inference engine.\n\n',parse_special=True)
tail=t.encode('\n\nUsing the code above, explain how the KV cache is allocated and reused across requests, then write a new C++ function that evicts the least recently used sequence when the cache is full, with comments.<|im_end|>\n<|im_start|>assistant\n',parse_special=True)
body=[]
for f in files:
    body+=t.encode(f'=== {f[5:]} ===\n'+open(f,errors='replace').read()+'\n')
    if len(body)>200000: break
print('corpus tokens',len(body))
for k in (32,64,128,192):
    n=k*1024-len(head)-len(tail)
    ids=head+body[:n]+tail
    open(f'/w/long_{k}k.tokens','w').write(','.join(map(str,ids)))
    print(k,len(ids))
