import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch as replace

from plcbench.deltas import CODES, directive, fields, patch
from plcbench.handoff import Handoff
from plcbench.repair_xml import inspect_action
from plcbench.timing import episode, verify
from plcbench.workspace import read, sha
from scripts.delta_study import samples, jobs
from scripts.format_stress import parse, request, query
from scripts.lexicon_study import CONDITIONS, prepare, normalize
from scripts.new_sources import OUT, select
from scripts.replay_handoff import simulate


class ResearchTests(unittest.TestCase):
    def test_named_strictness(self):
        for key in CODES:
            self.assertEqual(parse("fields-low", json.dumps(fields(key))), key)
        for wrong in ({"threshold":True}, {"level":False}, {"mode":"RR"}, {"carry":"1"}, {"extra":1}):
            self.assertIsNone(parse("fields-none",json.dumps(dict(fields("E511"),**wrong))))
        self.assertIsNone(parse("fields-none",'{"code":"R301"}'))

    def test_full_delta_vocabulary(self):
        for a in CODES:
            for b in CODES:
                self.assertEqual(patch(a,directive(a,b)), b)
        self.assertEqual(patch("R211","极性取反，等待延长20毫秒。"),"R301")

    def test_no_label_in_queries(self):
        self.assertEqual(len(jobs(samples())),96)
        for t,arm in jobs(samples()):
            self.assertEqual(set(t), {"id","text"})
            body = json.loads(request(arm,t["text"]))
            self.assertNotIn(t["id"],body["messages"][0]["content"])
            self.assertFalse(body["provider"]["allow_fallbacks"])
            self.assertTrue(body["reasoning"]["exclude"])
        self.assertEqual(normalize("从有电变成没电"),"从高电平变成低电平")

    def test_price_and_repeat_controls(self):
        for t in samples():
            for c in CONDITIONS:
                _,_,_,body=prepare(t,c)
                self.assertEqual(json.loads(body)["max_tokens"],c[2])
                self.assertLessEqual(len(body)+1024+3*c[2],10000)
                if c[0]=="raw" and c[2]==1024:
                    self.assertEqual(body,request("fields-"+c[1],t["text"]))

    def test_real_request_cache_key(self):
        with TemporaryDirectory() as temp, replace("scripts.intent_calls.CACHE",Path(temp)), \
             replace("scripts.format_stress.send",side_effect=lambda *args:dict(usd="0.0001")) as stub:
            item = dict(id="synthetic",text="test")
            a = query((item,"fields-low"))
            self.assertEqual(query((item,"fields-low")), a)
            b = query((item,"code-low"))
            self.assertNotEqual(a["request"],b["request"])
            self.assertEqual(sha(stub.call_args_list[0].args[1]), a["request"])
            self.assertEqual(stub.call_count,2)

    def test_handoff_charges_and_is_permanent(self):
        obs = dict(sites=[[0,False],[1,False]],width=2,paths=[[0,1]], versions=[[]],
                   turns_left=4,probes_left=4,writes_left=4,tests=[["00",1]],last="invalid_probe")
        select_action = Handoff(lambda _:self.fail("fallback released"))
        decision = select_action(obs)
        self.assertIsNone(inspect_action(decision,obs))
        self.assertIn("flip",decision)
        select_action(dict(obs,last="failed"))
        self.assertEqual(select_action.actors,["limit2","limit2"])

    def test_real_rejected_version_replay(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            t = next(t for t in select(root)["tasks.json"] if t["id"]=="04838af3410d6ff7")
            raw = (root/t["file"]).read_bytes()
            row = read(OUT/"runs/qwen-one-feedback/04838af3410d6ff7.json")
            case = simulate(raw,t,row,"first")
            self.assertEqual(case["actors"],["proposer"]*3+["limit2"])
            self.assertEqual([e["status"] for e in case["result"]["events"]],
                             ["tested","failed","duplicate_version","verified"])
            row["events"][1]["observation"]["tests"] = []
            with self.assertRaisesRegex(ValueError,"different history"):
                simulate(raw,t,row,"first")

    def test_counterexample_repair(self):
        self.assertTrue(verify("S210","S211",True)["ok"])
        r = episode("S211","S210",strategy="partition")
        self.assertTrue(r["passed"])
        self.assertEqual([e["proof"].get("trace") for e in r["events"]],["1|1","10|1",None])

    def test_reset_and_polarity(self):
        from plcbench.change_order import propose
        self.assertEqual(propose("S311","更新时清零。"),"S310")
        self.assertEqual(propose("S311","更新时不清零。"),"S311")
        self.assertEqual(propose("R510","每次从有电变成没电时算一次。"),"E500")
        self.assertEqual(propose("E200","从低电平转为高电平。"),"E210")
        self.assertEqual(propose("R301","门限改为5。","selective"),"R501")
        with self.assertRaisesRegex(ValueError,"No proposal reader"):
            propose("S200","通电时累计。","selective")
