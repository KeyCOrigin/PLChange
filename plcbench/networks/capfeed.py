"""A typed four-call local projection from the supplementary Schlenker regression."""
from itertools import product
import re

from ..core.data import ROOT,sha
from ..audit.common import jsonl
from .intake import git_id

BASE = ROOT/"evidence/135-source"
REV = "a75450ee3cb338c98537bac8d350d65a2d875f94"
PIN = (("02_DB_Global.scl","b44c11145346ce9295faa0486b5a9d695480c4c9"),
       ("11_FB_Application.scl","171f5a6fc91dd41a2bbab2954987b6292ddb43e5"),
       ("10O_FB_OpenPoints.scl","37628623003f260b247af76f748f984cb2d0f1d1"))
DEFAULTS = {508:1000,509:1000,512:0,513:3000}


def verify(cache,out):
    notes,parts = [],[]
    for name,blob in PIN:
        raw = (cache/blob).read_bytes()
        if git_id(raw)!=blob:
            raise ValueError("Changed source")
        notes.append(dict(path="REV12/PLC_Sources/"+name,revision=REV,blob=blob,digest=sha(raw)))
        parts.append([re.sub(r"\s+","",s.lower()) for s in raw.decode("utf-8-sig").splitlines()])
    db,app,fb = parts
    for i,suffix in enumerate(("delaytostart","delaytostop","nopulsetimeout")):
        name = "capdistributor"+suffix
        if (db[75+i]!=f"par.{name}:=t#{(1,1,3)[i]}s;" or
                app[1511+i]!=f'{name}:="db_global".par.{name},' or name not in "".join(fb[507:514])):
            raise ValueError("Parameter flow changed")
    if not all(token in "".join(fb[498:514]) for token in
               ("caprawDemand:=productionactive".lower(),"andnoto.capsystem.notcommissioned",
                "capstartdelay(in:=caprawdemand","capstopdelay(in:=capstartdelay.q",
                "cappulseedge(clk:=capdistributorpulseandcapdistributorpulsevalid)",
                "capnopulsetimer(in:=capstopdelay.qandcapdistributorpulsevalidandnotcappulseedge.q")):
        raise ValueError("Source selection drift")
    jsonl(out/"bindings.jsonl",notes)
    return dict(defaults_ms=[1000,1000,3000],calls=[508,509,512,513])


def circuit(mode="gated",timeout=3000):
    if mode not in ("gated","loose"):
        raise ValueError("Unknown network")
    req,valid,pulse = [["port",i] for i in range(3)]
    q = [["q",i] for i in range(3)]
    demand = ["and",req,valid] if mode=="gated" else req
    return dict(ports=3,blocks=[["ton",1000,demand],["tof",1000,q[0]],
                                ["r_trig",0,["and",pulse,valid]],
                                ["ton",timeout,["and",["and",q[1],valid],["not",q[2]]]]])


def jobs():
    for dt,enable,valid,pattern in product((20,125,167,200,249,250,251,300,333,334,499,500,501,600,999,1000,1001),
                                            ("ready","drop","off"),("high","loss","low"),
                                            ("none","held","rise","fall")):
        words = []
        for j in range(16):
            req = enable=="ready" or enable=="drop" and j<7
            v = valid=="high" or valid=="loss" and not 6<=j<=9
            pulse = pattern=="held" or pattern=="rise" and j>=6 or pattern=="fall" and j<9
            words.append(int(req)+2*v+4*pulse)
        yield dict(probe=f"{dt}-{enable}-{valid}-{pattern}",times=[i*dt for i in range(16)],cut=8,signals=words)
