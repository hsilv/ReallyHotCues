# Data Model: Steady Tempo, Phrase-Aware Sections, Cue Editing and Learning

This file covers only what changes from feature 001's and feature 002's data models. All times
are in seconds from the first decoded sample.

## Label (changed)

- Adds `POST_CHORUS = "Post-Chorus"`. It gets its own color in `cues/colors.py` (FR-007).
- Feature 001's naming applies ("Post-Chorus 2" when it repeats).

## Flag (changed)

- Adds `OFF_PHRASE = "off_phrase"`: a section boundary moved more than one bar to reach a phrase
  start (research T2).
- It is counted in the report's "flagged" number, next to `variable_tempo` and `no_beat`.

## CueCandidate (new; replaces the delivered role of `HotCue` for our cues)

| Field | Type | Rule |
|---|---|---|
| `label` | Label | the section label, or First Sound |
| `time` | float | on a value of `beat_map.beats` (analysis puts it on a downbeat) |
| `name` | str | derived from the label, as `cue_name` does today |
| `color` | RGB | `COLORS[label]` |
| `hot` | bool | marked to be delivered as a Hot Cue |
| `memory` | bool | marked to be delivered as a Memory Cue |

Validation (`Track.__post_init__`):
- at most `MAX_CANDIDATES = 16` candidates;
- at most `MAX_HOT` (8, minus the slots taken under Fill) are `hot`;
- at most `MAX_MEMORY = 10` are `memory`;
- no two candidates share a `time`.

`HotCue` stays for cues read from files (`existing_hot_cues`) and as the per-slot shape that the
exporters write. Slots are derived, never stored for our cues: `final_cues(track)` puts the
`hot` candidates in chronological order into the free slots (FR-009b).

## Track (changed)

| Field | Change |
|---|---|
| `hot_cues` | **removed**. Replaced by `candidates` |
| `candidates` | **new** `tuple[CueCandidate, ...]`: the current, editable cues |
| `analyzed_candidates` | **new** `tuple[CueCandidate, ...]`: analysis output, for reset and comparison (FR-013, FR-014) |
| `bar_shift` | **new** `int`, default 0: the DJ's bar-1 shift in beats (FR-012a) |
| `raw_segments` | **new** `tuple[RawSegment, ...]`: mapped segments before quantization. The rule-free input that learning replays (research T7) |

Derived values (functions, not stored):
- `corrected(track)` is true when `candidates != analyzed_candidates` or `bar_shift != 0`.
- `downbeats(track)` returns the model downbeats moved by `bar_shift` beats.
- `phrase_starts(track, phrase_bars)` returns the downbeats that start a phrase, using the anchor
  rule of research T2.
- `memory_cues(track)` returns the `memory` candidates.

`replaced_cues` and `existing_cue_choice` are unchanged.

### Status transitions

```text
pending → analyzed → approved ⇄ rejected (unchanged)
approved → delivered (unchanged)
analyzed | approved | rejected | delivered --edit--> analyzed           (new, FR-014a)
analyzed --re-analyze--> analyzed (candidates replaced only if not corrected,
                                   or the DJ explicitly discards corrections; edge case)
```

## Correction (new, persisted: table `corrections`)

It is written when a **corrected** track is approved. A later approval of the same track replaces
it (one row per fingerprint).

| Field | Type | Rule |
|---|---|---|
| `fingerprint` | str (PK) | the track |
| `raw_segments` | `[RawSegment]` | copied from the track |
| `beat_map` | BeatMap | copied from the track |
| `bar_shift` | int | the DJ's bar-1 shift |
| `analyzed` | `[CueCandidate]` | what analysis proposed |
| `final` | `[CueCandidate]` | what the DJ approved |
| `approved_at` | ISO-8601 str | for display only |

Tracks with an empty `raw_segments` (stored before this feature) are skipped by learning until
they are re-analyzed (research T9).

## Rules (new, derived; never stored)

`learn(corrections) -> Rules` is recomputed after each write to `corrections` and on start.

| Field | Type | Default (no evidence) |
|---|---|---|
| `phrase_bars` | 4 \| 8 | 4 |
| `renames` | `{(label, prev, next): label}` | empty |
| `offsets` | `{label: bars}` | empty |
| `corrections_used` | int | 0 (shown to the DJ, FR-021) |

- **Evidence rule**: a rename or offset needs ≥ 3 supporting cases from ≥ 3 tracks; renames also
  need ≥ 60 % agreement.
- **Gate (FR-020)**: each rule is kept only if, in leave-one-out over the corrections,
  `cues_needing_correction` with the rule ≤ without it.

### Score: `cues_needing_correction(proposed, final)`

1. Match proposed candidates to final candidates when they have the same `label` and their times
   are within half a beat; each final candidate is matched at most once, the closest first.
2. Score = unmatched final candidates + unmatched proposed candidates + matched pairs whose
   `hot`/`memory` marks differ.

The same score drives SC-005 (before vs after learning on held-out tracks) and SC-006.

## Settings

No change: learning has no settings. Reset deletes the rows of `corrections`.
