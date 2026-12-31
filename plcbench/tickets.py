"""Anonymous Chinese monitoring requests. Only ticket text is visible to predictors."""
from itertools import product
import re

from .workspace import ROOT, sha

CODES = tuple("".join(x) for x in product("RSE", "235", "01", "01"))
FIELDS = ("mode", "threshold", "level", "carry")


def canonical(code):
    m, n, a, h = code
    return (f"输入为{'高' if a=='1' else '低'}电平时有效。"
            + {"R":"连续有效满", "S":"累计有效满", "E":"进入有效状态满"}[m]
            + n + ("次则锁存。" if m=="E" else "拍则点亮，失效立即灭。" if m=="R" else "拍则锁存。")
            + ("版本切换时保留全部历史。" if h=="1" else "版本切换时清空全部历史。"))


def tickets(split):
    path = ROOT/"fixtures/timing"/(split+".tsv")
    expected = {k for i,k in enumerate(CODES)
                if sum(seq.index(v) for seq,v in zip(("RSE","235","01","01"),k))%2 ==
                {"development":0, "holdout":1}[split]}
    rows = []
    for line in path.read_text().splitlines():
        code, message = line.split("\t")
        expected.remove(code)
        for style, text in [("explicit",canonical(code)),("narrative",message)]:
            rows.append(dict(id=sha(text.encode())[:16], style=style, text=text, target=code))
    if expected or len({x["id"] for x in rows}) != len(rows):
        raise ValueError("Incomplete or duplicate request")
    return sorted(rows, key=lambda x:x["id"])


def message(text):
    return """将离线仿真监测需求转为四位配置，扫描周期20毫秒。只返回JSON对象，唯一键code，值为四字符字符串。
第1位 R 连续有效满门限才亮，一旦中断立即灭并从头等；S 有效拍数累计，允许间隔，达到门限后锁存；E 每次从无效进入有效才计一次，达到门限后锁存。
第2位 门限是2、3或5，R与S按扫描拍数，E按事件数。
第3位 原信号的有效电平，0表示低，1表示高。
第4位 切换版本时是否继承全部状态，1继承，0清空并视作此前无效。
优先当前要求，忽略废止的旧规则。需求如下：
""" + text


def language_rule(text):
    """Deterministic compositional baseline. Explicit flags plus ordinary numeric cues."""
    text = re.split(r"现(?:在)?改为|现在|新需求是|取消[，。]", text)[-1]
    text = text.translate(str.maketrans("零一二两三四五", "0122345"))
    duration = re.findall(r"(40|60|100)\s*(?:ms|毫秒)", text, flags=re.I)
    counts = re.findall(r"([235])(?:次|个|拍|回|段|份)", text)
    n = str(int(duration[-1])//20) if duration else counts[-1] if counts else "2"
    if re.search(r"上升沿|下降沿|进入|瞬间|跳到|变高|变低|脉冲到来|边沿|段.{0,6}只算|0到1|1到0|才加1",text):
        m = "E"
    elif re.search(r"累计|总共|收集|总数|允许中断|暂停|间隔|空隙|凑|锁存|锁住|攒",text):
        m = "S"
    else:
        m = "R"
    if re.search(r"连续|相邻|持续|连着", text) and m!="E" and not re.search(r"不要求|允许|累计", text):
        m = "R"
    levels = re.findall(r"下降沿|上升沿|从0到1|从1到0|低电平|高电平|低位|高位|为[01高低]|认[低高]|低脉冲|[01]样本|无电|断电|通电|有电|没电|读到[01]|输入[高低]",text)
    value = levels[0] if levels else ""
    if re.search(r"由低变高|从0到1|上升沿|0跳到1", text):
        value = "高"
    a = "0" if re.search(r"低|下降|0$|没电|断电|无电|0样本",value) else "1"
    h = "1" if re.search(r"保留|继承|接续|接着|沿用|连续使用|继续使用|跨版本|不能.{0,8}(?:打断|丢|重复|抹掉)|不丢|换版前", text) else "0"
    return m+n+a+h


def distance(text, descriptions):
    """Character bigram retrieval with no fitted weights."""
    def grams(s):
        return set(zip(s,s[1:]))
    q = grams(text)
    def sim(item):
        v = grams(item[1])
        return len(q & v)/max(1,len(q | v))
    return max(descriptions, key=sim)[0]


def retrieval(text):
    return distance(text, [(k,canonical(k)) for k in CODES])
