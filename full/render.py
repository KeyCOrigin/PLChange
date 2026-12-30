from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'exp6a'))
from prepare import render as series
@lru_cache(None)
def font(n):
    return ImageFont.truetype('DejaVuSans.ttf',n)
def render(t):
    sides=[[r.split() for r in t[k].split(';')] for k in ('old','new')]
    if all(len(r)==2 for side in sides for r in side):return series(t)
    im=Image.new('RGB',(1344,224+112*max(sum(len(r)-1 for r in s) for s in sides)),'white')
    d=ImageDraw.Draw(im)
    ink='#13253c'
    def line(*args):d.line(args,fill=ink,width=4)
    def label(x,y,v,n=28,c=ink):d.text((x,y),v,font=font(n),fill=c,anchor='mm')
    label(672,42,'INPUTS    '+', '.join(t['I'])+'          |          OBSERVED OUTPUTS    '+', '.join(t['O']),30)
    for j,side in enumerate(sides):
        x=j*672
        d.rectangle((x+16,84,x+656,146),fill='#164266')
        label(x+336,114,['OLD','NEW'][j],31,'white')
        y=235
        for idx,(coil,*paths) in enumerate(side):
            assert 1<=len(paths)<=2
            label(x+42,y,str(idx+1),22)
            line(x+80,y,x+120,y)
            if len(paths)==2:
                for px in (120,455):line(x+px,y,x+px,y+112)
            for z,path in enumerate(paths):
                assert 1<=len(path)<=3
                a=x+120;b=y+112*z
                for h,v in enumerate(path):
                    p=x+180+h*108
                    line(a,b,p-14,b)
                    for w in (-14,14):line(p+w,b-22,p+w,b+22)
                    if v.islower():line(p-24,b+23,p+24,b-23)
                    label(p,b-46,v.upper());a=p+14
                line(a,b,x+455,b)
            line(x+455,y,x+528,y)
            d.ellipse((x+528,y-23,x+574,y+23),outline=ink,width=4)
            line(x+574,y,x+630,y)
            label(x+551,y-46,coil)
            y+=112*len(paths)
        for p in (80,630):line(x+p,175,x+p,y-72)
    return im
