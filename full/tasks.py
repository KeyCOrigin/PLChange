import csv, hashlib, io, json, re, urllib.request, urllib.parse, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT.parent/'PLChange-Exp5D.zip'
CACHE = ROOT/'cache'
SIZES = {'T1':104,'T2':218,'T3':4,'history':25,'micro':6483}
REFS = list(csv.DictReader((ROOT/'refs.csv').open()))
T2 = ROOT.parent/'T2'
def t2_gold():
    rows=json.loads((T2/'gold.json').read_text())
    return {i:dict(id=i,label=v['label'],origin=v['category']) for i,v in rows.items()}

def read(name):
    if name=='data/T2':
        return [dict(t,track='T2',split='test') for t in map(json.loads,(T2/'blind.jsonl').read_text().splitlines())]
    with zipfile.ZipFile(ARCHIVE) as z:
        return list(map(json.loads,z.read('PLChange-Bench-v1/'+name+'.jsonl').splitlines()))

def tasks(tracks):
    if any(k!='T2' for k in tracks) and hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!='e3a3bb3ce03fca1bce31cb182fa06d23d8d5a994a3e2b04496901c33dc872fd1':
        raise ValueError('Incorrect archive checksum')
    result=[]
    for k in tracks:
        items=read('data/'+k)
        if len(items)!=SIZES[k]:raise ValueError(k)
        for x in items:
            x.setdefault('track',k)
            x.setdefault('split','replay')
        result.extend(items)
    if len(set(t['id'] for t in result))!=len(result):raise ValueError('Duplicate IDs')
    return result

def graph(t,version):
    row=next(r for r in REFS if all(t[f]==r[f] for f in ('repo','path','pou','commit','parent')))
    sha=row['old_blob' if version=='parent' else 'new_blob']
    path=CACHE/(sha+'.xml')
    if not path.exists():
        url='https://raw.githubusercontent.com/'+row['repo']+'/'+row[version]+'/'+urllib.parse.quote(row['path'])
        with urllib.request.urlopen(url,timeout=45) as response:
            raw=response.read()
    else:raw=path.read_bytes()
    if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=sha:
        raise ValueError('Git blob mismatch '+sha)
    if not path.exists():path.write_bytes(raw)
    root=ET.fromstring(raw)
    for v in root.iter():v.tag=v.tag.split('}')[-1]
    pou=next(p for p in root.findall('.//pou') if p.get('name','').lower()==row['pou'])
    out=['tasks '+str([x.get('interval') for x in root.findall('.//task')])]
    for group in pou.find('interface'):
        for v in group.findall('variable'):
            typ=v.find('type')[0]
            init=v.find('.//simpleValue')
            out.append(' '.join([group.tag,v.get('name'),typ.get('name',typ.tag),v.get('address',''),init.get('value','') if init is not None else '']).strip())
    def links(n):
        return ','.join(c.get('refLocalId','?')+('.'+c.get('formalParameter') if c.get('formalParameter') else '') for c in n.findall('connectionPointIn/connection'))
    def attrs(n):
        return ' '.join(k+'='+v for k,v in n.attrib.items() if k in ['negated','edge','storage','executionOrderId'] and v not in ('false','none','0'))
    for n in pou.find('body/LD'):
        if n.tag in ('comment','rightPowerRail'):continue
        line=[n.get('localId','?'),n.tag,n.get('typeName',''),n.get('instanceName',''),n.findtext('variable') or n.findtext('expression') or '',attrs(n)]
        if links(n):line.append('<-'+links(n))
        for a in n.findall('inputVariables/variable'):
            line.append(a.get('formalParameter','?')+'='+(links(a) or a.findtext('expression') or '?')+' '+attrs(a))
        out.append(' '.join(x.strip() for x in line if x))
    return '\n'.join(out)

def program_prompt(t):
    pre='Two PLCopen LD POU graphs in document order. Nodes start with local IDs. <- lists source IDs. Block inputs refer to IDs or inline values. Missing or unconnected pins may be unknown. Each scan runs ordered rungs with immediate writes.\n'
    graphs='OLD\n'+graph(t,'parent')+'\nNEW\n'+graph(t,'commit')
    if t['track']=='history':
        return pre+graphs+'''
Predict the most appropriate audit category. A=cold start observable difference under both execution orders. B=incompatible interface, address, task or project change. C=behavioral conclusion depends on executionOrderId versus document order. D=renamed port requiring further runtime checks. E=behavior preserved under the common-state model and both name-based migrations. Compare both implementations from startup. Return one letter A-E only.'''
    order='XML document order' if t['order']=='doc' else 'ascending executionOrderId'
    return pre+graphs+f'''
Run both from zero for the following scans, in {order}. Scan interval 50 ms. A TON starts at elapsed time zero. Disabled MOVE keeps its destination. Inputs not listed are false. Compare written external variables and declared outputs at each scan end. True inputs per scan: {json.dumps(t['inputs'])}
Return only a JSON array with one object per scan. Each object maps only changed variable names to [old_value,new_value]. Use JSON booleans for BOOL and integers for INT. Use an empty object for no difference.'''

def prompt(t):
    k=t['track']
    if k=='T2':return (T2/'prompt.txt').read_text().strip()+'\n'+json.dumps({w:t[w] for w in ('old','new')},separators=(',',':'))
    if k=='T1':return '''Compare two PLC ladder diagrams from all-false initial states. A slash means normally closed, series is AND, parallel is OR. Each circle writes its Boolean coil. Rungs execute top to bottom with immediate writes. Inputs may change arbitrarily each scan but are identical for the two programs. Compare observed outputs after each scan. A = different for some input sequence. B = equal for every sequence. Return only A or B.'''
    if k in ('history','T3'):return program_prompt(t)
    settings={f:t[f] for f in ('block','PV','outer','pt_ms','scan_ms','policy','prefix') if f in t}
    if t['block'] in ('RS','SR'):
        rules='Low bit set, high bit reset. RS reset dominates, SR set dominates. reset clears the latch.'
    elif t['block'] in ('TON','TOF'):
        rules='Binary input. TON delays rising, TOF delays falling. Trigger scan starts at elapsed 0; compare elapsed >= PT from the following scan. reset restores the initial block state.'
    else:
        rules='''Low bit is the count signal, high bit resets CTU to 0 or loads CTD to PV with priority. CTU increments up to PV, Q=(CV>=PV); CTD decrements down to 0, Q=(CV<=0). Count on rising edges only. Update edge memory every scan even during reset/load. outer=1 adds an upstream rising-edge detector. full retains all. cv_only clears only internal edge memory. reset_counter reinitializes counter including CV and internal memory but keeps outer memory. drop_outer clears only upstream memory. drop_both_edges clears both memories, keeping CV.'''
    return 'Initially zero, execute the prefix one integer per scan, then apply the policy. Compare to keeping all state under identical arbitrary future inputs. '+rules+' '+json.dumps(settings)+' Can Q differ at the end of any future scan? A = risk, B = preserved. Return only A or B.'
