"""Decoded audio to an analyzed Track: beats, sections, labels, cues (research R2-R6)."""

import numpy as np

from reallyhotcues.analysis.beats import analyze_beats
from reallyhotcues.analysis.labels import map_labels, phrase_labels
from reallyhotcues.analysis.sections import detect_sections
from reallyhotcues.audio import Decoded, first_sound, loudness_db, peaks
from reallyhotcues.cues.build import apply_cues, off_phrase, phrase_starts, quantize
from reallyhotcues.device import make_deterministic, run_with_cpu_fallback
from reallyhotcues.model import (
    NO_RULES,
    CueChoice,
    Flag,
    HotCue,
    RawSegment,
    Rules,
    Section,
    SectionModel,
    Status,
    TempoProfile,
    Track,
)


def structure(
    segments: tuple[RawSegment, ...],
    downbeats: tuple[float, ...],
    duration: float,
    rules: Rules = NO_RULES,
) -> tuple[tuple[Section, ...], bool]:
    """Mapped segments to phrase-snapped, Pre-/Post-Chorus-labeled sections with the learned rules
    applied, and whether a boundary moved more than a bar (research T2, T3, T7). Learning replays
    this same function on stored input."""
    if not segments or len(downbeats) < 2:
        return (), False
    phrases = phrase_starts(downbeats, list(segments), rules.phrase_bars)
    grid = tuple(sorted({downbeats[0], *phrases}))  # a pickup before the first phrase is a section
    bar = (downbeats[-1] - downbeats[0]) / (len(downbeats) - 1)
    sections = phrase_labels(quantize(list(segments), grid, duration), bar * rules.phrase_bars)
    return learned(sections, rules, downbeats, duration), off_phrase(list(segments), grid, bar)


def learned(
    sections: tuple[Section, ...], rules: Rules, downbeats: tuple[float, ...], duration: float
) -> tuple[Section, ...]:
    """Learned renames by (label, previous, next), then learned whole-bar offsets (research T7)."""
    if not sections or not (rules.renames or rules.offsets):
        return sections
    bars = np.array(downbeats)
    moved = []
    for i, s in enumerate(sections):
        prev = sections[i - 1].label if i else None
        nxt = sections[i + 1].label if i + 1 < len(sections) else None
        label = rules.renames.get((s.label, prev, nxt), s.label)
        k = int(np.argmin(np.abs(bars - s.start))) + rules.offsets.get(label, 0)
        moved.append(RawSegment(downbeats[min(max(k, 0), len(downbeats) - 1)], s.end, label))
    return quantize(moved, downbeats, duration)  # collapses and merges as analysis does


def analyze_track(
    decoded: Decoded,
    fingerprint: str,
    paths: tuple[str, ...],
    existing_hot_cues: tuple[HotCue, ...] = (),
    existing_cue_choice: CueChoice | None = None,
    device: str | None = None,
    section_model: SectionModel = SectionModel.ALL_IN_ONE,
    rules: Rules = NO_RULES,
) -> Track:
    make_deterministic()
    beat_map, profile, flags = run_with_cpu_fallback(lambda d: analyze_beats(decoded, d), device)
    sections, segments = (), ()
    if profile is not TempoProfile.NO_BEAT:
        raw = run_with_cpu_fallback(lambda d: detect_sections(decoded, d, section_model), device)
        loudness = [loudness_db(decoded, s.start, s.end) for s in raw]
        segments = tuple(map_labels(raw, loudness))
        sections, moved = structure(segments, beat_map.downbeats, decoded.duration, rules)
        if moved:
            flags = flags | {Flag.OFF_PHRASE}
    track = Track(
        fingerprint=fingerprint,
        paths=paths,
        duration=decoded.duration,
        status=Status.ANALYZED,
        tempo_profile=profile,
        first_sound=first_sound(decoded),
        existing_hot_cues=existing_hot_cues,
        existing_cue_choice=existing_cue_choice,
        flags=flags,
        beat_map=beat_map,
        sections=sections,
        raw_segments=segments,
        section_model=section_model,
        peaks=tuple(round(p, 4) for p in peaks(decoded)),
    )
    return apply_cues(track)
