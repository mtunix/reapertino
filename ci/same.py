#!/usr/bin/env python3
"""Compares two builds:  python3 ci/same.py dist other-dist
Same files, same texts (line ends aside), pictures of the same size that look the same: the library that draws letters may differ a little from system to system."""
import io,os,sys,zipfile
from PIL import Image,ImageChops
def tree(d):
    o={}
    for p,_,fs in os.walk(d):
        for f in fs:
            q=os.path.join(p,f);n=os.path.relpath(q,d).replace(os.sep,'/')
            if f.endswith('.ReaperThemeZip'):
                z=zipfile.ZipFile(q);o.update({f'{n}/{k}':z.read(k) for k in z.namelist()})
            else:
                with open(q,'rb') as h: o[n]=h.read()
    return o
def main(a,b):
    a,b=tree(a),tree(b);bad=[f'only in one of them: {k}' for k in sorted(a.keys()^b.keys())];pixels=0
    for k in sorted(a.keys()&b.keys()):
        if a[k]==b[k]: continue
        if not k.endswith('.png'): bad+=[f'another text: {k}']*(a[k].replace(b'\r\n',b'\n')!=b[k].replace(b'\r\n',b'\n'));continue
        x,y=(Image.open(io.BytesIO(q[k])) for q in(a,b))
        if x.size!=y.size: bad.append(f'another size: {k} {x.size} {y.size}');continue
        h=ImageChops.difference(x.convert('RGBA'),y.convert('RGBA')).convert('RGBA').histogram();n=x.width*x.height;pixels+=1
        off=max(sum(h[256*c+64:256*c+256]) for c in range(4))          # pixels that are clearly different
        if off>max(6,.04*n): bad.append(f'looks different: {k}, {off} of {n} pixels')
    print(f'{len(a)} and {len(b)} files, {pixels} pictures with small differences, {len(bad)} faults')
    for x in bad[:40]: print('FAIL '+x)
    return bool(bad)
if __name__=='__main__': sys.exit(main(*sys.argv[1:3]))
