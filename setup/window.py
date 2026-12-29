#!/usr/bin/env python3
"""The setup window of ReaPertino:  python3 setup/window.py      installs, changes and removes the theme without a terminal.
All the work is done by install.py. ci/setup_app.py makes a program out of this that needs no Python.

  --resource DIR   REAPER's resource folder        --reaper PATH    REAPER, or the folder it is in, for the button "Start REAPER"
  --ready FILE     is written as soon as the window can be seen: setup/reapertino_setup.lua waits for it before it closes REAPER
  --check FILE     for the tests: installs into an empty folder and out again, opens the window for a moment, writes the result to FILE
"""
import argparse,contextlib,glob,io,math,os,queue,re,struct,subprocess,sys,tempfile,threading,time,traceback,webbrowser,zlib
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,os.path.dirname(HERE))
import install as I
PICTURES=os.path.join(I.HERE,'setup')
SITE='https://github.com/mtunix/reapertino'
NAMES={'dark13':'Dark 13','classic':'Classic'}          # after Logic 13, and after Logic 11 and 12
# the parts: option of install.py, name, what it does
PARTS=[('panels','Buttons and panels','Library, Inspector, Smart Controls, Step Sequencer ...'),('keys','Key commands','About 365 keys as in Logic 13'),('mouse','Mouse actions','Clicking and dragging as in Logic'),
 ('menus','Menus and toolbars','Sorted as in Logic'),('prefs','Behaviour of REAPER','Playback, recording and piano roll work as in Logic')]
SETS=[('all','Like Logic',{'panels','keys','mouse','menus','prefs'}),('panels','Look and panels',{'panels'}),('look','Only the look',set())]
# where in the preview something comes or goes, in thousandths of its width: (left, top, right, bottom)
CHANGES={'dark13':{'panels':[(5,6,60,33),(151,6,178,33),(596,6,634,33),(644,6,694,33),(730,6,760,33),(883,6,993,33),(8,44,163,64),(219,44,240,64),(468,44,490,64),(606,44,697,64),(703,44,802,64),(809,44,833,64),(322,138,341,434),(1,72,184,634)],'menus':[(188,72,381,117)]},
 'classic':{'panels':[(8,9,57,32),(116,9,141,32),(545,6,592,33),(600,9,646,32),(677,9,703,32),(898,9,992,32),(8,44,163,64),(219,44,240,64),(468,44,490,64),(606,44,697,64),(703,44,802,64),(809,44,833,64),(334,138,352,434),(1,72,184,634)],'menus':[(188,72,381,117)]}}
OLDER='Undo History and the zoom of single tracks'          # what differs between the keys of Logic 11.2 and 12.3
AMBER='#e9b04a'
BG,CARD,LINE,TEXT,SOFT,BLUE,RED='#1b1b1e','#26262a','#3a3a40','#f2f2f4','#a0a0a8','#3e7ce8','#ff8a80'
EDGE,LIT,WELL,OFF='#64646e','#5b92f0','#1f1f23','#6c6c74'      # edge of an empty box, blue under the mouse, inside of an empty box, switched off

# ---- the drawings of the controls: made here for the scale of the screen, smooth, on a transparent ground
def box(x0,y0,x1,y1,r):
    """how far a point is outside of a box with round corners"""
    def f(x,y): a=abs(x-(x0+x1)/2)-(x1-x0)/2+r;b=abs(y-(y0+y1)/2)-(y1-y0)/2+r;return math.hypot(max(a,0),max(b,0))+min(max(a,b),0)-r
    return f
def stroke(pts,w):
    def f(x,y):
        o=1e9
        for (a,b),(c,d) in zip(pts,pts[1:]): q=max(0,min(1,((x-a)*(c-a)+(y-b)*(d-b))/((c-a)**2+(d-b)**2)));o=min(o,math.hypot(x-a-q*(c-a),y-b-q*(d-b)))
        return o-w/2
    return f
def rgb(c): return [int(c[i:i+2],16) for i in(1,3,5)]
def drawing(w,h,z,layers):
    """a PNG of w x h units at the scale z. layers: (shape, colour, opacity), the last one on top"""
    W,H=round(w*z),round(h*z);l=[(f,rgb(c),a) for f,c,a in layers];o=bytearray()
    for j in range(H):
        o.append(0)
        for i in range(W):
            x,y=(i+.5)/z,(j+.5)/z;c,al=[0,0,0],0
            for f,q,a in l:
                k=max(0,min(1,.5-f(x,y)*z))*a
                if k: n=k+al*(1-k);c=[(u*k+v*al*(1-k))/n for u,v in zip(q,c)];al=n
            o+=bytes([*(round(v) for v in c),round(al*255)])
    part=lambda n,b:struct.pack('>I',len(b))+n+b+struct.pack('>I',zlib.crc32(n+b))
    return b'\x89PNG\r\n\x1a\n'+part(b'IHDR',struct.pack('>IIBBBBB',W,H,8,6,0,0,0))+part(b'IDAT',zlib.compress(bytes(o)))+part(b'IEND',b'')
def mark(round_,on,state=''):
    """a check box or a radio button, 22 x 22 with room for the ring of the focus"""
    r=lambda i:(9-i if round_ else 5-i*.8);b=lambda i:box(2+i,2+i,20-i,20-i,r(i));o=[]
    if state=='focus': o=[(box(0,0,22,22,11 if round_ else 6.6),BLUE,.45)]
    if not on: return o+[(b(0),{'active':'#9a9aa4','disabled':LINE}.get(state,EDGE),1),(b(1.3),CARD if state=='disabled' else WELL,1)]
    o.append((b(0),{'active':LIT,'disabled':LINE}.get(state,BLUE),1));ink=OFF if state=='disabled' else '#ffffff'
    return o+[(box(7.4,7.4,14.6,14.6,3.6) if round_ else stroke([(6.7,11.4),(9.7,14.4),(15.4,8)],2),ink,1)]
def plate(fill,line,ring=None,r=7):
    """a button or a card: only the middle is stretched"""
    o=[(box(0,0,32,32,r+2),ring,.45)] if ring else [];return o+[(box(2,2,30,30,r),line,1),(box(3,3,29,29,r-1),fill,1)]

def own_environment():
    """the packed program brings its own libraries, and REAPER or the browser must not get them"""
    if not getattr(sys,'frozen',False): return
    for k in('LD_LIBRARY_PATH','DYLD_LIBRARY_PATH'):
        old=os.environ.pop(k+'_ORIG',None);os.environ.pop(k,None)
        if old: os.environ[k]=old
    if sys.platform=='win32': import ctypes;ctypes.windll.kernel32.SetDllDirectoryW(None)
def version():
    try: return open(os.path.join(PICTURES,'version.txt'),encoding='utf-8').read().strip()
    except OSError: return ''
def call(*a):
    """install.py with these words: (0 when all is well, what it said)"""
    o=io.StringIO()
    with contextlib.redirect_stdout(o),contextlib.redirect_stderr(o): c=I.main(list(a))
    return c,o.getvalue().strip()
def plain(t):
    """the messages of install.py speak of commands, here there are buttons"""
    for a,b in((', or "install.py uninstall" to go back',', or remove ReaPertino to go back'),('run the same command again','try again'),(', or name the folder with --resource',', or choose the folder with "Change..."'),
        (', or name the right folder with --resource',', or choose the right folder with "Change..."'),('When REAPER is closed, look at "install.py status"','Close REAPER'),(' and install again if it names changes.',' and install once more.'),
        ('"install.py uninstall --without-backup"','"Remove without the backup"'),('run install or uninstall again','install or remove it again')): t=t.replace(a,b)
    return t
def notes(t):
    """the lines under "Please note:" """
    return re.findall(r'(?m)^  - (.+)$',t.split('Please note:\n',1)[1].split('\nDone.')[0]) if 'Please note:\n' in t else []
def state(root):
    """what is installed there: (manifest or None, its options, a problem or '')"""
    if not os.path.isfile(os.path.join(root,'reaper.ini')): return None,I.options(None),'There are no REAPER settings in this folder. Start REAPER once, then open this window again. Or choose another folder.'
    try: m=(I.installation(root)[0] or [None])[0]
    except I.Stop as e: return None,I.options(None),plain(str(e))
    return m,I.options(m),''
def find_reaper(hint=''):
    """REAPER's program, or on a Mac the app"""
    if sys.platform=='darwin': inside,usual='REAPER*.app',['/Applications','~/Applications']
    elif sys.platform=='win32': inside,usual='reaper.exe',[os.path.join(os.environ.get(k) or 'C:\\',n) for k in('ProgramW6432','ProgramFiles') for n in('REAPER (x64)','REAPER (arm64ec)','REAPER')]
    else: inside,usual='reaper',['/opt/REAPER','~/opt/REAPER','~/.local/opt/REAPER','/usr/lib/REAPER','/usr/local/bin','~/.local/bin','/usr/bin']
    if '.app/' in hint+'/': return (hint+'/').split('.app/')[0]+'.app'
    if os.path.isfile(hint): return hint
    for d in [hint]*bool(hint)+usual:
        l=sorted(glob.glob(os.path.join(glob.escape(os.path.expanduser(d)),inside)))
        if l: return l[0]
def start_reaper(exe,root):
    a=[]
    beside=os.path.dirname(exe)
    if os.path.realpath(root) not in map(os.path.realpath,(os.path.expanduser(I.usual()),beside)): a=['-cfgfile',os.path.join(root,'reaper.ini')]
    if sys.platform=='darwin': c=['open','-a',exe]+(['--args',*a] if a else [])
    else: c=[exe,*a]
    k={'creationflags':0x208} if sys.platform=='win32' else {'start_new_session':True}      # it must live on when this window closes
    subprocess.Popen(c,cwd=os.path.expanduser('~'),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**k)

class Window:
    def __init__(s,resource,reaper='',ready=''):
        import tkinter as tk
        from tkinter import ttk,font
        s.tk,s.ttk=tk,ttk
        if sys.platform=='win32':
            import ctypes
            try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except (AttributeError,OSError): pass
        s.resource=resource;s.reaper=reaper;s.ready=ready;s.events=queue.Queue();s.stop=threading.Event();s.busy=False;s.page=None
        w=s.w=tk.Tk(className='ReaPertino Setup');w.withdraw();w.title('ReaPertino Setup');w.configure(bg=BG);w.resizable(False,False)
        # as large as the scale of the screen, but the buttons at the bottom must not be under the taskbar or outside: 688 units high, the title bar and the taskbar need 80. A 14 inch laptop with 1920x1080 at 150% has not enough room
        z=1 if sys.platform=='darwin' else min(3,max(1,w.winfo_fpixels('1i')/96));s.room=w.winfo_screenwidth(),w.winfo_screenheight()-(120 if sys.platform=='darwin' else round(80*z))
        s.zoom=1 if sys.platform=='darwin' else max(.7,min(z,s.room[1]/688,s.room[0]/960));s.size=None
        if s.zoom<z: w.tk.call('tk','scaling',float(w.tk.call('tk','scaling'))*s.zoom/z)          # the fonts too
        s.images={'icon':tk.PhotoImage(file=os.path.join(PICTURES,'icon.png'))};w.iconphoto(True,s.images['icon'])
        s.images['icon']=s.images['icon'].subsample(max(1,round(512/s.px(44))))
        f=s.font=font.nametofont('TkDefaultFont').actual()['family'];z=13 if sys.platform=='darwin' else 10
        s.fonts={'text':(f,z),'bold':(f,z,'bold'),'big':(f,z+9,'bold'),'small':(f,z-1)}
        s.style(ttk.Style(w));w.protocol('WM_DELETE_WINDOW',s.close)
        s.variant,s.logic,s.set=tk.StringVar(w),tk.StringVar(w),tk.StringVar(w);s.parts={n:tk.BooleanVar(w) for n,*_ in PARTS};s.keys,s.mouse=s.parts['keys'],s.parts['mouse']
        s.main();w.update_idletasks();x,y=(w.winfo_screenwidth()-w.winfo_reqwidth())//2,(w.winfo_screenheight()-w.winfo_reqheight())//3;w.geometry(f'+{max(0,x)}+{max(0,y)}');w.deiconify();w.lift();w.focus_force()
        w.attributes('-topmost',True);w.after(1500,lambda:w.attributes('-topmost',False))          # opened from REAPER it would stand behind it
        if ready: w.after(200,s.tell)
        s.poll()
    def px(s,n): return round(n*s.zoom)
    def tell(s):
        with contextlib.suppress(OSError),open(s.ready,'w') as f: f.write('ready')
    def style(s,t):
        t.theme_use('clam');p=s.px
        t.configure('.',background=BG,foreground=TEXT,font=s.fonts['text'],bordercolor=LINE,focuscolor=BLUE)
        t.map('.',background=[('disabled',BG),('active',BG)])          # clam's own is nearly white, it would show in the round corners under the mouse
        for n,o in{'TLabel':{},'Soft.TLabel':{'foreground':SOFT},'Red.TLabel':{'foreground':RED},'Small.TLabel':{'foreground':SOFT,'font':s.fonts['small']},'Big.TLabel':{'font':s.fonts['big']},'Bold.TLabel':{'font':s.fonts['bold']}}.items(): t.configure(n,**o)
        # ---- our own drawings as parts of the normal controls, so that keys, focus and screen readers work as ever
        def part(name,draw,states,w=22,**k):
            pic=lambda *a:s.keep(drawing(w,w,s.zoom,draw(*a)));t.element_create(name,'image',pic(*states[0]),*((*c.split(),pic(*a)) for c,a in states[1:]),**k)
        for n,q in(('Check',False),('Radio',True)):
            part(n+'.sign',lambda *a:mark(q,*a),[(False,),('disabled selected',(True,'disabled')),('disabled',(False,'disabled')),('active selected',(True,'active')),('focus selected',(True,'focus')),('selected',(True,)),('active',(False,'active')),('focus',(False,'focus'))],width=p(30),sticky='w')
            n='T'+n+'button';t.layout(n,[('Checkbutton.padding',{'sticky':'nswe','children':[(n[1:-6]+'.sign',{'side':'left'}),('Checkbutton.label',{'side':'left','sticky':'w'})]})])
            for m,b in((n,BG),('Card.'+n,CARD)): t.configure(m,background=b,foreground=TEXT,padding=(0,p(1)));t.map(m,background=[('active',b)],foreground=[('disabled',OFF)])
        t.configure('Card.TRadiobutton',font=s.fonts['bold']);[t.configure(f'Row.Card.T{n}button',font=s.fonts['text']) for n in('Check','Radio')]
        slim=dict(w=32,border=p(11),padding=p(2),sticky='nswe')
        for n,b,e,h in(('TButton','#2f2f35','#45454d','#3b3b43'),('Go.TButton',BLUE,BLUE,LIT)):
            part(n+'.plate',plate,[(b,e),('disabled',(CARD,LINE)),('pressed',(e,e)),('active focus',(h,h,BLUE)),('active',(h,h if n!='TButton' else '#5a5a64')),('focus',(b,'#ffffff' if n!='TButton' else e,BLUE))],**slim)
            t.layout(n,[(n+'.plate',{'sticky':'nswe','children':[('Button.padding',{'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})]})])
            t.configure(n,background=BG,foreground='#ffffff',borderwidth=0,padding=(p(18),p(9)),anchor='center');t.map(n,background=[('disabled',BG),('active',BG)],foreground=[('disabled',OFF)])
        for n,c,pts in(('warn',AMBER,((11,7.2),(11,11.8))),('info',BLUE,((11,10.4),(11,15)))): s.images[n]=s.keep(drawing(22,22,s.zoom,[(box(2,2,20,20,9),c,1),(stroke(pts,2),BG if n=='warn' else '#ffffff',1),(box(9.8,13.8,12.2,16.2,1.2) if n=='warn' else box(9.8,6,12.2,8.4,1.2),BG if n=='warn' else '#ffffff',1)]))
        t.configure('Slim.TButton',padding=(p(12),p(5)),font=s.fonts['small'])
        part('Card.plate',plate,[(CARD,'#34343a'),('selected',(CARD,BLUE,BLUE)),('active',(CARD,EDGE))],**slim);t.layout('Card.TFrame',[('Card.plate',{'sticky':'nswe'})]);t.configure('Card.TFrame',background=BG)
        t.configure('In.TFrame',background=CARD);t.configure('Line.TFrame',background='#34343a');[t.configure('Card.'+n,background=CARD) for n in('TLabel','Small.TLabel','Bold.TLabel')];t.configure('Head.TLabel',font=s.fonts['bold'],foreground='#c8c8d0')
        t.configure('TScrollbar',background=LINE,troughcolor=CARD,bordercolor=CARD,arrowcolor=TEXT,lightcolor=LINE,darkcolor=LINE);t.map('TScrollbar',background=[('active','#4a4a52')])
        for n,c in(('trough',CARD),('pbar',BLUE)): t.element_create('Slim.'+n,'image',s.keep(drawing(24,6,s.zoom,[(box(0,0,24,6,3),c,1)])),border=(p(4),0),padding=0,sticky='we')
        t.layout('Horizontal.TProgressbar',[('Slim.trough',{'sticky':'we','children':[('Slim.pbar',{'side':'left','sticky':'we'})]})]);t.configure('Horizontal.TProgressbar',background=BG)
    def keep(s,png):
        """Tk forgets a picture that nobody holds"""
        i=s.tk.PhotoImage(master=s.w,data=png);s.images[len(s.images)]=i;return i
    def soften(s,im,r):
        """round corners for a picture that lies on a card"""
        w,h=im.width(),im.height();f=box(0,0,w,h,r);back=rgb(CARD)
        for i in range(r):
            for j in range(r):
                for x,y in((i,j),(w-1-i,j),(i,h-1-j),(w-1-i,h-1-j)):
                    k=max(0,min(1,.5-f(x+.5,y+.5)))
                    if k<1: im.put('#%02x%02x%02x'%tuple(round(a*k+b*(1-k)) for a,b in zip(im.get(x,y),back)),(x,y))
    def card(s,on,pad=14,**k):
        """(the card, the room inside of it)"""
        f=s.ttk.Frame(on,style='Card.TFrame');i=s.ttk.Frame(f,style='In.TFrame');i.pack(fill='both',expand=True,padx=s.px(pad),pady=s.px(k.get('pady',pad)));return f,i
    def rows(s,on,parts,do):
        """one line for each part: a check box, its name, what it does. The whole line can be clicked"""
        f,i=s.card(on,14,pady=5);i.columnconfigure(0,weight=1)
        for n,(k,name,what) in enumerate(parts):
            if n: s.ttk.Frame(i,style='Line.TFrame',height=1).grid(row=3*n-1,column=0,columnspan=2,sticky='we')
            w={'columnspan':1 if k=='keys' else 2}          # beside the keys stands a choice, see below
            c=s.ttk.Checkbutton(i,text=name,variable=s.parts[k],style='Row.Card.TCheckbutton',command=lambda k=k:do(k));c.grid(row=3*n,column=0,sticky='we',pady=(s.px(5),0),**w)
            l=s.ttk.Label(i,text=what,style='Card.Small.TLabel');l.grid(row=3*n+1,column=0,sticky='we',padx=(s.px(30),0),pady=(0,s.px(6)),**w)
            for e,v in(('<Enter>','active'),('<Leave>','!active')): l.bind(e,lambda _,c=c,v=v:c.state([v]))
            l.bind('<Button-1>',lambda _,c=c:c.invoke())
            if k=='keys':                                  # Classic follows two versions of Logic
                s.about=l;q=s.years=s.ttk.Frame(i,style='In.TFrame');q.grid(row=3*n,column=1,rowspan=2,sticky='e')
                for v in I.LOGIC: s.ttk.Radiobutton(q,text='Logic '+v,variable=s.logic,value=v,style='Row.Card.TRadiobutton',command=s.year).pack(side='left',padx=(s.px(10),0))
        return f
    def choices(s,on,var,items,do):
        """cards side by side, one of them is chosen: items [(value, name)]. Returns {value: card}"""
        c=s.ttk.Frame(on);c.pack(fill='x');o={};last=len(items)-1
        for i,(v,name) in enumerate(items):
            c.columnconfigure(i,weight=1);f,q=s.card(c,10,pady=7);f.grid(row=0,column=i,sticky='nswe',padx=(0 if not i else s.px(4),0 if i==last else s.px(4)));o[v]=f
            r=s.ttk.Radiobutton(q,text=name,variable=var,value=v,style='Card.TRadiobutton',command=do);r.pack(side='left')
            for x in(f,q): x.bind('<Button-1>',lambda e,r=r:r.invoke())
            f.bind('<Enter>',lambda e,f=f:f.state(['active']));f.bind('<Leave>',lambda e,f=f:f.state(['!active']))
        return o
    def show(s):
        """an empty page"""
        if s.page: s.page.destroy()
        s.page=s.ttk.Frame(s.w,padding=s.px(22));s.page.pack(fill='both',expand=True);s.w.unbind('<Return>');return s.page
    def label(s,on,text,style='TLabel',width=700,**k): l=s.ttk.Label(on,text=text,style=style,wraplength=s.px(width),justify='left');l.pack(anchor='w',**k);return l
    def button(s,on,text,do,style='TButton',**k):
        b=s.ttk.Button(on,text=text,command=do,style=style,takefocus=True);b.pack(**{'side':'right','padx':(s.px(10),0),**k});b.bind('<Return>',lambda e:(b.invoke(),'break')[1]);return b
    # ---- the first page
    def main(s):
        """with the largest preview that fits on the screen"""
        l=[x for x,z in(('@200',1.75),('@150',1.2),('',0),('@75',0)) if s.zoom>=z]
        for s.size in l[l.index(s.size) if s.size in l else 0:]:
            s.first();s.w.update_idletasks()
            if s.w.winfo_reqwidth()<=s.room[0] and s.w.winfo_reqheight()<=s.room[1]: break
    def first(s):
        p,ttk,tk=s.show(),s.ttk,s.tk;m,o,problem=state(s.resource);s.found=m
        s.variant.set(o['variant'] if m else 'dark13');s.logic.set(o['logic'])
        h=ttk.Frame(p);h.pack(fill='x');ttk.Label(h,image=s.images['icon']).pack(side='left',padx=(0,s.px(14)));q=ttk.Frame(h);q.pack(side='left')
        s.label(q,'ReaPertino'+(' '+version() if version() else ''),'Big.TLabel')
        old='' if problem else I.advice(s.resource)          # to update an older REAPER
        if problem and '"Remove without the backup"' not in problem: s.label(q,problem,'Red.TLabel',900)
        else:
            t=f'{NAMES.get(m["variant"],m["variant"])}{" with the keys of Logic "+o["logic"] if o["variant"]=="classic" and o["keys"] else ""} is installed, since {m["time"][:16]}. You can change or remove it here.' if m else 'Makes REAPER look and work in the style of Logic Pro. You can remove it again at any time.'
            s.label(q,t+(' '+old if old else ''),'Soft.TLabel',900 if old else 700)          # two lines at most: beside the icon there is room for them
        if '"Remove without the backup"' in problem: return s.lost(p,problem)
        for n,v in s.parts.items(): v.set(o[n])
        c=ttk.Frame(p);c.pack(fill='x',pady=(s.px(6 if old else 14),0));l,r=ttk.Frame(c),ttk.Frame(c);l.pack(side='left',fill='both',expand=True);r.pack(side='right',fill='y',padx=(s.px(20),0))
        s.label(l,'Look','Head.TLabel',pady=(0,s.px(5)));s.cards=s.choices(l,s.variant,list(NAMES.items()),s.changed)
        s.label(l,'What comes along','Head.TLabel',pady=(s.px(14),s.px(5)));s.starts=s.choices(l,s.set,[x[:2] for x in SETS],s.start);ttk.Frame(l,height=s.px(8)).pack();s.rows(l,PARTS,s.tick).pack(fill='x')
        s.shown=None;s.later=None
        f,q=s.card(r,7);f.pack(fill='x');i=s.preview('dark13','look');s.canvas=tk.Canvas(q,width=i.width(),height=i.height(),bg=CARD,highlightthickness=0,bd=0);s.canvas.pack()
        f,q=s.card(r,14,pady=9);f.pack(fill='both',expand=True,pady=(s.px(8),0));w=i.width()/s.zoom-20
        s.sign=ttk.Label(q,style='Card.TLabel');s.sign.pack(side='left',anchor='n',padx=(0,s.px(10)));g=ttk.Frame(q,style='In.TFrame');g.pack(side='left',fill='both',expand=True)
        s.title_=s.label(g,'','Card.Bold.TLabel',w-40);s.what=s.label(g,'','Card.Small.TLabel',w-40,pady=(s.px(2),0))
        long=[]                                            # room for the longest text, so that the window does not jump
        for x in(s.message({'look'}),s.message({'panels','keys','mouse'}),s.message({'panels','keys','mouse','menus','prefs'})): s.what.configure(text=x[2]);s.w.update_idletasks();long.append(s.what.winfo_reqheight())
        ttk.Frame(q,style='In.TFrame',width=1,height=max(long)+s.title_.winfo_reqheight()+s.px(3)).pack(side='right');s.changed()
        l=ttk.Frame(p);l.pack(fill='x',pady=(s.px(14),0))
        go=s.button(l,'Install again or change' if m else 'Install',s.install,'Go.TButton');s.button(l,'Close',s.close)
        if m: s.button(l,'Remove ReaPertino',s.remove)
        s.label(l,f'REAPER settings:  {s.short(s.resource)}','Small.TLabel',330,side='left');b=ttk.Button(l,text='Change...',command=s.folder,style='Slim.TButton');b.pack(side='left',padx=(s.px(10),0))
        if problem: go.state(['disabled'])
        else: go.focus_set()
    def lost(s,p,problem):
        """the first page when the backup is gone: what that means and the one thing to do, the exact words only on request"""
        f,i=s.card(p,16);f.pack(fill='x',pady=(s.px(20),0));l=lambda t,style,**k:s.label(i,t,style,650,**k)
        l('The backup of your old settings is missing','Card.Bold.TLabel');l('ReaPertino is installed, but the folder with your REAPER settings from before is gone or damaged.\n\nYou can still remove ReaPertino. Only your old keys, menus and settings do not come back. After that you can install it again.','Card.TLabel',pady=(s.px(6),0))
        r=s.ttk.Frame(p);r.pack(fill='x',pady=(s.px(20),0));go=s.button(r,'Remove without the backup',lambda:s.remove(True),'Go.TButton');s.button(r,'Close',s.close);go.focus_set()
        def details(): d.destroy();l(problem,'Card.Small.TLabel',pady=(s.px(12),0))
        d=s.button(r,'Details',details,side='left',padx=0)
    def short(s,d): h=os.path.expanduser('~');return '~'+d[len(h):] if d.startswith(h+os.sep) else d
    def on(s): return {k for k,v in s.parts.items() if v.get()}
    def start(s):
        """one of the three starting points"""
        for k,v in s.parts.items(): v.set(k in next(x[2] for x in SETS if x[0]==s.set.get()))
        s.changed()
    def tick(s,k):
        """a part was switched on or off. What calls our scripts cannot be there without them"""
        names={k:n for k,n,_ in PARTS};need=[x for x in names if x in I.SCRIPTED];hint=None
        if k in need and s.parts[k].get() and not s.parts['panels'].get(): s.parts['panels'].set(True);hint=(True,'Also switched on: Buttons and panels',f'{names[k]} need its scripts to work.')
        elif k=='panels' and not s.parts[k].get() and (l:=[x for x in need if s.parts[x].get()]):
            for x in l: s.parts[x].set(False)
            hint=(True,'Also switched off: '+', '.join(names[x] for x in l),'They need the scripts of Buttons and panels. Yours stay as they are.')
        s.changed(hint)
    def year(s):
        """the keys of Logic 11.2 or 12.3"""
        v=s.logic.get();s.changed((False,f'Keys as in Logic {v}',f'Only six differ from Logic {next(x for x in I.LOGIC if x!=v)}: {OLDER}.'))
    def message(s,on):
        """what this choice means: (is it a warning, a title, a text)"""
        if 'panels' not in on: return True,'Part of the control bar disappears','Library, Inspector, Smart Controls, the lists, the menus and the freeze button need scripts, so they are left out. All other buttons work, but they do not light up when something is on.'
        names={'keys':'keys','mouse':'mouse actions','menus':'menus','prefs':'settings'};l=[n for k,n in names.items() if k in on];stay=[n for k,n in names.items() if k not in on];join=lambda l:', '.join(l[:-1])+' and '+l[-1] if l[1:] else l[0]
        if not l: return False,'REAPER works as you know it',f'All buttons and panels work. Your own {join(stay)} stay as they are.'
        return False,'REAPER works like Logic' if not stay else 'All buttons and panels work',f'The {join(l)} of Logic replace yours. Yours come back when you remove ReaPertino.'+(f' Your own {join(stay)} stay as they are.' if stay else '')
    def changed(s,hint=None):
        on=s.on();s.set.set(next((n for n,_,x in SETS if x==on),''))
        for v,l in((s.variant,s.cards),(s.set,s.starts)):
            for n,f in l.items(): f.state(['selected' if n==v.get() else '!selected'])
        old=s.variant.get()=='classic';s.about.configure(text='About 365 keys'+' as in Logic 13'*(not old));s.years.grid() if old else s.years.grid_remove()
        for x in s.years.winfo_children(): x.state(['!disabled' if 'keys' in on else 'disabled'])
        warn,title,text=hint or s.message(on);s.sign.configure(image=s.images['warn' if warn else 'info']);s.title_.configure(text=title,foreground=AMBER if warn else TEXT);s.what.configure(text=text)
        s.picture(s.variant.get(),'look' if 'panels' not in on else 'all' if 'menus' in on else 'panels')
    def preview(s,look,part):
        n=f'{look}-{part}{s.size}'
        if n not in s.images: s.images[n]=s.tk.PhotoImage(master=s.w,file=os.path.join(PICTURES,f'{n}.png'));s.soften(s.images[n],s.px(5))
        return s.images[n]
    def picture(s,look,part):
        """shows the new state. What comes gets a frame for a moment. What goes gets one before it is gone, so that nobody has to search for the difference"""
        was,s.shown=s.shown,(look,part);c=s.canvas
        if s.later: s.w.after_cancel(s.later);s.later=None
        def show(l): c.delete('all');c.create_image(0,0,image=s.preview(look,part),anchor='nw');frames(l,BLUE)
        def frames(l,colour):
            k=s.preview(look,part).width()/1000
            for a,b,x,y in l: c.create_rectangle(a*k,b*k,x*k,y*k,outline=colour,width=max(2,s.px(2)),tags='frame')
        if not was or was[0]!=look or was==s.shown: show([]);return
        less=was[1]!='look' and part=='look';l=CHANGES[look]['panels' if 'look' in(was[1],part) else 'menus']
        if less: c.delete('frame');frames(l,AMBER);s.later=s.w.after(1100,lambda:show([]))
        else: show(l);s.later=s.w.after(1100,lambda:c.delete('frame'))
    def folder(s):
        from tkinter import filedialog
        d=filedialog.askdirectory(parent=s.w,initialdir=s.resource if os.path.isdir(s.resource) else os.path.expanduser('~'),title="REAPER's settings folder (in REAPER: Options, Show REAPER resource path)",mustexist=True)
        if d: s.resource=os.path.abspath(d);s.main()
    # ---- the work, in a thread of its own
    def install(s):
        a=['install','--variant',s.variant.get()]
        for n,v in s.parts.items(): a.append(('--' if v.get() else '--no-')+n)
        if s.variant.get()=='classic' and s.keys.get(): a+=['--logic',s.logic.get()]
        s.work(a,'Installing ...')
    def remove(s,lost=False):
        from tkinter import messagebox
        if messagebox.askokcancel('Remove ReaPertino','Your keys, menus and settings from before ReaPertino can NOT come back, because their backup is missing or damaged. Remove it anyway?' if lost else 'Remove ReaPertino and bring your old REAPER back?',parent=s.w,icon='warning' if lost else 'question'): s.work(['uninstall']+['--without-backup']*lost,'Removing ...')
    def work(s,a,title):
        p=s.show();s.stop.clear();s.busy=True;s.head=s.label(p,title,'Big.TLabel');s.text=s.label(p,'This takes a few seconds.','Soft.TLabel',pady=(s.px(8),s.px(20)));b=s.ttk.Progressbar(p,mode='indeterminate',length=s.px(700));b.pack();b.start(15)
        l=s.ttk.Frame(p);l.pack(fill='x',pady=(s.px(24),0));s.cancel=s.button(l,'Cancel',s.back);s.title=title;a=[*a,'--resource',s.resource];threading.Thread(target=s.run,args=(a,),daemon=True).start()
    def run(s,a):
        """waits until REAPER is closed, then calls install.py. Between the two REAPER can be started again: then once more"""
        try:
            while True:
                told=False
                while I.users(a[-1]):
                    if not told: s.events.put(('wait',));told=True
                    if s.stop.wait(1): s.events.put(('back',));return
                if s.stop.is_set(): s.events.put(('back',));return
                s.events.put(('go',));c,t=call(*a)
                if c==2 and 'REAPER is running with this folder' in t and not 'stopped in the middle' in t: continue
                s.events.put(('done',a,c,t));return
        except Exception: s.events.put(('done',a,2,'A mistake in the setup window, please report it:\n'+traceback.format_exc()))
    def poll(s):
        with contextlib.suppress(queue.Empty):
            while True:
                e=s.events.get_nowait()
                if e[0]=='wait': s.head.configure(text='Please close REAPER');s.text.configure(text='REAPER is still open, and it would overwrite the new settings. Save your project and close it. Then it goes on here by itself.')
                elif e[0]=='go': s.head.configure(text=s.title);s.text.configure(text='This takes a few seconds.');s.cancel.state(['disabled'])
                elif e[0]=='back': s.busy=False;s.main()
                else: s.busy=False;s.result(*e[1:])
        s.w.after(100,s.poll)
    def back(s): s.stop.set();s.cancel.state(['disabled'])
    def close(s):
        """not in the middle of the work"""
        if s.busy and s.cancel.instate(['disabled']): return
        s.stop.set();s.w.destroy()
    # ---- the last page
    def result(s,a,code,said):
        p=s.show();inst=a[0]=='install';l=notes(said);good=code==0
        s.label(p,('ReaPertino is ready' if inst else 'ReaPertino is removed') if good else 'That did not work','Big.TLabel')
        if good: s.label(p,'Start REAPER and press Shift+/ for the list of all keys. To change or remove ReaPertino, open this window again.' if inst and '--keys' in a else 'Start REAPER. To change or remove ReaPertino, open this window again.' if inst else 'REAPER looks and works as before.','Soft.TLabel',pady=(s.px(8),0))
        else: s.label(p,plain(said),'Red.TLabel',pady=(s.px(8),0))
        if good and inst and 'The SWS extension is missing' in said:
            r=s.ttk.Frame(p);r.pack(fill='x',pady=(s.px(16),0));s.label(r,'One thing is missing: a few keys need the free SWS extension for REAPER.','TLabel',500,side='left');s.button(r,'Get SWS',lambda:webbrowser.open('https://www.sws-extension.org'))
        if good and l:
            s.label(p,'Good to know','Bold.TLabel',pady=(s.px(16),s.px(6)));g,f=s.card(p,4);g.pack(fill='both');t=s.tk.Text(f,height=min(9,2*len(l)),width=1,wrap='word',bg=CARD,fg=TEXT,font=s.fonts['small'],bd=0,highlightthickness=0,padx=s.px(10),pady=s.px(6),spacing3=s.px(4))
            b=s.ttk.Scrollbar(f,command=t.yview);t.configure(yscrollcommand=b.set);t.pack(side='left',fill='both',expand=True);t.insert('1.0','\n'.join(plain(x) for x in l));t.configure(state='disabled')
        s.tk.Frame(p,bg=BG,width=s.px(700),height=1).pack()
        if good and l:
            s.w.update_idletasks()
            if t.yview()!=(0.0,1.0): b.pack(side='right',fill='y',before=t)
        r=s.ttk.Frame(p);r.pack(fill='x',pady=(s.px(24),0));exe=find_reaper(s.reaper)
        if good and exe: b=s.button(r,'Start REAPER',lambda:s.launch(exe),'Go.TButton')
        elif not good: b=s.button(r,'Back',s.main,'Go.TButton');s.button(r,'Report a problem',lambda:webbrowser.open(SITE+'/issues'),side='left',padx=0)
        else: b=None
        c=s.button(r,'Close',s.close);(b or c).focus_set()
    def launch(s,exe):
        try: start_reaper(exe,s.resource)
        except OSError as e:
            from tkinter import messagebox
            messagebox.showerror('REAPER',f'REAPER does not start: {e}',parent=s.w);return
        s.close()

def check(out):
    """does everything come along in the packed program?"""
    o=[]
    try:
        with tempfile.TemporaryDirectory() as t:
            t=os.path.join(t,'REAPER ü');os.mkdir(t);b=b'[REAPER]\nundomaxmem=0\n';open(t+'/reaper.ini','wb').write(b)
            for a in(['install','--variant','dark13'],['install','--variant','classic','--logic','12.3'],['install','--no-keys'],['uninstall']):
                c,x=call(*a,'--resource',t)
                if c or 'skipped' in x: raise RuntimeError(f'{a}: {x}')
                if a[0]=='install' and not os.listdir(t+'/ColorThemes'): raise RuntimeError('no theme was installed')
                o.append(' '.join(a)+' ok')
            if open(t+'/reaper.ini','rb').read()!=b: raise RuntimeError('reaper.ini is not as before')
            I.users(t);w=Window(t);w.w.update();o.append(f'window {w.w.winfo_width()} x {w.w.winfo_height()}, version {version() or "none"}')
            if w.w.winfo_width()<500: raise RuntimeError('the window is empty')
            w.w.destroy()
        o.append('OK')
    except Exception: o.append(traceback.format_exc())
    with open(out,'w',encoding='utf-8') as f: f.write('\n'.join(o)+'\n')
    return o[-1]!='OK'
def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    for n,d in(('resource',I.usual()),('reaper',''),('ready',''),('check','')): p.add_argument('--'+n,default=d)
    a,_=p.parse_known_args();own_environment()
    if a.check: return check(a.check)
    try: w=Window(os.path.abspath(os.path.expanduser(a.resource)),a.reaper,a.ready)
    except ImportError: sys.exit('The window needs Tk (sudo apt install python3-tk). Without it: python3 install.py install --variant dark13')
    w.w.mainloop()
if __name__=='__main__': sys.exit(main())
