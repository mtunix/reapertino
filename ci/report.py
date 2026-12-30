#!/usr/bin/env python3
"""Runs a command of the automatic tests and puts what matters on the page of the run at GitHub, so
that nobody has to search the log.

  python3 ci/report.py COMMAND ...

The last part of the output goes into the summary. When the command fails, each failed test becomes
an error message on the page.
"""

import os
import re
import subprocess
import sys

# GitHub cuts longer texts and shows only a few messages
SUMMARY_LENGTH = 60000
MESSAGE_LENGTH = 3800
TITLE_LENGTH = 90
MOST_ERRORS = 9
# Lines of ci/smoke.py that are worth a message also when all is well
NOTICES = ("fonts:", "playing: not tested", "names of keys:", "screen:", "smoke test ")
# The tests put details below a line with this indentation
DETAIL = "       "


def run(command):
    """shows the output while it comes; returns (exit code, its lines)"""
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    lines = []
    for line in process.stdout:
        print(line, end="", flush=True)
        lines.append(line.rstrip())
    return process.wait(), lines


def write_summary(path, code, lines):
    if code == 0:
        lines = [line for line in lines if not line.startswith(DETAIL)]
    with open(path, "a", encoding="utf-8") as f:
        f.write("```\n" + "\n".join(lines)[-SUMMARY_LENGTH:] + "\n```\n")


def failures(text):
    """the parts of the output that begin with FAIL, or its end when there are none"""
    parts = re.split(r"\n(?=FAIL )", text)
    failed = [part for part in parts if part.startswith("FAIL ")]
    return failed[:MOST_ERRORS] or [text[-MESSAGE_LENGTH:]]


def escaped(text):
    """as GitHub wants it in a message"""
    return text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")


def show_error(text):
    title = escaped(text.split("\n")[0][:TITLE_LENGTH]).replace(",", " ").replace(":", " ")
    print(f"::error title={title}::{escaped(text[:MESSAGE_LENGTH])}")


def main(command):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    code, lines = run(command)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        write_summary(summary, code, lines)
    for line in lines:
        if line.lstrip().startswith(NOTICES):
            print("::notice title=smoke::" + line.strip())
    if code:
        for text in failures("\n".join(lines)):
            show_error(text)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
