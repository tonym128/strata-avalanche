#!/usr/bin/env python3
"""Convert invalid ca65 ':name' labels to unique global labels.
Each reference resolves to the NEXT definition of the same name after it (forward jump)."""
import re, sys

path = sys.argv[1]
src = open(path).read()
lines = src.split('\n')

def is_def(ln):
    return re.match(r'^:(\w+)\b', ln)

defs = []  # (idx, name)
for i, ln in enumerate(lines):
    m = is_def(ln)
    if m:
        defs.append((i, m.group(1)))

refs = []  # (idx, name_start_col, name)
for i, ln in enumerate(lines):
    if is_def(ln):
        continue
    for m in re.finditer(r':(\w+)\b', ln):
        refs.append((i, m.start(1), m.group(1)))

defmap = {}
used = set()
for di, name in defs:
    un = 'lbl_%d_%s' % (di, name)
    while un in used: un += 'x'
    used.add(un)
    defmap[di] = un

unresolved = []
refmap = {}  # idx -> list of (name_start_col, unique)
for ri, col, name in refs:
    nxt = None
    for di, dn in defs:
        if di > ri and dn == name:
            nxt = di; break
    if nxt is None:
        unresolved.append((ri + 1, name))
    else:
        refmap.setdefault(ri, []).append((col, defmap[nxt]))

# rewrite references (right-to-left within a line)
for ri, lst in refmap.items():
    ln = lines[ri]
    for col, un in sorted(lst, key=lambda t: -t[0]):
        ln = ln[:col] + un + ln[col + len(''):col] if False else ln[:col] + un + ln[col:]
        # note: we replaced starting at col; but col is name start; the ':' before stays? No.
    lines[ri] = ln

# The above is wrong because ':' precedes the name. Redo cleanly:
lines = src.split('\n')
for ri, lst in refmap.items():
    ln = lines[ri]
    out = []
    pos = 0
    for m in re.finditer(r':(\w+)\b', ln):
        col = m.start(1)
        un = None
        for (c, u) in lst:
            if c == col:
                un = u; break
        if un:
            out.append(ln[pos:m.start()])  # includes the ':'
            out.append(un)
            pos = m.end(1)
    out.append(ln[pos:])
    lines[ri] = ''.join(out)

# rewrite definitions
for di, name in defs:
    ln = lines[di]
    lines[di] = defmap[di] + ':' + ln[1 + len(name):]

open(path, 'w').write('\n'.join(lines))
print('defs:', len(defs), 'refs:', len(refs), 'unresolved:', unresolved)