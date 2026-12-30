import unittest

from plcbench.slices import parse, reload_feed
from plcbench.workspace import read
from scripts.build_feeds import DATA, OUT, check, load


class SlicesTest(unittest.TestCase):
    def test_rebuild(self):
        stats = check()
        self.assertGreaterEqual(stats["kept"], 100)
        self.assertFalse(set(stats["by_repository"]) & set(read(OUT / "reserve.json")))

    def test_locality_and_negation(self):
        task = read(OUT / "tasks.json")[0]
        raw, feed = load(task)
        mutated = feed.render(raw, [0])
        after = reload_feed(mutated, task)
        self.assertNotEqual(after.sites, feed.sites)
        self.assertEqual(after.render(mutated, [0]), raw)
        for edit in [[0, 0], [-1], [True], ["0"], [len(feed.sites)]]:
            with self.assertRaises(ValueError):
                feed.render(raw, edit)
        self.assertEqual([after.path_value(v) for v in after.vectors()],
                         [after.wires(v) for v in after.vectors()])

    def test_entity_rejected(self):
        with self.assertRaises(ValueError):
            parse(b'<!DOCTYPE project [<!ENTITY example "X">]><project/>')
