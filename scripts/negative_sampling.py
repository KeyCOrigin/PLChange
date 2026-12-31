"""Exp42: controlled negative sampling and feature removal on the original splits."""
import argparse
from collections import Counter
from math import exp,log1p
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from plcbench.feedback import hypotheses
from plcbench.repair_xml import options,predict
from plcbench.slices import reload_feed
from plcbench.workspace import ROOT, read, write, dump, sha
from scripts.build_feeds import OUT,load
from scripts.failure_rank import corpus, features, score, DEST as EXP35
from scripts.adaptive_xml import archive

DEST=ROOT/"evidence/42-negatives"
ARMS=("random","failed","true_negative","mix","hard","easy","random_drop","failed_drop")


def prepare(inputs,pairs):
    tasks={t["id"]:t for t in read(OUT/"tasks.json")}
    pools={}
    totals=Counter()
    for key,(pos,failures) in pairs.items():
        obs=inputs[key]
        all_edits=[a for a in options(obs) if a!=pos]
        # This is the only place labels are used to filter the training pool.
        task=tasks[key]
        _,feed=load(task)
        vectors=feed.vectors()
        negatives=[a for a in all_edits if any(predict(obs,a,v)!=y for v,y in zip(vectors,task["target"]))]
        hard=[a for a in failures if all(predict(obs,a,v)==y for v,y in obs["tests"])]
        easy=[a for a in failures if a not in hard]
        if not negatives or not all(a in negatives for a in failures):
            raise ValueError("Mislabeled failed edit")
        totals.update(dict(tasks=1, alternatives=len(all_edits),equivalent=len(all_edits)-len(negatives),
                           real_failures=len(failures),hard=len(hard),easy=len(easy),
                           has_hard=int(bool(hard)),has_easy=int(bool(easy)),
                           has_both=int(bool(hard and easy))))
        pools[key]=dict(random=all_edits,failed=failures,true_negative=negatives,
                        hard=hard or failures,easy=easy or failures)
    return pools,dict(totals)


def phi(obs,edits,arm):
    vals=features(obs,edits)
    if arm.endswith("_drop"):
        for i in (1,2,8,9):
            vals[i]=0.
    return vals


def train(inputs,pairs,pools,arm,seed):
    rng=random.Random(seed)
    keys=sorted(pairs)
    weights=[0.]*10
    history=[]
    for epoch in range(32):
        loss=0.
        rng.shuffle(keys)
        source=arm.removesuffix("_drop")
        if source=="mix":
            source="true_negative" if epoch%2 else "failed"
        for key in keys:
            pool=pools[key][source]
            negative=pool[int(rng.random()*len(pool))]
            a,b=(phi(inputs[key],v,arm) for v in [pairs[key][0],negative])
            gap=[x-y for x,y in zip(a,b)]
            margin=score(weights,gap)
            loss+=log1p(exp(-margin))
            for i,z in enumerate(gap):
                weights[i]+=0.15*z/(1+exp(margin))
        history.append(round(loss/len(keys),8))
    return dict(weights=[round(w,8) for w in weights],loss=history)


def assess(test, inputs, runs):
    """Evaluate frozen rankings by writing and reloading every distinct chosen XML."""
    for key,r in runs.items():
        r.update(forward=[],reverse=[])
    cases=[]
    with TemporaryDirectory() as tmp:
        for t in test:
            raw,feed=load(t)
            obs=inputs[t["id"]]
            choices=hypotheses(obs)
            result=dict(id=t["id"],versions=[],selection={})
            for key,r in runs.items():
                arm=key.split("-")[0]
                values=[score(r["weights"],phi(obs,a,arm)) for a in choices]
                best=[a for a,v in zip(choices,values) if v==max(values)]
                result["selection"][key]=[best[0],best[-1]]
            # All predictions are locked before revealing this task's outputs.
            visited=set()
            for key,(a,b) in result["selection"].items():
                for order,edits in [("forward",a),("reverse",b)]:
                    if tuple(edits) not in visited:
                        visited.add(tuple(edits))
                        path=Path(tmp)/"trial.xml"
                        path.write_bytes(feed.render(raw,edits))
                        buf=path.read_bytes()
                        g=reload_feed(buf,t)
                        if g.render(buf,edits)!=raw:
                            raise ValueError("Nonlocal change")
                        outputs=[g.wires(v) for v in g.vectors()]
                        err=next((v for v,x,y in zip(g.vectors(),outputs,t["target"]) if x!=y),None)
                        result["versions"].append(dict(edits=edits,error=err,outputs=outputs,digest=sha(buf)))
                    if next(row for row in result["versions"] if row["edits"]==edits)["error"] is None:
                        r=runs[key]
                        r[order].append(t["id"])
            cases.append(result)
    return cases


def experiment():
    test,inputs,pairs,train_ids=corpus()
    if (len(train_ids),len(pairs),len(test))!=(59,51,85):
        raise ValueError("Split drift")
    pools,composition=prepare(inputs,pairs)
    runs={f"{arm}-{seed}":train(inputs,pairs,pools,arm,seed) for arm in ARMS for seed in range(5)}
    old=read(EXP35/"report.json")["runs"]
    cases = assess(test, inputs, runs)
    for seed in range(5):
        for arm,previous in [("random","success"),("failed","failure")]:
            a,b=runs[f"{arm}-{seed}"],old[f"{previous}-{seed}"]
            if a["weights"]!=b["weights"] or a["loss"]!=b["loss"] or a["forward"]!=b["passed"]:
                raise ValueError("Failed to reproduce Exp35")
    results={}
    for arm in ARMS:
        per_seed=[]
        for seed in range(5):
            r=runs[f"{arm}-{seed}"]
            passed=set(r["forward"])
            baseline=set(runs[f"random-{seed}"]["forward"])
            per_seed.append(dict(passed=len(passed),reverse=len(r["reverse"]),
                                 gained=sorted(passed-baseline),lost=sorted(baseline-passed)))
        results[arm]=per_seed
    return dict(composition=composition,arms=results),dict(pool=pools,runs=runs,cases=cases)


def check(save=False):
    summary,details=experiment()
    archive(DEST/"trials.json.gz",dump(details).encode(),save)
    if save:
        write(DEST/"report.json",summary)
    if read(DEST/"report.json")!=summary:
        raise ValueError("Negative sampling drift")
    print(summary["composition"])
    for k,rows in summary["arms"].items():
        print(k,[r["passed"] for r in rows],[r["reverse"] for r in rows])
    return summary


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    check(p.parse_args().save)
