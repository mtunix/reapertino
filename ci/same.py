#!/usr/bin/env python3
"""Compares two builds:  python3 ci/same.py dist other-dist
Same files, same texts (line ends aside), pictures of the same size that look the same: on Linux Pillow spaces letters with another library (raqm) than on macOS and Windows, so a letter may be shifted by up to 1/20 of the height."""

import io, os, sys, zipfile
from PIL import Image, ImageChops, ImageFilter


def tree(d):
    o = {}
    for p, _, fs in os.walk(d):
        for f in fs:
            q = os.path.join(p, f)
            n = os.path.relpath(q, d).replace(os.sep, "/")
            if f.endswith(".ReaperThemeZip"):
                z = zipfile.ZipFile(q)
                o.update({f"{n}/{k}": z.read(k) for k in z.namelist()})
            else:
                with open(q, "rb") as h:
                    o[n] = h.read()
    return o


def missing(x, y, r):
    """how many pixels of x are clearly different from everything within r pixels of the same place in y"""
    lo, hi = (
        (y.filter(f(2 * r + 1)) for f in (ImageFilter.MinFilter, ImageFilter.MaxFilter))
        if r
        else (y, y)
    )
    h = ImageChops.add(ImageChops.subtract(lo, x), ImageChops.subtract(x, hi)).histogram()
    return max(sum(h[256 * c + 64 : 256 * c + 256]) for c in range(4))


def main(a, b):
    a, b = tree(a), tree(b)
    bad = [f"only in one of them: {k}" for k in sorted(a.keys() ^ b.keys())]
    pixels = 0
    for k in sorted(a.keys() & b.keys()):
        if a[k] == b[k]:
            continue
        if not k.endswith(".png"):
            bad += [f"another text: {k}"] * (
                a[k].replace(b"\r\n", b"\n") != b[k].replace(b"\r\n", b"\n")
            )
            continue
        x, y = (Image.open(io.BytesIO(q[k])) for q in (a, b))
        if x.size != y.size:
            bad.append(f"another size: {k} {x.size} {y.size}")
            continue
        x, y = x.convert("RGBA"), y.convert("RGBA")
        n = x.width * x.height
        if x.tobytes() == y.tobytes():
            continue
        pixels += 1
        most = max(2, 0.01 * n)
        if missing(x, y, 0) <= most:
            continue
        # slow, so only where something is different
        r = max(1, round(y.height / 20))
        off = max(missing(x, y, r), missing(y, x, r))
        if off > most:
            bad.append(f"looks different: {k}, {off} of {n} pixels")
    print(
        f"{len(a)} and {len(b)} files, {pixels} pictures with small differences, {len(bad)} faults"
    )
    for x in bad[:40]:
        print("FAIL " + x)
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
