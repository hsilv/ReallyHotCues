"""Mixing rules as pure functions: sections to Hot Cues (FR-004, FR-005, FR-006, FR-008b)."""

from collections import Counter
from dataclasses import replace

import numpy as np

from reallyhotcues.cues.colors import COLORS
from reallyhotcues.model import (
    MAX_CANDIDATES,
    MAX_HOT,
    MAX_MEMORY,
    CueCandidate,
    CueChoice,
    Flag,
    HotCue,
    Label,
    RawSegment,
    Section,
    TempoProfile,
    Track,
)

MIX_IN = (Label.CHORUS, Label.DROP)


def quantize(
    segments: list[RawSegment], grid: tuple[float, ...], duration: float
) -> tuple[Section, ...]:
    """Snap each section start to the nearest grid time (phrase starts, feature 003); the first
    section starts at the first one.

    Boundaries that collapse onto the same grid time keep the later label; neighbors with the same
    label merge. Occurrence counts every section of a label in track order (FR-005).
    """
    if not segments or not grid:
        return ()
    times = np.array(grid)
    items: list[tuple[Label, float]] = []
    for i, seg in enumerate(segments):
        start = float(times[0]) if i == 0 else float(times[np.argmin(np.abs(times - seg.start))])
        while items and start <= items[-1][1]:
            items.pop()  # the earlier section collapsed to zero length
        items.append((Label(seg.label), start))
    return sections_from(items, duration)


def sections_from(items: list[tuple[Label, float]], duration: float) -> tuple[Section, ...]:
    """(label, start) in time order to Sections: same-label neighbors merge, occurrences count."""
    merged: list[tuple[Label, float]] = []
    for label, start in items:
        if not merged or merged[-1][0] != label:
            merged.append((label, start))
    counts: Counter[Label] = Counter()
    sections = []
    for i, (label, start) in enumerate(merged):
        counts[label] += 1
        end = merged[i + 1][1] if i + 1 < len(merged) else max(duration, start + 0.001)
        sections.append(Section(label, start, end, counts[label]))
    return tuple(sections)


def phrase_starts(
    downbeats: tuple[float, ...], segments: list[RawSegment], phrase_bars: int = 4
) -> tuple[float, ...]:
    """Every `phrase_bars`-th downbeat, from the bar (mod phrase_bars) most section boundaries
    fall nearest to; a tie goes to bar 1 (research T2)."""
    if not downbeats:
        return ()
    bars = np.array(downbeats)
    votes = [int(np.argmin(np.abs(bars - s.start))) % phrase_bars for s in segments[1:]]
    anchor = int(np.bincount(votes, minlength=phrase_bars).argmax()) if votes else 0
    return tuple(downbeats[anchor::phrase_bars])


def off_phrase(segments: list[RawSegment], grid: tuple[float, ...], bar: float) -> bool:
    """True when snapping moved any boundary more than one bar (Flag.OFF_PHRASE)."""
    times = np.array(grid)
    return any(float(np.min(np.abs(times - s.start))) > bar for s in segments[1:])


def cue_name(section: Section, sections: tuple[Section, ...]) -> str:
    repeats = sum(s.label == section.label for s in sections) > 1
    return _name(section.label, section.occurrence, repeats)


def _name(label: Label, occurrence: int, repeats: bool) -> str:
    """ "Chorus 2" when the label repeats, else "Chorus" (FR-005)."""
    return f"{label} {occurrence}" if repeats else str(label)


def priority(sections: tuple[Section, ...]) -> list[int]:
    """FR-006 priority (feature 001): first section, Chorus/Drop starts, Outro, then the rest."""
    order = [0] if sections else []
    order += [i for i, s in enumerate(sections) if s.label in MIX_IN]
    order += [i for i, s in enumerate(sections) if s.label is Label.OUTRO]
    order += range(len(sections))
    return list(dict.fromkeys(order))


def select(sections: tuple[Section, ...], capacity: int) -> list[Section]:
    """The `capacity` highest-priority sections, in track order."""
    return [sections[i] for i in sorted(priority(sections)[:capacity])]


def candidates(track: Track) -> tuple[CueCandidate, ...]:
    """Analysis' cue candidates with their preselected marks (FR-009, FR-009a, research T4)."""
    if track.tempo_profile is TempoProfile.NO_BEAT:
        if track.first_sound is None:
            return ()
        label = Label.FIRST_SOUND
        hot = track.hot_limit > 0
        return (CueCandidate(label, track.first_sound, str(label), COLORS[label], hot, True),)
    order = priority(track.sections)[:MAX_CANDIDATES]
    hot, memory = set(order[: track.hot_limit]), set(order[:MAX_MEMORY])
    return tuple(
        CueCandidate(
            s.label, s.start, cue_name(s, track.sections), COLORS[s.label], i in hot, i in memory
        )
        for i, s in ((i, track.sections[i]) for i in sorted(order))
    )


def apply_cues(track: Track) -> Track:
    """Return the track with candidates, replaced_cues and cue flags set for its FR-008b choice."""
    flags = set(track.flags) - {Flag.PARTIALLY_FILLED, Flag.HAS_EXISTING_CUES}
    if track.existing_hot_cues:
        flags.add(Flag.HAS_EXISTING_CUES)
    choice = track.effective_choice
    if choice is CueChoice.SKIP:
        cues = ()
    else:
        cues = candidates(track)
        if choice is CueChoice.FILL and len(track.sections) > track.hot_limit:
            flags.add(Flag.PARTIALLY_FILLED)
    replaced = track.existing_hot_cues if choice is CueChoice.REDO else ()
    return replace(
        track,
        candidates=cues,
        analyzed_candidates=cues,
        replaced_cues=replaced,
        flags=frozenset(flags),
    )


def kept_cues(track: Track) -> tuple[HotCue, ...]:
    """Existing Hot Cues that stay in their slots: all of them under Fill, none otherwise."""
    return track.existing_hot_cues if track.effective_choice is CueChoice.FILL else ()


def final_cues(track: Track) -> tuple[HotCue, ...]:
    """Hot Cues after delivery: kept existing ones (Fill) plus the hot candidates, whose slots
    are the free ones in chronological order (FR-009b)."""
    kept = kept_cues(track)
    taken = {c.slot for c in kept}
    free = [s for s in range(MAX_HOT) if s not in taken]
    hot = sorted((c for c in track.candidates if c.hot), key=lambda c: c.time)
    ours = [HotCue(slot, c.label, c.time, c.name, c.color) for slot, c in zip(free, hot)]
    return tuple(sorted((*kept, *ours), key=lambda c: c.slot))


def memory_cues(track: Track) -> tuple[CueCandidate, ...]:
    return tuple(sorted((c for c in track.candidates if c.memory), key=lambda c: c.time))


def slot_of(candidate: CueCandidate, track: Track) -> int | None:
    """The Hot Cue slot a candidate will be delivered in, None when not hot."""
    return next((c.slot for c in final_cues(track) if c.label and c.time == candidate.time), None)


def corrected(track: Track) -> bool:
    """The DJ changed the cues or the grid (data-model.md derived values)."""
    return track.candidates != track.analyzed_candidates or track.bar_shift != 0


# --- editing (feature 003 US3, research T5): each returns a new Track or raises ValueError ------


def downbeats(track: Track) -> tuple[float, ...]:
    """The model's downbeats moved `bar_shift` beats along the beat grid (data-model.md)."""
    if not track.beat_map or not track.bar_shift:
        return track.beat_map.downbeats if track.beat_map else ()
    beats = track.beat_map.beats
    idx = np.searchsorted(beats, track.beat_map.downbeats) + track.bar_shift
    return tuple(beats[i] for i in idx if 0 <= i < len(beats))


def _snap(track: Track, time: float) -> float:
    """Nearest beat, at any distance (FR-012); unchanged without a beat grid."""
    if not track.beat_map or not track.beat_map.beats:
        return time
    beats = np.array(track.beat_map.beats)
    return float(beats[np.argmin(np.abs(beats - time))])


def _find(track: Track, time: float) -> CueCandidate:
    for c in track.candidates:
        if abs(c.time - time) < 1e-3:
            return c
    raise ValueError("No cue at that position.")


def _with(track: Track, cues) -> Track:
    """Candidates in time order, renamed by label occurrence among themselves (FR-005)."""
    cues = sorted(cues, key=lambda c: c.time)
    totals = Counter(c.label for c in cues)
    seen: Counter[Label] = Counter()
    named = []
    for c in cues:
        seen[c.label] += 1
        named.append(replace(c, name=_name(c.label, seen[c.label], totals[c.label] > 1)))
    return replace(track, candidates=tuple(named))  # Track validates the limits


def _swap(track: Track, time: float, new: CueCandidate | None) -> Track:
    old = _find(track, time)
    return _with(track, [c for c in track.candidates if c is not old] + ([new] if new else []))


def move(track: Track, time: float, to_time: float) -> Track:
    return _swap(track, time, replace(_find(track, time), time=_snap(track, to_time)))


def add(track: Track, time: float, label: Label | str) -> Track:
    label = Label(label)
    new = CueCandidate(label, _snap(track, time), str(label), COLORS[label])
    return _with(track, [*track.candidates, new])


def delete(track: Track, time: float) -> Track:
    return _swap(track, time, None)


def relabel(track: Track, time: float, label: Label | str) -> Track:
    label = Label(label)
    return _swap(track, time, replace(_find(track, time), label=label, color=COLORS[label]))


def mark(track: Track, time: float, hot: bool, memory: bool) -> Track:
    return _swap(track, time, replace(_find(track, time), hot=hot, memory=memory))


def beats_per_bar(track: Track) -> int:
    bm = track.beat_map
    if not bm or len(bm.downbeats) < 2 or len(bm.beats) < 2:
        return 4
    return max(1, round(float(np.median(np.diff(bm.downbeats)) / np.median(np.diff(bm.beats)))))


def shift_bar(track: Track, beats: int) -> Track:
    """Bar 1 moves `beats` beats; every candidate moves with it (FR-012a)."""
    if not track.beat_map or not track.beat_map.beats:
        raise ValueError("This track has no beat grid.")
    grid = track.beat_map.beats
    moved = []
    for c in track.candidates:
        i = grid.index(_snap(track, c.time)) + beats
        if not 0 <= i < len(grid):
            raise ValueError("A cue would move outside the track.")
        moved.append(replace(c, time=grid[i]))
    shifted = replace(track, bar_shift=(track.bar_shift + beats) % beats_per_bar(track))
    return _with(shifted, moved)


def reset(track: Track) -> Track:
    return replace(track, candidates=track.analyzed_candidates, bar_shift=0)


def bar_number(cue: HotCue | CueCandidate, downbeats: tuple[float, ...]) -> int | None:
    """1-based index of the cue's downbeat (FR-009), None for a First Sound cue."""
    try:
        return downbeats.index(cue.time) + 1
    except ValueError:
        return None
