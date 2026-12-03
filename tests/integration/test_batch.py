"""FR-001, FR-011, FR-012: recursive scan, skip-and-continue, copies, re-runs, report, delivery."""

import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from reallyhotcues import batch as batches
from reallyhotcues.cues.build import apply_cues, corrected, final_cues, move, shift_bar
from reallyhotcues.export import serato_tags
from reallyhotcues.model import (
    BeatMap,
    Flag,
    Label,
    RawSegment,
    Section,
    SectionModel,
    Status,
    Target,
    TempoProfile,
    Track,
)
from reallyhotcues.store import Store


class FakeAnalyzer:
    """Stands in for the ML models: the batch rules are what is under test here."""

    def __init__(self):
        self.calls: list[str] = []
        self.models: list[SectionModel] = []

    def __call__(
        self, decoded, fp, paths, existing=(), choice=None, section_model=None, rules=None
    ):
        self.calls.append(paths[0])
        self.models.append(section_model)
        beats = tuple(0.5 + 0.5 * i for i in range(int(decoded.duration * 2) - 1))  # 120 BPM
        track = Track(
            fingerprint=fp,
            paths=paths,
            duration=decoded.duration,
            status=Status.ANALYZED,
            tempo_profile=TempoProfile.VARIABLE,
            flags=frozenset({Flag.VARIABLE_TEMPO}),
            existing_hot_cues=existing,
            beat_map=BeatMap(beats, beats[::4], 120.0),
            sections=(
                Section(Label.INTRO, 0.5, 2.5, 1),
                Section(Label.CHORUS, 2.5, decoded.duration, 1),
            ),
        )
        return apply_cues(track)


@pytest.fixture
def folder(fixtures, tmp_path):
    root = tmp_path / "crate"
    (root / "sub").mkdir(parents=True)
    shutil.copy(fixtures["constant"].paths["mp3"], root / "a.mp3")
    shutil.copy(fixtures["constant"].paths["mp3"], root / "sub" / "a copy.mp3")  # same audio
    shutil.copy(fixtures["stepped"].paths["flac"], root / "sub" / "b.flac")
    (root / "cover.jpg").write_bytes(b"\xff\xd8 not audio")
    (root / "broken.mp3").write_bytes(b"this is not an mp3")
    return root


def run(folder, store, analyzer, reanalyze=False):
    b = batches.new_batch(str(folder))
    batches.run(b, store, reanalyze=reanalyze, analyze=analyzer)
    return b


def test_scan_skip_copies_and_report(folder, tmp_path):
    store, analyzer = Store(tmp_path / "s.db"), FakeAnalyzer()
    b = run(folder, store, analyzer)

    assert b.phase == "done" and len(b.tracks) == 2
    copies = next(t for t in b.tracks.values() if len(t.paths) == 2)
    assert {Path(p).name for p in copies.paths} == {"a.mp3", "a copy.mp3"}
    assert {Path(p).name: r for p, r in b.skipped} == {
        "cover.jpg": "unsupported format",
        "broken.mp3": "could not be decoded (InvalidDataError)",
    }
    r = batches.report(b)
    assert (r.processed, r.flagged, len(r.skipped), len(r.duplicates)) == (2, 2, 2, 1)


def test_rerun_rules(folder, tmp_path):
    store, analyzer = Store(tmp_path / "s.db"), FakeAnalyzer()
    b = run(folder, store, analyzer)
    fps = list(b.tracks)
    batches.set_status(b, store, [fps[0]], Status.REJECTED)  # the other stays "analyzed"

    analyzer.calls.clear()
    b2 = run(folder, store, analyzer)
    assert (
        len(analyzer.calls) == 1 and b2.tracks[fps[0]].status is Status.ANALYZED
    )  # rejected redone

    analyzer.calls.clear()
    run(folder, store, analyzer, reanalyze=True)
    assert len(analyzer.calls) == 2

    analyzer.calls.clear()
    batches.reanalyze(b2, store, fps[1], analyze=analyzer)
    assert len(analyzer.calls) == 1


def test_delivery_reaches_every_copy_and_warns(folder, tmp_path):
    store, analyzer = Store(tmp_path / "s.db"), FakeAnalyzer()
    b = run(folder, store, analyzer)
    batches.set_status(b, store, list(b.tracks), Status.APPROVED)

    batches.deliver(b, store)

    assert all(t.status is Status.DELIVERED for t in b.tracks.values())
    serato = [r for t in b.tracks.values() for r in t.delivery if r.target is Target.SERATO_TAGS]
    assert len(serato) == 3 and all(r.ok for r in serato)  # both copies tagged
    r = batches.report(b)
    assert [Path(p).name for p, _ in r.outputs] == ["rekordbox.xml", "ReallyHotCues.nml"]
    assert all("may replace Hot Cues" in w for _, w in r.outputs)
    assert Path(r.outputs[0][0]).parent == folder / batches.DEFAULT_OUTPUT
    # the export folder is not scanned as input next time
    assert not any("ReallyHotCues export" in p for p, _ in run(folder, store, analyzer).skipped)


def test_rejected_tracks_are_never_delivered(folder, tmp_path):
    store, analyzer = Store(tmp_path / "s.db"), FakeAnalyzer()
    b = run(folder, store, analyzer)
    batches.set_status(b, store, list(b.tracks), Status.REJECTED)
    batches.deliver(b, store)
    assert all(t.status is Status.REJECTED and not t.delivery for t in b.tracks.values())
    assert b.outputs == []


def test_analysis_uses_the_active_model(folder, tmp_path):
    store = Store(tmp_path / "s.sqlite3")
    store.set_setting("section_model", SectionModel.SONGFORMER)
    analyzer = FakeAnalyzer()
    run(folder, store, analyzer)
    assert analyzer.models and set(analyzer.models) == {SectionModel.SONGFORMER}


# --- editing (feature 003 US3) -----------------------------------------------------------------


def test_an_edit_reopens_a_delivered_track_and_redelivery_replaces_its_cues(folder, tmp_path):
    store, analyzer = Store(tmp_path / "s.db"), FakeAnalyzer()
    b = run(folder, store, analyzer)
    fp = next(fp for fp, t in b.tracks.items() if len(t.paths) == 1)
    batches.set_status(b, store, [fp], Status.APPROVED)
    batches.deliver(b, store)
    assert b.tracks[fp].status is Status.DELIVERED

    first = b.tracks[fp].candidates[1].time
    track = batches.edit(b, store, fp, lambda t: move(t, first, first - 0.5))
    assert track.status is Status.ANALYZED and corrected(track)
    assert store.load(fp) == track  # saved at once (FR-013)

    batches.set_status(b, store, [fp], Status.APPROVED)
    batches.deliver(b, store)
    path = b.tracks[fp].paths[0]
    in_file = serato_tags.read_hot_cues(path)
    assert sorted(c.time for c in in_file) == sorted(c.time for c in final_cues(b.tracks[fp]))


def test_reanalysis_keeps_corrections_unless_discarded(folder, tmp_path):
    store, analyzer = Store(tmp_path / "s.db"), FakeAnalyzer()
    b = run(folder, store, analyzer)
    fp = next(iter(b.tracks))
    t = batches.edit(b, store, fp, lambda t: shift_bar(t, 1))
    kept = batches.reanalyze(b, store, fp, analyze=analyzer)
    assert kept.candidates == t.candidates and kept.bar_shift == 1
    fresh = batches.reanalyze(b, store, fp, analyze=analyzer, discard_corrections=True)
    assert not corrected(fresh)


def test_approving_a_corrected_track_records_it_for_learning(folder, tmp_path):
    store, analyzer = Store(tmp_path / "s.db"), FakeAnalyzer()
    b = run(folder, store, analyzer)
    fp = next(iter(b.tracks))
    b.tracks[fp] = replace(b.tracks[fp], raw_segments=(RawSegment(0.5, 2.5, Label.INTRO),))
    batches.set_status(b, store, [fp], Status.APPROVED)
    assert store.corrections() == []  # nothing corrected, nothing to learn
    batches.edit(b, store, fp, lambda t: shift_bar(t, 1))
    batches.set_status(b, store, [fp], Status.APPROVED)
    assert [c.fingerprint for c in store.corrections()] == [fp]
    batches.set_status(b, store, [fp], Status.REJECTED)
    assert store.corrections() == []  # counts only while approved
