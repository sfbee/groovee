#!/usr/bin/env python3
# Usage: python3 midi2tab.py song.mid > song.txt
import sys, mido
ROWS=[('CC',(49,57,55,52)),('RD',(51,59,53)),('HH',(42,44,46)),('T1',(48,50)),('T2',(45,47)),('FT',(41,43)),('SD',(38,40,37)),('BD',(35,36))]
m=mido.MidiFile(sys.argv[1]); tpb=m.ticks_per_beat
hits=[]; sigs=[(0,4,4)]; tempos={}; other=set()
for tr in m.tracks:
    t=0
    for x in tr:
        t+=x.time
        if x.type=='time_signature': sigs.append((t,x.numerator,x.denominator))
        elif x.type=='set_tempo': tempos[t]=x.tempo
        elif x.type=='note_on' and x.velocity and x.channel==9: hits.append((t,x.note))
sigs.sort(key=lambda s:s[0])
step=tpb/4; grid={}
off=0
for t,n in hits:
    row=next((r for r,ns in ROWS if n in ns),None)
    if not row: other.add(n); continue
    s=round(t/step); off+=abs(t-s*step)>tpb/48
    ch='o' if row in('SD','BD','T1','T2','FT') else ('O' if n==46 else 'x')
    grid[row,s]=ch
if not grid: sys.exit('No drum notes found on MIDI channel 10.')
last=max(s for _,s in grid)
bars=[]; s=0; i=0
while s<=last:
    while i+1<len(sigs) and sigs[i+1][0]<=s*step: i+=1
    ln=sigs[i][1]*16//sigs[i][2]; bars.append((s,ln)); s+=ln
used=[r for r,_ in ROWS if any(k[0]==r for k in grid)]
# Bar index -> new tempo. MIDI's default is 120 BPM.
marks={}; current=None
for b,(start,n) in enumerate(bars):
    due=[t for t in tempos if t<(start+n)*step]
    bpm=round(mido.tempo2bpm(tempos[max(due)] if due else 500000),2)
    if any(start*step<t for t in due): print(f'warning: tempo change inside bar {b+1} moved to its start',file=sys.stderr)
    if bpm!=current: marks[b]=current=bpm
b=0
while b<len(bars):
    end=b+1
    while end<min(b+4,len(bars)) and end not in marks: end+=1
    if b in marks: print(f'Tempo {marks[b]:g}')
    print(f'Bar {b+1}')
    for r in used:
        print(r+' |'+''.join(''.join(grid.get((r,s+j),'-') for j in range(n))+'|' for s,n in bars[b:end]))
    print(); b=end
print(f'{off}/{len(hits)} hits moved to the nearest 16th; unmapped notes: {sorted(other) or "none"}',file=sys.stderr)
