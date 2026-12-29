#!/usr/bin/env python3
"""Checks mapping.tsv, scripts.tsv and the built files without REAPER."""
from common import *
import re,subprocess
def i3_keys():
    """chords in our words that i3 takes for itself"""
    f=os.path.expanduser('~/.config/i3/config');o=set()
    if not os.path.exists(f): return None
    names={v.lower():k for k,v in XK.items() if not k.startswith('kp:')};names.update({'return':'enter','grave':'backquote'})
    mode=False
    for l in open(f,errors='replace'):
        if re.match(r'\s*mode\s+".*{',l): mode=True
        elif mode and l.strip()=='}': mode=False
        m=re.match(r'\s*bind(sym|code)\s+((?:--\S+\s+)*)(\S+)',l)
        if not m or mode or m.group(1)=='code': continue
        p=m.group(3).split('+');mods={{'$mod':'ctrl','mod4':'ctrl','mod1':'alt','control':'cmd','ctrl':'cmd','shift':'shift'}.get(x.lower(),'?') for x in p[:-1]};k=p[-1].lower()
        if '?' in mods: continue
        o.add(B.norm('+'.join([*mods,names.get(k,k)])))
    return o
def main():
    rep=Report('mapping');T=rep.check;rows=B.load('mapping.tsv');acts=B.actions();S={r['name']:r for r in B.load('scripts.tsv')};vers=[v for _,v in B.VARIANTS.values()];logic=[{**r,'version':v} for v in vers for r in B.logic_keys(v)]
    so=os.path.expanduser('~/.config/REAPER/UserPlugins/reaper_sws-x86_64.so');sws=open(so,'rb').read() if os.path.exists(so) else None      # only read
    core=open(ROOT+'/scripts/reapertino_core.lua').read();keys={(r['version'],r['page'],B.norm(r['chord'])) for r in logic}
    for n,r in enumerate(rows):
        w=f'{r["variant"]} {r["section"]} {r["chord"]} {r["logic_function"][:40]}';a=r['action'];s=B.MAIN if r['section']=='main' else B.MIDI
        T(w+': fields',r['variant'] in('both','classic','classic11','classic12','dark13','classic12+dark13') and r['section'] in('main','midi') and r['grade'] in('same','close','partial') and all(r[k] for k in('group','logic_function','chord','action','action_name')),r)
        if a[0]=='@': T(w+': script',a[1:] in S and r['action_name']=='ReaPertino: '+S[a[1:]]['title'],a)
        elif a.isdigit(): T(w+': action',(s,a) in acts and acts[s,a][0]==r['action_name'],(a,acts.get((s,a))))
        else: T(w+': SWS action',sws is None or a.encode() in sws,a)
        if r['grade']!='same': T(w+': a weak match is explained',bool(r['note']) or 'Velocity' in r['action_name'] or 'velocity' in r['action_name'])
        if r['logic_page']!='-':
            for v in[x for n,(_,x) in B.VARIANTS.items() if B.of(r,n)]:
                k=B.norm(r['chord']);T(f'{w}: Logic {v} has this key',(v,r['logic_page'],k) in keys or 'Screenset' in r['logic_function'] and (v,r['logic_page'],'kp:'+k) in keys)
    for r in S.values(): T(f'script {r["name"]}: function exists',re.search(r'function L\.'+r['call'].split('(')[0]+r'\(',core),r['call'])
    used={r['action'][1:] for r in rows if r['action'][0]=='@'}|{'setup','setup_undo','mouse','mouse_undo','nothing','clear_marquee'}|set(re.findall(r'@(\w+)/',open(ROOT+'/menus/build.py').read()+open(ROOT+'/menus/context_menus.py').read()))|{x.lower() for x in re.findall(r"'_RSREAPERTINO_(\w+)'",open(ROOT+'/theme/parts/transport.py').read())}|{x.lower() for x in re.findall(r'_RSREAPERTINO_(\w+)',open(ROOT+'/theme/parts/tcp.py').read())}|{x.lower() for x in re.findall(r'"_RSREAPERTINO_(\w+)", "',core)}|{x.lower() for x in re.findall(r'=_RSREAPERTINO_(\w+)',open(ROOT+'/install.py').read())};T('every script is used',set(S)==used,set(S)^used)
    raw=B.load('logic-keys.tsv');at=lambda v:{(r['page'],r['function']):r['chord'] for r in raw if r['version']==v};a,b=at('11.2'),at('12.3');T('12.3 is written down as what differs from 11.2',b and all(k in a and a[k]!=c for k,c in b.items()),[k for k,c in b.items() if a.get(k,c)==c])
    a,b=({(r['section'],r['logic_function']):r['chord'] for r in rows if B.of(r,v)} for v in('classic','classic12'));d=sorted(k[1] for k in a.keys()|b.keys() if a.get(k)!=b.get(k));T('six keys differ between the two versions of classic, the setup window says so',d==sorted(['Undo History','Individual Track Zoom In','Individual Track Zoom Out','Toggle Individual Track Zoom','Reset Individual Track Zoom','Individual Track Zoom Reset for All Tracks']),d)
    i3=i3_keys();extra={r['chord']:r['extra'] for r in B.load('extra-keys.tsv')}
    for v in B.VARIANTS:
        try: km=B.keymap(v,acts)
        except ValueError as e: T(v+': no key twice',False,e);continue
        for s in km:
            seen={}
            for ch,(cmd,_) in km[s].items():
                c=B.code(ch)[:2];T(f'{v} {s} {ch}: one entry per key code',c not in seen,seen.get(c));seen[c]=ch
        if i3 is not None:
            T('the i3 configuration was understood',len(i3)>20,len(i3))
            for ch,(cmd,_) in km[B.MAIN].items():
                if cmd!='0' and ch in i3: T(f'{v} {ch}: i3 owns it, there is an extra key',ch in extra and B.norm(extra[ch]) not in i3 and km[B.MAIN][B.norm(extra[ch])][0]==cmd,ch)
        T(v+': Esc, Space and Enter do something',all(km[B.MAIN][k][0]!='0' for k in('escape','space','enter','backspace','delete')))
    c=subprocess.run([sys.executable,'-B',ROOT+'/keymap/build.py','--check'],capture_output=True,text=True);T('built files',c.returncode==0,c.stdout+c.stderr)
    return rep.end()
if __name__=='__main__': sys.exit(main())
