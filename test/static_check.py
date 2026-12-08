import re, sys, collections
src = open(sys.argv[1] if len(sys.argv) > 1 else '../Palmos.jsfx').read()
# strip strings and comments
code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', src)
code = re.sub(r'//[^\n]*', '', code)
code = re.sub(r'/\*.*?\*/', '', code, flags=re.S)
body = code.split('@init', 1)[1]
ids = re.findall(r'#?[A-Za-z_][A-Za-z0-9_.]*', body)
groups = collections.defaultdict(set)
for t in ids: groups[t.lower()].add(t)
bad = {k: v for k, v in groups.items() if len(v) > 1}
print('case collisions:', bad if bad else 'none')
print('shift ops:', re.findall(r'.{20}(?:<<|>>).{10}', body) or 'none')
print('sci notation:', re.findall(r'\b\d+\.?\d*[eE][-+]?\d+\b', body) or 'none')
print('call-result indexing:', len(re.findall(r'\)\[', body)))
# functions used before definition, per section
secs = re.split(r'\n(@\w+)[^\n]*', '\n@init' + body)
defined = set(); prob = []
builtin_ok = None
for i in range(1, len(secs), 2):
    name, text = secs[i], secs[i + 1]
    for m in re.finditer(r'\bfunction\s+(\w+)|(\b[A-Za-z_]\w*)\s*\(', text):
        if m.group(1): defined.add(m.group(1).lower()); continue
        f = m.group(2).lower()
        if f in ('function', 'loop', 'while', 'local', 'instance', 'globals', 'static'): continue
        if f in user_funcs if 'user_funcs' in dir() else False: pass
    # second pass: user functions must be defined earlier in the file (sections are concatenated in order init<slider<block<sample<serialize<gfx)
allf = [m.group(1).lower() for m in re.finditer(r'\bfunction\s+(\w+)', body)]
pos = {f: body.lower().find('function ' + f) for f in allf}
late = []
for f in allf:
    first_use = None
    for m in re.finditer(r'\b' + re.escape(f) + r'\s*\(', body.lower()):
        st = m.start()
        if body.lower()[max(0, st - 9):st] == 'function ': continue
        first_use = st; break
    if first_use is not None and first_use < pos[f]: late.append(f)
print('used before definition:', late or 'none')
# functions called from @init/@block/@serialize code but defined in @gfx
gfxpos = body.find('\n@gfx')
gfx_funcs = [f for f in allf if pos[f] > gfxpos]
nongfx = body[:gfxpos].lower()
wrong = [f for f in gfx_funcs if re.search(r'\b' + f + r'\s*\(', nongfx)]
print('gfx functions used outside @gfx:', wrong or 'none')
print('dup function names:', [f for f, n in collections.Counter(allf).items() if n > 1] or 'none')
