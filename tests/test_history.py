import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from plcbench.active_history import Verifier,execute
from plcbench.delegate import problem, run, tests as stimuli
from plcbench.history import scan, mutate, reread, simulate, inputs
from plcbench.workspace import read,sha
from scripts.history_demo import catalog_rows, export, find, reference
from scripts.history_intake import load_pair
from scripts.history_resolution import representative
from scripts.history_run import decode,note


def xml(body):
    return ('<?xml version="1.0"?><TcPlcObject><POU><Implementation><ST><![CDATA[\r\n'
            +body+'\r\n]]></ST></Implementation></POU></TcPlcObject>').encode()


class HistoricalLoop(unittest.TestCase):
    def test_scope_guard(self):
        self.assertEqual(scan(xml("// IF bReady THEN\r\n(*\r\nbX := TRUE;\r\n*)")),())
        with self.assertRaises(ValueError):
            scan(b'<!DOCTYPE x><TcPlcObject/>')
        self.assertEqual(scan(xml('x := runThing(TRUE);')),())

    def test_whole_file_roundtrip(self):
        old = xml("IF bReady AND NOT bFull THEN\r\nEND_IF;")
        a, = scan(old)
        val = "bReady OR NOT bFull"
        actual = mutate(old,a,val)
        self.assertEqual(actual,old.replace(b" AND ",b" OR "))
        self.assertEqual(reread(old,actual,[a],(0,val)),((1,0,1,1),))
        with self.assertRaises(ValueError):
            reread(old,actual.replace(b"END_IF;",b"END_IF; //extra"),[a],(0,val))
        with self.assertRaises(ValueError):
            mutate(old,a,"TRUE; other := TRUE")

    def test_st_domains(self):
        self.assertEqual([simulate("R_TRIG","edge",t) for t in inputs("R_TRIG","edge")],[0,1,0,0])
        self.assertEqual(simulate("F_TRIG","edge","10"),1)
        self.assertEqual(simulate("a OR b AND NOT c","bool","011"),0)
        self.assertEqual(simulate("a >= b","compare",(3,3)),1)
        self.assertEqual(simulate("T#1m","time",59999),0)
        self.assertEqual(simulate("T#60s","time",60000),1)

    def test_reachability_and_no_implicit_extra_targets(self):
        old = xml("IF bHit THEN\r\nEND_IF;\r\nbOut := TRUE;")
        changed = old.replace(b"TRUE",b"FALSE")
        sites,goal = reference(old,changed,"bool",0)
        p = problem(sites,"")
        self.assertIn(goal,p.tables)
        with self.assertRaises(ValueError):
            reference(old,changed.replace(b"IF bHit",b"IF NOT bHit"),"bool",0)
        with self.assertRaises(ValueError):
            reference(old,old,"bool",0)

    def test_oracle_cannot_accept_an_incomplete_plan(self):
        v=Verifier(((1,0),))
        with self.assertRaises(ValueError):
            v.check(((1,0),),[(0,0)])
        with self.assertRaises(ValueError):
            v.check(((1,0),),[(0,1),(0,1)])
        self.assertEqual(v.check(((1,1),),[(0,1),(0,0)]),((0,1),0,1))

    def test_first_request_cannot_see_target(self):
        old = xml("waitTime : TIME := T#10s;")
        p=problem(list(scan(old)),"increase wait")
        history=[]
        def ask(view):
            history.append(json.loads(json.dumps(view)))  # Snapshot at dispatch, before later feedback.
            return {"probe":0},"mock"
        for target in (p.tables[0],p.tables[-1]):
            trial = run(old,p,target,"reader",ask)
            self.assertEqual(trial["events"][0]["status"],"invalid")
            self.assertLessEqual(len(trial["events"]),5)
            self.assertLessEqual(trial["writes"],3)
        self.assertEqual(history[0],history[1])
        self.assertEqual(history[0]["probes"],[])
        self.assertNotIn("target",json.dumps(history))

    def test_probe_selection_and_order(self):
        old = xml("timer(PT:= T#3s);")
        p = problem(list(scan(old)),"")
        remaining = tuple(range(len(p.tables)))
        a,b = stimuli(p,remaining)[0]
        self.assertEqual({t[a][b] for t in p.tables},{0,1})
        order = representative(p)
        self.assertCountEqual(order(remaining,0,"compact"),order(remaining,0,"forward"))
        v = execute(old,p,Verifier(p.tables[-1]),order,"compact")
        self.assertEqual(v["status"],"verified")

    def test_schema_and_archive(self):
        self.assertEqual(decode('{"edit":false}'),{})
        self.assertEqual(decode('{"probe":-1}'),{})
        self.assertEqual(decode('{"edit":0,"probe":1}'),{})
        self.assertEqual(decode('{"edit":4}'),{"edit":4})
        rows = list(catalog_rows())
        self.assertEqual(len({t["commit"] for _,t in rows}),22)
        for split,t in rows:
            old,sites,goal = load_pair(split,t)
            p = problem(sites,note(t))
            self.assertIn(goal,p.tables)
            self.assertEqual(sha(old),t["old"])

    def test_transfer_exports_use_the_frozen_verifier(self):
        with TemporaryDirectory() as temp:
            for split,t in catalog_rows():
                if split!="next":
                    continue
                for method in ("rule","compact","reader","selective"):
                    d=Path(temp)/t["id"]/method
                    d.parent.mkdir(exist_ok=True)
                    trace=export(t["id"],method,d)
                    self.assertEqual(trace["mode"],"forward" if method=="rule" else "compact")
                    self.assertIn("plan",trace["events"][-1])
                    self.assertEqual(trace["status"],"verified")

    def test_failed_and_repaired_exports(self):
        with TemporaryDirectory() as temp:
            d=Path(temp)
            bad=export("ce972","agent",d/"bad")
            good=export("ce972","compact",d/"good")
            self.assertEqual((bad["status"],good["status"]),("budget","verified"))
            self.assertEqual((d/"bad/v0.xml").read_bytes(),(d/"good/v0.xml").read_bytes())
            with self.assertRaises(FileExistsError):
                export("ce972","agent",d/"bad")
            replay=export("233cd","agent",d/"timer")
            self.assertEqual([e["status"] for e in replay["events"]],["failed","tested","verified"])
            self.assertEqual(replay["events"][-1]["value"],"T#5000ms")
            self.assertEqual(read(d/"timer/summary.json")["replayed"]["calls"],3)
            with self.assertRaises(ValueError):
                find("")
