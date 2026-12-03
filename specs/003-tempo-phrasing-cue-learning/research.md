# Research: Steady Tempo, Phrase-Aware Sections, Cue Editing and Learning

Numbering continues from feature 001 (R*) and 002 (S*): this feature uses **T1–T9**.

## T1. Why steady tracks are flagged variable tempo (FR-001–FR-003)

**Finding** (from `analysis/beats.py`):
- `tempo_profile` takes the mean of 8 inter-beat intervals (IBIs) per window. That mean equals
  `(b[i+8] − b[i]) / 8`, so it depends only on the two end beats. `refine()` may move each beat by
  up to ±80 ms toward the strongest nearby attack. On dembow and trap, that attack is often an off-beat
  808 or a hi-hat roll, not the pulse. Two end beats moved in opposite directions by 60 ms change a
  95 BPM window by about 2.4 %, which is above `VARIABLE_DEVIATION = 0.02`. Eight such windows in a
  row are enough to flag the track.
- `beat_this` runs without a DBN (`dbn=False`). On syncopated music it can add a beat or drop one. A
  single extra or missing beat changes the mean of its 8-IBI window by 12.5 %.
- The tempo check and the grid share the per-beat refined times, so the same jitter also produces a
  grid that wanders off the pulse (FR-002).

**Decision**: tempo is judged from a model of the whole pulse, not from local IBIs:
1. **Beat indexing**: give every detected beat an integer index `round((b − b0) / median IBI)`.
   Extra beats (two beats with the same index) are dropped, keeping the one closer to the fit.
   Missing beats leave a gap in the index. Half-time passages detected at half density keep the
   same pulse, because their indices step by 2 (FR-003).
2. **Constant-tempo test**: robust linear fit `time = t0 + index · period` (Theil–Sen on the
   unrefined model beats). The track is **variable** only if the local period, fitted over
   non-overlapping 32-beat windows, differs from the global period by more than `TEMPO_TOLERANCE`
   (start value 1 %) in at least `MIN_VARIABLE_WINDOWS` (start value 2) windows, or the residuals
   drift monotonically (a ramp). The start values are calibrated on the SC-001/SC-002 reference
   sets (task), then fixed in code.
3. **Constant-tempo grid**: for a constant track, the beat map becomes the regular grid
   `t0 + k · period` over the audible span. Only the global phase `t0` is refined: the onset
   envelope is averaged over all grid positions, within ±40 ms. One shift for the whole track
   cannot be pulled onto an off-beat, because off-beat hits do not repeat on every beat.
   BPM = 60 / period, rounded to 0.01.
4. **Downbeats** on a constant grid: the bar phase (0–3 in 4/4) chosen by most of the model's
   downbeat votes; beats per bar is the median spacing of model downbeats, in beats (3 for 3/4).
5. **Variable tracks** keep today's path (model beats + per-beat `refine`).

**Rationale**: a DJ grid is a constant-tempo grid, and Rekordbox, Serato and Traktor all assume
one. Fitting the whole track makes single wrong beats irrelevant. No new dependency: numpy only.
The same code runs on every platform and device, because beat_this inference is unchanged
(Constitution VI, VII).

**Alternatives considered**:
- `beat_this` with its DBN post-processing: it imposes tempo continuity, but it needs `madmom`
  (an extra dependency that does not build on Python 3.12/ARM). It also still returns per-beat
  times.
- Only widening the window/threshold: this hides real tempo changes (SC-002) and does not fix the
  grid (FR-002).
- Dropping `refine` entirely: the beat_this frames are 20 ms and late, the reason `refine` exists
  (feature 001). A global-phase refine keeps its benefit.

## T2. Phrase grid (FR-005, FR-006)

**Decision**:
- A phrase = `phrase_bars` consecutive bars (default 4, or the learned value from T7).
- **Phrase anchor**: the bar index (mod `phrase_bars`) that most raw section boundaries fall
  nearest to. A tie goes to bar 1. This uses the model's best evidence: the reggaeton first chorus
  it gets right pins the phrase phase for the rest of the track. The DJ's bar-1 shift (T5)
  re-anchors bars, so phrases follow.
- **Snapping** (`quantize`): every section start moves to the nearest phrase start, at any
  distance (clarification 2026-12-02). If it moved more than one bar, the track gets the new flag
  `off_phrase`, counted in the report like the tempo flags. The first section still starts at the
  first downbeat, as today.
- Sections that collapse onto the same phrase start keep the later label, as today's rule does
  for downbeats.

**Rationale**: one more grid level on top of the existing downbeat quantization, in the same
function (`cues/build.py: quantize`), which already owns "where a section starts".

**Alternatives considered**: a fixed anchor at bar 1. Rejected: pickups and beatless intros shift
the phase, which is the off-phrase error seen in reggaeton.

## T3. Pre-Chorus and Post-Chorus with either model (FR-007, FR-008)

**Finding**: All-In-One has no pre-chorus or post-chorus label. SongFormer has `pre-chorus` but no
post-chorus. Both tend to merge a short pre-chorus into the verse, and a post-chorus hook into the
chorus or into `inst`/`bridge`.

**Decision**: structural relabeling in `analysis/labels.py` (the single owner of label mapping),
run after phrase snapping. It uses phrase lengths, which is why it runs after T2:
- A section of 1–2 phrases labeled Verse or Bridge, directly before a Chorus → **Pre-Chorus**.
- A section of 1–2 phrases labeled Bridge, Drop or Breakdown (from `inst`), directly after a
  Chorus and not followed by another Chorus → **Post-Chorus**.
- Learned renames (T7) run after these rules. They cover what fixed rules miss in the DJ's own
  music.

**Verification gate**: SC-003 is measured on the DJ's reference set right after this task (a
quickstart step). If pre/post-chorus recall stays under 80 %, the shortfall is recorded in
`verification.md`. Section-level splitting (phrase self-similarity with `librosa` chroma, already
installed) is then specified as a follow-up, not added here (Constitution II).

**Alternatives considered**: splitting long Chorus sections by novelty now. Rejected for this
feature. It needs a per-phrase similarity model and its own verification, and it may not be
needed once rules and learning run.

## T4. Cue candidates, Hot Cues and Memory Cues (FR-009–FR-009c)

**Decision**:
- `Track.hot_cues` (exactly what gets delivered, at most 8) is replaced by `Track.candidates`:
  at most 16, each flagged `hot` and/or `memory`.
- Hot Cue slots are **derived** at delivery: the hot candidates in chronological order fill the
  free slots, so there is no stored slot to keep in sync (DRY).
- Preselection reuses feature 001's `select()` priority:
  - the first 8 by priority are `hot`;
  - the first 10 by the same priority are `memory`;
  - candidates come from the first 16 by priority (edge case: more than 16 sections).
  - Under Fill, the 8 becomes the number of free slots.
- `MAX_HOT = 8` (renamed from `MAX_CUES`), `MAX_MEMORY = 10`, `MAX_CANDIDATES = 16` live in
  `model.py`. These are app rules, not program limits: 10 matches Rekordbox, and the export
  boundary does not need to know it.

**Export** (Constitution V, one module per target):
- **Rekordbox XML**: Hot Cue = `POSITION_MARK Num="0..7"`. Memory Cue = `POSITION_MARK Num="-1"`
  with the same Name/Type/Start/colors. VERIFY on a real Rekordbox import with feature 001's
  program-matrix task.
- **Traktor NML**: Hot Cue = `CUE_V2 HOTCUE="0..7"`. Memory Cue = `CUE_V2 HOTCUE="-1"` (a stored
  cue point without a hot cue button).
- **Serato Markers2**: no Memory Cue concept. Hot Cues only. The delivery result for Serato
  carries the note "Memory Cues not supported by Serato; left out" when the track has Memory
  Cues, and the report shows it (FR-009c).

## T5. Editing model: bar-1 shift, beat snapping, undo, reset (FR-010–FR-014a)

**Decision**:
- **Bar-1 shift** = `Track.bar_shift: int` (beats, −3..+3 for 4/4). Effective downbeats are
  model downbeats moved by `bar_shift` beats along `beat_map.beats`. One function
  (`cues/build.py: downbeats(track)`) owns this. Every caller that reads `beat_map.downbeats` today
  (quantize, `bar_number`, bridge JSON) goes through it. Shifting also moves every candidate by the
  same number of beats. The BPM is untouched.
- **Snapping**: a dragged or added cue goes to the nearest value of `beat_map.beats`, with no
  bar or phrase forcing. A position already held by another candidate is refused with a reason.
- **Analyzed snapshot**: `Track.analyzed_candidates` keeps analysis output. "Reset" copies it
  back and sets `bar_shift = 0`. "Corrected" is derived (candidates or bar_shift differ from the
  analyzed values), not stored (DRY).
- **Undo**: each edit call saves the track (FR-013) and pushes the previous `(candidates,
  bar_shift)` on an in-memory stack per track in the bridge. Undo survives navigation but not a
  restart. Reset always works across restarts. *shortcut: undo history is per session; persist it
  if the DJ asks.*
- **Re-editing approved/delivered tracks** (FR-014a): any edit sets status back to `analyzed`,
  which is the existing "not yet approved" state. Approve → deliver works as today.
- **Delivered grid**: the app does not export a beat grid (it never has; the programs analyze
  their own). FR-012a's "delivery uses the shifted grid" means that delivered cue times are the
  shifted ones. Exporting grids is out of scope.

## T6. Re-delivery replaces earlier cues (FR-014a)

**Finding**: `serato_tags.write_cues` keeps every CUE entry already in the file unless the choice
is Redo. After a first delivery, the file also holds *our* cues, so a re-delivery under Fill
would duplicate them. The XML/NML files are rewritten whole, so they are not affected.

**Decision**: `write_cues` removes the CUE entries in the slots ReallyHotCues owns. Under
Fill these are the slots not taken by `existing_hot_cues`; under Redo it is every slot. This is
one rule in the Serato module, and it is also correct for first deliveries.

## T7. Learning: rules learned from approved corrections (FR-017–FR-021)

**Decision**: learning is a pure function over stored corrections, with no model training:

```text
learn(corrections) -> Rules        # recomputed whenever a track is approved or reset
apply(raw analysis, Rules) -> candidates
```

- **Correction record**: written when a corrected track is approved. It holds the rule-free
  analysis input (mapped raw segments, beat map, bar shift) and the DJ's final candidates. Because
  it holds the input, any rule set can be replayed on it without audio.
- **Rules** (one set for the library):
  1. `phrase_bars` ∈ {4, 8}: the value under which more of the DJ's final cues fall on phrase
     starts.
  2. `renames`: `(label, previous label, next label) → new label`, kept when the DJ made that
     rename in ≥ 60 % of ≥ 3 occurrences.
  3. `offsets`: per label, a shift in whole bars kept when ≥ 3 corrections agree on its median
     and the median is non-zero. Example: the DJ always moves Post-Chorus one bar earlier.
- **Minimum evidence**: a rule needs ≥ 3 supporting corrections from ≥ 3 different tracks. One
  track cannot swing results (edge case).
- **Gate (FR-020, SC-006)**: leave-one-out over corrected tracks. For each track, learn from the
  others, apply, and score against its final cues. A rule is kept only if the total score with it
  is ≥ the score without it. Scoring is `cues_needing_correction`, defined in data-model.md.
- **Where it applies**: at the end of `analyze_track`, before preselection. Rules therefore reach
  a track only when it is analyzed or re-analyzed (FR-017a). Approved, delivered and corrected
  tracks are never re-analyzed by learning (FR-019).
- **Reset**: deletes the correction records; the rules become empty. The count shown is the
  number of correction records (FR-021).
- **Storage**: a `corrections` table in the existing SQLite file. Local only (FR-018).

**Rationale**: the clarification chose rule adjustment. Rules are explainable, deterministic and
cheap. Replaying stored inputs makes FR-020 testable without audio.

**Alternatives considered**: weighting model outputs or fine-tuning. Rejected by the
clarification and by Constitution IV (hard to verify).

## T8. Waveform zoom for beat-level editing (FR-010)

**Finding**: the waveform is 1000 peaks across the whole track. At 100 BPM a 4-minute track has
about 400 beats, so a beat is about 2 px wide, which is too dense to drag to a single beat.

**Decision**:
- `waveform()` also returns `detail` peaks at 100 per second (24 000 values for 4 minutes,
  computed from the decoded PCM the player already holds).
- The detail view shows a window of 16 bars around the playhead or the selected cue, with zoom
  in/out (8–64 bars). The overview stays and marks the window.
- Lines are drawn only when they are ≥ 6 px apart. Phrase lines are always drawn, bar lines when
  they fit, and beat lines in the zoomed view.

**Alternatives considered**: a server-side render per zoom level. Rejected: it adds a bridge round
trip per zoom, and 100 peaks/s is small.

## T9. Old stored tracks (data migration)

**Decision**: `from_json` reads rows from features 001–002 with these defaults:
- `hot_cues` become candidates with `hot=True` and `memory=False`;
- `analyzed_candidates` is the same list;
- `bar_shift` is 0;
- `raw_segments` is empty.

Rows with an empty `raw_segments` cannot feed learning until they are re-analyzed. Their
corrections are still kept in the track itself. FR-004 is a filter in the list ("Flagged:
variable tempo") plus the existing re-analyze action, run over the selection.
