import unittest
from plcbench.audit.exp208 import pair
from plcbench.networks.dispatch import compose,job


class Calendar(unittest.TestCase):
    def test_release(self):
        t=pair(10,20)
        self.assertEqual(job(t,4)["signals"],[3,1,3,1])
        self.assertEqual(job(t,4,word=1023)["signals"],[3,1,3,1])
        with self.assertRaises(ValueError):
            job(t,4,offsets={"@release2":1})

    def test_ties(self):
        with self.assertRaisesRegex(ValueError,"tied_priority"):
            list(compose(None,{},[dict(priority=2,us=1000)]*2))
