import re, sys
src = open('main.s').read().split('\n')
out = []
glob = 'top'
# first pass: nothing; we track current global label
defs = {}   # (glob,name) -> unique
count = [0]
def uniq(g, n):
    key = (g, n)
    if key not in defs:
        count[0] += 1
        defs[key] = 'L%d' % count[0]
    return defs[key]

for line in src:
    stripped = line.strip()
    # comment-only line: leave as-is
    if stripped.startswith(';'):
        out.append(line)
        continue
    # global label definition: ^\w+:
    m = re.match(r'^([A-Za-z_]\w*):\s*$', line)
    if m:
        glob = m.group(1)
        out.append(line)
        continue
    # local named label definition: ^\s*:(\w+)\s*$
    m = re.match(r'^(\s*):([A-Za-z_]\w*)\s*$', line)
    if m:
        u = uniq(glob, m.group(2))
        out.append('%s%s:' % (m.group(1), u))
        continue
    # reference line: replace :name (not :- or :+) with unique
    def repl(mo):
        u = uniq(glob, mo.group(1))
        return u
    newline = re.sub(r':([A-Za-z_]\w*)', repl, line)
    out.append(newline)

open('main.s', 'w').write('\n'.join(out))
print('converted', count[0], 'labels')