---

description: "Task list for Steady Tempo, Phrase-Aware Sections, Cue Editing and Learning"
---

# Tasks: Steady Tempo, Phrase-Aware Sections, Cue Editing and Learning

**Input**: Design documents from `/specs/003-tempo-phrasing-cue-learning/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/ui-bridge.md,
contracts/export-formats.md, quickstart.md

**Tests**: Included. Constitution IV requires automated verification. Real-model tests use the
existing `models` marker.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4)
- Paths are relative to the repository root (single project, see plan.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: a measured baseline before any change (Constitution IV, quickstart prerequisites).

- [ ] T001 Create specs/003-tempo-phrasing-cue-learning/verification.md.
  - **Prepare (DJ)**: reference sets A (≥ 30 steady Latin/trap), B (≥ 10 real tempo changes) and
    C (≥ 10 with hand-marked section starts), with the DJ's BPM for A.
  - **Record**:
    - each set's file list;
    - baseline results with the current build: variable-tempo count on A and B, and boundary
      results on C (on-phrase share, pre/post-chorus/bridge recall within one bar).
  - **Script**: add the small script that produces these numbers as
    tests/integration/test_reference_sets.py (marker `models`, skipped when the set paths are not
    configured through the `RHC_REFERENCE_SETS` env var pointing to a JSON list of sets). It
    prints the numbers; it does not assert them yet.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: replace `Track.hot_cues` with cue candidates (research T4, T9). Every story builds on
it, and it changes export, store and bridge at once. Behavior stays as today: same preselected
Hot Cues and no Memory Cues delivered yet.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 In src/reallyhotcues/model.py:
  - add `Label.POST_CHORUS` (data-model.md `Label`) and `Flag.OFF_PHRASE` (data-model.md `Flag`);
  - add the frozen dataclass `CueCandidate` (data-model.md `CueCandidate.label`, `.time`,
    `.name`, `.color`, `.hot`, `.memory`);
  - rename `MAX_CUES` to `MAX_HOT = 8` and add `MAX_MEMORY = 10` and `MAX_CANDIDATES = 16`;
  - change `Track`: remove `hot_cues`, add `candidates`, `analyzed_candidates`, `bar_shift`
    and `raw_segments` (data-model.md `Track.candidates`, `Track.analyzed_candidates`,
    `Track.bar_shift`, `Track.raw_segments`);
  - enforce in `Track.__post_init__` the validation listed under data-model.md `CueCandidate`
    (limits and unique `time`). The hot limit there is `MAX_HOT` minus the slots kept under
    Fill.
- [X] T003 [P] Add a Post-Chorus color to `COLORS` in src/reallyhotcues/cues/colors.py. It must be
  distinct from every existing cue color; check it with tests/unit/test_palette.py.
- [X] T004 In src/reallyhotcues/cues/build.py:
  - replace the creation of `HotCue` in `apply_cues` with `candidates(track)`. It builds one
    candidate per section plus First Sound and keeps the first 16 by `select()` priority. It
    marks `hot` on the first N by priority (N = free slots: 8, or fewer under Fill) and `memory`
    on the first 10 by the same priority (research T4). It sets `analyzed_candidates` to the
    same tuple.
  - `final_cues(track)` derives slots from the `hot` candidates in chronological order into the
    free slots, plus the kept existing ones (data-model.md `CueCandidate`, FR-009b).
  - add `memory_cues(track)`.
  - keep the `partially_filled` flag rule. "Corrected" is a derived function `corrected(track)`
    (data-model.md derived values).
- [X] T005 Update every reader of `hot_cues` to use `final_cues(track)`:
  - src/reallyhotcues/export/__init__.py (`to_write` filter);
  - src/reallyhotcues/export/serato_tags.py (`deliver`: write the non-existing entries of
    `final_cues(track)`);
  - src/reallyhotcues/batch.py;
  - src/reallyhotcues/ui/bridge.py.

  `cue_json` becomes `candidate_json` with the `Candidate` shape and the derived `slot`
  (contracts/ui-bridge.md Shapes). Keep `cues` out of `TrackDetail` and add `candidates`.
- [X] T006 Update src/reallyhotcues/ui/web/app.js so the existing detail view and markers read
  `candidates`. Marks are display-only for now; marker name and color are unchanged.
- [X] T007 In src/reallyhotcues/store.py:
  - serialize the new `Track` fields;
  - load old rows with the defaults of research T9: `hot_cues` → candidates with `hot=True` and
    `memory=False`, `analyzed_candidates` = the same list, `bar_shift=0`, `raw_segments=()`.
- [X] T008 [P] Tests:
  - tests/unit/test_cues.py: candidate limits, preselection order, Fill shrinking the hot count,
    and slot derivation;
  - tests/unit/test_store.py: round trip of the new fields, and an old row with `hot_cues`
    loading as hot candidates.

  Update existing tests that read `hot_cues` (tests/unit/test_cues.py,
  tests/integration/test_batch.py, test_serato_tags.py, test_rekordbox_xml.py,
  test_traktor_nml.py) and run `uv run pytest`; it must be green.

**Checkpoint**: the app behaves as before, on the new data model.

---

## Phase 3: User Story 1 - Steady-tempo tracks are not flagged as variable (Priority: P1) 🎯 MVP

**Goal**: steady tracks with syncopated hits are constant tempo, with one BPM and a grid on the
pulse; real tempo changes are still flagged (research T1).

**Independent Test**: quickstart §2. Reference sets A and B meet SC-001 and SC-002.

### Tests for User Story 1

- [X] T009 [P] [US1] Write tests/unit/test_tempo.py with synthetic beat and downbeat arrays, no
  audio.
  - These must give a **constant** profile and a regular grid within 1 ms of the true pulse:
    - a steady 95 BPM pulse with ±60 ms jitter;
    - a pulse with inserted off-beat extra beats;
    - a pulse with dropped beats;
    - a pulse with a half-density (half-time) stretch.
  - These must give **variable**: a 3 % ramp and a 95→100 BPM step.
  - Also assert: the downbeat phase vote on noisy downbeats, and 3/4 bars kept as 3 beats.

### Implementation for User Story 1

- [X] T010 [US1] In src/reallyhotcues/analysis/beats.py (research T1):
  - add beat indexing (dedupe extra beats, keep gaps);
  - add the Theil–Sen global fit, and local fits over non-overlapping 32-beat windows;
  - replace the `tempo_profile` decision with `TEMPO_TOLERANCE` and `MIN_VARIABLE_WINDOWS`
    (start values 0.01 and 2), plus the ramp check on residuals. Keep the NO_BEAT checks.
- [X] T011 [US1] In src/reallyhotcues/analysis/beats.py, `analyze_beats`:
  - for a constant profile, build the regular grid over the audible span;
  - refine only the global phase (onset envelope averaged over grid positions, ±40 ms);
  - set downbeats by the phase vote and beats per bar, and BPM = 60/period, rounded to 0.01.

  For a variable profile, keep today's per-beat `refine` path. Remove constants that are no
  longer used (`WINDOW_BEATS`, `VARIABLE_DEVIATION`, `VARIABLE_MIN_BEATS` if unused).
- [X] T012 [US1] FR-004 batch re-analysis:
  - add `reanalyze_tracks(fingerprints)` to src/reallyhotcues/ui/bridge.py. It runs
    `batches.reanalyze` for each one in a worker thread, reports progress through
    `batch_status`, and follows contracts/ui-bridge.md;
  - in src/reallyhotcues/ui/web/app.js and index.html, add a "Re-analyze flagged variable tempo"
    action on the track list. It targets tracks with the `variable_tempo` flag.
- [ ] T013 [US1] VERIFY with quickstart §2.
  - Run tests/integration/test_reference_sets.py on sets A and B.
  - Calibrate `TEMPO_TOLERANCE` / `MIN_VARIABLE_WINDOWS` until SC-001 and SC-002 pass, fix them in
    code with a one-line why, and make T009's thresholds match.
  - Check three heavy-808 tracks for a grid on the pulse.
  - Record the results in verification.md. Then turn the A/B numbers in test_reference_sets.py
    into assertions.

**Checkpoint**: the variable-tempo flag is trustworthy. US1 is shippable alone.

---

## Phase 4: User Story 2 - Phrase-aware section boundaries (Priority: P1)

**Goal**: boundaries land on phrase starts; pre-chorus, chorus, post-chorus and bridge are
separate sections (research T2, T3).

**Independent Test**: quickstart §3 on reference set C (SC-003).

### Tests for User Story 2

- [X] T014 [P] [US2] Phrase tests in tests/unit/test_cues.py:
  - the anchor vote: a boundary majority on bar 2 mod 4, and a tie going to bar 1;
  - snapping at any distance;
  - `off_phrase` set only when a move is > 1 bar;
  - sections collapsing on one phrase start keep the later label;
  - the first section starts at the first downbeat;
  - 3/4 tracks use 4-bar phrases of 3-beat bars.
- [X] T015 [P] [US2] Label tests in tests/unit/test_labels.py:
  - a short Verse/Bridge before a Chorus → Pre-Chorus;
  - a short Bridge/Drop/Breakdown after a Chorus and not before a Chorus → Post-Chorus;
  - long sections and other contexts unchanged.

### Implementation for User Story 2

- [X] T016 [US2] In src/reallyhotcues/cues/build.py:
  - add `phrase_starts(downbeats, raw_segments, phrase_bars=4)` with the anchor vote;
  - make `quantize` snap every boundary to the nearest phrase start, and return the moved-more-
    than-one-bar condition so the caller sets `Flag.OFF_PHRASE` (data-model.md `Flag`).
- [X] T017 [US2] In src/reallyhotcues/analysis/labels.py, add `phrase_labels(sections, phrase_len)`
  with the Pre-/Post-Chorus rules of research T3. It runs on quantized sections, so it uses
  phrase counts, and recomputes `occurrence`.
- [X] T018 [US2] In src/reallyhotcues/analysis/__init__.py, update `analyze_track`:
  - keep `raw_segments` (the mapped segments before quantization; data-model.md
    `Track.raw_segments`);
  - quantize to phrases, then apply `phrase_labels`;
  - set `OFF_PHRASE`.

  Then add `Flag.OFF_PHRASE` to `REPORT_FLAGS` in src/reallyhotcues/batch.py and its chip text in
  src/reallyhotcues/ui/web/app.js.
- [ ] T019 [US2] VERIFY with quickstart §3.
  - Run test_reference_sets.py on set C with both section models, and record SC-003 in
    verification.md.
  - If pre/post-chorus recall is < 80 %, record the shortfall and the follow-up (research T3)
    without changing rules ad hoc.
  - Run `uv run pytest -m models tests/integration/test_determinism.py`; it must still be green.

**Checkpoint**: US1 + US2 give the improved automatic analysis.

---

## Phase 5: User Story 3 - Edit Hot Cues on the waveform with a beat grid (Priority: P2)

**Goal**:
- the DJ sees beats, bars and phrases on the waveform;
- the DJ can move, add, delete, relabel and mark candidates, shift bar 1, undo and reset;
- Memory Cues are delivered (research T4–T6, T8).

**Independent Test**: quickstart §4.

### Tests for User Story 3

- [X] T020 [P] [US3] Edit tests in tests/unit/test_cues.py:
  - `downbeats(track)` with `bar_shift`;
  - moving snaps to the nearest beat at any distance;
  - a move onto another candidate is refused;
  - the 9th hot, 11th memory and 17th candidate are refused;
  - relabel updates name and color;
  - shift_bar moves every candidate by N beats and normalizes `bar_shift`;
  - reset restores `analyzed_candidates`;
  - `corrected()` is true after any edit and false after reset.
- [X] T021 [P] [US3] Export tests:
  - tests/integration/test_rekordbox_xml.py: a Memory Cue as `Num="-1"`;
  - tests/integration/test_traktor_nml.py: a Memory Cue as `HOTCUE="-1"`;
  - tests/integration/test_serato_tags.py:
    - a re-delivery after an edit leaves no duplicate CUEs;
    - Fill keeps the existing slots byte-for-byte;
    - a track with Memory Cues gives an ok result with the "left out" reason.

  The cases come from contracts/export-formats.md §1–§3.
- [X] T022 [P] [US3] Batch tests in tests/integration/test_batch.py:
  - an edit on approved/delivered sets `analyzed`;
  - re-analyzing a corrected track keeps candidates and `bar_shift` unless
    `discard_corrections`;
  - re-delivery replaces the earlier cues.

### Implementation for User Story 3

- [X] T023 [US3] In src/reallyhotcues/cues/build.py:
  - add `downbeats(track)`: model downbeats moved by `bar_shift` beats (data-model.md
    `Track.bar_shift`);
  - route `quantize` callers, `bar_number` and the bridge's downbeats through it;
  - add pure edit functions that return a new Track or raise `ValueError` with an English
    reason: `move`, `add`, `delete`, `relabel`, `mark`, `shift_bar`, `reset` (contracts/ui-bridge.md
    "New: editing"; data-model.md `CueCandidate` validation).
- [X] T024 [US3] In src/reallyhotcues/batch.py:
  - add `edit(batch, store, fp, fn)`: apply an edit function, set status `analyzed`, save
    (FR-013, FR-014a);
  - give `reanalyze` the `discard_corrections` behavior (data-model.md status transitions).
- [X] T025 [US3] Memory Cues in src/reallyhotcues/export/rekordbox_xml.py (`Num="-1"`) and
  src/reallyhotcues/export/traktor_nml.py (`HOTCUE="-1"`), from `memory_cues(track)`
  (contracts/export-formats.md §2, §3).
- [X] T026 [US3] In src/reallyhotcues/export/serato_tags.py:
  - `write_cues` removes the CUE entries in our slots before writing (research T6);
  - `deliver` adds the "Memory Cues … left out" reason when `memory_cues(track)` is non-empty.

  In src/reallyhotcues/export/__init__.py and src/reallyhotcues/batch.py `report`, collect ok
  results with a reason into `Report.notes` (src/reallyhotcues/model.py). Show them in
  `report_json` and in the report view in app.js.
- [X] T027 [US3] In src/reallyhotcues/ui/bridge.py, add the edit methods: `move_cue`, `add_cue`,
  `delete_cue`, `relabel_cue`, `mark_cue`, `shift_bar`, `undo` and `reset_cues`.
  - Each edit pushes the previous `(candidates, bar_shift)` onto a per-fingerprint in-memory undo
    stack. Comment: `# shortcut: undo history is per session; persist it if the DJ asks`.
  - Extend `detail_json`: `candidates`, `corrected`, `bar_shift`, `beats`, shifted `downbeats`,
    `phrase_starts`, `limits` and `can_undo`.
  - Add `detail` peaks at 100/s to `waveform` (src/reallyhotcues/audio.py `peaks` with an `n`
    from duration).
  - Extend `reanalyze_track` with `discard_corrections`.
  - All of it follows contracts/ui-bridge.md.
- [X] T028 [US3] Add the grid tokens `--grid-phrase`, `--grid-bar` and `--grid-beat` (grays, with
  contrast checked as in feature 002) to src/reallyhotcues/ui/web/tokens.css. In styles.css, style
  the detail window, the selected marker, the candidate list and the limit counters.
- [X] T029 [US3] In src/reallyhotcues/ui/web/index.html and app.js:
  - **Waveform**:
    - an overview plus a zoomed detail window (8–64 bars, default 16);
    - phrase, bar and beat lines drawn when ≥ 6 px apart (research T8).
  - **Editing**:
    - drag to move, with live snap to the nearest beat;
    - double-click to add (label menu), click to select;
    - keys as in contracts/ui-bridge.md "UI-only behavior": ←/→ beat, Shift bar, H, M, L,
      Delete, Ctrl/Cmd+Z;
    - "◀ Bar 1 / Bar 1 ▶" buttons;
    - a candidate list with Hot/Memory checkboxes and "Hot n/limit · Memory n/10";
    - Reset and Undo buttons;
    - errors from the bridge as toasts.
  - The detail view shows a "Corrected" chip when `corrected` is true.
- [ ] T030 [US3] VERIFY with quickstart §4, steps 1–10:
  - include the SC-004 timings;
  - deliver to real Rekordbox, Traktor and Serato, where available on this machine; record the
    others for the platform task.

  Record the results in verification.md.

**Checkpoint**: DJ corrections are possible and delivered. They are also the input US4 needs.

---

## Phase 6: User Story 4 - The app learns from the DJ's corrections (Priority: P3)

**Goal**: approved corrections produce gated rules that improve later analyses (research T7).

**Independent Test**: quickstart §5. `python -m reallyhotcues.learning --holdout 20` meets SC-005
and SC-006.

### Tests for User Story 4

- [X] T031 [P] [US4] Write tests/unit/test_learning.py with synthetic corrections, no audio:
  - **Score**: `cues_needing_correction` matches by label within half a beat and counts mark
    differences (data-model.md "Score").
  - **Evidence rule**: 2 tracks do not create a rename or offset; 3 tracks with ≥ 60 % agreement
    do (data-model.md `Rules.renames`, `Rules.offsets`).
  - **phrase_bars**: chosen 8 when the DJ's cues sit on 8-bar starts (data-model.md
    `Rules.phrase_bars`).
  - **Gate**: a rule that worsens leave-one-out is dropped.
  - **Determinism**: the same corrections give the same rules.
  - **Reset**: no rules and `corrections_used = 0`.

### Implementation for User Story 4

- [X] T032 [US4] In src/reallyhotcues/store.py, add the `corrections` table with these methods:
  - `save_correction(c)`: one row per fingerprint, replaced on re-approval;
  - `corrections()`;
  - `delete_corrections()`.

  The fields follow data-model.md `Correction.fingerprint`, `.raw_segments`, `.beat_map`,
  `.bar_shift`, `.analyzed`, `.final` and `.approved_at`.
- [X] T033 [US4] Create src/reallyhotcues/learning.py with:
  - `Correction` and `Rules` (data-model.md `Rules.phrase_bars`, `.renames`, `.offsets`,
    `.corrections_used`);
  - `score` (data-model.md "Score");
  - `learn(corrections)`, with the evidence rule and the leave-one-out gate (FR-020);
  - `apply(raw_segments, beat_map, bar_shift, rules, ...)`. It returns sections and
    candidates through the same `quantize`, `phrase_labels` and `candidates` functions used by
    analysis (no second pipeline);
  - a `__main__` with `--holdout N`. It reads the store, learns from all but the last N approved
    corrections, and prints the score with and without the rules on those N (SC-005, SC-006).
- [X] T034 [US4] Wire learning in:
  - **Analysis**: `analyze_track` in src/reallyhotcues/analysis/__init__.py takes `rules` and
    uses `learning.apply`, so the learned renames, offsets and `phrase_bars` take effect.
    `batch.analyze_paths` in src/reallyhotcues/batch.py passes the store's current rules.
    Learning never touches tracks that are not being analyzed (FR-017a, FR-019).
  - **Approve**: `set_status` → approved on a `corrected(track)` with a non-empty `raw_segments`
    saves the Correction and recomputes the rules, cached on the Store.
  - **Bridge** (src/reallyhotcues/ui/bridge.py): `learning()` and `reset_learning()`
    (contracts/ui-bridge.md "New: learning").
- [X] T035 [US4] Show the Learning block in the Preferences panel (src/reallyhotcues/ui/web/index.html,
  app.js): the corrections count, the active rules in plain English, and "Reset learning" with a
  confirmation.
- [ ] T036 [US4] VERIFY with quickstart §5 after the DJ corrects and approves 40 tracks. Run
  `uv run python -m reallyhotcues.learning --holdout 20`. Record SC-005 and SC-006, plus checks 4
  and 5 (FR-017a, FR-019, reset), in verification.md.

**Checkpoint**: all four stories done.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T037 [P] Run `uv run ruff check src tests` and `uv run ruff format --check src tests`;
  fix what they report.
- [X] T038 [P] Remove leftovers made dead by this feature: `MAX_CUES` references, the old
  window-based tempo code and `cue_json`. Grep src/ and tests/ for each.
- [ ] T039 Run the platform task: quickstart §6 (steps 1, 2.1 and 4.8) on macOS, Windows and Linux.
  Record per platform in verification.md (Constitution VI).
- [ ] T040 Run the full `uv run pytest` and `uv run pytest -m models`. Update
  specs/003-tempo-phrasing-cue-learning/verification.md with the final SC-001–SC-006 table.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (T001)**: no dependencies. Do it first, so the baseline is measured on the unchanged
  build.
- **Foundational (T002–T008)**: after T001; blocks all stories.
- **US1 (T009–T013)** and **US2 (T014–T019)**: after Foundational.
  - Both touch src/reallyhotcues/analysis/__init__.py only in T018, so they can run in parallel.
  - T019's measurement is cleaner after T013, because phrase snapping uses the downbeats US1
    fixes.
- **US3 (T020–T030)**: after Foundational. It does not depend on US1/US2 to work, but its grid
  is better with them.
- **US4 (T031–T036)**:
  - needs US3, which produces corrections;
  - needs T018 (`raw_segments` kept);
  - T036 needs the DJ's 40 approved corrections.
- **Polish (T037–T040)**: after the stories you ship.

### Within Each User Story

- Tests are written first and must fail before implementation.
- Pure functions (build, beats, labels, learning) come before batch, then bridge, then UI.
- VERIFY tasks close each story.

### Parallel Opportunities

- T003 runs alongside T002/T004. T008 is written alongside T004–T007.
- T009 (US1 tests), T014/T015 (US2 tests), T020–T022 (US3 tests) and T031 (US4 tests) are separate
  files and can be written together after Foundational.
- T025 (Rekordbox/Traktor) runs alongside T026 (Serato). T028 (CSS) runs alongside T027 (bridge).

---

## Parallel Example: User Story 3

```bash
# Tests, together:
Task: "T020 edit tests in tests/unit/test_cues.py"
Task: "T021 export tests in tests/integration/test_rekordbox_xml.py, test_traktor_nml.py, test_serato_tags.py"
Task: "T022 batch tests in tests/integration/test_batch.py"

# Exporters, together:
Task: "T025 Memory Cues in rekordbox_xml.py and traktor_nml.py"
Task: "T026 Serato re-delivery and note in serato_tags.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. T001: baseline.
2. Phase 2: Foundational.
3. US1 (T009–T013): the false variable-tempo flag is gone.
4. **Stop and validate** on sets A and B (SC-001, SC-002), then ship.

### Incremental Delivery

1. Add US2: phrase-snapped boundaries, Pre-/Post-Chorus. Validate SC-003.
2. Add US3: the editor, Memory Cues and re-delivery. Validate SC-004 and the program imports.
3. Add US4: learning, after real corrections exist. Validate SC-005 and SC-006.

Each step is shipped only if its VERIFY passes and nothing already verified gets worse
(Constitution IV).
