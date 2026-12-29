"""Reads a layout (rtconfig.txt) as REAPER does: puts the content of each macro in the place of its call."""

import re

WORD = re.compile(r"[\w.]+")
ARGUMENT = re.compile(r"'[^']*'|\"[^\"]*\"|\S+")


def statements(text):
    """the lines without comments; a line that ends with a backslash goes on in the next one"""
    text = re.sub(r"(?m)[ \t]*;.*$", "", text)
    text = re.sub(r"\\\n", " ", text)
    return [line.strip() for line in text.split("\n") if line.strip()]


def fill_in(line, values):
    """parameters are replaced as whole words, also inside quotes; ## joins two words"""
    line = WORD.sub(lambda m: values.get(m[0], m[0]), line)
    return line.replace("##", "")


def expand(text):
    """[statement]: the whole layout without macros. Names of a def stay as they are"""
    macros = {}
    result = []

    def run(line):
        name, *rest = line.split(None, 1)
        if name not in macros:
            result.append(" ".join(line.split()))
            return
        parameters, body = macros[name]
        given = [a.strip("'") for a in ARGUMENT.findall(rest[0] if rest else "")]
        values = dict(zip(parameters, given))
        for inner in body:
            run(fill_in(inner, values))

    # a macro may use another one that stands further down, so all of them are read first
    main = []
    body = None
    for line in statements(text):
        words = line.split()
        if words[0] == "macro":
            body = []
            macros[words[1]] = (words[2:], body)
        elif words[0] == "endmacro":
            body = None
        else:
            (main if body is None else body).append(line)
    for line in main:
        run(line)
    return result
