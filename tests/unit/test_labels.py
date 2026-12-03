import pytest

from reallyhotcues.analysis.labels import map_labels, phrase_labels
from reallyhotcues.model import Label, Section
from reallyhotcues.model import RawSegment as S


def labels(segments, loudness):
    return [(s.label, s.start, s.end) for s in map_labels(segments, loudness)]


def test_direct_mapping_and_ignored():
    segs = [
        S(0, 1, "start"),
        S(1, 10, "intro"),
        S(10, 20, "verse"),
        S(20, 30, "chorus"),
        S(30, 40, "bridge"),
        S(40, 50, "break"),
        S(50, 60, "outro"),
        S(60, 61, "end"),
    ]
    assert [x[0] for x in labels(segs, [-20] * len(segs))] == [
        Label.INTRO,
        Label.VERSE,
        Label.CHORUS,
        Label.BRIDGE,
        Label.BREAKDOWN,
        Label.OUTRO,
    ]


def test_instrumental_is_drop_or_breakdown_against_chorus():
    segs = [S(0, 10, "chorus"), S(10, 20, "inst"), S(20, 30, "verse"), S(30, 40, "solo")]
    got = labels(segs, [-10.0, -9.0, -15.0, -18.0])
    assert [x[0] for x in got] == [Label.CHORUS, Label.DROP, Label.VERSE, Label.BREAKDOWN]


def test_instrumental_without_chorus_uses_track_median():
    segs = [S(0, 10, "verse"), S(10, 20, "inst"), S(20, 30, "verse"), S(30, 40, "inst")]
    got = labels(segs, [-12.0, -8.0, -12.0, -20.0])
    assert [x[0] for x in got] == [Label.VERSE, Label.DROP, Label.VERSE, Label.BREAKDOWN]


def test_adjacent_same_labels_merge():
    segs = [S(0, 10, "verse"), S(10, 20, "verse"), S(20, 30, "break"), S(30, 40, "inst")]
    got = labels(segs, [-10.0, -10.0, -20.0, -25.0])
    assert got == [(Label.VERSE, 0, 20), (Label.BREAKDOWN, 20, 40)]


def test_unknown_label_is_an_error():
    with pytest.raises(ValueError):
        map_labels([S(0, 1, "kazoo")], [-10.0])


def test_songformer_labels():
    """The strings SongFormer emits (T001: intro, verse, chorus, bridge, inst, outro, silence,
    pre-chorus) all map (research S4)."""
    segments = [
        S(0, 10, "intro"),
        S(10, 20, "verse"),
        S(20, 30, "pre-chorus"),
        S(30, 40, "chorus"),
        S(40, 50, "inst"),
        S(50, 60, "bridge"),
        S(60, 70, "outro"),
        S(70, 72, "silence"),
    ]
    loudness = [-20, -15, -14, -10, -8, -16, -18, -60]
    assert [s[0] for s in labels(segments, loudness)] == [
        Label.INTRO,
        Label.VERSE,
        Label.PRE_CHORUS,
        Label.CHORUS,
        Label.DROP,
        Label.BRIDGE,
        Label.OUTRO,
    ]


def test_unknown_songformer_label_raises():
    with pytest.raises(ValueError):
        map_labels([S(0, 10, "prechorus")], [-10])


# --- Pre-/Post-Chorus by phrase length (feature 003 US2, research T3) --------------------------

PHRASE = 8.0  # seconds per 4-bar phrase in these tests


def secs(*spec):
    """(label, phrases) pairs laid end to end from 0."""
    out, t, counts = [], 0.0, {}
    for label, n in spec:
        counts[label] = counts.get(label, 0) + 1
        out.append(Section(label, t, t + n * PHRASE, counts[label]))
        t += n * PHRASE
    return tuple(out)


def test_short_bridge_or_verse_before_chorus_is_pre_chorus():
    got = phrase_labels(secs((Label.VERSE, 4), (Label.BRIDGE, 1), (Label.CHORUS, 2)), PHRASE)
    assert [s.label for s in got] == [Label.VERSE, Label.PRE_CHORUS, Label.CHORUS]
    got = phrase_labels(secs((Label.CHORUS, 2), (Label.VERSE, 1), (Label.CHORUS, 2)), PHRASE)
    assert [s.label for s in got] == [Label.CHORUS, Label.PRE_CHORUS, Label.CHORUS]


def test_short_section_after_chorus_is_post_chorus():
    spec = ((Label.CHORUS, 2), (Label.DROP, 1), (Label.VERSE, 4), (Label.CHORUS, 2))
    got = phrase_labels(secs(*spec), PHRASE)
    assert [s.label for s in got] == [Label.CHORUS, Label.POST_CHORUS, Label.VERSE, Label.CHORUS]


def test_long_sections_and_other_contexts_keep_their_label():
    spec = ((Label.VERSE, 4), (Label.BRIDGE, 3), (Label.CHORUS, 2), (Label.BREAKDOWN, 2))
    spec += ((Label.CHORUS, 2),)  # breakdown between two choruses: not a post-chorus
    got = phrase_labels(secs(*spec), PHRASE)
    assert [s.label for s in got] == [s[0] for s in spec]
    assert [s.occurrence for s in got] == [1, 1, 1, 1, 2]
