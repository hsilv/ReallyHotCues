"""Bridge editing: errors come back as {"error"}, undo restores (contracts/ui-bridge.md)."""

from reallyhotcues.batch import new_batch
from reallyhotcues.cues.build import apply_cues, quantize
from reallyhotcues.model import BeatMap, Label, RawSegment, Status, TempoProfile, Track
from reallyhotcues.store import Store
from reallyhotcues.ui.bridge import Bridge

BEATS = tuple(x / 2 for x in range(4, 400))
DOWNBEATS = BEATS[::4]


def bridge(tmp_path):
    segs = [RawSegment(2.0, 20.0, Label.INTRO), RawSegment(20.0, 60.0, Label.CHORUS)]
    track = apply_cues(
        Track(
            "f",
            ("/a.mp3",),
            200.0,
            status=Status.DELIVERED,
            tempo_profile=TempoProfile.CONSTANT,
            beat_map=BeatMap(BEATS, DOWNBEATS, 120.0),
            sections=quantize(segs, DOWNBEATS, 200.0),
            raw_segments=tuple(segs),
        )
    )
    b = Bridge(Store(tmp_path / "s.db"), player=object())
    batch = new_batch(str(tmp_path))
    batch.tracks["f"] = track
    b._batches["x"] = batch
    return b, track


def test_edit_then_undo_restores_and_reopens(tmp_path):
    b, _ = bridge(tmp_path)
    moved = b.move_cue("f", 20.0, 30.2)
    assert moved["corrected"] and moved["can_undo"] and moved["status"] == "analyzed"
    assert [c["time"] for c in moved["candidates"]] == [2.0, 30.0]
    back = b.undo("f")
    assert not back["corrected"] and not back["can_undo"]
    assert b.undo("f") == {"error": "Nothing to undo"}


def test_a_refused_edit_is_an_error_and_changes_nothing(tmp_path):
    b, _ = bridge(tmp_path)
    assert "share a position" in b.move_cue("f", 20.0, 2.0)["error"]
    assert not b.track("f")["can_undo"]


def test_shift_bar_reports_shifted_downbeats(tmp_path):
    b, _ = bridge(tmp_path)
    d = b.shift_bar("f", 1)
    assert d["bar_shift"] == 1 and d["downbeats"][:2] == [2.5, 4.5]
    assert d["limits"] == {"hot": 8, "memory": 10, "candidates": 16}
