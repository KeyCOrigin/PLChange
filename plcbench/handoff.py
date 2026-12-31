"""A per-episode selector for the bounded XML environment. No task or oracle access."""
from .repair_xml import control

REJECTED = frozenset(("duplicate_version", "invalid_probe", "invalid_edit", "invalid_action"))
TRIGGERS = ("first", "second", "any_failure", "always")


class Handoff:
    """Spend the rejected step, then permanently switch to the observable-only controller."""

    def __init__(self, propose, trigger="first"):
        if trigger not in TRIGGERS:
            raise ValueError("Unknown trigger")
        self.propose = propose
        self.trigger = trigger
        self.rejections = 0
        self.actors = []
        self.local = trigger == "always"

    def __call__(self, obs):
        self.rejections += int(obs["last"] in REJECTED)
        if (self.rejections >= (2 if self.trigger == "second" else 1)
                or (self.trigger == "any_failure" and obs["last"] == "failed")):
            self.local = True
        self.actors.append("limit2" if self.local else "proposer")
        if self.local:
            return control(obs, "limit2", None)
        return self.propose(obs)
