"""Independent identifiability bound from the two physical channels, before pricing any action."""
from functools import lru_cache
from itertools import combinations


@lru_cache(maxsize=8192)
def support(samples,length,fault):
    """Eight simultaneous two-bit samples. Loss blanks both channels; a glitch flips one input bit."""
    if len(samples)!=8 or any(x not in range(4) for x in samples) or length not in range(1,9):
        raise ValueError("invalid observation contract")
    codes=set()
    n={"clean":0,"drop":8,"glitch":16}[fault]
    for i in range(-1,n):
        data=list(samples)
        if i>=0:
            if fault=="drop":
                data[i]=0
            else:
                data[i//2]^=1<<(i%2)
        code=0
        for j in range(8):
            value=0
            for k in range(max(0,j+1-length),j+1):
                value|=data[k]
            code|=value<<(2*j)
        codes.add(code)
    return tuple(sorted(codes))


@lru_cache(maxsize=65536)
def closest(left,right):
    return min(((a^b).bit_count(),a,b) for a in left for b in right)


def distances(bank,length,fault):
    """Order is healthy, reset first, reset last. Every test retains its own ambiguity witness."""
    if not bank:
        raise ValueError("no trials")
    result=[]
    for tag,(_,raw) in sorted(bank.items()):
        if len(raw)!=2 or any(len(row)!=3 for row in raw):
            raise ValueError("expected two persistent phases and three labels")
        words=[support(tuple(p),length,fault) for row in raw for p in row]
        pairs={(a,b):closest(words[a],words[b]) for a,b in combinations(range(6),2) if a%3!=b%3}
        result.append((tag,pairs))
    return result


def bound(table,phase):
    """min over conflicting worlds, max over actions, min over allowed pre-sampling faults."""
    def obligations():
        if phase=="drifting":
            for a,b in combinations(range(3),2):
                yield [(i,j) for i,j in table[0][1] if {i%3,j%3}=={a,b}]
        elif phase in ("known","hidden"):
            for i,j in table[0][1]:
                if phase=="hidden" or i//3==j//3:
                    yield [(i,j)]
        else:
            raise ValueError("unknown phase regime")
    rows=[]
    for rivals in obligations():
        actions=[]
        for tag,pairs in table:
            d,i,j,x,y=min((pairs[a,b][0],a,b,*pairs[a,b][1:]) for a,b in rivals)
            actions.append((d,tag,i,j,x,y))
        peak=max(actions)
        rows.append((peak[0],rivals,peak,actions))
    gap,rivals,best,all_actions=min(rows)
    return dict(gap=gap,rivals=rivals,best=best,proof=all_actions)


def collision(x,y,budget):
    """Construct one possible common post-transmission report, or reject an invalid certificate."""
    diff=x^y
    if diff.bit_count()>budget*2:
        raise ValueError("separated")
    report=x
    for _ in range(min(budget,diff.bit_count())):
        bit=diff&-diff
        diff-=bit
        report^=bit
    assert max((x^report).bit_count(),(y^report).bit_count())<=budget
    return report
