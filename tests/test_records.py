import unittest
from pathlib import Path

from plcbench.model import menu
from plcbench.records import verify

ROOT = Path(__file__).resolve().parents[1]


class Episodes(unittest.TestCase):
    def test_archived_model_evidence(self):
        for name in ("02-open", "03-guarded", "04-rotated", "05-words", "05-words-rotated"):
            with self.subTest(name=name):
                result = verify(ROOT / "evidence" / name)
                self.assertEqual(result["replayed"], 24)

    def test_guard_only_defers_submission(self):
        _, before = menu({}, {}, 12, "guarded")
        self.assertNotIn("submit", [k for k, args in before.values()])
        for log in ({"diff": {"removed": ["M"]}}, {"search": {"closed": True}},
                    {"simulate": {"first": {"scan": 1}}}):
            _, after = menu({}, log, 3, "guarded")
            self.assertEqual({v["verdict"] for k, v in after.values() if k == "submit"},
                             {"rejected", "risk", "preserved"})


if __name__ == "__main__":
    unittest.main()
