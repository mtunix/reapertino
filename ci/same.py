#!/usr/bin/env python3
"""Compares two builds:  python3 ci/same.py dist other-dist

They are the same when they have the same files, the same texts (line ends aside), and pictures of
the same size that look the same. On Linux Pillow spaces letters with another library (raqm) than on
macOS and Windows, so a letter may be shifted by up to 1/20 of the height.
"""

import io
import os
import sys
import zipfile

from PIL import Image, ImageChops, ImageFilter

# Two values of a colour channel (0 to 255) are clearly different from here on
CLEARLY_DIFFERENT = 64
# So many clearly different pixels do not matter: a part of the picture, but at least 2
DIFFERENT_PART = 0.01
# A letter may be shifted by the height of the picture divided by this
HEIGHT_PER_SHIFT = 20
MOST_FAULTS_SHOWN = 40


def read_build(root):
    """{path: content} of all files; a theme or zip file counts as a folder with files"""
    files = {}
    for folder, _, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if name.endswith((".ReaperThemeZip", ".zip")):
                with zipfile.ZipFile(path) as theme:
                    files.update({f"{rel}/{n}": theme.read(n) for n in theme.namelist()})
            else:
                with open(path, "rb") as f:
                    files[rel] = f.read()
    return files


def count_missing(picture, other, radius):
    """how many pixels of a picture are clearly different from everything in the other one that is
    within this radius of the same place"""
    darkest = lightest = other
    if radius:
        size = 2 * radius + 1
        darkest = other.filter(ImageFilter.MinFilter(size))
        lightest = other.filter(ImageFilter.MaxFilter(size))
    too_dark = ImageChops.subtract(darkest, picture)
    too_light = ImageChops.subtract(picture, lightest)
    histogram = ImageChops.add(too_dark, too_light).histogram()
    channels = [histogram[256 * n : 256 * (n + 1)] for n in range(4)]
    return max(sum(channel[CLEARLY_DIFFERENT:]) for channel in channels)


def compare_pictures(name, content, other_content):
    """(whether they differ at all, a message when they look different)"""
    picture, other = (Image.open(io.BytesIO(c)) for c in (content, other_content))
    if picture.size != other.size:
        return False, f"another size: {name} {picture.size} {other.size}"
    picture, other = picture.convert("RGBA"), other.convert("RGBA")
    if picture.tobytes() == other.tobytes():
        return False, None
    pixels = picture.width * picture.height
    allowed = max(2, DIFFERENT_PART * pixels)
    if count_missing(picture, other, 0) <= allowed:
        return True, None
    # slow, so only where something is different
    radius = max(1, round(other.height / HEIGHT_PER_SHIFT))
    missing = max(count_missing(picture, other, radius), count_missing(other, picture, radius))
    if missing <= allowed:
        return True, None
    return True, f"looks different: {name}, {missing} of {pixels} pixels"


def with_plain_line_ends(content):
    return content.replace(b"\r\n", b"\n")


def main(root, other_root):
    build, other = read_build(root), read_build(other_root)
    faults = [f"only in one of them: {name}" for name in sorted(build.keys() ^ other.keys())]
    changed_pictures = 0
    for name in sorted(build.keys() & other.keys()):
        content, other_content = build[name], other[name]
        if content == other_content:
            continue
        if name.endswith(".png"):
            changed, fault = compare_pictures(name, content, other_content)
            changed_pictures += changed
            if fault:
                faults.append(fault)
        elif with_plain_line_ends(content) != with_plain_line_ends(other_content):
            faults.append(f"another text: {name}")
    print(
        f"{len(build)} and {len(other)} files, "
        f"{changed_pictures} pictures with small differences, {len(faults)} faults"
    )
    for fault in faults[:MOST_FAULTS_SHOWN]:
        print("FAIL " + fault)
    return bool(faults)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
