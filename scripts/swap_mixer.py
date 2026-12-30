"""Derive an offline refactoring task from the bundled ESBMC-PLC mixer program."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from plcbench.workspace import ARCHIVE, ARCHIVE_SHA, sha, write

SOURCE = "PLChange/sources/benchmarks/chemical_batch/g_batch_mixer/clean.xml"
NAMESPACE = "http://www.plcopen.org/xml/tc6_0200"


def revise(xml):
    # Insert a single internal coil feeding mixer; leave alarm and task schedule alone.
    root = ET.fromstring(xml)
    q = "{" + NAMESPACE + "}"
    pou = root.find(".//" + q + "pou")
    local = ET.SubElement(pou.find(q + "interface"), q + "localVars")
    node = ET.SubElement(local, q + "variable", name="Permit")
    ET.SubElement(ET.SubElement(node, q + "type"), q + "BOOL")
    ladder = pou.find(q + "body/" + q + "LD")
    coil = next(n for n in ladder if n.findtext(q + "variable") == "mixer")
    mid = deepcopy(coil)
    mid.set("localId", "100")
    mid.find(q + "variable").text = "Permit"
    contact = deepcopy(next(n for n in ladder if n.findtext(q + "variable") == "mix_cmd"))
    contact.set("localId", "101")
    contact.find(q + "variable").text = "Permit"
    rail = ladder.find(q + "leftPowerRail")
    contact.find(".//" + q + "connection").set("refLocalId", rail.get("localId"))
    contact.find(q + "position").set("y", "20")
    coil.find(q + "position").set("y", "20")
    coil.find(".//" + q + "connection").set("refLocalId", "101")
    pos = list(ladder).index(coil)
    ladder.insert(pos, mid)
    ladder.insert(pos + 1, contact)
    ET.register_namespace("", NAMESPACE)
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def prepare(dest):
    if sha(ARCHIVE.read_bytes()) != ARCHIVE_SHA:
        raise ValueError("Wrong source bundle")
    with ZipFile(ARCHIVE) as z:
        raw = z.read("PLChange-Bench-v1/archive/PLChange-Exp4.zip")
    with ZipFile(BytesIO(raw)) as z:
        old = z.read(SOURCE)
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "old.xml").write_bytes(old)
    (dest / "new.xml").write_bytes(revise(old))
    write(dest / "source.json", {
        "id": "mixer-permit-v1", "group": "g_batch_mixer", "split": "demo",
        "adapter": "cyclic-bool-1", "source": SOURCE, "archive_sha256": ARCHIVE_SHA,
        "change": "Synthetic edit. Insert Permit before mixer. Preserve mixer and alarm behavior.",
        "rights": ("ESBMC-PLC v1.0.0, P. Dantas, L. C. Cordeiro and W. Junior. "
                   "https://github.com/pierredantas/esbmc-plc-benchmark-suite/releases/tag/v1.0.0 "
                   "CC BY 4.0 https://creativecommons.org/licenses/by/4.0/"),
    })


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
