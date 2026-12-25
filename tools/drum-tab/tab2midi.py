#!/usr/bin/env python3
# Usage: python3 tab2midi.py song.txt song-new.mid [bpm]
# A 'Tempo 126' line changes the tempo from the next bar. [bpm] applies only before the first one.
import os, sys, mido
NOTE={'CC':49,'RD':51,'HH':42,'T1':48,'T2':45,'FT':41,'SD':38,'BD':36}
src,out=sys.argv[1],sys.argv[2]; bpm=float(sys.argv[3]) if len(sys.argv)>3 else 120
if os.path.exists(out): sys.exit(f'{out} already exists; pick a new name')
tpb=480; step=tpb//4
blocks=[[]]; marks={}  # block index -> tempo
for line in open(src):
    w=line.split()
    if len(w)==2 and w[0].lower()=='tempo':
        if blocks[-1]: blocks.append([])
        marks[len(blocks)-1]=float(w[1])
    elif line[:2] in NOTE and line[2:4]==' |': blocks[-1].append((line[:2],line.rstrip()[4:].rstrip('|').split('|')))
    elif blocks[-1]: blocks.append([])
ev=[]; t=0; sig=None
if 0 not in marks: ev.append((0,0,mido.MetaMessage('set_tempo',tempo=mido.bpm2tempo(bpm))))
for k,b in enumerate(blocks):
    if k in marks: ev.append((t,0,mido.MetaMessage('set_tempo',tempo=mido.bpm2tempo(marks[k]))))
    if not b: continue
    for i in range(len(b[0][1])):
        lens={len(bars[i]) for _,bars in b}
        if len(lens)!=1: sys.exit(f'Uneven bar lengths in block starting {b[0]}')
        n=lens.pop()
        s=(n//4,4) if n%4==0 else (n//2,8) if n%2==0 else (n,16)
        if s!=sig: ev.append((t,0,mido.MetaMessage('time_signature',numerator=s[0],denominator=s[1]))); sig=s
        for row,bars in b:
            for j,c in enumerate(bars[i]):
                if c=='-': continue
                note=46 if row=='HH' and c=='O' else NOTE[row]
                on=t+j*step
                ev.append((on,2,mido.Message('note_on',channel=9,note=note,velocity=100)))
                ev.append((on+step,1,mido.Message('note_off',channel=9,note=note)))
        t+=n*step
if not any(e[1]==2 for e in ev): sys.exit('No drum hits found. Rows look like  SD |----o-------|  (space before the bar).')
m=mido.MidiFile(ticks_per_beat=tpb); tr=mido.MidiTrack(); m.tracks.append(tr)
last=0
for at,_,msg in sorted(ev,key=lambda e:e[:2]):
    tr.append(msg.copy(time=at-last)); last=at
m.save(out)
