from copy import deepcopy
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from plcbench.agent.ldcheck import compare, passes_example
from plcbench.agent.openplc import Diagram, LD, Project


class OpenPLC(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name) / "project"

    def test_pinned_originals_match_independent_scans(self):
        for name, transitions in (("latch", 8), ("switches", 32), ("conveyor", 1040)):
            project = Project(name)
            graph = project.reopen(project.src)
            original = compare(name, graph, False)
            self.assertTrue(original["passed"])
            self.assertEqual(original["transitions"], transitions)
            ticket = compare(name, graph)
            self.assertFalse(ticket["passed"])
            self.assertFalse(passes_example(name, graph, ticket["counterexample"]))

    def test_latch_requires_memory_and_stop_dominates(self):
        graph = Project("latch").template
        state = (False,)
        for buttons, expected in [((True, False), True), ((False, False), True),
                                  ((True, True), False), ((False, False), False)]:
            state = graph.scan(state, buttons)
            self.assertEqual(state, (expected,))

    def test_openplc_write_scope_and_reopen(self):
        p = Project("latch")
        shutil.copytree(p.src, self.work)
        path = self.work / LD
        path.write_bytes(p.edit(p.template, next(p.actions(p.template))))
        self.assertNotEqual(path.read_bytes(), p.original)
        self.assertEqual(p.reopen(self.work).render(), path.read_bytes())
        self.assertEqual((p.src / LD).read_bytes(), p.original)
        path.write_bytes(p.original.replace(b'"comment": "', b'"comment": "added'))
        with self.assertRaises(ValueError):
            p.reopen(self.work)
        path.write_bytes(p.original)
        (self.work / "project.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            p.reopen(self.work)

    def test_reject_out_of_scope_contact_or_hidden_extra_file(self):
        p = Project("conveyor")
        shutil.copytree(p.src, self.work)
        with self.assertRaises(ValueError):
            p.edit(p.template, dict(site="r5n2", variant="negated"))
        (self.work / LD).write_bytes(p.original.replace(b'"variant": "default"',
                                                        b'"variant": "negated"', 1))
        with self.assertRaises(ValueError):
            p.reopen(self.work)
        (self.work / LD).write_bytes(p.original)
        (self.work / "extra").touch()
        with self.assertRaises(ValueError):
            p.reopen(self.work)

    def test_conveyor_edge_retain_reset_priority(self):
        g = Project("conveyor").template
        state = tuple(k == "FAULT_LATCHED" for k in g.state)
        for buttons, expected in [
            ((False, True, False, False), (False, True, False)),
            ((True, True, True, True), (False, True, True)),
            ((True, True, False, True), (False, True, False)),
            ((False, True, False, False), (False, True, False)),
            ((False, True, False, True), (False, False, True)),
            ((True, True, False, False), (True, False, False)),
            ((True, False, False, False), (False, False, False)),
        ]:
            state = g.scan(state, buttons)
            values = dict(zip(g.state, state))
            self.assertEqual(tuple(values[k] for k in ("MOTOR", "FAULT_LATCHED", "RESET_PULSE")),
                             expected)

    def test_reject_broken_wire_unbound_and_duplicate_json(self):
        original = Project("switches").template
        for change in ("wire", "name", "pin"):
            graph = deepcopy(original)
            rung = graph.body["rungs"][0]
            if change == "wire":
                rung["edges"].pop()
            elif change == "name":
                rung["nodes"][1]["data"]["variable"]["name"] = "Missing"
            else:
                rung["edges"][0]["sourceHandle"] = "invalid"
            with self.assertRaises(ValueError):
                Diagram(graph.render())
        with self.assertRaises(ValueError):
            Diagram(original.render().replace(b'"name": "main"', b'"name": "x", "name": "main"'))

    def test_can_pass_first_witness_but_fail_later(self):
        p = Project("switches")
        first = compare(p.name, p.template)["counterexample"]
        graph = Diagram(p.edit(p.template, list(p.actions(p.template))[1]))
        self.assertTrue(passes_example(p.name, graph, first))
        result = compare(p.name, graph)
        self.assertFalse(result["passed"])
        self.assertFalse(passes_example(p.name, graph, result["counterexample"]))
