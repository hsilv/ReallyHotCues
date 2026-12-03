---

description: "Task list for Automatic Structure-Based Hot Cues (v0)"
---

# Tasks: Automatic Structure-Based Hot Cues (v0)

**Input**: Design documents from `/specs/001-auto-structure-hotcues/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. Constitution IV requires automated verification, and research R11 defines the
test strategy (synthetic fixtures, round-trips, safety, determinism).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)
- Paths are relative to the repository root (single project, see plan.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and the three research checks that decide dependencies

- [X] T001 Create `pyproject.toml` (Python 3.12, `uv`): dependencies from plan.md Technical Context, console entry point `reallyhotcues = reallyhotcues.__main__:main`, ruff config, pytest markers `device_equivalence` and `safety`
- [X] T002 [P] Create the package tree from plan.md (empty modules with one-line docstrings) under src/reallyhotcues/ and tests/{unit,integration,fixtures}/
- [X] T003 [P] VERIFY SongFormer (research R3): confirm the weights license allows use, and that install + inference run on macOS, Windows and Linux; record the outcome in specs/001-auto-structure-hotcues/research.md R3. If either fails, switch to `all-in-one-infer` and record that decision there. **Done: license failed (MuQ CC-BY-NC), switched; macOS/Windows install moves to T045**
- [X] T004 [P] VERIFY beat_this on CUDA, MPS and CPU (research R2); record the outcome in specs/001-auto-structure-hotcues/research.md R2. Also confirm PyTorch, PyAV and sounddevice install on Windows ARM64; if any does not, remove Windows ARM64 from plan.md Target Platform. **Done: CUDA = CPU; no PyTorch Windows ARM64 wheel, removed; MPS moves to T045**
- [ ] T005 [P] VERIFY import behavior (FR-008c, research R7): in scratch libraries of Rekordbox and Traktor, give a track hand-set Hot Cues, then import a hand-written rekordbox.xml / .nml carrying other cues for it; record per program whether cues are replaced, merged or ignored, and the resulting FR-008c warning text, in specs/001-auto-structure-hotcues/research.md R7

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Entities, device selection, decoding, state store and the empty UI shell

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T006 Define frozen dataclasses for Track, BeatMap, Section, HotCue, DeliveryResult, Batch and the Status/Label enums in src/reallyhotcues/model.py, per data-model.md (all fields of every entity, incl. data-model.md `Track.paths`, `Track.flags`, `HotCue.label`, `Batch.output_folder`; enforce data-model.md `Track.paths` non-empty, data-model.md `Track.hot_cues` ≤ 8, `HotCue.slot` 0–7, `Section.end` > `Section.start`, `BeatMap.beats` strictly increasing and `BeatMap.downbeats` ⊆ `BeatMap.beats` in `__post_init__`)
- [X] T007 [P] Implement device selection CUDA → MPS → CPU and a `run_with_cpu_fallback(step)` helper that retries a failing GPU step on CPU and logs it, in src/reallyhotcues/device.py (research R6)
- [X] T008 [P] Implement decode-to-float32-PCM with PyAV, PCM fingerprint (data-model.md `Track.fingerprint`) and first-sound detection (−50 dBFS RMS, 10 ms frames, research R4) in src/reallyhotcues/audio.py
- [X] T009 [P] Write the synthetic fixture generator in tests/conftest.py: click tracks with accented downbeats at constant tempo, accelerating tempo, stepped tempo, a beatless pad, and a 4 s silent lead-in; exported as WAV, MP3, FLAC and M4A; each fixture carries its true downbeat times
- [X] T010 Implement the SQLite store keyed by data-model.md `Track.fingerprint`, persisting `Track.status`, `Track.existing_cue_choice`, `Track.paths` and the analysis result, in src/reallyhotcues/store.py (research R10; user data dir via platformdirs)
- [X] T011 [P] Build the glassmorphism shell: src/reallyhotcues/ui/web/tokens.css (all colors, blur, radii, spacing as CSS variables), src/reallyhotcues/ui/web/styles.css (glass panels via `backdrop-filter`, text contrast ≥ WCAG AA), src/reallyhotcues/ui/web/index.html (header showing the device in use), src/reallyhotcues/ui/web/app.js (empty)
- [X] T012 Implement src/reallyhotcues/ui/bridge.py with the error-wrapping rule from contracts/ui-bridge.md (no method raises into the UI) and src/reallyhotcues/__main__.py opening the pywebview window with the bridge
- [X] T013 [P] Unit tests in tests/unit/test_device.py: preference order and CPU retry on a simulated GPU failure
- [X] T014 [P] Unit tests in tests/unit/test_audio.py: fingerprint identical after a tag-only change, different after an audio change; first sound found at 4.0 s on the silent lead-in fixture
- [X] T015 [P] Unit tests in tests/unit/test_store.py: save/load round trip, lookup by fingerprint after the file is renamed

**Checkpoint**: Foundation ready. `uv run reallyhotcues` opens an empty glass window showing the device.

---

## Phase 3: User Story 1 - Structure-based Hot Cues on a track (Priority: P1) 🎯 MVP

**Goal**: Analyze the tracks of a chosen folder, show each track's labeled, quantized cues, and deliver approved tracks to all three formats.

**Independent Test**: Analyze a track the DJ knows well; every cue sits on a downbeat at a real section start with the right label, and appears identically in Serato, Rekordbox and Traktor.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T016 [P] [US1] Integration tests in tests/integration/test_beats.py: on every tempo fixture, detected downbeats match the true ones within ±10 ms; accelerating and stepped fixtures get data-model.md `Track.tempo_profile` = `variable`, constant gets `constant`, beatless gets `no_beat`
- [X] T017 [P] [US1] Unit tests in tests/unit/test_labels.py: model label → spec label mapping, `inst` → Drop/Breakdown by loudness vs Chorus (and vs overall median when there is no Chorus), `silence` dropped, adjacent same labels merged (research R3)
- [X] T018 [P] [US1] Unit tests in tests/unit/test_cues.py: section start snaps to nearest downbeat; selection order incl. Outro right after Chorus/Drop, and chronological slots (data-model.md HotCue Selection); naming incl. occurrences that count unslotted sections (data-model.md `Section.occurrence`, `HotCue.name`); colors (data-model.md `HotCue.color`); `skip`/`fill`/`redo` incl. "partially filled" flag and replaced cues; `no_beat` → exactly one "First Sound" cue
- [X] T019 [P] [US1] Integration tests in tests/integration/test_serato_tags.py (marker `safety`): write → read back equal for MP3, M4A, FLAC, WAV, AIFF; other Markers2 entries preserved byte-for-byte; PCM fingerprint unchanged; read-only file → DeliveryResult not ok with reason; a failure injected before replace leaves the original byte-identical
- [X] T020 [P] [US1] Integration test in tests/integration/test_rekordbox_xml.py: write → parse back equal (Num, Name, Start, RGB, Location encoding)
- [X] T021 [P] [US1] Integration test in tests/integration/test_traktor_nml.py: write → parse back equal (HOTCUE, NAME, START ms, LOCATION)
- [X] T022 [P] [US1] Integration tests in tests/integration/test_determinism.py: same file analyzed twice → identical cues (FR-013); marker `device_equivalence`: GPU vs CPU → identical cues (research R6)

### Implementation for User Story 1

- [X] T023 [P] [US1] Implement beat_this wrapper, tempo profile (8-beat window, 2% rule) and no-beat check (research R4) producing data-model.md BeatMap and `Track.tempo_profile`, and setting the `variable_tempo`/`no_beat` marks in data-model.md `Track.flags`, in src/reallyhotcues/analysis/beats.py
- [X] T024 [P] [US1] Implement the SongFormer (or T003 fallback) wrapper returning raw labeled segments, in src/reallyhotcues/analysis/sections.py
- [X] T025 [P] [US1] Implement label mapping and merging into data-model.md `Section.label` values, in src/reallyhotcues/analysis/labels.py
- [X] T026 [P] [US1] Implement the label → color table (data-model.md `HotCue.color`) in src/reallyhotcues/cues/colors.py
- [X] T027 [US1] Implement cue building as pure functions: quantize to downbeats (data-model.md `Section.start`, `HotCue.time`), occurrence numbering (data-model.md `Section.occurrence`), cue labels and names (data-model.md `HotCue.label`, `HotCue.name`), selection per data-model.md HotCue Selection, slot assignment (data-model.md `HotCue.slot`), existing-cue choice handling (data-model.md `Track.existing_cue_choice`), the `partially_filled` mark in data-model.md `Track.flags`, and first-sound case, in src/reallyhotcues/cues/build.py
- [X] T028 [US1] Implement `analyze_track(path) -> Track` (decode → beats → sections → labels → cues, each model step via `run_with_cpu_fallback`, deterministic per research R6) in src/reallyhotcues/analysis/__init__.py
- [X] T029 [P] [US1] Implement Serato Markers2 read (existing cues → data-model.md `Track.existing_hot_cues`, ; the `has_existing_cues` mark in data-model.md `Track.flags` is derived in cues/build.py `apply_cues`) and atomic write (research R8, contracts/export-formats.md §1) in src/reallyhotcues/export/serato_tags.py
- [X] T030 [P] [US1] Implement rekordbox.xml writer per contracts/export-formats.md §2 in src/reallyhotcues/export/rekordbox_xml.py
- [X] T031 [P] [US1] Implement Traktor NML writer per contracts/export-formats.md §3 in src/reallyhotcues/export/traktor_nml.py
- [X] T032 [US1] Implement `deliver(tracks, out_folder)` running the three exporters for approved tracks only, writing to every path in data-model.md `Track.paths`, and returning data-model.md DeliveryResult per track/target (`DeliveryResult.target`, `DeliveryResult.reason`); a track whose targets all succeed moves to `delivered` (data-model.md `Track.status`), in src/reallyhotcues/export/__init__.py
- [X] T033 [US1] Add bridge methods `choose_folder`, `start_batch` (sequential, top-level files only; US2 extends it), `track`, `set_existing_cue_choice`, `approve`, `choose_output_folder`, `deliver` (default output folder per data-model.md `Batch.output_folder`) per contracts/ui-bridge.md, in src/reallyhotcues/ui/bridge.py
- [X] T034 [US1] Build the track view: track list, cue list (slot, name, time, bar, color swatch), Skip/Fill/Redo selector for tracks with existing cues, Approve and Deliver buttons, output-folder picker showing the default (FR-014), in src/reallyhotcues/ui/web/index.html and src/reallyhotcues/ui/web/app.js

**Checkpoint**: MVP. A folder's tracks get cues that can be checked in the three formats.

---

## Phase 4: User Story 2 - Batch a whole folder (Priority: P2)

**Goal**: Recursive folder batches with progress, skip-and-continue, a final report, and no re-work on re-runs.

**Independent Test**: A folder with valid, unsupported and corrupt files (incl. a subfolder): every valid track gets cues, every other file is reported with a reason, and a second run re-analyzes nothing.

### Tests for User Story 2 ⚠️

- [X] T035 [P] [US2] Integration tests in tests/integration/test_batch.py: recursive scan of data-model.md `Batch.tracks` extensions; unsupported and corrupt files skipped with reason while the batch continues; two copies of the same audio → one Track with both paths, both delivered; re-run skips analyzed/approved/delivered and re-analyzes rejected; `reanalyze=True` and `reanalyze_track` re-run; report counts, duplicates and FR-008c warnings match (data-model.md Batch.report)

### Implementation for User Story 2

- [X] T036 [US2] Move batch logic into src/reallyhotcues/batch.py: recursive scan of data-model.md `Batch.folder` into data-model.md `Batch.tracks` (supported extensions only; files with the same `Track.fingerprint` grouped into one Track's `Track.paths`), worker thread, per-track status updates (data-model.md `Track.status`), skip-and-continue with reasons
- [X] T037 [US2] Add re-run rules via the store (skip analyzed/approved/delivered, re-analyze rejected), the folder `reanalyze` flag and single-track re-analysis (FR-012, data-model.md Status transitions) in src/reallyhotcues/batch.py
- [X] T038 [US2] Build data-model.md `Batch.report` (processed, approved, rejected, flagged, skipped, duplicates, delivery failures, outputs with the FR-008c warning text from research R7) in src/reallyhotcues/batch.py
- [X] T039 [US2] Wire `start_batch` to batch.py and add `batch_status` and `reanalyze_track` per contracts/ui-bridge.md in src/reallyhotcues/ui/bridge.py
- [X] T040 [US2] Add progress (500 ms polling), per-track flags, a Reanalyze button in the track view, and the final report view (duplicates, FR-008c warning next to each import file) in src/reallyhotcues/ui/web/app.js and src/reallyhotcues/ui/web/index.html

**Checkpoint**: US1 and US2 work together; large folders run unattended.

---

## Phase 5: User Story 3 - Pre-listen and verify each cue (Priority: P3)

**Goal**: Play from any cue, then approve or reject per track or all at once.

**Independent Test**: Open an analyzed track, trigger each cue, and confirm playback starts exactly at that cue; rejected tracks are never delivered.

### Tests for User Story 3 ⚠️

- [X] T041 [P] [US3] Unit tests in tests/unit/test_playback.py (sounddevice mocked): playback starts at sample round(`HotCue.time` × sample rate); `stop` halts it; starting a new cue stops the previous one

### Implementation for User Story 3

- [X] T042 [US3] Implement playback from decoded PCM with sounddevice in src/reallyhotcues/playback.py (research R9)
- [X] T043 [US3] Add `play`, `stop`, `reject` and multi-track `approve` per contracts/ui-bridge.md, with data-model.md `Track.status` transitions (analyzed → approved/rejected), in src/reallyhotcues/ui/bridge.py
- [X] T044 [US3] Add play buttons per cue, Reject, Approve all, and the "cues that will be replaced" list under Redo (FR-008b) in src/reallyhotcues/ui/web/app.js and src/reallyhotcues/ui/web/index.html

**Checkpoint**: All user stories independently functional.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: The manual verifications that close the VERIFY items and the success criteria

- [ ] T045 Run quickstart.md §3 and §6 on macOS, Windows and Linux (incl. one ARM machine), including beat_this on MPS and the all-in-one-infer install on macOS and Windows (carried over from T003/T004); fix any platform failure. Linux x86-64 + CUDA: done 2026-12-02
- [ ] T046 Run the quickstart.md §5 program matrix; put any measured offset as a named constant in the matching src/reallyhotcues/export/*.py module; confirm the import behavior recorded by T005 for the other four programs and update the FR-008c warnings in specs/001-auto-structure-hotcues/research.md R7
- [ ] T047 Run the quickstart.md §4 DJ review on ≥ 30 real pop/urban tracks; record the approval rate (SC-001, SC-003) and time 10 tracks from opening to playing any cue (SC-007, ≤ 5 s) in specs/001-auto-structure-hotcues/quickstart.md

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies. T003/T004 must finish before T023/T024; T005 before T038.
- **Foundational (Phase 2)**: depends on Setup; blocks all stories. T006 before T010, T012.
- **US1 (Phase 3)**: after Foundational.
- **US2 (Phase 4)**: after US1 (extends `start_batch` and the track list).
- **US3 (Phase 5)**: after US1; independent of US2.
- **Polish (Phase 6)**: after all stories.

### Within User Story 1

- Tests T016–T022 first (failing).
- T023–T026 in parallel → T027 → T028.
- T029–T031 in parallel → T032.
- T028 + T032 → T033 → T034.

### Parallel Opportunities

- Setup: T002, T003, T004, T005.
- Foundational: T007, T008, T009, T011, then T013–T015.
- US1: all tests T016–T022; T023–T026; T029–T031.
- US2 and US3 can run in parallel after US1 (different methods in bridge.py: coordinate edits).

---

## Parallel Example: User Story 1

```bash
# Tests first:
Task: "Integration tests in tests/integration/test_beats.py"
Task: "Unit tests in tests/unit/test_labels.py"
Task: "Unit tests in tests/unit/test_cues.py"
Task: "Integration tests in tests/integration/test_serato_tags.py"

# Analysis pieces:
Task: "beat_this wrapper in src/reallyhotcues/analysis/beats.py"
Task: "SongFormer wrapper in src/reallyhotcues/analysis/sections.py"
Task: "Label mapping in src/reallyhotcues/analysis/labels.py"

# Exporters:
Task: "Serato tags in src/reallyhotcues/export/serato_tags.py"
Task: "rekordbox.xml in src/reallyhotcues/export/rekordbox_xml.py"
Task: "Traktor NML in src/reallyhotcues/export/traktor_nml.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 (incl. the SongFormer and beat_this checks).
2. Phase 2.
3. Phase 3 (US1).
4. **STOP and VALIDATE**: a few known tracks through Serato, Rekordbox and Traktor.

### Incremental Delivery

1. Setup + Foundational → empty glass window.
2. US1 → cues on a folder's tracks (MVP).
3. US2 → unattended large folders.
4. US3 → pre-listen, reject, approve all.
5. Polish → platform runs, program matrix, DJ review.

---

## Notes

- Commit after each task or logical group; stop at any checkpoint to validate.
