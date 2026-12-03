"""Rules learned from the DJ's approved corrections (feature 003 US4, research T7, FR-017-FR-021).

No model training: `learn` derives a few explainable rules from stored corrections, and keeps each
one only if leave-one-out shows it does not make the cues worse. Corrections hold the rule-free
analysis input, so any rule set is replayed through the same `structure` and `candidates`
functions analysis uses, without audio.

    uv run python -m reallyhotcues.learning --holdout 20     # SC-005, SC-006
"""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import median

import numpy as np

from reallyhotcues.analysis import structure
from reallyhotcues.cues.build import candidates, corrected, downbeats
from reallyhotcues.model import (
    NO_RULES,
    BeatMap,
    CueCandidate,
    RawSegment,
    Rules,
    TempoProfile,
    Track,
)

MIN_TRACKS = 3  # a rule needs this many supporting tracks: one track cannot swing it
MIN_AGREEMENT = 0.6  # share of a context's occurrences a rename needs
OFFSET_REACH = 4  # bars: a final cue farther than this from a same-label section is no offset

Item = tuple[str, object, object]  # (kind, key, value): one rule, as the gate weighs it


@dataclass(frozen=True)
class Correction:
    """data-model.md Correction: written when a corrected track is approved."""

    fingerprint: str
    raw_segments: tuple[RawSegment, ...]
    beat_map: BeatMap
    bar_shift: int
    analyzed: tuple[CueCandidate, ...]
    final: tuple[CueCandidate, ...]
    approved_at: str


def correction_of(track: Track, approved_at: str) -> Correction | None:
    """The record an approval writes; None when the track holds nothing to learn from."""
    if not corrected(track) or not track.raw_segments or not track.beat_map:
        return None
    return Correction(
        track.fingerprint,
        track.raw_segments,
        track.beat_map,
        track.bar_shift,
        track.analyzed_candidates,
        track.candidates,
        approved_at,
    )


# --- replay and score -------------------------------------------------------------------------


def _track(c: Correction, sections=()) -> Track:
    # shortcut: replays with all 8 Hot slots free; store the Fill limit if marks under Fill matter
    return Track(
        c.fingerprint,
        ("<replay>",),  # no file: replay reads only the stored input
        c.raw_segments[-1].end,
        tempo_profile=TempoProfile.CONSTANT,
        beat_map=c.beat_map,
        bar_shift=c.bar_shift,
        sections=sections,
    )


def _sections(c: Correction, rules: Rules):
    t = _track(c)
    return structure(c.raw_segments, downbeats(t), t.duration, rules)[0]


def propose(c: Correction, rules: Rules) -> tuple[CueCandidate, ...]:
    """What analysis proposes for this track under `rules`, on the DJ's bar-1 shift."""
    return candidates(_track(c, _sections(c, rules)))


def score(proposed, final, half_beat: float) -> int:
    """data-model.md cues_needing_correction: unmatched cues on both sides plus matched pairs
    (same label, within half a beat, closest first) whose Hot/Memory marks differ."""
    pairs = sorted(
        (abs(p.time - f.time), i, j)
        for i, p in enumerate(proposed)
        for j, f in enumerate(final)
        if p.label == f.label and abs(p.time - f.time) <= half_beat
    )
    used_p, used_f, marks = set(), set(), 0
    for _, i, j in pairs:
        if i in used_p or j in used_f:
            continue
        used_p.add(i)
        used_f.add(j)
        marks += (proposed[i].hot, proposed[i].memory) != (final[j].hot, final[j].memory)
    return len(final) - len(used_f) + len(proposed) - len(used_p) + marks


def cost(c: Correction, rules: Rules) -> int:
    half_beat = float(np.median(np.diff(c.beat_map.beats))) / 2
    return score(propose(c, rules), c.final, half_beat)


# --- learning ---------------------------------------------------------------------------------


def _phrase_bars(cs: list[Correction]) -> int:
    """8 when more of the DJ's cues come out right with 8-bar phrases, on enough tracks."""
    eight = Rules(phrase_bars=8)
    better = [c for c in cs if cost(c, eight) < cost(c, NO_RULES)]
    total = sum(cost(c, eight) - cost(c, NO_RULES) for c in cs)
    return 8 if len(better) >= MIN_TRACKS and total < 0 else 4


def _renames(cs: list[Correction], rules: Rules) -> dict:
    cases = defaultdict(list)  # (label, previous, next): [(track, the DJ's label)]
    for c in cs:
        half_beat = float(np.median(np.diff(c.beat_map.beats))) / 2
        sections = _sections(c, rules)
        for i, s in enumerate(sections):
            prev = sections[i - 1].label if i else None
            nxt = sections[i + 1].label if i + 1 < len(sections) else None
            f = next((f for f in c.final if abs(f.time - s.start) <= half_beat), None)
            if f:
                cases[(s.label, prev, nxt)].append((c.fingerprint, f.label))
    renames = {}
    for key, seen in cases.items():
        to, n = Counter(label for _, label in seen).most_common(1)[0]
        tracks = {fp for fp, label in seen if label == to}
        if to != key[0] and len(tracks) >= MIN_TRACKS and n / len(seen) >= MIN_AGREEMENT:
            renames[key] = to
    return renames


def _offsets(cs: list[Correction], rules: Rules) -> dict:
    cases = defaultdict(list)  # label: [(track, bars the DJ moved it)]
    for c in cs:
        bar = float(np.median(np.diff(downbeats(_track(c)))))
        sections = _sections(c, rules)
        for f in c.final:
            starts = [s.start for s in sections if s.label == f.label]
            if starts:
                bars = round((f.time - min(starts, key=lambda t: abs(t - f.time))) / bar)
                if abs(bars) <= OFFSET_REACH:
                    cases[f.label].append((c.fingerprint, bars))
    offsets = {}
    for label, seen in cases.items():
        m = round(median(b for _, b in seen))
        if m != 0 and len({fp for fp, b in seen if b == m}) >= MIN_TRACKS:
            offsets[label] = m
    return offsets


def _derive(cs: list[Correction]) -> Rules:
    """The evidence rule, no gate. Each kind is derived on top of the ones before it, so they
    do not double-count one fix (8-bar phrases, then renames, then offsets)."""
    if len(cs) < MIN_TRACKS:
        return NO_RULES
    rules = Rules(phrase_bars=_phrase_bars(cs))
    rules = Rules(rules.phrase_bars, _renames(cs, rules))
    return Rules(rules.phrase_bars, rules.renames, _offsets(cs, rules))


def _items(rules: Rules) -> list[Item]:
    items: list[Item] = [("phrase_bars", None, 8)] if rules.phrase_bars == 8 else []
    items += [("rename", k, v) for k, v in rules.renames.items()]
    return items + [("offset", k, v) for k, v in rules.offsets.items()]


def _rules(items: list[Item], used: int = 0) -> Rules:
    return Rules(
        phrase_bars=8 if any(kind == "phrase_bars" for kind, _, _ in items) else 4,
        renames={k: v for kind, k, v in items if kind == "rename"},
        offsets={k: v for kind, k, v in items if kind == "offset"},
        corrections_used=used,
    )


def _without(rules: Rules, item: Item) -> Rules:
    return _rules([i for i in _items(rules) if i[:2] != item[:2]])


def learn(corrections: list[Correction]) -> Rules:
    """Rules for the whole library (FR-017). The gate (FR-020): leave each track out, learn from
    the rest, and keep a rule only if the left-out tracks score no worse with it than without."""
    cs = sorted((c for c in corrections if c.raw_segments), key=lambda c: c.fingerprint)
    full = _derive(cs)
    loo = [_derive(cs[:k] + cs[k + 1 :]) for k in range(len(cs))]
    kept = [
        item
        for item in _items(full)
        if sum(cost(c, r) for c, r in zip(cs, loo))
        <= sum(cost(c, _without(r, item)) for c, r in zip(cs, loo))
    ]
    return _rules(kept, len(corrections))


# --- SC-005 / SC-006 --------------------------------------------------------------------------


def holdout(corrections: list[Correction], n: int) -> tuple[Rules, int, int]:
    """Learn from all but the last n approved corrections; score those n without and with it."""
    cs = sorted(corrections, key=lambda c: c.approved_at)
    rules = learn(cs[:-n])
    test = [c for c in cs[-n:] if c.raw_segments]
    return rules, sum(cost(c, NO_RULES) for c in test), sum(cost(c, rules) for c in test)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m reallyhotcues.learning")
    parser.add_argument("--holdout", type=int, required=True, help="tracks held out (SC-005)")
    args = parser.parse_args(argv)
    from reallyhotcues.store import Store  # the store imports this module for its rules

    corrections = Store().corrections()
    if args.holdout < 1 or len(corrections) <= args.holdout:
        parser.error(f"need more than {args.holdout} corrections; the store has {len(corrections)}")
    rules, before, after = holdout(corrections, args.holdout)
    print(f"Learned from {rules.corrections_used} corrections: {rules}")
    print(f"Cues needing correction on the last {args.holdout} approved tracks:")
    print(f"  without learning {before}, with learning {after}")
    if before:
        print(f"  {100 * (before - after) / before:.0f} % fewer (SC-005 asks for at least 25 %)")
    print("SC-006 (never worse): " + ("PASS" if after <= before else "FAIL"))


if __name__ == "__main__":
    main()
