import unittest

from plcbench.probes.cases import cases
from plcbench.probes.diagnose import VIEWS, direct, target
from plcbench.probes.score import truth


class DirectReadout(unittest.TestCase):
    def test_question_polarities_and_component_targets(self):
        for row in cases():
            if row["split"] != "prospective":
                continue
            proof = truth(row)
            cv, m, _ = proof["before"]
            for v in VIEWS:
                positive = direct(row, v, False)
                negative = direct(row, v, True)
                self.assertNotEqual(positive, negative)
                self.assertNotIn(row["id"], positive)
                if v in "Mm":
                    self.assertEqual(target(row, proof, v) == "risk", not m)
                elif v in "Cc":
                    self.assertEqual(target(row, proof, v) == "risk",
                                     cv < row["PV"] if row["block"] == "CTU" else cv > 0)
                else:
                    self.assertEqual(target(row, proof, v), proof["label"])
            self.assertIn("Complete input history", direct(row, "C", False))
            self.assertIn("State after history", direct(row, "c", False))
