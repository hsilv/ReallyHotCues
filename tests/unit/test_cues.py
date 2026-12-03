from dataclasses import replace

import pytest

from reallyhotcues.cues.build import (
    add,
    apply_cues,
    corrected,
    delete,
    downbeats,
    final_cues,
    mark,
    memory_cues,
    move,
    off_phrase,
    phrase_starts,
    quantize,
    relabel,
    reset,
    select,
    shift_bar,
)
from reallyhotcues.cues.colors import COLORS
from reallyhotcues.model import (
    MAX_CANDIDATES,
    BeatMap,
    CueCandidate,
    CueChoice,
    Flag,
    HotCue,
    Label,
    Section,
    TempoProfile,
    Track,
)
from reallyhotcues.model import RawSegment as S

DOWNBEATS = tuple(float(x) for x in range(2, 400, 2))  # a downbeat every 2 s from 2.0


def track(sections, existing=(), choice=None, profile=TempoProfile.CONSTANT, first_sound=None):
    beats = tuple(x / 2 for x in range(4, 800))
    return Track(
        fingerprint="f",
        paths=("/a.mp3",),
        duration=400.0,
        tempo_profile=profile,
        first_sound=first_sound,
        existing_hot_cues=existing,
        existing_cue_choice=choice,
        beat_map=BeatMap(beats, DOWNBEATS, 120.0),
        sections=sections,
    )


def ours(t):
    """Our delivered Hot Cues (existing ones have no label)."""
    return tuple(c for c in final_cues(t) if c.label is not None)


def sections_from(labels):
    segs = [S(10.0 * i + 0.7, 10.0 * i + 10.7, lab) for i, lab in enumerate(labels)]
    return quantize(segs, DOWNBEATS, 400.0)


def test_starts_snap_to_nearest_downbeat_and_first_is_first_downbeat():
    secs = quantize([S(0.3, 9.1, Label.INTRO), S(9.1, 20.9, Label.VERSE)], DOWNBEATS, 400.0)
    assert [(s.label, s.start) for s in secs] == [(Label.INTRO, 2.0), (Label.VERSE, 10.0)]
    assert secs[-1].end == 400.0


def test_collapsed_boundaries_keep_later_label_and_merge():
    segs = [S(1.0, 10.0, Label.INTRO), S(10.0, 10.4, Label.VERSE), S(10.4, 30, Label.CHORUS)]
    secs = quantize(segs, DOWNBEATS, 400.0)
    assert [(s.label, s.start) for s in secs] == [(Label.INTRO, 2.0), (Label.CHORUS, 10.0)]


def test_selection_priority_with_outro_right_after_chorus_and_drop():
    labels = [
        Label.INTRO,
        Label.VERSE,
        Label.PRE_CHORUS,
        Label.CHORUS,
        Label.VERSE,
        Label.PRE_CHORUS,
        Label.CHORUS,
        Label.BREAKDOWN,
        Label.DROP,
        Label.BRIDGE,
        Label.CHORUS,
        Label.OUTRO,
    ]
    secs = sections_from(labels)
    kept = select(secs, 8)
    kept_labels = [s.label for s in kept]
    assert kept_labels[0] is Label.INTRO
    assert kept_labels.count(Label.CHORUS) == 3 and Label.DROP in kept_labels
    assert Label.OUTRO in kept_labels
    assert [s.start for s in kept] == sorted(s.start for s in kept)
    assert (
        len(kept) == 8 and Label.BRIDGE not in kept_labels
    )  # fills in track order: verse, pre-chorus


def test_names_count_unslotted_sections_and_slots_are_chronological():
    labels = [Label.INTRO] + [Label.VERSE, Label.CHORUS] * 5 + [Label.OUTRO]
    t = apply_cues(track(sections_from(labels)))
    names = [c.name for c in ours(t)]
    assert names[0] == "Intro" and "Chorus 5" in names and "Outro" in names
    assert "Verse 1" in names  # numbers kept even though later verses got no slot
    assert [c.slot for c in ours(t)] == list(range(8))
    assert [c.time for c in ours(t)] == sorted(c.time for c in ours(t))
    assert all(c.time in DOWNBEATS for c in ours(t))


def test_colors_follow_label():
    t = apply_cues(track(sections_from([Label.INTRO, Label.CHORUS, Label.DROP])))
    assert [c.color for c in ours(t)] == [
        COLORS[Label.INTRO],
        COLORS[Label.CHORUS],
        COLORS[Label.DROP],
    ]
    assert COLORS[Label.FIRST_SOUND] == (255, 255, 255)


EXISTING = (HotCue(0, None, 1.0, "Mine A", (1, 1, 1)), HotCue(2, None, 5.0, "Mine B", (2, 2, 2)))


def test_skip_is_default_and_adds_nothing():
    t = apply_cues(track(sections_from([Label.INTRO, Label.CHORUS]), EXISTING))
    assert t.candidates == () and Flag.HAS_EXISTING_CUES in t.flags


def test_fill_uses_free_slots_and_flags_partial():
    labels = [Label.INTRO] + [Label.VERSE, Label.CHORUS] * 4
    t = apply_cues(track(sections_from(labels), EXISTING, CueChoice.FILL))
    assert [c.slot for c in ours(t)] == [1, 3, 4, 5, 6, 7]
    assert Flag.PARTIALLY_FILLED in t.flags
    assert [c.slot for c in final_cues(t)] == list(range(8))
    assert t.replaced_cues == ()


def test_redo_replaces_and_lists_replaced():
    t = apply_cues(track(sections_from([Label.INTRO, Label.CHORUS]), EXISTING, CueChoice.REDO))
    assert [c.slot for c in ours(t)] == [0, 1]
    assert t.replaced_cues == EXISTING
    assert final_cues(t) == ours(t)


def test_no_beat_gives_exactly_one_first_sound_cue():
    t = apply_cues(track((), profile=TempoProfile.NO_BEAT, first_sound=0.73))
    assert len(ours(t)) == 1
    cue = ours(t)[0]
    assert (cue.slot, cue.label, cue.time, cue.name) == (0, Label.FIRST_SOUND, 0.73, "First Sound")


def test_occurrence_counts_every_section():
    secs = sections_from([Label.VERSE, Label.CHORUS, Label.VERSE, Label.CHORUS])
    assert [(s.label, s.occurrence) for s in secs] == [
        (Label.VERSE, 1),
        (Label.CHORUS, 1),
        (Label.VERSE, 2),
        (Label.CHORUS, 2),
    ]
    assert isinstance(secs[0], Section)


def test_candidates_mark_hot_and_memory_by_priority():
    labels = [Label.INTRO] + [Label.VERSE, Label.CHORUS] * 5 + [Label.OUTRO]  # 12 sections
    t = apply_cues(track(sections_from(labels)))
    assert len(t.candidates) == 12 and t.analyzed_candidates == t.candidates
    assert sum(c.hot for c in t.candidates) == 8 and sum(c.memory for c in t.candidates) == 10
    assert all(c.memory for c in t.candidates if c.hot)  # memory is a superset by priority
    assert [c.time for c in t.candidates] == sorted(c.time for c in t.candidates)
    assert len(memory_cues(t)) == 10 and not corrected(t)


def test_more_than_16_sections_keep_16_by_priority():
    labels = [Label.INTRO] + [Label.VERSE, Label.CHORUS] * 10 + [Label.OUTRO]
    t = apply_cues(track(sections_from(labels)))
    assert len(t.candidates) == MAX_CANDIDATES
    kept = {c.name for c in t.candidates}
    assert {"Intro", "Outro"} <= kept and all(f"Chorus {i}" in kept for i in range(1, 11))


def test_fill_shrinks_the_hot_limit():
    labels = [Label.INTRO] + [Label.VERSE, Label.CHORUS] * 4
    t = apply_cues(track(sections_from(labels), EXISTING, CueChoice.FILL))
    assert t.hot_limit == 6 and sum(c.hot for c in t.candidates) == 6


def test_candidate_limits_are_enforced():
    c = [CueCandidate(Label.VERSE, float(i), "V", (0, 0, 0), hot=True) for i in range(9)]
    with pytest.raises(ValueError, match="Hot Cues"):
        replace(track(()), candidates=tuple(c))
    same = (CueCandidate(Label.VERSE, 1.0, "V", (0, 0, 0)),) * 2
    with pytest.raises(ValueError, match="share a position"):
        replace(track(()), candidates=same)


# --- phrase grid (feature 003 US2, research T2) ------------------------------------------------

BAR = 2.0  # DOWNBEATS are 2 s apart


def test_phrase_anchor_follows_the_boundary_majority():
    segs = [S(2.0, 12.0, Label.INTRO), S(12.0, 28.0, Label.VERSE), S(28.0, 44.0, Label.CHORUS)]
    # boundaries at 12 s and 28 s are downbeat indices 5 and 13: both 1 mod 4
    assert phrase_starts(DOWNBEATS, segs)[:3] == (4.0, 12.0, 20.0)


def test_phrase_anchor_tie_goes_to_bar_one():
    segs = [S(2.0, 4.0, Label.INTRO), S(4.0, 10.0, Label.VERSE), S(10.0, 19.0, Label.CHORUS)]
    assert phrase_starts(DOWNBEATS, segs)[0] == 2.0  # votes: index 1 and index 4 (0 mod 4)


def test_boundaries_snap_to_phrase_starts_at_any_distance_and_flag_long_moves():
    grid = (2.0, 10.0, 18.0, 26.0, 34.0)  # 4-bar phrases from bar 1
    segs = [S(2.0, 13.0, Label.VERSE), S(13.0, 21.0, Label.CHORUS)]  # 13 s: 1.5 bars past 10
    secs = quantize(segs, grid, 400.0)
    assert [s.start for s in secs] == [2.0, 10.0]
    assert off_phrase(segs, grid, BAR)
    assert not off_phrase([S(2.0, 11.0, Label.VERSE), S(11.0, 20, Label.CHORUS)], grid, BAR)


def test_three_four_phrases_are_four_bars_of_three_beats():
    downbeats = tuple(1.5 * i for i in range(1, 60))  # 3/4 at 120 BPM: a bar every 1.5 s
    starts = phrase_starts(downbeats, [S(1.5, 50, Label.VERSE)])
    assert starts[:3] == (1.5, 7.5, 13.5)


# --- editing (feature 003 US3, research T5) ----------------------------------------------------


def edited():
    labels = [Label.INTRO, Label.VERSE, Label.CHORUS, Label.VERSE, Label.CHORUS, Label.OUTRO]
    return apply_cues(track(sections_from(labels)))  # beats every 0.5 s, downbeats every 2 s


def test_bar_shift_moves_downbeats_along_the_beats():
    t = replace(edited(), bar_shift=1)
    assert downbeats(t)[:3] == (2.5, 4.5, 6.5)


def test_move_snaps_to_the_nearest_beat_at_any_distance():
    t = edited()
    first = t.candidates[1].time
    moved = move(t, first, first + 7.3)
    assert first + 7.5 in [c.time for c in moved.candidates] and corrected(moved)


def test_move_onto_another_cue_is_refused():
    t = edited()
    with pytest.raises(ValueError, match="share a position"):
        move(t, t.candidates[1].time, t.candidates[2].time)


def test_add_delete_relabel_and_mark():
    t = edited()
    t = add(t, 101.1, Label.POST_CHORUS)
    new = next(c for c in t.candidates if c.time == 101.0)
    assert (new.label, new.name, new.color) == (
        Label.POST_CHORUS,
        "Post-Chorus",
        COLORS[Label.POST_CHORUS],
    )
    assert not new.hot and not new.memory
    t = relabel(t, 101.0, Label.BRIDGE)
    assert next(c for c in t.candidates if c.time == 101.0).name == "Bridge"
    t = mark(t, 101.0, hot=False, memory=True)
    assert next(c for c in t.candidates if c.time == 101.0).memory
    t = delete(t, 101.0)
    assert 101.0 not in [c.time for c in t.candidates]


def test_names_renumber_after_a_relabel():
    t = edited()
    verse2 = next(c for c in t.candidates if c.name == "Verse 2")
    t = relabel(t, verse2.time, Label.CHORUS)
    assert [c.name for c in t.candidates if c.label is Label.CHORUS] == [
        "Chorus 1",
        "Chorus 2",
        "Chorus 3",
    ]


def test_limits_refuse_a_ninth_hot_and_a_seventeenth_cue():
    t = edited()
    for i in range(10):
        t = add(t, 200.0 + 2 * i, Label.VERSE)
    with pytest.raises(ValueError, match="at most 16"):
        add(t, 300.0, Label.VERSE)
    free = [c.time for c in t.candidates if not c.hot]
    for time in free[:2]:
        t = mark(t, time, hot=True, memory=False)
    with pytest.raises(ValueError, match="Hot Cues"):
        mark(t, free[2], hot=True, memory=False)


def test_shift_bar_moves_every_cue_and_normalizes():
    t = edited()
    times = [c.time for c in t.candidates]
    shifted = shift_bar(t, 1)
    assert [c.time for c in shifted.candidates] == [x + 0.5 for x in times]
    assert shifted.bar_shift == 1 and shift_bar(shifted, -1).bar_shift == 0
    assert shift_bar(replace(t, bar_shift=3), 1).bar_shift == 0  # 4 beats per bar


def test_reset_restores_the_analysis():
    t = edited()
    changed = shift_bar(move(t, t.candidates[1].time, 55.0), 1)
    back = reset(changed)
    assert back.candidates == t.analyzed_candidates and back.bar_shift == 0
    assert not corrected(back)
