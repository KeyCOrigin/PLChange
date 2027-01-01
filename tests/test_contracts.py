import unittest
from plcbench.audit.exp254 import evaluate,parse


class Contracts(unittest.TestCase):
    def test_operations(self):
        self.assertEqual(evaluate(parse("min(x+1,5)"),{"x":5}),5)
        self.assertEqual(evaluate(parse("not b and x > 0"),{"x":1,"b":0}),1)
        self.assertRaises(ValueError,evaluate,parse("f(x)"),{"x":1})
        self.assertRaises(KeyError,evaluate,parse("missing"),{})
