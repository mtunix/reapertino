#!/usr/bin/env python3
"""The cheat sheets (site/cheat_sheets.py): every command exists, every key is the one of the key map, every page fits, and the PDFs in site/ are up to date. test_cheat_sheets.py

Needs no REAPER. Without Chrome or Chromium the part "fits" is left out, without pdftotext (poppler-utils) the texts of the PDFs: the test says so then. The program itself
writes no PDF in which something does not fit."""

import html
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from common import ROOT, B, Report

sys.path.insert(0, ROOT + "/site")
import cheat_sheets as S  # noqa: E402


def check_data(T, sheets):
    """nothing in cheat_sheets.toml is forgotten or there twice"""
    data = sheets[0].data
    on_pages = [name for page in data["page"] for column in page["columns"] for name in column]
    there = [*data["box"], *data["by_hand"]["boxes"]]
    T("every box is on one page", sorted(on_pages) == sorted(there), set(on_pages) ^ set(there))
    used = {
        command.removeprefix("hand: ")
        for box in data["box"].values()
        for _, *commands in box["rows"]
        for command in commands
        if command.startswith("hand: ")
    }
    single = set(data["by_hand"]) - {"taken", "boxes"}
    T("every key written by hand is used", used == single, used ^ single)


def check_keys(T, sheet, factory):
    """the keys on a sheet against the finished key map, as REAPER gets it"""
    key_map = {"main": sheet.key_map[B.MAIN], "midi": sheet.key_map[B.MIDI]}
    factory = {"main": factory[B.MAIN], "midi": factory[B.MIDI]}
    wrong, count = [], 0
    for page in sheet.data["page"]:
        for name in (name for column in page["columns"] for name in column):
            box = sheet.data["box"].get(name)
            for label, *commands in box["rows"] if box else ():
                if sheet.wanted(label) is None or sheet.wanted(box["title"]) is None:
                    continue
                section = box.get("keys", "main")
                for command in commands:
                    if command in S.WORDS_BETWEEN or command.startswith("hand: "):
                        continue
                    right = {
                        key_map[section][B.norm(row["chord"])][0]
                        for row in sheet.rows[section]
                        if command in (row["logic_function"], row["action"])
                    }
                    for chord in sheet.chords(command, section, box.get("second", False)):
                        count += 1
                        now = key_map[section].get(chord, ("nothing",))[0]
                        if now not in right or now == B.OFF:
                            wrong.append(f"{label}: {chord} does {now}")
    T(f"{sheet.name}: the keys are those of the key map", count > 400 and not wrong, wrong or count)
    for name, script in (("clear the marquee", "clear_marquee"), ("delete track", "delete_tracks")):
        there = key_map["main"].get(S.chord_of(sheet.data["by_hand"][name]), ("nothing",))[0]
        T(f"{sheet.name}: {name}", there == B.script_id(script, B.MAIN), there)
    wrong, count = [], 0
    for name, box in sheet.data["by_hand"]["boxes"].items():
        if "reaper" in box:
            for label, keys in sheet.box(box, name, False, False)["rows"]:
                for chord in set(keys) - set(S.WORDS_BETWEEN):
                    count += 1
                    if chord not in factory[box["reaper"]] or chord in key_map[box["reaper"]]:
                        wrong.append(f"{label}: {chord}")
    T(f"{sheet.name}: REAPER's own keys are REAPER's", count > 50 and not wrong, wrong or count)


def letters(text):
    """how often each character is there. Not their order: that is different in a PDF"""
    return Counter("".join(text.split()))


def text_of(page):
    """the texts of the pages of a sheet, from its HTML"""
    body = page.split("<body", 1)[1].split("<script", 1)[0]
    parts = body.split('<div class="page')[1:]
    return [html.unescape(re.sub(r"<[^>]*>", "", part.split(">", 1)[1])) for part in parts]


def check_pdf(T, sheet):
    file = f"{S.FOLDER}/ReaPertino-Cheat-Sheet-{sheet.name}.pdf"
    again = "run python3 site/cheat_sheets.py"
    if not T(f"{sheet.name}: there is a PDF", os.path.exists(file), again):
        return
    run = subprocess.run(["pdftotext", file, "-"], capture_output=True, text=True, check=True)
    now, then = text_of(S.draw(sheet)), run.stdout.split("\f")[:-1]
    T(f"{sheet.name}: number of pages", len(now) == len(then), f"{len(then)}, {again}")
    for number, (a, b) in enumerate(zip(now, then), 1):
        a, b = letters(a), letters(b)
        info = f"{again}. Missing: {dict(a - b)}, too much: {dict(b - a)}"
        T(f"{sheet.name}: page {number} of the PDF is up to date", a == b, info)


def browser_works():
    try:
        return bool(S.browser()) and "works" in S.run_browser("<p>works</p>", "--dump-dom")
    except (OSError, subprocess.SubprocessError):
        return False


def main():
    R = Report("cheat sheets")
    T = R.check
    try:
        sheets = S.sheets()
        for sheet in sheets:
            S.draw(sheet)
    except S.Trouble as trouble:
        T("every command exists", False, trouble)
        return R.end()
    T("nine sheets", len(sheets) == 9, len(sheets))
    check_data(T, sheets)
    factory, _ = B.factory(B.actions())
    for sheet in sheets:
        check_keys(T, sheet, factory)
    if shutil.which("pdftotext"):
        for sheet in sheets:
            check_pdf(T, sheet)
    else:
        print("  left out: are the PDFs up to date? There is no pdftotext (poppler-utils)")
    if browser_works():
        with ThreadPoolExecutor(S.BROWSERS_AT_ONCE) as pool:
            for sheet, trouble in zip(sheets, pool.map(lambda s: S.measure(S.draw(s)), sheets)):
                T(f"{sheet.name}: every page fits", not trouble, trouble)
    else:
        print("  left out: does every page fit? There is no Chrome or Chromium that starts")
    return R.end()


if __name__ == "__main__":
    sys.exit(main())
