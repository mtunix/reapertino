#!/usr/bin/env python3
"""Flex Pitch in the project (scripts/reapertino_pitch_region.lua): the notes of a self-made voice are changed, then the region is cut, moved, stretched. At the place of each note the
effect must still get the right shift.
  python3 tests/test_pitch_region.py write     what is written, undone, removed; locked, frozen, MIDI, several rounds of a loop, transposed, faster
  python3 tests/test_pitch_region.py later     cut, trimmed and split afterwards, saved and opened again; Flex Time before and after it; notes as MIDI"""
import math,struct,sys,wave
from common import *
PART=(sys.argv+['write'])[1]
NOTES=[(.3,.8,57.3),(.8,1.3,59.8),(1.3,1.7,61.2),(2.0,2.6,64.35),(2.6,3.1,62.0),(3.4,3.9,57.7)]          # from, to, pitch in MIDI notes: with pauses at 1.7 and 3.1
DUR=4.2
def voice(path,notes=NOTES,dur=DUR,sr=44100):
    """a buzz with two formants, glides of 40 ms between notes that touch"""
    n=int(dur*sr);out=[0.0]*n;ph=0.0
    for i in range(n):
        t=i/sr;q=next((x for x in notes if x[0]<=t<x[1]),None)
        if not q: ph=0;continue
        p=q[2]
        for a in notes:
            if abs(a[1]-q[0])<1e-9 and t-q[0]<.04: p=a[2]+(q[2]-a[2])*(t-q[0])/.04
        f=440*2**((p-69)/12);ph+=2*math.pi*f/sr;e=min(1,(t-q[0])/.02 if not any(abs(a[1]-q[0])<1e-9 for a in notes) else 1,(q[1]-t)/.02 if not any(abs(a[0]-q[1])<1e-9 for a in notes) else 1)
        out[i]=.12*e*sum(math.sin(k*ph)*(1/k+.6*math.exp(-((k*f-650)/180)**2)+.3*math.exp(-((k*f-1200)/220)**2)) for k in range(1,12))
    w=wave.open(path,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr);w.writeframes(b''.join(struct.pack('<h',int(max(-1,min(1,x))*32000)) for x in out));w.close();return path
LUA='''local r=reaper local S=r.GetResourcePath().."/%s/" local F=dofile(S.."reapertino_flex_engine.lua") local E=dofile(S.."reapertino_pitch_engine.lua") local ear=dofile(S.."reapertino_pitch_ear.lua") local R=dofile(S.."reapertino_pitch_region.lua")(E,F)
local function I(i) return r.GetMediaItem(0,i-1) end local function K(i) return r.GetActiveTake(I(i)) end local floor,abs=math.floor,math.abs
local function step(name,fn) r.Undo_BeginBlock2(0) local a,b=fn() r.Undo_EndBlock2(0,name,a==false and 0 or 4) return a,b end
local function load(i) local d,why=R.read(I(i)) if not d then return nil,why end local j=ear.job(d.src) while not j.done and not j.fault do j:step(1) end local l={} for k,n in ipairs(j.notes) do l[k]={a=n.s0,b=n.s1,p=n.p+d.tune} end
 d.track=R.track(d,j.track) d.notes=d.notes and E.merge(d.notes,l) or l return d end
local function write(d,name) return step(name or "pitch",function() return R.write(d,E.curve(d.track,d.notes,d.set),d.track) end) end
-- the shift that arrives in the middle of each note, of all regions: "57>58.00" the pitch that is heard there
local function heard() local o={} for i=1,r.CountMediaItems(0) do local tk=K(i) if tk and not r.TakeIsMIDI(tk) then local d=load(i) local e=r.TakeFX_GetCount(tk)>0 and r.TakeFX_GetEnvelope(tk,0,0,false) local en=r.TakeFX_GetCount(tk)>0 and r.TakeFX_GetEnabled(tk,0)
 local l={} for _,s in ipairs{.55,1.05,1.5,2.3,2.85,3.65} do for _,o in ipairs(d.rounds) do local t=d.time(s+o) if t>d.pos and t<d.pos+d.len then local v=0 if e and en then _,v=r.Envelope_Evaluate(e,(t-d.pos)*d.rate,0,0) end
  local p for _,n in ipairs(d.notes) do if n.a<=s and n.b>s then p=n.p end end l[#l+1]=string.format("%%.2f",(p or 0)+v) end end end o[#o+1]=table.concat(l," ") end end return table.concat(o," | ") end
'''%SCR_DIR
def new(r,more=''):
    f=voice(r.dir+'/voice.wav') if not os.path.exists(r.dir+'/voice.wav') else r.dir+'/voice.wav'
    return r.lua('local r=reaper while r.CountTracks(0)>0 do r.DeleteTrack(r.GetTrack(0,0)) end r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[%s]])) r.SetMediaItemInfo_Value(it,"D_POSITION",1) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.2) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",0) %s r.SetMediaItemSelected(it,true) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"base",-1,-1)'%(f,more))
def near(a,b,e=.08):
    a=[[float(x) for x in q.split()] for q in a.split('|')];b=[[float(x) for x in q.split()] for q in b.split('|')];return len(a)==len(b) and all(len(p)==len(q) and all(abs(x-y)<=e for x,y in zip(p,q)) for p,q in zip(a,b))
SUNG='57.30 59.80 61.20 64.35 62.00 57.70';RIGHT='57 60 61 64 62 58'
def write(T,r):
    g=lambda c:r.lua(LUA+c,60);ok=lambda what,v,w,e=.08:T.check(what,near(v,w,e),v)
    new(r);v=g('local d=load(1) return #d.notes.." "..heard()');T.check('six notes, as sung',v[:2]=='6 ' and near(v[2:],SUNG),v)
    FX='r.TakeFX_GetCount(K(1)).." "..tostring(select(2,r.GetSetMediaItemTakeInfo_String(K(1),"P_EXT:reapertino_pitch","",false))~="")'
    v=g('local d=load(1) local ok,why=write(d) return tostring(ok).." "..tostring(why).." "..'+FX);T.check('nothing to correct: no effect',v=='true nil 0 true',v)
    ok('all corrected',g('local d=load(1) d.set.correct=100 write(d) return heard()'),RIGHT)
    ok('half corrected',g('local d=load(1) d.set.correct=50 write(d) return heard()'),'57.15 59.9 61.1 64.18 62 57.85')
    v=g('return r.Undo_CanUndo2(0).." "..'+FX);T.check('one effect, one undo step',v=='pitch 1 true',v)
    ok('undone',g('r.Undo_DoUndo2(0) return heard()'),RIGHT);ok('and all of it',g('r.Undo_DoUndo2(0) r.Undo_DoUndo2(0) return heard()'),SUNG);v=g('return '+FX);T.check('nothing left after Undo',v=='0 false',v)
    ok('one note by hand, its neighbours stay',g('local d=load(1) d.notes[2].to=62 write(d) return heard()'),'57.3 62 61.2 64.35 62 57.7')
    v=g('local d=load(1) d.changed=not R.same(d,E.curve(d.track,d.notes,d.set)) local a=d.changed local e=r.TakeFX_GetEnvelope(K(1),0,0,false) r.DeleteEnvelopePointRange(e,.9,1.2) r.InsertEnvelopePoint(e,1.05,-3,0,0,false,false) return tostring(a).." "..tostring(R.same(d,E.curve(d.track,d.notes,d.set)))');T.check('it sees that somebody drew in the envelope',v=='false false',v)
    v=g('local d=load(1) local ok=step("off",function() return R.clear(d) end) return tostring(ok).." "..'+FX);T.check('removed',v=='true 0 false',v);ok('as sung again',g('return heard()'),SUNG)
    new(r,'r.SetMediaItemTakeInfo_Value(k,"D_PLAYRATE",1.25) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.2/1.25)');ok('faster, the pitch kept',g('local d=load(1) d.set.correct=100 write(d) return heard()'),RIGHT)
    new(r,'r.SetMediaItemTakeInfo_Value(k,"D_PITCH",2.4)');ok('transposed: corrected to what is heard',g('local d=load(1) d.set.correct=100 write(d) return heard()'),'60 62 64 67 64 60')
    ok('and transposed again: the correction stays the same',g('r.SetMediaItemTakeInfo_Value(K(1),"D_PITCH",0) return heard()'),'57.6 59.6 61.6 64.6 61.6 57.6')
    new(r,'r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(it,"D_LENGTH",10)');v=g('local d=load(1) d.notes[1].to=60 write(d) return heard()').split();T.check('a loop: the note is moved in every round',v[:3]==['60.00']*3 and len(v)==15,v)
    for what,code,say in(('locked','r.SetMediaItemInfo_Value(I(1),"C_LOCK",1)','This region is locked. Unlock it first.'),('gone','r.DeleteTrackMediaItem(r.GetTrack(0,0),I(1))','The region is not there any more.')):
        new(r);v=g('local d=load(1) d.set.correct=100 '+code+' local ok,why=write(d) return tostring(ok).." "..tostring(why)');T.check(what,v=='false '+say,v)
def later(T,r):
    g=lambda c:r.lua(LUA+c,60);ok=lambda what,v,w,e=.08:T.check(what,near(v,w,e),v);do='local d=load(1) d.set.correct=100 write(d) '
    new(r);ok('split',g(do+'r.SplitMediaItem(I(1),3.1) return heard()'),'57 60 61 | 64 62 58')
    ok('the second half goes on by itself',g('local d=load(2) d.notes[4].to=66 write(d) return heard()'),'57 60 61 | 66 62 58');v=g('local o="" for i=1,2 do local d=load(i) o=o..tostring(R.same(d,E.curve(d.track,d.notes,d.set))).." " end return o');T.check('both are what the panel shows',v=='true true ',v)
    new(r);ok('left edge trimmed with the mouse',g(do+'r.SetEditCurPos(2.0,false,false) r.SelectAllMediaItems(0,true) r.Main_OnCommand(41305,0) return heard()'),'60 61 64 62 58');v=g('local d=load(1) return tostring(R.same(d,E.curve(d.track,d.notes,d.set)))');T.check('the panel agrees',v=='true',v)
    ok('pulled out again',g('r.SetEditCurPos(1.0,false,false) r.Main_OnCommand(41305,0) return heard()'),RIGHT)
    new(r);ok('moved',g(do+'r.SetMediaItemInfo_Value(I(1),"D_POSITION",7.3) return heard()'),RIGHT)
    v=g('local d=load(1) r.SetMediaItemTakeInfo_Value(K(1),"D_STARTOFFS",.4) local d=load(1) return tostring(R.same(d,E.curve(d.track,d.notes,d.set)))');T.check('slipped by somebody: it is noticed',v=='false',v)
    ok('and Update brings it right',g('local d=load(1) write(d) return heard()'),RIGHT)
    # Flex Time: markers move the notes, the shifts go along
    mark='r.SetTakeStretchMarker(K(1),-1,0,0) r.SetTakeStretchMarker(K(1),-1,1.1,.8) r.SetTakeStretchMarker(K(1),-1,1.5,1.3) r.SetTakeStretchMarker(K(1),-1,2.4,2.0) r.SetTakeStretchMarker(K(1),-1,4.2,4.2) '
    new(r);ok('on a stretched region',g(mark+do+'return heard()'),RIGHT)
    new(r);ok('stretched afterwards',g(do+'local b=R.before{I(1)} '+mark+'R.follow(b) return heard()'),RIGHT)
    v=g('local d=load(1) return tostring(R.same(d,E.curve(d.track,d.notes,d.set)))');T.check('the panel agrees after that',v=='true',v)
    new(r);p=r.dir+'/saved.rpp';ok('saved and opened again',g(do+f'r.Main_SaveProjectEx(0,[[{p}]],0) r.Main_openProject("noprompt:"..[[{p}]]) return heard()'),RIGHT)
    new(r);v=g(do+'local ok=step("midi",function() return R.midi(d,d.notes,d.track) end) local tk=r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,1),0)) local o={} local _,n=r.MIDI_CountEvts(tk) for i=0,n-1 do local _,_,_,a,b,_,p,v=r.MIDI_GetNote(tk,i) o[#o+1]=string.format("%d %.2f",p,r.MIDI_GetProjTimeFromPPQPos(tk,a)) end return table.concat(o," ")').split()
    T.check('notes as MIDI, where they are heard',v[::2]==['57','60','61','64','62','58'] and all(abs(float(a)-1-q[0])<.06 for a,q in zip(v[1::2],NOTES)),v)
if __name__=='__main__':
    T=Report('pitch region '+PART)
    with installed() as r: {'write':write,'later':later}[PART](T,r)
    sys.exit(T.end())
