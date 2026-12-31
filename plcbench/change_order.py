"""Pure text preprocessor for offline monitor changes under an explicit simulation convention."""
import re

from .deltas import patch

LEVEL_WORDS = re.compile("通电|有电|接通|失电|没电|断电")
STAGES = ("original","reset","levels","edges","selective")


def translate(note, stage="edges"):
    if stage not in STAGES:
        raise ValueError("Unknown normalization")
    if stage == "original":
        return note
    # Preserve reset semantics before the original parser translates Chinese digits.
    text = re.sub("清零|归零","清空",note)
    if stage == "reset":
        return text
    text = LEVEL_WORDS.sub(lambda m:"高电平" if m[0] in ("通电","有电","接通") else "低电平",text)
    if stage == "levels":
        return text
    for a,b,name in [("高","低","下降沿"),("低","高","上升沿")]:
        text = re.sub(f"(?:从|由)?{a}电平(?:变成|转为|变为|到){b}电平",name,text)
    return text


def propose(before, note, stage="edges", reader=None):
    """No label access. A reader, if selected, receives only the base and note."""
    if stage == "selective" and LEVEL_WORDS.search(note):
        if reader is None:
            raise ValueError("No proposal reader")
        return reader(before,note)
    return patch(before,translate(note,stage))
