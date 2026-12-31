import unittest

from tests.test_contacts import contact_sample
from plcbench.verification.corpus import certify, generate


class CorpusTests(unittest.TestCase):
    def test_hidden_targets_are_executable(self):
        raw, sample = contact_sample()
        failures = []
        tasks = list(generate(raw, failures))
        self.assertEqual(len(tasks), 10)
        self.assertFalse(failures)
        self.assertIn(sample, [item[0] for item in tasks])
        for task, feed, edits in tasks:
            self.assertNotEqual(certify(raw, task, feed, edits), task["source"])
            with self.assertRaises(ValueError):
                certify(raw + b" ", task, feed, edits)
