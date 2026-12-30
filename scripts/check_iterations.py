"""One offline audit of discovery controls, revision logs, failures and exported mappings."""
from .check_agent import check as agent
from .check_discovery import SOURCE, check as discovery
from .check_repairs import check as repair
from plcbench.experiment import read_rows
from plcbench.logic import equal
from plcbench.patches import process
from plcbench.workspace import dump, read

EVIDENCE = SOURCE.parent


def failed_trials(folder):
    for row in read_rows(folder):
        for attempt in row["attempts"]:
            validation = attempt["validation"]
            if validation["status"] == "verified":
                continue
            yield {"id": row["id"], "round": attempt["round"], "patch": attempt["mapping"],
                   "failure": validation["counterexample"], "end": row["status"]}


def require(path, result):
    if not equal(read(path), result):
        raise ValueError(f"Inconsistent archived results: {path}")


def check():
    controls = discovery()
    require(SOURCE / "verified.json", controls)
    result = {"discovery": {key: data["crosschecked_steps"] for key, data in controls.items()}}
    for name in ("08-literal", "09-boolean", "09-first"):
        folder = EVIDENCE / name
        details = repair(folder)
        require(folder / "verified.json", details)
        result[name] = details["summary"]
    selected = EVIDENCE / "09-boolean"
    result["boolean_exports"] = process(SOURCE / "feedback", selected, selected / "patches", check=True)
    folder = EVIDENCE / "10-agent"
    details = agent()
    require(folder / "verified.json", details)
    require(folder / "discovery-verified.json", {k: v for k, v in details.items()
                                               if k not in ("repairs", "verified_end_to_end")})
    require(folder / "failures.json", list(failed_trials(folder / "repair")))
    result["agent"] = {k: details[k] for k in ("checked_steps", "risk_cases", "verified_end_to_end")}
    result["agent"]["repairs"] = details["repairs"]["summary"]
    return result


if __name__ == "__main__":
    print(dump(check()))
