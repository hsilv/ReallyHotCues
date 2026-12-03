# Quickstart: validating feature 003

## Prerequisites

- Features 001 and 002 working: `uv sync`, and the app starts with `uv run reallyhotcues`.
- **Reference sets**, chosen and hand-checked by the DJ. List them in
  `specs/003-tempo-phrasing-cue-learning/verification.md` before step 1:
  - **A**: ≥ 30 steady-tempo reggaeton / Latin urban / trap tracks (SC-001);
  - **B**: ≥ 10 tracks with real tempo changes (SC-002);
  - **C**: ≥ 10 tracks whose section starts (incl. pre-chorus, post-chorus, bridge) the DJ marked
    by hand (SC-003).
- **Baseline**: run sets A–C with the current build, before any change, and record:
  - the variable-tempo count on A and B;
  - the boundary results on C.

## 1. Unit and integration tests

```bash
uv run pytest -v                       # synthetic grids, phrase grid, labels, learning, store migration
uv run pytest -m models -v             # real beat_this / section models, determinism (both models)
```

Expected, without audio fixtures (research T1, T7):
- Synthetic beat lists with ±60 ms jitter, extra beats, missing beats and half-time stretches are
  **constant**.
- 3 % ramps and 95→100 BPM steps are **variable**.
- Learning replays stored corrections deterministically.
- A rule that worsens leave-one-out is dropped.

## 2. Steady tempo (US1)

1. Analyze set A. **SC-001**: at most 1 in 30 is flagged variable tempo. Each BPM is within 0.1 of
   the DJ's known BPM.
2. Analyze set B. **SC-002**: at least 9 in 10 are still flagged.
3. Open three A tracks with heavy 808s. Zoom to beat level. The beat lines sit on the pulse from
   the first beat to the last, never on an off-beat hit (FR-002).
4. If 1 or 2 fail, calibrate `TEMPO_TOLERANCE` / `MIN_VARIABLE_WINDOWS` on A+B (research T1), fix
   the values in code, and rerun.

## 3. Phrases and labels (US2)

1. Analyze set C with each section model. **SC-003**:
   - every boundary is on a phrase line;
   - at least 80 % of the hand-marked pre-chorus, post-chorus and bridge starts are found within
     one bar.
2. Tracks with a boundary moved more than one bar show the `off_phrase` flag.
3. If pre/post-chorus recall is under 80 %, record it in `verification.md` and open the follow-up
   (research T3). Do not widen the rules on the spot.

## 4. Editing (US3)

On an analyzed track:
1. Drag a cue by 3 beats. It lands on a beat, playback from it starts exactly there, and the change
   persists across an app restart.
2. Drag a cue onto another one. It is refused with a reason (edge case).
3. Relabel a cue to Post-Chorus. Its name and color update.
4. Add a cue, delete a cue, mark Hot/Memory up to the limits. The 9th Hot and the 11th Memory are
   refused.
5. Shift bar 1 by +1. Bar, phrase lines and all cues move one beat, and the BPM is unchanged.
6. Undo several times, then reset. The analyzed cues come back.
7. **SC-004**: time one move-or-relabel (< 10 s) and one full fix of a wrong track (< 2 min).
8. Approve, then deliver:
   - **Rekordbox**: Hot Cues in slots in time order, Memory Cues in the memory list;
   - **Traktor**: Hot Cues, and Memory Cues as stored cue points;
   - **Serato**: Hot Cues only, and the report notes "Memory Cues … left out".
9. Edit the delivered track and deliver again. Each program shows the new cues only, with no
   duplicates in Serato (research T6).
10. Under Fill, on a file with 3 existing Hot Cues, only 5 Hot marks are allowed, and the existing
    cues are untouched.

## 5. Learning (US4)

1. Reset learning. Correct and approve 40 tracks (the DJ's normal fixes).
2. **SC-005**: score the last 20 approved tracks (`cues_needing_correction`, data-model.md)
   twice, by replaying their stored analysis input:
   - with rules learned from the first 20 only;
   - with no rules.

   `uv run python -m reallyhotcues.learning --holdout 20` prints both scores. Pass: at least 25 %
   fewer cues need correction with the rules.
3. **SC-006**: the leave-one-out score with the learned rules is ≤ the score without them. The
   Preferences panel shows the count and the rules.
4. Approved and delivered tracks keep their cues after re-learning (FR-019). Analyzed,
   uncorrected tracks change only after "Re-analyze" (FR-017a).
5. Reset learning. The count is 0 and the rules are empty.

## 6. Platforms

Repeat steps 1, 2.1 and 4.8 on macOS, Windows and Linux with feature 001's platform task.
