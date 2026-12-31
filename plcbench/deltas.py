"""Deterministic incremental monitor editing for a small Chinese change vocabulary."""
import re

from .tickets import CODES, FIELDS

MODES = {"R":"连续计时", "S":"累计计时", "E":"边沿计数"}


def fields(code):
    if code not in CODES:
        raise ValueError("Unknown configuration")
    return dict(zip(FIELDS, [code[0], *map(int, code[1:])], strict=True))


def directive(before, target):
    phrases = [f"模式改为{MODES[target[0]]}", f"门限改为{target[1]}",
               "改为低电平有效" if target[2]=="0" else "改为高电平有效",
               "切换版本时保留历史" if target[3]=="1" else "切换版本时清空历史"]
    return "，".join(p for i,p in enumerate(phrases) if before[i]!=target[i])+"。"


def patch(before, note):
    """Address the last applicable clause per field. No labels or file metadata."""
    mode, n, level, keep = before
    text = note.translate(str.maketrans("零一二两三四五", "0122345"))
    text = re.sub(r"十分之1秒|0[.]1秒", "100毫秒", text)
    for part in re.split(r"[，。；,]|但是|取消|改成|改为", text):
        if re.search(r"边沿|上升沿|下降沿|每段.{0,5}(?:1次|1回)|跳变|进入有效|脉冲个数",part):
            mode = "E"
        elif re.search(r"累计|累加|(?<!不)允许中断|不必连续|无需连续|不要求连续|暂停|凑满|攒够|总时长|加起来",part):
            mode = "S"
        elif re.search(r"连续|相邻|不许断|不允许中断|从头等|中断.{0,5}重[来计]",part):
            mode = "R"
        if re.search(r"极性.{0,4}(?:反|换)|高低互换|有效电平.{0,4}(?:反|换)|取反|反相", part):
            level = str(1-int(before[2]))
        elif re.search(r"下降沿|低电平|低位|低有效|断电|无电|为0|读到0|从1到0",part):
            level = "0"
        elif re.search(r"上升沿|高电平|高位|高有效|通电|有电|为1|读到1|从0到1",part):
            level = "1"
        if re.search(r"不清零|不清空|不丢弃|不忘掉|不能.{0,5}(?:清零|清空|丢弃)",part):
            keep = "1"
        elif re.search(r"不保留|不继承|不带入|清空|清零|作废|丢弃|归零|从零|从0|重新起算|忘掉",part):
            if "从0到1" not in part:
                keep = "0"
        elif re.search(r"保留|继承|接续|接着|沿用|继续使用|跨版本|不能.{0,8}(?:丢|清|忘)|不丢|不清零|带入",part):
            keep = "1"
        relative = re.search(r"(增加|减少|延长|缩短|多|少|再加|减去)([123])(?:个)?(?:拍|次|回)",part)
        duration = re.search(r"(20|40|60|100)\s*(毫秒|ms)",part,re.I)
        absolute = re.search(r"(?:门限|阈值|设为|满|第|够)(?:改为|为|调到|到)?([235])|([235])(?:个)?(?:拍|次|回|段)",part)
        if duration:
            value = int(duration[1])//20
            if re.search(r"增加|延长|再加|多",part):
                value += int(before[1])
            elif re.search(r"减少|缩短|减去|少",part):
                value = int(before[1])-value
            if value in (2,3,5):
                n = str(value)
        elif relative:
            sign = -1 if relative[1] in ("减少","缩短","少","减去") else 1
            value = int(before[1])+sign*int(relative[2])
            if value in (2,3,5):
                n = str(value)
        elif absolute:
            n = absolute[1] or absolute[2]
        elif part in ("2","3","5"):
            n = part
    code = mode+n+level+keep
    if code not in CODES:
        raise ValueError("Invalid patch")
    return code
