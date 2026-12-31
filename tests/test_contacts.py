from io import BytesIO
import unittest
from zipfile import ZipFile

from plcbench.core.contacts import parse, reload_feed
from plcbench.core.data import ARCHIVE, sha


def contact_sample():
    with ZipFile(ARCHIVE) as archive:
        nested = archive.read("PLChange-Bench-v1/archive/PLChange-Exp4.zip")
    with ZipFile(BytesIO(nested)) as archive:
        raw = archive.read("PLChange/xml/FB0670.xml")
    return raw, {"ld": 0, "terminal": "24", "source": sha(raw), "target": [0, 1, 0, 0],
                 "id": "5e5d540d18f6cd28", "template": "5ec4a83da66ea8e2"}


class Contacts(unittest.TestCase):
    def test_locality_and_negation(self):
        raw, task = contact_sample()
        feed = reload_feed(raw, task)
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
