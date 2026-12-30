"""Compare decisions only after checking that preceding events are identical."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1] / "evidence"


def episodes(name):
    with (ROOT / name / "episodes.jsonl").open() as stream:
        return {r["run"]["id"]: r for r in map(json.loads, stream)}


def compare(first, second):
    a, b = episodes(first), episodes(second)
    assert a.keys() == b.keys()
    changed = []
    for key, left in a.items():
        right = b[key]
        assert left["run"]["task"] == right["run"]["task"]
        assert left["trace"][-1]["tool"] == right["trace"][-1]["tool"] == "submit"
        assert left["trace"][:-1] == right["trace"][:-1]
        if left["report"]["verdict"] != right["report"]["verdict"]:
            changed.append(key)
    return dict(conditions=[first, second], matched=len(a), changed=len(changed), ids=changed)


if __name__ == "__main__":
    print(json.dumps([compare("03-guarded", "04-rotated"),
                      compare("05-words", "05-words-rotated")], indent=2))
