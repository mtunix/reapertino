#!/usr/bin/env python3
"""Builds everything that install.py needs into dist/:  python3 build.py [--fast]     (about 2 minutes; --fast: the theme for 100 % screens only)
Needs Python 3.11, Pillow and REAPER itself: the few images that the theme does not draw are read from your own copy of REAPER.
When REAPER is not found: REAPER_DIR=/folder/of/REAPER python3 build.py"""
import os,subprocess,sys,time
HERE=os.path.dirname(os.path.abspath(__file__))
def main():
    if sys.version_info<(3,11): sys.exit('Python 3.11 or newer is needed.')
    try: import PIL
    except ImportError: sys.exit('Pillow is missing: sudo apt install python3-pil, or pip install pillow')
    sys.path.insert(0,HERE+'/theme')
    from kit import reaper
    reaper()          # stops here when REAPER is not found, before anything in dist/ changes
    t=time.time()
    for steps in((('keymap',),),(('menus',),('panels',),('swell',),('trackicons',)),(('theme','classic',*sys.argv[1:]),('theme','dark13',*sys.argv[1:]))):          # those in one row do not need each other
        jobs=[(s,subprocess.Popen([sys.executable,f'{HERE}/{s[0]}/build.py',*s[1:]],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)) for s in steps]
        for s,p in jobs:
            out=p.communicate()[0].strip()
            if p.returncode: [q.kill() for _,q in jobs if q.poll() is None];sys.exit(f'{s[0]}/build.py failed:\n{out}')
            print(f'{" ".join(s[:2]):16} done',flush=True)
    print(f'Ready after {time.time()-t:.0f} s. Now close REAPER and run: python3 install.py install --variant dark13')
if __name__=='__main__': main()
