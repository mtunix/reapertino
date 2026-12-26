import sys,os,subprocess,time;S='/tmp/claude-1000/s/557640332597/scratchpad/';sys.path.insert(0,S+'km')
from gen import *
form=sys.argv[1];D=S+'pt_'+form
TT=[(r['ch'],False) for r in spec()]+[(c,False) for _,c,_,_ in SCR]+[(c,True) for _,c,_,_ in KPROWS]
TT+=[('backspace',False),('delete',False),('shift+slash',False),('shift+d',False)]
if form=='char': TT=[t for t in TT if key(t[0],False,'char')[0]==0]
seen=set();TT=[t for t in TT if not(t in seen or seen.add(t))]
if sys.argv[2]=='make':
    os.makedirs(D+'/Scripts',exist_ok=True)
    open(D+'/reaper-kb.ini','w').write(''.join('KEY %d %d 40364 0\n'%key(c,k,form) for c,k in TT))
    open(D+'/reaper.ini','w').write(open(S+'k2/reaper.ini').read().replace('/k2/','/pt_'+form+'/'))
    open(D+'/Scripts/__startup.lua','w').write('''local out=os.getenv("RP_OUT");local l=-1
local function loop() local s=reaper.GetToggleCommandState(40364); if s~=l then l=s; local g=io.open(out.."/state.txt","w"); g:write(s); g:close() end reaper.defer(loop) end loop()''')
else:
    XK={'left':'Left','up':'Up','right':'Right','down':'Down','home':'Home','end':'End','pageup':'Prior','pagedown':'Next','delete':'Delete','backspace':'BackSpace','enter':'Return','tab':'Tab','semicolon':'semicolon','equal':'equal','comma':'comma','minus':'minus','period':'period','slash':'slash','backquote':'grave','bracketleft':'bracketleft','backslash':'backslash','bracketright':'bracketright','quote':'apostrophe'}
    MM={'cmd':'ctrl','alt':'alt','ctrl':'super','shift':'shift'}
    st=lambda:open(D+'/state.txt').read()
    sys.argv=['x','focus:Error','Escape','sleep:0.5','focus:REAPER v7'];exec(open(S+'tools/xkey.py').read(),globals())
    def press(c,kp):
        *m,k=c.split('+');k=('KP_'+{'enter':'Enter','period':'Decimal'}.get(k,k)) if kp else XK.get(k,k)
        for x in m: globals()['key_'](M[MM[x]],1)
        key_(k,1);key_(k,0)
        for x in reversed(m): key_(M[MM[x]],0)
    globals()['key_']=globals()['key'];ok=[];bad=[]
    if form=='vk': key_('Num_Lock',1);key_('Num_Lock',0)
    for c,k in TT:
        a=st();press(c,k)
        for _ in range(12):
            time.sleep(.03)
            try:b=st()
            except Exception:b=a
            if b and b!=a:break
        (ok if b!=a else bad).append(('KP ' if k else '')+c)
    print(form,'fired',len(ok),'of',len(TT),'\nNOT fired:',bad)
