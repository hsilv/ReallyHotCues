"""FR-008, FR-008a, SC-006: in-file Serato cues, round trip, safety."""

import os
import shutil
import stat
from dataclasses import replace
from pathlib import Path

import pytest

from reallyhotcues.audio import decode, fingerprint
from reallyhotcues.export import serato_tags
from reallyhotcues.model import CueCandidate, CueChoice, HotCue, Label, Target, Track

pytestmark = pytest.mark.safety

CUES = (
    HotCue(0, Label.INTRO, 0.5, "Intro", (46, 134, 255)),
    HotCue(1, Label.CHORUS, 16.5, "Chorus 1", (239, 68, 68)),
    HotCue(2, Label.OUTRO, 48.5, "Outro", (100, 116, 139)),
)
CANDIDATES = tuple(CueCandidate(c.label, c.time, c.name, c.color, hot=True) for c in CUES)
OTHER_ENTRIES = [
    ("COLOR", b"\x00\xff\xff\xff"),
    ("BPMLOCK", b"\x01"),
    ("LOOP", b"\x00" * 21 + b"Loop A\x00"),
]


def copy_of(fixtures, ext, tmp_path):
    dst = tmp_path / f"track.{ext}"
    shutil.copy(fixtures["constant"].paths[ext], dst)
    return str(dst)


def as_tuples(cues):
    return [(c.slot, c.time, c.name, c.color) for c in cues]


@pytest.mark.parametrize("ext", ["mp3", "m4a", "flac", "wav", "aiff"])
def test_round_trip_keeps_audio_and_other_entries(fixtures, tmp_path, ext):
    path = copy_of(fixtures, ext, tmp_path)
    before = fingerprint(decode(path))
    existing = (HotCue(5, None, 30.0, "DJ cue", (1, 2, 3)),)
    serato_tags._write_value(
        Path(path),
        serato_tags.dump_value(OTHER_ENTRIES + [serato_tags.encode_cue(existing[0])]),
    )
    track = Track(
        "f",
        (path,),
        60.0,
        existing_hot_cues=existing,
        existing_cue_choice=CueChoice.FILL,
        candidates=CANDIDATES,
    )

    result = serato_tags.deliver(track, path)

    assert result.ok and result.target is Target.SERATO_TAGS
    assert as_tuples(serato_tags.read_hot_cues(path)) == as_tuples(
        sorted((*CUES, *existing), key=lambda c: c.slot)
    )
    entries = serato_tags.read_entries(path)
    assert [e for e in entries if e[0] != "CUE"] == OTHER_ENTRIES  # byte-for-byte
    assert fingerprint(decode(path)) == before


def test_redo_removes_old_cues_only(fixtures, tmp_path):
    path = copy_of(fixtures, "mp3", tmp_path)
    old = HotCue(0, None, 3.0, "Old", (9, 9, 9))
    serato_tags.write_cues(path, (old,))
    track = Track(
        "f",
        (path,),
        60.0,
        existing_hot_cues=(old,),
        existing_cue_choice=CueChoice.REDO,
        candidates=CANDIDATES,
    )
    assert serato_tags.deliver(track, path).ok
    assert as_tuples(serato_tags.read_hot_cues(path)) == as_tuples(CUES)


@pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0, reason="needs POSIX permissions, non-root"
)
def test_read_only_file_is_reported_not_written(fixtures, tmp_path):
    path = copy_of(fixtures, "mp3", tmp_path)
    original = Path(path).read_bytes()
    os.chmod(path, stat.S_IRUSR)
    result = serato_tags.deliver(Track("f", (path,), 60.0, candidates=CANDIDATES), path)
    assert not result.ok and result.reason == "read-only file"
    assert Path(path).read_bytes() == original


def test_failure_before_replace_leaves_original_identical(fixtures, tmp_path, monkeypatch):
    path = copy_of(fixtures, "flac", tmp_path)
    original = Path(path).read_bytes()

    def broken_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(serato_tags.os, "replace", broken_replace)
    result = serato_tags.deliver(Track("f", (path,), 60.0, candidates=CANDIDATES), path)
    assert not result.ok and "disk full" in result.reason
    assert Path(path).read_bytes() == original
    assert sorted(p.name for p in tmp_path.iterdir()) == ["track.flac"]  # no temp file left


def test_audio_change_is_caught(fixtures, tmp_path, monkeypatch):
    path = copy_of(fixtures, "wav", tmp_path)
    original = Path(path).read_bytes()
    real = serato_tags.fingerprint
    calls = iter([real, lambda d: "different"])
    monkeypatch.setattr(serato_tags, "fingerprint", lambda d: next(calls)(d))
    result = serato_tags.deliver(Track("f", (path,), 60.0, candidates=CANDIDATES), path)
    assert not result.ok and "audio content changed" in result.reason
    assert Path(path).read_bytes() == original


def test_redelivery_replaces_our_cues_and_keeps_existing_ones(fixtures, tmp_path):
    path = copy_of(fixtures, "mp3", tmp_path)
    existing = (HotCue(5, None, 30.0, "DJ cue", (1, 2, 3)),)
    serato_tags.write_cues(path, existing)
    track = Track(
        "f",
        (path,),
        60.0,
        existing_hot_cues=existing,
        existing_cue_choice=CueChoice.FILL,
        candidates=CANDIDATES,
    )
    assert serato_tags.deliver(track, path).ok
    moved = replace(track, candidates=(replace(CANDIDATES[0], time=1.5), *CANDIDATES[1:]))
    assert serato_tags.deliver(moved, path).ok
    cues = as_tuples(serato_tags.read_hot_cues(path))
    assert len(cues) == len(CUES) + 1  # no duplicates
    assert [c for c in serato_tags.read_hot_cues(path) if c.slot == 5] == list(existing)


def test_memory_cues_are_left_out_with_a_note(fixtures, tmp_path):
    path = copy_of(fixtures, "mp3", tmp_path)
    marked = (replace(CANDIDATES[0], memory=True), *CANDIDATES[1:])
    result = serato_tags.deliver(Track("f", (path,), 60.0, candidates=marked), path)
    assert result.ok and "Memory Cues" in result.reason
