import xml.etree.ElementTree as ET
from dataclasses import replace
from urllib.parse import unquote

from reallyhotcues.export import rekordbox_xml
from reallyhotcues.model import CueCandidate, HotCue, Label, Status, Track

CUES = (
    HotCue(0, Label.INTRO, 0.4959, "Intro", (46, 134, 255)),
    HotCue(1, Label.CHORUS, 32.25, "Chorus 1", (239, 68, 68)),
)
CANDIDATES = tuple(CueCandidate(c.label, c.time, c.name, c.color, hot=True) for c in CUES)


def test_write_then_parse_back(tmp_path):
    song = tmp_path / "Música" / "Sol & Brisa - Uno.mp3"
    song.parent.mkdir()
    song.write_bytes(b"")
    track = Track("f", (str(song),), 200.0, status=Status.APPROVED, candidates=CANDIDATES)

    out = rekordbox_xml.write([track], str(tmp_path))

    root = ET.parse(out).getroot()
    node = root.find("COLLECTION/TRACK")
    location = node.get("Location")
    assert location.startswith("file://localhost/")
    assert "/" + unquote(location.removeprefix("file://localhost/")) == song.resolve().as_posix()
    marks = [
        (
            int(m.get("Num")),
            m.get("Name"),
            float(m.get("Start")),
            (int(m.get("Red")), int(m.get("Green")), int(m.get("Blue"))),
        )
        for m in node.findall("POSITION_MARK")
    ]
    assert marks == [(0, "Intro", 0.496, (46, 134, 255)), (1, "Chorus 1", 32.25, (239, 68, 68))]
    assert all(m.get("Type") == "0" for m in node.findall("POSITION_MARK"))
    assert root.find("PLAYLISTS/NODE/NODE/TRACK").get("Key") == node.get("TrackID")


def test_memory_cues_are_position_marks_without_a_slot(tmp_path):
    song = tmp_path / "a.mp3"
    song.write_bytes(b"")
    marked = (CANDIDATES[0], replace(CANDIDATES[1], hot=False, memory=True))
    track = Track("f", (str(song),), 200.0, status=Status.APPROVED, candidates=marked)
    node = ET.parse(rekordbox_xml.write([track], str(tmp_path))).getroot().find("COLLECTION/TRACK")
    marks = [(m.get("Num"), m.get("Name")) for m in node.findall("POSITION_MARK")]
    assert marks == [("0", "Intro"), ("-1", "Chorus 1")]
