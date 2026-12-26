import re,sys
from PIL import Image,ImageDraw
S='/tmp/claude-1000/s/557640332597/scratchpad';T=S+'/th/ColorThemes';D=T+'/LogicProto/'
P=(255,0,255,255)
def aa(w,h,fn,k=8):
    im=Image.new('RGBA',(w*k,h*k),(0,0,0,0));fn(ImageDraw.Draw(im),k);return im.resize((w,h),Image.LANCZOS)
def nine(im,l,t,r,b):
    w,h=im.size;o=Image.new('RGBA',(w+2,h+2),(0,0,0,0));o.paste(im,(1,1))
    for x in range(0,l+1):o.putpixel((x,0),P)
    for y in range(0,t+1):o.putpixel((0,y),P)
    for x in range(w+1-r,w+2):o.putpixel((x,h+1),P)
    for y in range(h+1-b,h+2):o.putpixel((w+1,y),P)
    return o
# round slider thumb, transparent slider background
aa(16,16,lambda d,k:d.ellipse((k,k,15*k,15*k),fill=(150,150,150,235),outline=(20,20,20,255),width=k//2)).save(D+'tcp_volthumb.png')
Image.new('RGBA',(24,16),(0,0,0,0)).save(D+'tcp_volbg.png')
# dark pill trough used as custom element image
nine(aa(20,14,lambda d,k:d.rounded_rectangle((0,0,20*k-1,14*k-1),7*k,fill=(30,30,30,255))),8,6,8,6).save(D+'logic_trough.png')
# rounded region: transparent centre, arrange-coloured corners
bg=(48,48,48,255)
def corners(sel):
    k=8;w,h=24,24;im=Image.new('RGBA',(w*k,h*k),bg);d=ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,w*k-1,h*k-1),4*k,fill=(255,255,255,70 if sel else 0));
    return nine(im.resize((w,h),Image.LANCZOS),6,6,6,6)
corners(0).save(D+'item_bg.png');corners(1).save(D+'item_bg_sel.png')
# buttons M S R I : 3 states side by side
from PIL import ImageFont
f=ImageFont.truetype(__import__('os').path.expanduser('~/.local/opt/REAPER/Plugins/Inter-Medium.ttf'),11*4)
def btn(ch,fill,fg,name):
    im=Image.new('RGBA',(60*4,16*4),(0,0,0,0));d=ImageDraw.Draw(im)
    for i in range(3):
        x=i*20*4;g=8*i;d.rounded_rectangle((x+4,2,x+76,62),12,fill=tuple(min(255,c+g) for c in fill)+(255,));d.text((x+40,32),ch,font=f,fill=fg,anchor='mm')
    im.resize((60,16),Image.LANCZOS).save(D+name)
G=(110,110,110);W=(235,235,235,255)
for n,ch,on in(('mute','M',(28,140,214)),('solo','S',(214,190,30))):
    btn(ch,G,W,f'track_{n}_off.png');btn(ch,on,(20,20,20,255),f'track_{n}_on.png')
btn('R',G,W,'track_recarm_off.png');btn('R',(200,40,40),W,'track_recarm_on.png')
btn('I',G,W,'track_monitor_off.png');btn('I',(230,130,30),W,'track_monitor_on.png')
import glob,os
for x in glob.glob(D+'*_ol.png'): os.remove(x)
rt='''version 7.0
use_pngs 1
warnings all
tcp_showborders 0
tcp_heights 24 30 44 60
tcp_folderindent 0
clear tcp.*
set tcp.size [380 44 200 24]
custom tcp.custom.bg
set tcp.custom.bg [0 0 380 44 0 0 1 1]
set tcp.custom.bg.color ?track_selected [0 0 0 0 110 110 110 255] [0 0 0 0 83 83 83 255]
set tcp.trackidx [0 0 18 43 0 0 0 1]
set tcp.trackidx.color ?trackcolor_valid [255 255 255 255 trackcolor_r trackcolor_g trackcolor_b 255] [255 255 255 255 90 90 90 255]
set tcp.trackidx.font [2]
set tcp.trackidx.margin [0 0 0 0 0.5]
set tcp.label [100 3 140 18 0 0 1 0]
set tcp.label.color [235 235 235 255]
set tcp.label.font [3]
set tcp.label.margin [0 0 0 0 0]
set tcp.mute [100 23 20 16]
set tcp.solo [120 23 20 16]
set tcp.recarm [144 23 20 16]
set tcp.recmon [164 23 20 16]
custom tcp.custom.trough '' 0 '' 'logic_trough'
set tcp.custom.trough [238 24 100 14 1 0 1 0]
set tcp.meter [244 27 88 8 1 0 1 0]
set tcp.meter.vu.div [1]
set tcp.volume [238 23 100 16 1 0 1 0]
set tcp.volume.fadermode [-1]
set tcp.pan [348 13 22 22 1 0 1 0]
set tcp.pan.fadermode [1]
front tcp.volume
'''
src=open(D+'rtconfig.txt',errors='ignore').read()
open(D+'rtconfig.txt','w').write(rt)
t=open(S+'/t7/Default_7.0_unpacked.ReaperTheme',errors='ignore').read()
def col(r,g,b):return r|g<<8|b<<16
for a,v in {'ui_img':'LogicProto','col_arrangebg':col(48,48,48),'col_tr1_bg':col(48,48,48),'col_tr2_bg':col(48,48,48),'col_tracklistbg':col(83,83,83)}.items(): t=re.sub(rf'(?m)^{a}=.*$',f'{a}={v}',t)
open(T+'/LogicProto.ReaperTheme','w').write(t)

# ---- second iteration (needs an argument: tinttcp value, 298 used) ----
Image.new('RGBA',(8,8),(0,0,0,0)).save(D+'meter_bg_h.png')
Image.new('RGBA',(8,8),(0,0,0,0)).save(D+'meter_ol_h.png')
nine(aa(24,40,lambda d,k:d.rounded_rectangle((0,0,24*k-1,40*k-1),6*k,fill=(16,19,26,255))),8,8,8,8).save(D+'logic_lcd.png')
def slot(c,a=255):
    return aa(60,18,lambda d,k:d.rounded_rectangle((2*k,k,58*k,17*k),4*k,fill=c+(a,)))
def stack3(c,n):
    o=Image.new('RGBA',(60,54),(0,0,0,0))
    for i in range(3): o.paste(slot(tuple(min(255,x+10*i) for x in c)),(0,18*i))
    o.save(D+n)
stack3((0,99,186),'mcp_fxlist_norm.png');stack3((70,70,72),'mcp_fxlist_byp.png');stack3((40,40,42),'mcp_fxlist_empty.png')
x=open(D+'rtconfig.txt').read().replace('tcp_showborders 0','tcp_showborders 0\ntinttcp TINT\npeaksedges 0')
x=x.replace('set tcp.label.color [235 235 235 255]','set tcp.label.color [235 235 235 255 0 0 0 0]')
x+='''
set tcp.meter.scale.color.lit.top [0 0 0 0 0 0 0 0]
set tcp.meter.scale.color.lit.bottom [0 0 0 0 0 0 0 0]
set tcp.meter.scale.color.unlit.top [0 0 0 0 0 0 0 0]
set tcp.meter.scale.color.unlit.bottom [0 0 0 0 0 0 0 0]
set tcp.meter.readout.color [0 0 0 0 0 0 0 0]
front tcp.custom.trough tcp.meter tcp.volume
clear trans.*
set trans.size [1000 54]
set trans.size.dockedheight [54]
set trans.size.minmax [600 54 4000 54]
custom trans.custom.bg
set trans.custom.bg [0 0 w h]
set trans.custom.bg.color [0 0 0 0 166 166 166 255]
set mid - * 0.5 [w w w w] [170 170 170 170]
set trans.rew + [mid{0}] [-200 12 28 30]
set trans.fwd + [mid{0}] [-172 12 28 30]
set trans.stop + [mid{0}] [-144 12 28 30]
set trans.play + [mid{0}] [-116 12 32 30]
set trans.rec + [mid{0}] [-84 12 30 30]
set trans.repeat + [mid{0}] [-54 12 28 30]
custom trans.custom.lcd '' 0 '' 'logic_lcd'
set trans.custom.lcd + [mid{0}] [0 5 340 44]
set trans.status + [mid{0}] [10 8 190 38]
set trans.status.color [225 235 245 255 16 19 26 255]
set trans.bpm.edit + [mid{0}] [205 9 60 18]
set trans.bpm.edit.color [225 235 245 255 16 19 26 255]
set trans.bpm.edit.font [3]
custom trans.custom.tempolbl 'TEMPO' 0 '' ''
set trans.custom.tempolbl + [mid{0}] [205 30 60 12]
set trans.custom.tempolbl.color [120 130 145 255 0 0 0 0]
set trans.custom.tempolbl.font [1]
set trans.custom.tempolbl.margin [0 0 0 0 0.5]
set trans.curtimesig + [mid{0}] [275 9 55 18]
set trans.curtimesig.color [225 235 245 255 16 19 26 255]
set trans.curtimesig.font [3]
custom trans.custom.metro '1234' 40364 'Metronome' ''
set trans.custom.metro + [mid{0}] [360 14 44 26]
set trans.custom.metro.color [255 255 255 255 150 60 200 255]
set trans.custom.metro.margin [0 0 0 0 0.5]
front trans.custom.lcd trans.status trans.bpm.edit trans.curtimesig trans.custom.tempolbl trans.custom.metro
'''
open(D+'rtconfig.txt','w').write(x.replace('TINT',sys.argv[1]))
