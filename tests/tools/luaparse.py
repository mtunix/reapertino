"""Reads a Lua 5.4 file far enough to change it in places: its tokens without comments, its statements and its functions.

p=Parsed(text)
p.toks     Tok(kind, text, a, b, line): kind name, key, op, num, str; text[a:b] in the file
p.stats    Stat(kind, i, j, fn): kind call, set, local, if, return ...; tokens i to j-1
p.funcs    Func(name, i, j, top): top = the function on the first level that holds it (itself for that one)
p.binary   indexes of tokens that are an operator between two values, so no sign in front of a number"""

import re
from collections import namedtuple

Tok = namedtuple("Tok", "kind text a b line")
Stat = namedtuple("Stat", "kind i j")
Func = namedtuple("Func", "name i j top")
KEYS = set(
    "and break do else elseif end false for function goto if in local nil not or repeat return then true until while".split()
)
TOKEN = re.compile(
    r"""(?P<space>\s+)|(?P<comment>--\[(?P<c>=*)\[.*?\](?P=c)\]|--[^\n]*)|(?P<str>\[(?P<s>=*)\[.*?\](?P=s)\]|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(?P<num>0[xX][0-9a-fA-F.]+(?:[pP][+-]?\d+)?|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)|(?P<name>[A-Za-z_]\w*)|(?P<op>\.\.\.|\.\.|//|<<|>>|==|~=|<=|>=|::|[-+*/%^#&~|<>=(){}\[\];:,.])""",
    re.S,
)
BINARY = {
    "or",
    "and",
    "<",
    ">",
    "<=",
    ">=",
    "~=",
    "==",
    "|",
    "~",
    "&",
    "<<",
    ">>",
    "..",
    "+",
    "-",
    "*",
    "/",
    "//",
    "%",
    "^",
}


class Parsed:
    def __init__(s, text):
        s.text = text
        s.toks = []
        i = 0
        line = 1
        while i < len(text):
            m = TOKEN.match(text, i)
            if not m:
                raise SyntaxError(f"line {line}: {text[i : i + 20]!r}")
            k = (
                m.lastgroup
                if m.lastgroup not in ("c", "s")
                else "comment"
                if m["comment"]
                else "str"
            )
            t = m[0]
            if k == "name" and t in KEYS:
                k = "key"
            if k not in ("space", "comment"):
                s.toks.append(Tok(k, t, i, m.end(), line))
            line += t.count("\n")
            i = m.end()
        s.toks.append(Tok("end", "", i, i, line))
        s.n = 0
        s.stats = []
        s.funcs = []
        s.binary = set()
        s.names = []
        s.top = None
        s.block()
        if s.t.kind != "end":
            s.fail()

    @property
    def t(s):
        return s.toks[s.n]

    def fail(s):
        raise SyntaxError(f"line {s.t.line}: {s.t.text!r} not expected")

    def at(s, *x):
        return s.t.kind in ("key", "op") and s.t.text in x

    def take(s, *x):
        if s.at(*x):
            s.n += 1
            return True

    def need(s, x):
        if not s.take(x):
            s.fail()

    def name(s):
        if s.t.kind != "name":
            s.fail()
        s.n += 1
        return s.toks[s.n - 1].text

    def block(s):
        while not (s.t.kind == "end" or s.at("end", "else", "elseif", "until")):
            i = s.n
            k = s.stat()
            if k:
                s.stats.append(Stat(k, i, s.n))
            if k == "return":
                break

    def stat(s):
        if s.take(";"):
            return None
        if s.take("if"):
            s.expr()
            s.need("then")
            s.block()
            while s.take("elseif"):
                s.expr()
                s.need("then")
                s.block()
            if s.take("else"):
                s.block()
            s.need("end")
            return "if"
        if s.take("while"):
            s.expr()
            s.need("do")
            s.block()
            s.need("end")
            return "while"
        if s.take("do"):
            s.block()
            s.need("end")
            return "do"
        if s.take("repeat"):
            s.block()
            s.need("until")
            s.expr()
            return "repeat"
        if s.take("for"):
            s.name()
            while s.take(","):
                s.name()
            if not s.take("="):
                s.need("in")
            s.exprs()
            s.need("do")
            s.block()
            s.need("end")
            return "for"
        if s.at("function"):
            i = s.n
            s.n += 1
            n = s.name()
            while s.at(".", ":"):
                n += s.t.text
                s.n += 1
                n += s.name()
            s.body(n, i)
            return "function"
        if s.take("local"):
            if s.at("function"):
                i = s.n
                s.n += 1
                s.body(s.name(), i)
                return "function"
            n = s.name()
            s.attrib()
            while s.take(","):
                s.name()
                s.attrib()
            if s.take("="):
                s.names.append(n)
                s.exprs()
                s.names.pop()
            return "local"
        if s.take("goto"):
            s.name()
            return "goto"
        if s.take("::"):
            s.name()
            s.need("::")
            return "label"
        if s.take("break"):
            return "break"
        if s.take("return"):
            if not (s.t.kind == "end" or s.at("end", "else", "elseif", "until", ";")):
                s.exprs()
            s.take(";")
            return "return"
        i = s.n
        call = s.suffixed()
        if call and not s.at("=", ","):
            return "call"
        while s.take(","):
            s.suffixed()
        s.names.append(s.text[s.toks[i].a : s.toks[s.n - 1].b])
        s.need("=")
        s.exprs()
        s.names.pop()
        return "set"

    def attrib(s):
        if s.take("<"):
            s.name()
            s.need(">")

    def body(s, n, i):
        k = len(s.funcs)
        s.funcs.append(None)
        outer = s.top
        if outer is None:
            s.top = n
        s.need("(")
        while not s.take(")"):
            if not s.take("..."):
                s.name()
            s.take(",")
        names, s.names = s.names, []
        s.block()
        s.names = names
        s.need("end")
        s.funcs[k] = Func(n, i, s.n, s.top)
        s.top = outer

    def exprs(s):
        s.expr()
        while s.take(","):
            s.expr()

    def expr(s):
        while True:
            while s.take("not", "-", "#", "~"):
                pass
            if s.t.kind in ("num", "str") or s.at("nil", "true", "false", "..."):
                s.n += 1
            elif s.at("function"):
                i = s.n
                s.n += 1
                s.body(s.names[-1] if s.names else "(function)", i)
            elif s.at("{"):
                s.table()
            else:
                s.suffixed()
            if s.t.kind in ("key", "op") and s.t.text in BINARY:
                s.binary.add(s.n)
                s.n += 1
            else:
                return

    def table(s):
        s.need("{")
        while not s.take("}"):
            if s.take("["):
                s.expr()
                s.need("]")
                s.need("=")
                s.expr()
            elif (
                s.t.kind == "name" and s.toks[s.n + 1].text == "=" and s.toks[s.n + 1].kind == "op"
            ):
                s.names.append(s.name())
                s.n += 1
                s.expr()
                s.names.pop()
            else:
                s.expr()
            if not s.take(",", ";") and not s.at("}"):
                s.fail()

    def suffixed(s):
        """a name or (value) with all that hangs on it. True when it ends as a call"""
        if s.take("("):
            s.expr()
            s.need(")")
        else:
            s.name()
        call = False
        while True:
            if s.take("."):
                s.name()
                call = False
            elif s.take("["):
                s.expr()
                s.need("]")
                call = False
            elif s.take(":"):
                s.name()
                s.args()
                call = True
            elif s.at("(", "{") or s.t.kind == "str":
                s.args()
                call = True
            else:
                return call

    def args(s):
        if s.t.kind == "str":
            s.n += 1
        elif s.at("{"):
            s.table()
        else:
            s.need("(")
            if not s.take(")"):
                s.exprs()
                s.need(")")
