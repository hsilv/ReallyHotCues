import json

from reallyhotcues.model import (
    BeatMap,
    CueCandidate,
    CueChoice,
    DeliveryResult,
    Flag,
    HotCue,
    Label,
    RawSegment,
    Section,
    SectionModel,
    Status,
    Target,
    TempoProfile,
    Track,
)
from reallyhotcues.store import Store, from_json, to_json


def sample_track(paths=("/music/a.mp3",)) -> Track:
    return Track(
        fingerprint="abc",
        paths=paths,
        duration=180.0,
        status=Status.APPROVED,
        tempo_profile=TempoProfile.VARIABLE,
        first_sound=0.5,
        existing_hot_cues=(HotCue(3, None, 10.0, "Mine", (1, 2, 3)),),
        existing_cue_choice=CueChoice.FILL,
        flags=frozenset({Flag.VARIABLE_TEMPO, Flag.HAS_EXISTING_CUES}),
        beat_map=BeatMap((0.5, 1.0, 1.5, 2.0, 2.5), (0.5, 2.5), 120.0),
        sections=(Section(Label.INTRO, 0.5, 2.5, 1), Section(Label.CHORUS, 2.5, 180.0, 1)),
        candidates=(CueCandidate(Label.INTRO, 0.5, "Intro", (46, 134, 255), True, True),),
        analyzed_candidates=(CueCandidate(Label.INTRO, 0.5, "Intro", (46, 134, 255), True, False),),
        bar_shift=1,
        raw_segments=(RawSegment(0.4, 2.4, "Intro"),),
        delivery=(DeliveryResult(Target.SERATO_TAGS, "/music/a.mp3", False, "read-only file"),),
        section_model=SectionModel.SONGFORMER,
        peaks=(0.0, 0.5, 1.0),
    )


def test_round_trip(tmp_path):
    store = Store(tmp_path / "s.sqlite3")
    track = sample_track()
    store.save(track)
    assert store.load("abc") == track


def test_lookup_by_fingerprint_after_rename(tmp_path):
    store = Store(tmp_path / "s.sqlite3")
    store.save(sample_track(("/music/old name.mp3",)))
    reopened = Store(tmp_path / "s.sqlite3")
    assert reopened.load("abc").status is Status.APPROVED
    assert reopened.load("missing") is None


def test_setting_survives_a_new_store(tmp_path):
    Store(tmp_path / "s.sqlite3").set_setting("section_model", "songformer")
    assert Store(tmp_path / "s.sqlite3").section_model() is SectionModel.SONGFORMER


def test_missing_model_setting_is_all_in_one(tmp_path):
    assert Store(tmp_path / "s.sqlite3").section_model() is SectionModel.ALL_IN_ONE


def test_row_saved_before_model_choice_loads_as_all_in_one():
    data = json.loads(to_json(sample_track()))
    del data["section_model"]
    assert from_json(json.dumps(data)).section_model is SectionModel.ALL_IN_ONE


def test_rows_from_before_feature_003_load_hot_cues_as_hot_candidates(tmp_path):
    track = sample_track()
    data = json.loads(to_json(track))
    for key in ("candidates", "analyzed_candidates", "bar_shift", "raw_segments"):
        del data[key]
    data["hot_cues"] = [
        {"slot": 0, "label": "Intro", "time": 0.5, "name": "Intro", "color": [1, 2, 3]}
    ]
    loaded = from_json(json.dumps(data))
    cue = CueCandidate(Label.INTRO, 0.5, "Intro", (1, 2, 3), True, False)
    assert loaded.candidates == loaded.analyzed_candidates == (cue,)
    assert loaded.bar_shift == 0 and loaded.raw_segments == ()
