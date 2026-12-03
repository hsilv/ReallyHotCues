import xml.etree.ElementTree as ET
from dataclasses import replace

from reallyhotcues.export import traktor_nml
from reallyhotcues.model import CueCandidate, HotCue, Label, Status, Track

CUES = (
    HotCue(0, Label.INTRO, 0.4959, "Intro", (46, 134, 255)),
    HotCue(3, Label.OUTRO, 180.0, "Outro", (100, 116, 139)),
)
CANDIDATES = tuple(CueCandidate(c.label, c.time, c.name, c.color, hot=True) for c in CUES)


def test_write_then_parse_back(tmp_path):
    song = tmp_path / "crate" / "a b.flac"
    song.parent.mkdir()
    song.write_bytes(b"")
    track = Track("f", (str(song),), 200.0, status=Status.APPROVED, candidates=CANDIDATES)

    root = ET.parse(traktor_nml.write([track], str(tmp_path))).getroot()

    entry = root.find("COLLECTION/ENTRY")
    loc = entry.find("LOCATION")
    assert loc.get("FILE") == "a b.flac"
    assert loc.get("DIR").replace("/:", "/").rstrip("/") == str(song.resolve().parent)
    cues = [
        (int(c.get("HOTCUE")), c.get("NAME"), float(c.get("START")))
        for c in entry.findall("CUE_V2")
    ]
    assert cues == [(0, "Intro", 495.9), (1, "Outro", 180000.0)]  # slots chronological (FR-009b)
    assert all(c.get("TYPE") == "0" for c in entry.findall("CUE_V2"))


def test_memory_cues_are_cue_points_without_a_hotcue(tmp_path):
    song = tmp_path / "a.flac"
    song.write_bytes(b"")
    marked = (replace(CANDIDATES[0], memory=True), CANDIDATES[1])  # hot and memory: written twice
    track = Track("f", (str(song),), 200.0, status=Status.APPROVED, candidates=marked)
    entry = ET.parse(traktor_nml.write([track], str(tmp_path))).getroot().find("COLLECTION/ENTRY")
    cues = [(c.get("HOTCUE"), c.get("NAME")) for c in entry.findall("CUE_V2")]
    assert cues == [("0", "Intro"), ("1", "Outro"), ("-1", "Intro")]
