"""rekordbox.xml import file (contracts/export-formats.md §2). Read by Rekordbox, VirtualDJ, djay Pro."""

import datetime
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

from reallyhotcues.cues.build import final_cues, memory_cues
from reallyhotcues.model import Track

FILE_NAME = "rekordbox.xml"


def location(path: str) -> str:
    posix = Path(path).resolve().as_posix().lstrip("/")
    return "file://localhost/" + quote(posix, safe="/:")


def write(tracks: list[Track], out_folder: str) -> str:
    root = ET.Element("DJ_PLAYLISTS", Version="1.0.0")
    ET.SubElement(root, "PRODUCT", Name="ReallyHotCues", Version="0.1.0", Company="")
    entries = [(t, p) for t in tracks for p in t.paths]
    collection = ET.SubElement(root, "COLLECTION", Entries=str(len(entries)))
    for track_id, (track, path) in enumerate(entries, start=1):
        node = ET.SubElement(
            collection,
            "TRACK",
            TrackID=str(track_id),
            Name=Path(path).stem,
            Location=location(path),
            TotalTime=str(round(track.duration)),
        )
        marks = [(c.slot, c) for c in final_cues(track)] + [(-1, c) for c in memory_cues(track)]
        for num, cue in marks:  # Num -1 is a Memory Cue (contracts/export-formats.md §2)
            r, g, b = cue.color
            ET.SubElement(
                node,
                "POSITION_MARK",
                Name=cue.name,
                Type="0",
                Start=f"{cue.time:.3f}",
                Num=str(num),
                Red=str(r),
                Green=str(g),
                Blue=str(b),
            )
    playlists = ET.SubElement(root, "PLAYLISTS")
    top = ET.SubElement(playlists, "NODE", Type="0", Name="ROOT", Count="1")
    name = f"ReallyHotCues {datetime.date.today().isoformat()}"
    playlist = ET.SubElement(
        top, "NODE", Name=name, Type="1", KeyType="0", Entries=str(len(entries))
    )
    for track_id in range(1, len(entries) + 1):
        ET.SubElement(playlist, "TRACK", Key=str(track_id))
    out = Path(out_folder) / FILE_NAME
    ET.indent(root)
    ET.ElementTree(root).write(out, encoding="UTF-8", xml_declaration=True)
    return str(out)
