"""Learning from approved corrections (feature 003 US4, research T7). Synthetic, no audio."""

from dataclasses import replace

from reallyhotcues.cues.colors import COLORS
from reallyhotcues.learning import Correction, learn, propose, score
from reallyhotcues.model import BeatMap, CueCandidate, Label, RawSegment, Rules
from reallyhotcues.store import Store

BEATS = tuple(x / 2 for x in range(4, 200))  # 120 BPM from 2.0 s: a bar every 2 s
BEAT_MAP = BeatMap(BEATS, BEATS[::4], 120.0)
SONG = [
    (Label.INTRO, 2),
    (Label.CHORUS, 18),
    (Label.VERSE, 34),
    (Label.CHORUS, 50),
    (Label.OUTRO, 66),
]


def raw(parts, end=90.0):
    ends = [start for _, start in parts[1:]] + [end]
    return tuple(
        RawSegment(float(start), float(e), label) for (label, start), e in zip(parts, ends)
    )


def correction(fp, parts=SONG, edit=lambda cues: cues):
    """A track whose analysis is `parts`; the DJ's final cues are `edit` of the proposal."""
    segments = raw(parts)
    analyzed = propose(Correction(fp, segments, BEAT_MAP, 0, (), (), ""), Rules())
    return Correction(
        fp, segments, BEAT_MAP, 0, analyzed, tuple(edit(list(analyzed))), "2026-12-02"
    )


def relabel(time, label):
    def edit(cues):
        return [replace(c, label=label, color=COLORS[label]) if c.time == time else c for c in cues]

    return edit


def move(time, to):
    return lambda cues: [replace(c, time=to) if c.time == time else c for c in cues]


def cue(label, time, hot=True, memory=True):
    return CueCandidate(label, time, str(label), COLORS[label], hot, memory)


def test_score_counts_unmatched_cues_and_changed_marks():
    proposed = (cue(Label.CHORUS, 10.0), cue(Label.VERSE, 20.0))
    final = (cue(Label.CHORUS, 10.2, memory=False), cue(Label.BRIDGE, 30.0))
    assert score(proposed, final, half_beat=0.25) == 3  # marks + unmatched Verse + unmatched Bridge
    assert score(proposed, proposed, half_beat=0.25) == 0


def test_a_rename_needs_three_tracks():
    two = [correction(fp, edit=relabel(34.0, Label.BRIDGE)) for fp in "ab"]
    assert learn(two).renames == {}
    three = [correction(fp, edit=relabel(34.0, Label.BRIDGE)) for fp in "abc"]
    rules = learn(three)
    assert rules.renames == {(Label.VERSE, Label.CHORUS, Label.CHORUS): Label.BRIDGE}
    assert rules.corrections_used == 3


def test_a_bar_offset_needs_three_tracks():
    assert learn([correction(fp, edit=move(66.0, 64.0)) for fp in "ab"]).offsets == {}
    rules = learn([correction(fp, edit=move(66.0, 64.0)) for fp in "abc"])
    assert rules.offsets == {Label.OUTRO: -1}
    applied = propose(correction("d"), rules)
    assert [c.time for c in applied if c.label is Label.OUTRO] == [64.0]


def test_phrase_bars_follow_the_djs_eight_bar_starts():
    # the model puts the Chorus at 29 s: 4-bar phrases snap it to 26, 8-bar phrases to 34
    parts = [(Label.INTRO, 2), (Label.CHORUS, 29), (Label.OUTRO, 66)]
    eights = [correction(fp, parts, move(26.0, 34.0)) for fp in "abc"]
    assert learn(eights).phrase_bars == 8
    assert learn([correction(fp, parts) for fp in "abc"]).phrase_bars == 4


def test_a_rule_that_worsens_leave_one_out_is_dropped():
    # 3 of 4 tracks rename (75 %), but the 4th, scored by the other three's rule, gets worse
    cs = [correction(fp, edit=relabel(34.0, Label.BRIDGE)) for fp in "abc"] + [correction("d")]
    assert learn(cs).renames == {}


def test_learning_is_deterministic():
    cs = [correction(fp, edit=move(66.0, 64.0)) for fp in "abc"]
    assert learn(cs) == learn(cs) == learn(list(reversed(cs)))


def test_corrections_persist_and_reset_empties_the_rules(tmp_path):
    store = Store(tmp_path / "s.db")
    cs = [correction(fp, edit=move(66.0, 64.0)) for fp in "abc"]
    for c in cs:
        store.save_correction(c)
    store.save_correction(cs[0])  # re-approval replaces, never duplicates
    assert sorted(store.corrections(), key=lambda c: c.fingerprint) == cs
    assert store.rules().offsets == {Label.OUTRO: -1}
    store.delete_corrections()
    assert store.rules() == Rules()
