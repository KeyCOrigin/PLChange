import unittest
from plcbench.verification.dispatch import dispatch


class Dispatch(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(dispatch()["planner"],"feedback")
        self.assertEqual(dispatch(fee=100)["planner"],"fixed")
        self.assertEqual(dispatch(fee=100,uses=10)["planner"],"feedback")
        token = dispatch()["action"]["test"]
        for word,period in (("00000000",334),("00000111",125)):
            self.assertEqual(dispatch([dict(test=token,bits=word)])["action"]["times"][1],period)

    def test_reject(self):
        self.assertEqual(dispatch(key="gated.invalid")["status"],"unresolved")
        with self.assertRaises(ValueError):
            dispatch([dict(test="wrong",bits="00000000")])
        with self.assertRaises(ValueError):
            dispatch([dict(test=dispatch()["action"]["test"],bits="x")])
        with self.assertRaises(ValueError):
            dispatch(uses=False)
