import unittest
from plcbench.verification.reset_history import minimum


class History(unittest.TestCase):
    def test_counterexample(self):
        answer = minimum(["0000000000333222"], ["0000032200333222","0000032203333222"], 8)
        self.assertEqual(answer["clean"]["required_scans"], 1)
        self.assertIn("q1@7", answer["clean"]["single_extra_bits"])
        self.assertEqual(answer["one_error"]["required_scans"], 3)
        self.assertEqual(answer["one_error"]["single_extra_bits"], [])

    def test_cannot_separate(self):
        result = minimum(["012"], ["012"], 2)
        self.assertIsNone(result["clean"]["required_scans"])
        self.assertIsNone(result["one_error"]["required_scans"])
        with self.assertRaises(ValueError):
            minimum(["12"], ["24"], 1)
