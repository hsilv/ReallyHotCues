"""Model labels to spec labels; the single owner of this mapping (research R3)."""

from statistics import median

from reallyhotcues.cues.build import sections_from
from reallyhotcues.model import Label, RawSegment, Section

DIRECT = {
    "intro": Label.INTRO,
    "verse": Label.VERSE,
    "chorus": Label.CHORUS,
    "bridge": Label.BRIDGE,
    "outro": Label.OUTRO,
    "break": Label.BREAKDOWN,
    "pre-chorus": Label.PRE_CHORUS,  # SongFormer (research S4)
}
INSTRUMENTAL = {"inst", "solo"}  # Drop if at least as loud as the Chorus, else Breakdown
IGNORED = {"start", "end", "silence"}  # never a section, never a cue (silence: SongFormer)


def map_labels(segments: list[RawSegment], loudness: list[float]) -> list[RawSegment]:
    """Return segments relabeled with spec Label values, ignored ones dropped, neighbors merged.

    loudness[i] is the RMS level (dBFS) of segments[i].
    """
    unknown = {s.label for s in segments} - DIRECT.keys() - INSTRUMENTAL - IGNORED
    if unknown:
        raise ValueError(f"unknown section labels from the model: {sorted(unknown)}")
    chorus = [db for s, db in zip(segments, loudness) if s.label == "chorus"]
    audible = [db for s, db in zip(segments, loudness) if s.label not in IGNORED]
    reference = median(chorus) if chorus else (median(audible) if audible else 0.0)

    mapped: list[RawSegment] = []
    for s, db in zip(segments, loudness):
        if s.label in IGNORED:
            continue
        if s.label in INSTRUMENTAL:
            label = Label.DROP if db >= reference else Label.BREAKDOWN
        else:
            label = DIRECT[s.label]
        if mapped and mapped[-1].label == label:
            mapped[-1] = RawSegment(mapped[-1].start, s.end, label)
        else:
            mapped.append(RawSegment(s.start, s.end, label))
    return mapped


PRE_CHORUS_FROM = {Label.VERSE: 1, Label.BRIDGE: 2}  # label: most phrases it may span
POST_CHORUS_FROM = {Label.BRIDGE, Label.DROP, Label.BREAKDOWN}


def phrase_labels(sections: tuple[Section, ...], phrase: float) -> tuple[Section, ...]:
    """Short sections around a Chorus become Pre-/Post-Chorus (research T3). `phrase` is the
    phrase length in seconds; it runs on phrase-snapped sections, so lengths are whole phrases."""
    items = []
    for i, s in enumerate(sections):
        phrases = round((s.end - s.start) / phrase)
        prev = sections[i - 1].label if i else None
        nxt = sections[i + 1].label if i + 1 < len(sections) else None
        label = s.label
        if nxt is Label.CHORUS and 1 <= phrases <= PRE_CHORUS_FROM.get(s.label, 0):
            label = Label.PRE_CHORUS
        elif prev is Label.CHORUS and nxt is not Label.CHORUS and s.label in POST_CHORUS_FROM:
            label = Label.POST_CHORUS if 1 <= phrases <= 2 else label
        items.append((label, s.start))
    return sections_from(items, sections[-1].end) if sections else ()
