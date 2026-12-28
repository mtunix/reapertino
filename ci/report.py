#!/usr/bin/env python3
"""Runs a command and puts the last part of its output on the page of the run when it fails (also in the summary), so that nobody has to search the log:  python3 ci/report.py COMMAND ..."""

import os, re, subprocess, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = subprocess.Popen(
    sys.argv[1:],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    encoding="utf-8",
    errors="replace",
)
out = []
for l in p.stdout:
    print(l, end="", flush=True)
    out.append(l.rstrip())
c = p.wait()
text = "\n".join(out)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write(
            "```\n"
            + "\n".join(x for x in out if not x.startswith("       ") or c)[-60000:]
            + "\n```\n"
        )
for x in out:
    if x.lstrip().startswith(("fonts:", "names of keys:", "screen:", "smoke test ")):
        print("::notice title=smoke::" + x.strip())
if c:
    esc = lambda t: t.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    parts = re.split(r"\n(?=FAIL )", text) if "\nFAIL " in "\n" + text else []
    for x in [x for x in parts if x.startswith("FAIL ")][:9] or [text[-3800:]]:
        print(
            "::error title="
            + esc(x.split("\n")[0][:90]).replace(",", " ").replace(":", " ")
            + "::"
            + esc(x[:3800])
        )
sys.exit(c)
