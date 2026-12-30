"""Render the frozen Exp6-A test split. No labels are loaded here."""
import json, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def render(t):
    sides = [t[k].split(';') for k in ('old', 'new')]
    height = max(448, 224 + 112 * max(map(len, sides)))
    im = Image.new('RGB', (1344, height), 'white')
    d = ImageDraw.Draw(im)
    def label(x,y,s,size=28,color='#13253c'):
        font = ImageFont.truetype('DejaVuSans.ttf',size)
        d.text((x,y),s,fill=color,font=font,anchor='mm')
    def line(*coords):
        d.line(coords,fill='#13253c',width=4)
    label(672,42,'INPUTS    '+', '.join(t['I'])+'          |          OBSERVED OUTPUTS    '+', '.join(t['O']),30)
    for side,lines in enumerate(sides):
        start=672*side
        d.rectangle((start+16,84,start+656,146),fill='#164266')
        label(start+336,114,['OLD','NEW'][side],31,'white')
        left,right=start+80,start+630
        for x in (left,right):
            line(x,175,x,275+112*(len(lines)-1))
        for i,r in enumerate(lines):
            assert re.fullmatch('[A-Z] [A-Za-z]{1,3}',r),r
            out,path=r.split()
            y=235+112*i
            label(start+42,y,str(i+1),22)
            # Series contacts. The diagonal bar denotes a normally closed contact.
            pos=left
            for j,v in enumerate(path):
                x=start+155+123*j
                line(pos,y,x-14,y)
                for a in (-14,14):
                    line(x+a,y-22,x+a,y+22)
                if v.islower():
                    line(x-24,y+23,x+24,y-23)
                label(x,y-46,v.upper())
                pos=x+14
            x=start+551
            line(pos,y,x-23,y)
            line(x+23,y,right,y)
            d.ellipse((x-23,y-23,x+23,y+23),outline='#13253c',width=4)
            label(x,y-46,out)
    return im

if __name__=='__main__':
    Path('images').mkdir(exist_ok=True)
    tasks=list(map(json.loads,open('data/test.jsonl')))
    assert len(tasks)==len({t['id'] for t in tasks})==80
    for t in tasks:
        render(t).save('images/'+t['id']+'.png')
    print('Rendered',len(tasks),'pairs')
