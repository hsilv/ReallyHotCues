"""Traktor .nml import file (contracts/export-formats.md §3)."""

import xml.etree.ElementTree as ET
from pathlib import Path, PureWindowsPath

from reallyhotcues.cues.build import final_cues, memory_cues
from reallyhotcues.model import Track

FILE_NAME = "ReallyHotCues.nml"
# shortcut: Traktor names the macOS boot volume by its Finder name; the default name is assumed
# until the SC-004 program matrix (T046) checks it on a real install.
MAC_BOOT_VOLUME = "Macintosh HD"


def location(path: str) -> dict[str, str]:
    """Traktor LOCATION attributes: VOLUME, DIR in '/:' notation, FILE."""
    p = Path(path).resolve()
    if isinstance(p, PureWindowsPath):
        volume, parts = p.drive, p.parts[1:-1]
    elif len(p.parts) > 2 and p.parts[1] == "Volumes":
        volume, parts = p.parts[2], p.parts[3:-1]
    else:
        volume, parts = MAC_BOOT_VOLUME, p.parts[1:-1]
    return {"VOLUME": volume, "DIR": "".join(f"/:{d}" for d in parts) + "/:", "FILE": p.name}


def write(tracks: list[Track], out_folder: str) -> str:
    root = ET.Element("NML", VERSION="19")
    ET.SubElement(root, "HEAD", COMPANY="www.native-instruments.com", PROGRAM="Traktor")
    entries = [(t, p) for t in tracks for p in t.paths]
    collection = ET.SubElement(root, "COLLECTION", ENTRIES=str(len(entries)))
    for track, path in entries:
        entry = ET.SubElement(collection, "ENTRY", TITLE=Path(path).stem)
        ET.SubElement(entry, "LOCATION", **location(path), VOLUMEID="")
        marks = [(c.slot, c) for c in final_cues(track)] + [(-1, c) for c in memory_cues(track)]
        for slot, cue in marks:  # HOTCUE -1 is a plain cue point (contracts/export-formats.md §3)
            ET.SubElement(
                entry,
                "CUE_V2",
                NAME=cue.name,
                DISPL_ORDER="0",
                TYPE="0",
                START=f"{cue.time * 1000:.3f}",
                LEN="0.000",
                REPEATS="-1",
                HOTCUE=str(slot),
            )
    out = Path(out_folder) / FILE_NAME
    ET.indent(root)
    ET.ElementTree(root).write(out, encoding="UTF-8", xml_declaration=True)
    return str(out)
