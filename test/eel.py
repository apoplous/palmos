"""Minimal strict EEL2/JSFX interpreter for testing Palmos.jsfx offline.

Strict mode: rejects constructs whose meaning depends on EEL2 precedence rules that
differ from C (unparenthesized assignment in ternary branches, ternary as assignment
RHS, mixed && / ||, bitwise next to comparison, nested unparenthesized ternaries).
Unknown functions and calls to functions defined later are compile errors.
"""
import math, random, re, struct, wave, os
from PIL import Image, ImageDraw, ImageFont

STRICT_NAMES = True

class EELError(Exception):
    pass

TOKRE = re.compile(r'''
 (?P<ws>\s+|//[^\n]*|/\*.*?\*/)
|(?P<num>\$x[0-9a-fA-F]+|\$pi|\$e|\$phi|\d+\.\d*|\.\d+|\d+)(?![A-Za-z_])
|(?P<str>"(?:\\.|[^"\\])*")
|(?P<chr>'[^'\n]{1,4}')
|(?P<id>\#[A-Za-z_][A-Za-z0-9_.]*|[A-Za-z_][A-Za-z0-9_.]*)
|(?P<op>===|!==|==|!=|<=|>=|<<|>>|&&|\|\||\+=|-=|\*=|/=|%=|\|=|&=|~=|\^=|[-+*/%^!<>=?:;,()\[\]|&~])
''', re.S | re.X)

def lex(src, line0):
    toks = []
    pos = 0
    line = line0
    while pos < len(src):
        m = TOKRE.match(src, pos)
        if not m:
            raise EELError(f"line {line}: bad char {src[pos]!r}")
        kind = m.lastgroup
        text = m.group(kind)
        if kind != 'ws':
            toks.append((kind, text, line))
        line += text.count('\n')
        pos = m.end()
    toks.append(('eof', '', line))
    return toks

ASSIGN = {'=', '+=', '-=', '*=', '/=', '%=', '|=', '&=', '~=', '^='}
CMP = {'==', '!=', '===', '!==', '<', '>', '<=', '>='}

class Parser:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def peek(self):
        return self.t[self.i]

    def nxt(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def expect(self, text):
        tok = self.nxt()
        if tok[1] != text:
            raise EELError(f"line {tok[2]}: expected {text!r} got {tok[1]!r}")
        return tok

    def err(self, msg, tok=None):
        tok = tok or self.peek()
        raise EELError(f"line {tok[2]}: {msg}")

    def parse_seq(self, terms):
        items = []
        line = self.peek()[2]
        while True:
            tok = self.peek()
            if tok[1] in terms and tok[0] == 'op' or tok[0] == 'eof':
                break
            if tok[1] == ';':
                self.nxt()
                continue
            items.append(self.stmt())
            tok = self.peek()
            if tok[1] == ';':
                self.nxt()
            elif not (tok[0] == 'op' and tok[1] in terms) and tok[0] != 'eof':
                self.err(f"expected ';' got {tok[1]!r}")
        return ('seq', items, line)

    def stmt(self):
        tok = self.peek()
        if tok[0] == 'id' and tok[1] == 'function':
            return self.funcdef()
        return self.assign()

    def funcdef(self):
        self.nxt()
        name = self.nxt()
        if name[0] != 'id':
            self.err('bad function name', name)
        self.expect('(')
        params = []
        while self.peek()[1] != ')':
            tok = self.nxt()
            if tok[1] == ',':
                continue
            params.append(tok[1])
        self.expect(')')
        locs = []
        while self.peek()[0] == 'id' and self.peek()[1] in ('local', 'instance', 'globals', 'global'):
            kw = self.nxt()[1]
            self.expect('(')
            while self.peek()[1] != ')':
                tok = self.nxt()
                if tok[1] == ',':
                    continue
                if kw == 'local':
                    locs.append(tok[1])
            self.expect(')')
        self.expect('(')
        body = self.parse_seq({')'})
        self.expect(')')
        return ('funcdef', name[1].lower(), params, locs, body, name[2])

    @staticmethod
    def bare(node, kind):
        return node[0] == kind

    def assign(self):
        left = self.ternary()
        tok = self.peek()
        if tok[0] == 'op' and tok[1] in ASSIGN:
            self.nxt()
            right = self.assign()
            if right[0] == 'tern':
                self.err("strict: ternary as assignment RHS must be parenthesized", tok)
            if left[0] not in ('var', 'index', 'call'):
                self.err("bad lvalue", tok)
            if left[0] == 'call' and left[1] != 'spl':
                self.err("bad lvalue (call)", tok)
            return ('assign', tok[1], left, right, tok[2])
        return left

    def ternary(self):
        cond = self.logical()
        tok = self.peek()
        if tok[1] == '?' and tok[0] == 'op':
            self.nxt()
            a = self.assign()
            if a[0] in ('assign', 'tern'):
                self.err("strict: ternary branch must be parenthesized (assignment/ternary)", tok)
            b = None
            if self.peek()[1] == ':':
                self.nxt()
                b = self.assign()
                if b[0] in ('assign', 'tern'):
                    self.err("strict: else branch must be parenthesized (assignment/ternary)", tok)
            return ('tern', cond, a, b, tok[2])
        return cond

    def logical(self):
        left = self.comparison()
        while self.peek()[1] in ('&&', '||'):
            tok = self.nxt()
            right = self.comparison()
            if left[0] == 'logic' and left[1] != tok[1]:
                self.err("strict: mixed && / || needs parentheses", tok)
            left = ('logic', tok[1], left, right, tok[2])
        return left

    def comparison(self):
        left = self.bitwise()
        while self.peek()[0] == 'op' and self.peek()[1] in CMP:
            tok = self.nxt()
            right = self.bitwise()
            for n in (left, right):
                if n[0] == 'bin' and n[1] in ('|', '&', '~'):
                    self.err("strict: bitwise op next to comparison needs parentheses", tok)
            if left[0] == 'cmp':
                self.err("strict: chained comparison", tok)
            left = ('cmp', tok[1], left, right, tok[2])
        return left

    def bitwise(self):
        left = self.additive()
        while self.peek()[0] == 'op' and self.peek()[1] in ('|', '&', '~'):
            tok = self.nxt()
            right = self.additive()
            left = ('bin', tok[1], left, right, tok[2])
        return left

    def additive(self):
        left = self.shift()
        while self.peek()[0] == 'op' and self.peek()[1] in ('+', '-'):
            tok = self.nxt()
            right = self.shift()
            left = ('bin', tok[1], left, right, tok[2])
        return left

    def shift(self):
        left = self.mult()
        while self.peek()[0] == 'op' and self.peek()[1] in ('<<', '>>'):
            tok = self.nxt()
            self.err("strict: avoid << >> (EEL precedence differs)", tok)
        return left

    def mult(self):
        left = self.power()
        while self.peek()[0] == 'op' and self.peek()[1] in ('*', '/', '%'):
            tok = self.nxt()
            right = self.power()
            left = ('bin', tok[1], left, right, tok[2])
        return left

    def power(self):
        left = self.unary()
        while self.peek()[0] == 'op' and self.peek()[1] == '^':
            tok = self.nxt()
            right = self.unary()
            if left[0] == 'bin' and left[1] == '^':
                self.err("strict: chained ^", tok)
            if left[0] == 'neg':
                self.err("strict: -a^b ambiguous", tok)
            left = ('bin', '^', left, right, tok[2])
        return left

    def unary(self):
        tok = self.peek()
        if tok[0] == 'op' and tok[1] in ('!', '-', '+'):
            self.nxt()
            operand = self.unary()
            if tok[1] == '!':
                return ('not', operand, tok[2])
            if tok[1] == '-':
                return ('neg', operand, tok[2])
            return operand
        return self.postfix()

    def postfix(self):
        node = self.primary()
        while self.peek()[1] == '[' and self.peek()[0] == 'op':
            tok = self.nxt()
            if self.peek()[1] == ']':
                idx = ('num', 0.0, tok[2])
            else:
                idx = self.parse_seq({']'})
            self.expect(']')
            node = ('index', node, idx, tok[2])
        return node

    def primary(self):
        tok = self.nxt()
        k, text, line = tok
        if k == 'num':
            if text.startswith('$x'):
                return ('num', float(int(text[2:], 16)), line)
            if text == '$pi':
                return ('num', math.pi, line)
            if text == '$e':
                return ('num', math.e, line)
            if text == '$phi':
                return ('num', 1.618033988749894, line)
            return ('num', float(text), line)
        if k == 'str':
            s = bytes(text[1:-1], 'utf-8').decode('unicode_escape')
            return ('strlit', s, line)
        if k == 'chr':
            v = 0
            for ch in text[1:-1]:
                v = v * 256 + ord(ch)
            return ('num', float(v), line)
        if k == 'id':
            text = text.lower()
            if text.startswith('#'):
                return ('named', text, line)
            if self.peek()[1] == '(' and self.peek()[0] == 'op':
                self.nxt()
                if text == 'while':
                    cond = self.parse_seq({')'})
                    self.expect(')')
                    if self.peek()[1] == '(':
                        self.nxt()
                        body = self.parse_seq({')'})
                        self.expect(')')
                        return ('while', cond, body, line)
                    return ('dowhile', cond, line)
                args = []
                if self.peek()[1] != ')':
                    while True:
                        args.append(self.parse_seq({',', ')'}))
                        if self.peek()[1] == ',':
                            self.nxt()
                            continue
                        break
                self.expect(')')
                return ('call', text, args, line)
            return ('var', text, line)
        if k == 'op' and text == '(':
            seq = self.parse_seq({')'})
            self.expect(')')
            return ('paren', seq, line)
        raise EELError(f"line {line}: unexpected {text!r}")


def truth(x):
    return abs(x) >= 0.00001


class Frame(dict):
    pass


class CIDict(dict):
    def __getitem__(self, k): return dict.__getitem__(self, k.lower())
    def __setitem__(self, k, v): dict.__setitem__(self, k.lower(), v)
    def get(self, k, d=None): return dict.get(self, k.lower(), d)
    def setdefault(self, k, d=None): return dict.setdefault(self, k.lower(), d)
    def __contains__(self, k): return dict.__contains__(self, k.lower())


class Runtime:
    def __init__(self, path, srate=44100.0, gmem=None):
        self.g = CIDict()
        self.mem = {}
        self.gmem = gmem if gmem is not None else {}
        self.funcs = {}
        self.strings = {}
        self.strlit_ids = {}
        self.named_ids = {}
        self.next_lit = 100000
        self.next_named = 200000
        self.frame = None
        self.midi_out = []
        self.sliderchanges = []
        self.menu_answers = []
        self.menus = []
        self.dropfiles = []
        self.clock = 0.0
        self.ser = []
        self.ser_pos = 0
        self.ser_read = False
        self.files = {}
        self.next_handle = 1
        self.assigned = set()
        self.read_vars = {}
        self.divzero = 0
        self.fonts = {}
        self.curfont = None
        self.img = None
        self.draw = None
        self.sections = {}
        self.gfx_size = (1080, 700)
        self.sliders = {}
        self.slider_defs = {}
        self.parse_file(path)
        self.g['srate'] = srate
        for i in range(64):
            self.g[f'spl{i}'] = 0.0

    # --------------------------------------------------------- loading
    def parse_file(self, path):
        src = open(path).read()
        lines = src.split('\n')
        cur = None
        buf = []
        start = 0
        for n, ln in enumerate(lines, 1):
            if ln.startswith('@'):
                if cur:
                    self.sections[cur] = ('\n'.join(buf), start)
                parts = ln.split()
                cur = parts[0][1:]
                if cur == 'gfx' and len(parts) >= 3:
                    self.gfx_size = (int(parts[1]), int(parts[2]))
                buf = []
                start = n + 1
            elif cur:
                buf.append(ln)
            else:
                m = re.match(r'slider(\d+):([-\d.]+)<', ln)
                if m:
                    self.slider_defs[int(m.group(1))] = float(m.group(2))
        if cur:
            self.sections[cur] = ('\n'.join(buf), start)
        for k, v in list(self.slider_defs.items()):
            self.g[f'slider{k}'] = v
        self.code = {}
        for name in ('init', 'slider', 'block', 'sample', 'serialize', 'gfx'):
            if name in self.sections:
                text, line0 = self.sections[name]
                toks = lex(text, line0)
                p = Parser(toks)
                seq = p.parse_seq(set())
                if p.peek()[0] != 'eof':
                    raise EELError(f"[{name}] trailing tokens at line {p.peek()[2]}")
                self.code[name] = self.compile(seq, None)

    def eval(self, text):
        toks = lex(text, 1)
        pr = Parser(toks)
        seq = pr.parse_seq(set())
        f = self.compile(seq, None)
        self.frame = None
        return f()

    def run(self, name):
        if name in self.code:
            self.frame = None
            return self.code[name]()

    # --------------------------------------------------------- strings
    def lit_id(self, s):
        if s not in self.strlit_ids:
            self.strlit_ids[s] = self.next_lit
            self.strings[self.next_lit] = s
            self.next_lit += 1
        return float(self.strlit_ids[s])

    def named_id(self, n):
        if n not in self.named_ids:
            self.named_ids[n] = self.next_named
            self.strings[self.next_named] = ''
            self.next_named += 1
        return float(self.named_ids[n])

    def gets(self, v):
        i = int(v + 0.5)
        if i in self.strings:
            return self.strings[i]
        if 0 <= i < 1024:
            return ''
        raise EELError(f"not a string: {v}")

    def sets(self, v, s):
        i = int(v + 0.5)
        if 100000 <= i < 200000:
            raise EELError(f"write to string literal {self.strings[i]!r}")
        if not (0 <= i < 1024 or i >= 200000):
            raise EELError(f"bad string id {v}")
        self.strings[i] = s

    # --------------------------------------------------------- compile
    def compile(self, node, ctx):
        k = node[0]
        C = lambda n: self.compile(n, ctx)
        rt = self
        if k == 'num':
            v = node[1]
            return lambda: v
        if k == 'strlit':
            v = self.lit_id(node[1])
            return lambda: v
        if k == 'named':
            v = self.named_id(node[1])
            return lambda: v
        if k == 'seq':
            fs = [C(n) for n in node[1]]
            if not fs:
                return lambda: 0.0
            if len(fs) == 1:
                return fs[0]
            def seq():
                r = 0.0
                for f in fs:
                    r = f()
                return r
            return seq
        if k == 'paren':
            return C(node[1])
        if k == 'funcdef':
            _, name, params, locs, body, line = node
            params = [x.lower() for x in params]; locs = [x.lower() for x in locs]
            fctx = set(params) | set(locs)
            self.funcs[name] = (params, None)
            fbody = self.compile(body, fctx)
            self.funcs[name] = (params, fbody)
            return lambda: 0.0
        if k == 'var':
            name = node[1]
            if name in self.funcs and STRICT_NAMES:
                raise EELError(f"line {node[2]}: variable {name} has the same name as a function")
            self.read_vars.setdefault(name, node[2])
            if ctx is not None and name in ctx:
                return lambda: rt.frame.get(name, 0.0)
            g = self.g
            return lambda: g.get(name, 0.0)
        if k == 'index':
            mem = self.gmem if (node[1][0] == 'var' and node[1][1] == 'gmem') else self.mem
            b = (lambda: 0.0) if mem is self.gmem else C(node[1]); i = C(node[2])
            return lambda: mem.get(int(math.floor(b() + i() + 0.00001)), 0.0)
        if k == 'not':
            a = C(node[1])
            return lambda: 0.0 if truth(a()) else 1.0
        if k == 'neg':
            a = C(node[1])
            return lambda: -a()
        if k == 'bin':
            op = node[1]; a = C(node[2]); b = C(node[3])
            return self.binop(op, a, b)
        if k == 'cmp':
            op = node[1]; a = C(node[2]); b = C(node[3])
            if op == '==':
                return lambda: 1.0 if abs(a() - b()) < 0.00001 else 0.0
            if op == '!=':
                return lambda: 1.0 if abs(a() - b()) >= 0.00001 else 0.0
            if op == '===':
                return lambda: 1.0 if a() == b() else 0.0
            if op == '!==':
                return lambda: 1.0 if a() != b() else 0.0
            if op == '<':
                return lambda: 1.0 if a() < b() else 0.0
            if op == '>':
                return lambda: 1.0 if a() > b() else 0.0
            if op == '<=':
                return lambda: 1.0 if a() <= b() else 0.0
            if op == '>=':
                return lambda: 1.0 if a() >= b() else 0.0
        if k == 'logic':
            a = C(node[2]); b = C(node[3])
            if node[1] == '&&':
                return lambda: 1.0 if (truth(a()) and truth(b())) else 0.0
            return lambda: 1.0 if (truth(a()) or truth(b())) else 0.0
        if k == 'tern':
            c = C(node[1]); a = C(node[2]); b = C(node[3]) if node[3] is not None else None
            if b is None:
                return lambda: a() if truth(c()) else 0.0
            return lambda: a() if truth(c()) else b()
        if k == 'assign':
            return self.compile_assign(node, ctx)
        if k == 'while':
            c = C(node[1]); body = C(node[2])
            def wh():
                n = 0
                while truth(c()):
                    body()
                    n += 1
                    if n > 5000000:
                        raise EELError(f"line {node[3]}: runaway while")
                return 0.0
            return wh
        if k == 'dowhile':
            c = C(node[1])
            def dw():
                n = 0
                while truth(c()):
                    n += 1
                    if n > 5000000:
                        raise EELError("runaway while")
                return 0.0
            return dw
        if k == 'call':
            return self.compile_call(node, ctx)
        raise EELError(f"cannot compile {k}")

    def binop(self, op, a, b):
        rt = self
        if op == '+': return lambda: a() + b()
        if op == '-': return lambda: a() - b()
        if op == '*': return lambda: a() * b()
        if op == '/':
            def div():
                y = b()
                if y == 0:
                    rt.divzero += 1
                    return 0.0
                return a() / y
            return div
        if op == '%':
            def mod():
                y = int(b())
                if y == 0:
                    return 0.0
                return float(math.fmod(int(a()), y))
            return mod
        if op == '^':
            def pw():
                x = a(); y = b()
                try:
                    return float(math.pow(x, y))
                except (ValueError, OverflowError):
                    return 0.0
            return pw
        if op == '|': return lambda: float(int(a()) | int(b()))
        if op == '&': return lambda: float(int(a()) & int(b()))
        if op == '~': return lambda: float(int(a()) ^ int(b()))
        raise EELError(op)

    def lvalue(self, node, ctx):
        k = node[0]
        rt = self
        if k == 'var':
            name = node[1]
            self.assigned.add(name)
            if ctx is not None and name in ctx:
                return (lambda: rt.frame.get(name, 0.0)), (lambda v: rt.frame.__setitem__(name, v))
            g = self.g
            return (lambda: g.get(name, 0.0)), (lambda v: g.__setitem__(name, v))
        if k == 'index':
            mem = self.gmem if (node[1][0] == 'var' and node[1][1] == 'gmem') else self.mem
            b = (lambda: 0.0) if mem is self.gmem else self.compile(node[1], ctx); i = self.compile(node[2], ctx)
            cache = [0]
            def addr():
                return int(math.floor(b() + i() + 0.00001))
            def get():
                cache[0] = addr()
                return mem.get(cache[0], 0.0)
            def setv(v, _a=addr):
                mem[cache[0]] = v
            return get, setv
        if k == 'call' and node[1] == 'spl':
            ch = self.compile(node[2][0], ctx); g = self.g
            cache = [0]
            def get():
                cache[0] = int(ch() + 0.5)
                return g.get(f'spl{cache[0]}', 0.0)
            def setv(v):
                g[f'spl{cache[0]}'] = v
            return get, setv
        if k == 'paren':
            return self.lvalue(node[1][1][0], ctx) if node[1][0] == 'seq' and len(node[1][1]) == 1 else None
        raise EELError(f"bad lvalue {k}")

    def compile_assign(self, node, ctx):
        _, op, left, right, line = node
        get, setv = self.lvalue(left, ctx)
        r = self.compile(right, ctx)
        if op == '=':
            def asg():
                v = r()
                get()
                setv(v)
                return v
            return asg
        bop = {'+=': '+', '-=': '-', '*=': '*', '/=': '/', '%=': '%', '|=': '|', '&=': '&', '~=': '~', '^=': '^'}[op]
        f = self.binop(bop, get, r)
        def casg():
            v = f()
            setv(v)
            return v
        return casg

    LVAL_BUILTINS = {'gfx_measurestr': (1, 2), 'file_var': (1,), 'file_riff': (1, 2), 'midirecv': (0, 1, 2, 3)}
    midi_in = []
    def b_midirecv(self, parts):
        if not self.midi_in:
            return 0.0
        ev = self.midi_in.pop(0)
        for (kind, lv), v in zip(parts, ev):
            lv[1](float(v))
        return 1.0

    def compile_call(self, node, ctx):
        _, name, args, line = node
        rt = self
        if name == 'loop':
            cnt = self.compile(args[0], ctx); body = self.compile(args[1], ctx)
            def lp():
                n = int(cnt())
                for _ in range(max(0, n)):
                    body()
                return 0.0
            return lp
        if name in self.funcs:
            params, _ = self.funcs[name]
            if len(args) != len(params):
                raise EELError(f"line {line}: {name} expects {len(params)} args, got {len(args)}")
            afs = [self.compile(a, ctx) for a in args]
            def ucall():
                vals = [f() for f in afs]
                fb = rt.funcs[name][1]
                old = rt.frame
                fr = Frame()
                for p, v in zip(params, vals):
                    fr[p] = v
                rt.frame = fr
                try:
                    r = fb()
                finally:
                    rt.frame = old
                return r
            return ucall
        if name in self.LVAL_BUILTINS:
            lv_idx = self.LVAL_BUILTINS[name]
            parts = []
            for i, a in enumerate(args):
                if i in lv_idx:
                    inner = a[1][0] if a[0] == 'seq' and len(a[1]) == 1 else a
                    parts.append(('lv', self.lvalue(inner, ctx)))
                else:
                    parts.append(('v', self.compile(a, ctx)))
            fn = getattr(self, 'b_' + name)
            return lambda: fn(parts)
        fn = getattr(self, 'b_' + name, None)
        if fn is None:
            raise EELError(f"line {line}: unknown function {name}")
        afs = [self.compile(a, ctx) for a in args]
        return lambda: fn(*[f() for f in afs])

    # --------------------------------------------------------- builtins: math
    def b_sin(self, x): return math.sin(x)
    def b_cos(self, x): return math.cos(x)
    def b_tan(self, x): return math.tan(x)
    def b_atan(self, x): return math.atan(x)
    def b_atan2(self, a, b): return math.atan2(a, b)
    def b_sqrt(self, x): return math.sqrt(abs(x))
    def b_exp(self, x):
        try: return math.exp(x)
        except OverflowError: return float('inf')
    def b_log(self, x): return math.log(x) if x > 0 else -1e300
    def b_log10(self, x): return math.log10(x) if x > 0 else -1e300
    def b_pow(self, a, b): return math.pow(a, b)
    def b_abs(self, x): return abs(x)
    def b_min(self, a, b): return min(a, b)
    def b_max(self, a, b): return max(a, b)
    def b_floor(self, x): return float(math.floor(x))
    def b_ceil(self, x): return float(math.ceil(x))
    def b_sign(self, x): return (x > 0) - (x < 0)
    def b_rand(self, x=1.0): return random.random() * x
    def b_time_precise(self): return self.clock

    def b_memset(self, d, v, n):
        d = int(d + 0.00001)
        for i in range(int(n)):
            self.mem[d + i] = v
        return d
    def b_memcpy(self, d, s, n):
        d = int(d + 0.00001); s = int(s + 0.00001); n = int(n)
        vals = [self.mem.get(s + i, 0.0) for i in range(n)]
        for i, v in enumerate(vals):
            self.mem[d + i] = v
        return d

    # --------------------------------------------------------- strings
    def b_strcpy(self, d, s): self.sets(d, self.gets(s)); return d
    def b_strcat(self, d, s): self.sets(d, self.gets(d) + self.gets(s)); return d
    def b_strcmp(self, a, b):
        x, y = self.gets(a), self.gets(b)
        return float((x > y) - (x < y))
    def b_stricmp(self, a, b):
        x, y = self.gets(a).lower(), self.gets(b).lower()
        return float((x > y) - (x < y))
    def b_strlen(self, s): return float(len(self.gets(s)))
    def b_matchi(self, needle, hay):
        import fnmatch
        return 1.0 if fnmatch.fnmatchcase(self.gets(hay).lower(), self.gets(needle).lower()) else 0.0
    def b_match(self, needle, hay):
        import fnmatch
        return 1.0 if fnmatch.fnmatchcase(self.gets(hay), self.gets(needle)) else 0.0
    def b_str_getchar(self, s, i, typ=0):
        t = self.gets(s); i = int(i)
        return float(ord(t[i])) if 0 <= i < len(t) else 0.0
    def b_time(self, *a): return float(getattr(self, 'wall', 1765100000.0) + self.clock)
    def b_strcpy_substr(self, d, s, off, ln):
        t = self.gets(s); off = int(off); ln = int(ln)
        self.sets(d, t[off:off + ln] if ln >= 0 else t[off:])
        return d
    def b_sprintf(self, d, fmt, *args):
        f = self.gets(fmt)
        out = []
        ai = 0
        pos = 0
        for m in re.finditer(r'%([-+ 0#]*)(\d*)(?:\.(\d+))?([dfsxXci%])', f):
            out.append(f[pos:m.start()])
            pos = m.end()
            flags, width, prec, conv = m.groups()
            if conv == '%':
                out.append('%')
                continue
            if ai >= len(args):
                raise EELError(f"sprintf: missing arg for {f!r}")
            a = args[ai]; ai += 1
            spec = '%' + flags + width + (('.' + prec) if prec else '')
            if conv in 'di':
                out.append((spec + 'd') % int(a))
            elif conv == 'f':
                out.append((spec + 'f') % a)
            elif conv == 's':
                out.append((spec + 's') % self.gets(a))
            elif conv in 'xX':
                out.append((spec + conv) % int(a))
            elif conv == 'c':
                out.append(chr(int(a)))
        out.append(f[pos:])
        if ai != len(args):
            raise EELError(f"sprintf: extra args for {f!r}")
        self.sets(d, ''.join(out))
        return d

    # --------------------------------------------------------- serialize / files
    def b_file_avail(self, h):
        if h == 0:
            return float(len(self.ser) - self.ser_pos) if self.ser_read else -1.0
        f = self.files[int(h)]
        return float(len(f['data']) - f['pos'])
    def b_file_var(self, parts):
        h = parts[0][1](); get, setv = parts[1][1]
        if h == 0:
            if self.ser_read:
                v = self.ser[self.ser_pos] if self.ser_pos < len(self.ser) else 0.0
                self.ser_pos += 1
                setv(float(v))
            else:
                self.ser.append(get())
        return 1.0
    def b_file_mem(self, h, addr, n):
        addr = int(addr + 0.00001); n = int(n)
        if h == 0:
            if self.ser_read:
                for i in range(n):
                    self.mem[addr + i] = float(self.ser[self.ser_pos]) if self.ser_pos < len(self.ser) else 0.0
                    self.ser_pos += 1
            else:
                for i in range(n):
                    self.ser.append(self.mem.get(addr + i, 0.0))
            return float(n)
        f = self.files[int(h)]
        cnt = min(n, len(f['data']) - f['pos'])
        for i in range(cnt):
            self.mem[addr + i] = f['data'][f['pos'] + i]
        f['pos'] += cnt
        return float(cnt)
    def b_file_string(self, h, s):
        if h == 0:
            if self.ser_read:
                v = self.ser[self.ser_pos]; self.ser_pos += 1
                self.sets(s, v)
            else:
                self.ser.append(self.gets(s))
        return 1.0
    def b_file_open(self, s):
        path = self.gets(s)
        if not os.path.exists(path):
            return -1.0
        w = wave.open(path, 'rb')
        nch = w.getnchannels(); sr = w.getframerate(); sw = w.getsampwidth()
        raw = w.readframes(w.getnframes())
        w.close()
        assert sw == 2
        data = [x / 32768.0 for x in struct.unpack('<%dh' % (len(raw) // 2), raw)]
        h = self.next_handle; self.next_handle += 1
        self.files[h] = {'data': data, 'pos': 0, 'nch': nch, 'sr': sr}
        return float(h)
    def b_file_riff(self, parts):
        h = int(parts[0][1]())
        f = self.files[h]
        parts[1][1][1](float(f['nch']))
        parts[2][1][1](float(f['sr']))
        return 1.0
    def b_file_close(self, h):
        self.files.pop(int(h), None)
        return 0.0

    # --------------------------------------------------------- host
    def b_midisend(self, off, m1, m2, m3=0.0):
        self.midi_out.append((self.block_index, int(off), int(m1), int(m2), int(m3)))
        return m1
    def b_sliderchange(self, m):
        self.sliderchanges.append(m)
        return 0.0
    def b_spl(self, n):
        return self.g.get(f'spl{int(n + 0.5)}', 0.0)

    # --------------------------------------------------------- gfx
    def gfx_begin(self):
        w, h = self.gfx_size
        if self.img is None or self.img.size != (w, h):
            self.img = Image.new('RGB', (w, h), (0, 0, 0))
        self.draw = ImageDraw.Draw(self.img, 'RGBA')
        self.g['gfx_w'] = float(w); self.g['gfx_h'] = float(h)
        self.g.setdefault('gfx_ext_retina', 1.0)

    def rgba(self):
        g = self.g
        c = lambda x: max(0, min(255, int(x * 255 + 0.5)))
        return (c(g.get('gfx_r', 0)), c(g.get('gfx_g', 0)), c(g.get('gfx_b', 0)), c(max(0, min(1, g.get('gfx_a', 1)))))

    def b_gfx_set(self, r, g=None, b=None, a=1.0, *rest):
        self.g['gfx_r'] = r; self.g['gfx_g'] = r if g is None else g; self.g['gfx_b'] = r if b is None else b
        self.g['gfx_a'] = a
        return 0.0
    def b_gfx_rect(self, x, y, w, h, *rest):
        if w >= 1 and h >= 1:
            x0, y0 = int(math.floor(x)), int(math.floor(y))
            self.draw.rectangle([x0, y0, x0 + int(w) - 1, y0 + int(h) - 1], fill=self.rgba())
        return 0.0
    def b_gfx_line(self, x, y, x2, y2, aa=1.0):
        self.draw.line([x, y, x2, y2], fill=self.rgba(), width=1)
        return 0.0
    def b_gfx_circle(self, x, y, r, fill=0.0, aa=0.0):
        box = [x - r, y - r, x + r, y + r]
        if truth(fill):
            self.draw.ellipse(box, fill=self.rgba())
        else:
            self.draw.ellipse(box, outline=self.rgba())
        return 0.0
    def b_gfx_gradrect(self, x, y, w, h, r, g, b, a, drdx=0, dgdx=0, dbdx=0, dadx=0, drdy=0, dgdy=0, dbdy=0, dady=0):
        x0, y0 = int(x), int(y)
        for j in range(max(0, int(h))):
            aa = max(0.0, min(1.0, a + dady*j))
            c = lambda v: max(0, min(255, int(v*255)))
            if aa > 0.003:
                self.draw.rectangle([x0, y0 + j, x0 + max(0, int(w) - 1), y0 + j], fill=(c(r), c(g), c(b), c(aa)))
        return 0.0
    def b_gfx_roundrect(self, x, y, w, h, r, aa=0.0):
        self.draw.rounded_rectangle([x, y, x + w, y + h], radius=r, outline=self.rgba())
        return 0.0
    def b_gfx_setfont(self, idx, face=None, sz=None, flags=0.0):
        idx = int(idx)
        if face is not None:
            bold = int(flags) == ord('b')
            path = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
            self.fonts[idx] = ImageFont.truetype(path, max(6, int(sz * 0.92)))
        self.curfont = self.fonts.get(idx)
        self.curfont_idx = idx
        if self.curfont:
            self.g['gfx_texth'] = float(self.curfont.size)
        return 1.0
    def b_gfx_getfont(self, s=None):
        return float(getattr(self, 'curfont_idx', 0))
    def measure(self, s):
        f = self.curfont or ImageFont.load_default()
        b = f.getbbox(s or ' ')
        return (b[2] - b[0] if s else 0), f.size
    def b_gfx_measurestr(self, parts):
        s = self.gets(parts[0][1]())
        w, h = self.measure(s)
        parts[1][1][1](float(w)); parts[2][1][1](float(h))
        return 1.0
    def b_gfx_drawstr(self, s, flags=0.0, right=None, bottom=None):
        t = self.gets(s)
        w, h = self.measure(t)
        x = self.g.get('gfx_x', 0); y = self.g.get('gfx_y', 0)
        fl = int(flags)
        if right is not None:
            if fl & 1: x = x + (right - x - w) / 2
            elif fl & 2: x = right - w
            if fl & 4: y = y + (bottom - y - h) / 2
            elif fl & 8: y = bottom - h
            if not (fl & 1) and not (fl & 2) and right - x < w:
                # clip: trim characters
                while t and self.measure(t)[0] > right - x:
                    t = t[:-1]
        f = self.curfont or ImageFont.load_default()
        self.draw.text((x, y - 1), t, font=f, fill=self.rgba())
        self.g['gfx_x'] = x + w
        return 0.0
    keyq = []
    def b_gfx_getchar(self, *a):
        return float(self.keyq.pop(0)) if self.keyq else 0.0
    def b_gfx_showmenu(self, s):
        self.menus.append(self.gets(s))
        return float(self.menu_answers.pop(0)) if self.menu_answers else 0.0
    def b_gfx_getdropfile(self, i, s=None):
        i = int(i)
        if i < 0:
            self.dropfiles = []
            return 0.0
        if i < len(self.dropfiles):
            self.sets(s, self.dropfiles[i])
            return 1.0
        return 0.0

    # --------------------------------------------------------- driving
    block_index = 0

    def process(self, nblocks, bs, tempo=140.0, play=True, start_qn=0.0, sr=None):
        g = self.g
        sr = sr or g['srate']
        out = []
        qn = start_qn
        for b in range(nblocks):
            self.block_index = b
            g['samplesblock'] = float(bs); g['tempo'] = tempo
            g['play_state'] = 1.0 if play else 0.0
            g['beat_position'] = qn
            g['play_position'] = qn*60.0/tempo
            g['ts_num'] = g.get('ts_num', 4.0) or 4.0
            g['ts_denom'] = g.get('ts_denom', 4.0) or 4.0
            self.run('block')
            fs = self.code['sample']
            for i in range(bs):
                self.frame = None
                fs()
                out.append((g['spl0'], g['spl1']))
            qn += bs * tempo / 60.0 / sr
        return out

    def gfx_frame(self, mx=-1, my=-1, cap=0, wheel=0):
        self.gfx_begin()
        self.g['mouse_x'] = float(mx); self.g['mouse_y'] = float(my)
        self.g['mouse_cap'] = float(cap); self.g['mouse_wheel'] = float(wheel); self.g.setdefault('mouse_hwheel', 0.0)
        self.run('gfx')
        self.clock += 1 / 30.0

    def serialize_write(self):
        self.ser = []; self.ser_read = False
        self.run('serialize')
        return list(self.ser)

    def serialize_read(self, data):
        self.ser = list(data); self.ser_pos = 0; self.ser_read = True
        self.run('serialize')
        self.ser_read = False
        return self.ser_pos
