# Implementation Plan: Steady Tempo, Phrase-Aware Sections, Cue Editing and Learning

**Branch**: `003-tempo-phrasing-cue-learning` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-tempo-phrasing-cue-learning/spec.md`

## Summary

Four changes, each extending the module that already owns the concern:

- **Steady tempo** (US1): tempo is judged by a robust whole-track fit of indexed beats, not by
  8-beat windows of jittery beats. A constant track gets a regular grid with one global phase
  refinement. Variable tracks keep today's path (research T1).
- **Phrases and labels** (US2):
  - a phrase grid with its anchor voted by section boundaries;
  - every boundary snaps to a phrase start, with an `off_phrase` flag when it moved > 1 bar;
  - rules that turn short sections around choruses into Pre-Chorus / the new Post-Chorus
    (research T2, T3).
- **Editing** (US3):
  - each track has up to 16 cue candidates, each marked Hot (≤ 8) and/or Memory (≤ 10);
  - the waveform gets beat, bar and phrase lines and a zoomed view;
  - the DJ can move, add, delete and relabel cues, mark them, shift bar 1, undo and reset;
  - Memory Cues are exported to Rekordbox and Traktor, and Serato reports them as left out
    (research T4–T6, T8).
- **Learning** (US4):
  - approved corrections are stored with their rule-free analysis input;
  - three kinds of rules (phrase length, contextual renames, per-label bar offsets) are learned
    from them;
  - a rule is kept only if it passes a leave-one-out gate;
  - the rules are applied at analysis time (research T7).

## Technical Context

**Language/Version**: Python 3.12 (`uv`). HTML/CSS/JS without a framework, as in features
001–002.

**Primary Dependencies**: no new ones. numpy for the tempo fit, phrase grid and learning, plus
the existing stack (beat_this, All-In-One, SongFormer, mutagen, pywebview).

**Storage**: the existing SQLite file.
- `Track` JSON gains `candidates`, `analyzed_candidates`, `bar_shift` and `raw_segments`, and loses
  `hot_cues`. Old rows still load (research T9).
- New table `corrections`.

**Testing**: pytest.
- Synthetic beat lists drive the tempo tests; no audio fixtures are needed.
- Pure functions cover phrase, label, candidate and learning logic.
- Exporter tests check Memory Cues and re-delivery.
- Real-model tests stay marked `models`.

**Target Platform**: unchanged (macOS x86-64/Apple Silicon, Windows x86-64, Linux x86-64/ARM64).

**Project Type**: desktop app (single project).

**Performance Goals**:
- Each edit round trip (bridge call, save, re-render) is under 100 ms, so SC-004 depends on the
  DJ, not the app.
- Learning recompute is under 1 s for 1000 corrections (pure numpy over stored data).
- The tempo fit adds under 50 ms per track.

**Constraints**:
- Deterministic: the same audio and the same corrections give the same cues (Constitution IV).
- Local only (FR-018).
- No change to which GPU or CPU path runs inference (Constitution VII).

**Scale/Scope**:
- 1 new label, 1 new flag;
- 16 candidates per track;
- 3 rule kinds;
- 11 new or changed bridge methods;
- 2 exporters gain Memory Cues.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | Status | How |
|---|---|---|
| I. Simplicity | Pass | No new dependency. Slots, "corrected", effective downbeats and rules are derived, not stored (DRY). One new module (`learning.py`), for a concern nothing else owns. Undo is an in-memory stack (marked `shortcut:`). |
| II. Zero Phantom Scope | Pass | Only the three rule kinds the clarification lists. No beat-grid export, BPM editing, per-style learning or model retraining. Section splitting by self-similarity is deferred until SC-003 shows a need (research T3). |
| III. Quality Over Speed | Pass | The tempo fit and phrase snapping target result quality. The learning gate refuses any rule that lowers the score. |
| IV. Verifiable Results | Pass | Baseline-before / after on DJ reference sets A–C. Synthetic tempo tests. A leave-one-out score with a CLI (`python -m reallyhotcues.learning --holdout N`) for SC-005/SC-006. Results go in `verification.md`. |
| V. DJ-Software Agnostic | Pass | Candidates and marks are neutral. Memory Cue encoding and Serato's lack of them live only in each exporter. The 10-cue limit is an app rule in `model.py`, not exporter logic. |
| VI. Cross-Platform | Pass | Pure Python/numpy and the existing web UI. The platform run is quickstart step 6. |
| VII. GPU-First, CPU Fallback | Pass | Inference is unchanged. The new math is CPU numpy on small arrays, the same on every device. |
| VIII. English Only | Pass | All UI text, code and docs in English. |
| IX. Glassmorphism | Pass | Grid lines and the editor use new gray tokens in `tokens.css`. Cues stay the only color (FR-016). |

**Post-design re-check (after Phase 1)**: unchanged.
- The data model adds persisted fields, with defaults for old rows (Constitution II exception:
  persisted schema).
- Contracts add 11 bridge methods, and only the exporters know program formats.

## Project Structure

### Documentation (this feature)

```text
specs/003-tempo-phrasing-cue-learning/
├── plan.md
├── research.md          # T1–T9
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── ui-bridge.md
│   └── export-formats.md
├── checklists/requirements.md
├── verification.md      # created during validation (reference sets, baseline, results)
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
src/reallyhotcues/
├── model.py              # + Label.POST_CHORUS, Flag.OFF_PHRASE, CueCandidate, MAX_HOT/MAX_MEMORY/MAX_CANDIDATES;
│                         #   Track: candidates, analyzed_candidates, bar_shift, raw_segments (− hot_cues)
├── store.py              # new fields + old-row defaults (T9); corrections table: save/load/delete
├── learning.py           # NEW: Correction, Rules, learn(), apply(), score, leave-one-out gate, --holdout CLI
├── batch.py              # approve writes Correction + relearns; edit operations; reanalyze keeps corrections
├── analysis/
│   ├── __init__.py       # keep raw_segments; apply learned rules; build candidates
│   ├── beats.py          # T1: beat indexing, Theil–Sen tempo test, constant grid + global phase, downbeat phase vote
│   └── labels.py         # T3: Pre-/Post-Chorus structural rules (after phrase snapping)
├── cues/
│   ├── build.py          # downbeats(track) with bar_shift; phrase grid + anchor vote; quantize to phrases;
│   │                     #   candidates + preselection (select); final_cues/memory_cues from marks; bar_number
│   └── colors.py         # + Post-Chorus color
├── export/
│   ├── __init__.py       # Serato "Memory Cues left out" note → Report.notes
│   ├── rekordbox_xml.py  # Memory Cues: POSITION_MARK Num="-1"
│   ├── traktor_nml.py    # Memory Cues: CUE_V2 HOTCUE="-1"
│   └── serato_tags.py    # re-delivery removes CUEs in our slots (T6)
└── ui/
    ├── bridge.py         # contracts/ui-bridge.md; per-track undo stacks
    └── web/
        ├── tokens.css    # --grid-phrase/--grid-bar/--grid-beat
        ├── styles.css    # detail window, candidate list, selection
        ├── index.html    # zoom + bar-1 controls, candidate list, learning in Preferences
        └── app.js        # grid lines, zoom window, drag/keys editing, marks, learning panel

tests/
├── unit/
│   ├── test_tempo.py     # synthetic: jitter, extra/missing beats, half-time → constant; ramp/step → variable
│   ├── test_cues.py      # phrase anchor/snap, off_phrase, candidates, preselection, Fill, slots, bar_shift, edits
│   ├── test_labels.py    # Pre-/Post-Chorus rules
│   ├── test_learning.py  # evidence thresholds, renames, offsets, phrase_bars, leave-one-out gate, determinism
│   └── test_store.py     # old rows load; corrections round trip
└── integration/
    ├── test_rekordbox_xml.py / test_traktor_nml.py   # Memory Cues
    ├── test_serato_tags.py                          # re-delivery without duplicates, Fill slots kept
    ├── test_batch.py                                # edit → analyzed, approve → correction, reanalyze keeps corrections
    └── test_determinism.py                          # unchanged, still green
```

**Structure Decision**: same single project.
- `learning.py` is the only new module. Learning is its own concern: it learns from stored
  corrections and evaluates the rules, and that changes for different reasons than analysis or
  storage.
- `analysis` only calls `learning.apply`, and `store` only persists the rows.
- Everything else extends the module that already owns that knowledge.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Rule-free analysis input (`raw_segments`) stored per track and per correction | FR-020 needs the rules replayed on past corrections without re-decoding audio | Re-analyzing audio for each leave-one-out run is slow and needs the files present. Storing only final cues cannot test a rule |
| Leave-one-out gate | FR-020 / SC-006 require that a learned rule never worsens results | Accepting every rule that meets the evidence threshold cannot prove "does not worsen" |
