from itertools import product
from random import Random
import unittest

from plcbench.verification.strategy import build, encode_options, optimize, recommend, validate, interactive


class Strategy(unittest.TestCase):
    def test_against_all_subsets(self):
        rng = Random(119)
        for _ in range(36):
            jobs, outcomes, bank = {}, {}, {}
            # Only the first two scans have varying internal bits. All other internal
            # bits are constant across all hypotheses and cannot separate a pair.
            for tag in "abc":
                paths = [["0"*8+"".join(str(rng.randrange(8) if i<2 else 4*rng.randrange(2))
                                         for i in range(8)) for _ in range(4)] for _ in range(2)]
                bank[tag] = dict(paths=paths, signals=[], times=[])
                for selected in product((0, 1), repeat=4):
                    bits = sum(v << j for v, j in zip(selected, (0, 1, 8, 9)))
                    name = f"{tag}:{bits}"
                    jobs[name] = dict(extra=sum(selected))
                    outcomes[name] = encode_options(paths, 3, bits)
            sparse, actions = build(bank, 3)
            for budget in (0, 1, 2, 4):
                a = optimize(3, outcomes, jobs, budget)
                b = optimize(3, sparse, actions, budget)
                self.assertEqual([a.get(k) for k in ("rounds", "extra", "pairs")],
                                 [b.get(k) for k in ("rounds", "extra", "pairs")])
                validate(b, sparse, actions, 3)

    def test_interactive(self):
        key = "127df3e5ee77f67fe55f"
        answer = interactive(key)["result"]
        self.assertEqual(answer["status"], "request")
        got = dict(test=answer["test"], bits="00000000")
        follow = interactive(key, history=[got])["result"]
        self.assertEqual(follow["status"], "request")
        self.assertEqual(len(follow["candidates"]), 2)
        self.assertRaises(ValueError, interactive, key, history=[dict(test="other", bits="01010101")])
        self.assertRaises(ValueError, interactive, key, extra=-1)
