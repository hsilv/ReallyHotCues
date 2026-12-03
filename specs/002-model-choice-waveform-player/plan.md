# Implementation Plan: Model Choice, Waveform, Player and Monochrome UI

**Branch**: `002-model-choice-waveform-player` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-model-choice-waveform-player/spec.md`

## Summary

Four changes:

- **Model choice**: a Preferences & credits panel to choose the section model. SongFormer is
  added next to All-In-One. It runs through the Hugging Face `transformers` path, pinned to one
  commit. It is downloaded on selection, then hash-verified, and only then made active. Each track
  records the model that produced its sections.
- **Waveform**: a SoundCloud-style waveform computed from the same decoded PCM as analysis and
  playback.
- **Player**: the single player now runs on a callback stream, so it can report its position.
  The UI animates the played fill, seeks by click or by bar, and shows clickable cue markers.
- **Palette**: the whole UI goes dark monochrome. Hot Cues are the only color.

US1 is gated by a spike (T001). SongFormer's own code pins Python 3.10 / torch 2.4, so it must be
shown to run on our stack first (research S1).

## Technical Context

**Language/Version**: Python 3.12 (`uv`). HTML/CSS/JS without a framework, as in feature 001.

**Primary Dependencies**:
- Kept: PyTorch, beat_this, all-in-one-infer, PyAV, sounddevice, pywebview, numpy, platformdirs.
- New, for SongFormer (fixed by T001): `transformers` 4.x (`<5`, because `muq` breaks on 5),
  `muq`, `x-transformers`, `ema-pytorch`, `loguru`. `huggingface_hub` was already installed.
  `msaf` is replaced by a stub (research S1).

**Storage**: the existing SQLite file. It gains a `settings` table, and `Track` JSON gains
`section_model` (research S5).

**Testing**: pytest. Real-model tests are marked `models`, as in feature 001.

**Target Platform**: unchanged (macOS x86-64/Apple Silicon, Windows x86-64, Linux x86-64/ARM64).

**Project Type**: desktop app (single project).

**Performance Goals**:
- Waveform shown ≤ 1 s after opening a track (SC-003).
- Fill within 50 ms of the audio (SC-004).
- No target on SongFormer analysis time (Constitution III).

**Constraints**:
- Offline except the one-time model download.
- The download source is pinned (revision and SHA-256).
- The active model changes only after verification.

**Scale/Scope**:
- 2 models.
- 1 new panel.
- Waveform for tracks up to 60+ min.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | Status | How |
|---|---|---|
| I. Simplicity | Pass, with one justified item | One registry constant owns model knowledge. The waveform is computed rather than stored. Pause is `stop()` returning the position, with no extra method. New deps: see Complexity Tracking. |
| II. Zero Phantom Scope | Pass | Only two models. Settings holds one key. The player has no volume, loop or speed control. The persisting fallback for the waveform is built only if quickstart measures a need (S7). |
| III. Quality Over Speed | Pass | SongFormer ships only if it passes the cue-quality checks (SC-002, T001). Analysis time is not a criterion. |
| IV. Verifiable Results | Pass | Spike test and determinism on both models. Player position test on click fixtures. DJ side-by-side review recorded in `verification.md`. |
| V. DJ-Software Agnostic | Pass | No exporter changes. Labels are mapped in the one owner (`labels.py`) before any export. |
| VI. Cross-Platform | Pass, with a VERIFY | Everything is pure Python/PyTorch/sounddevice. SongFormer on macOS/Windows is verified with feature 001's platform task (T045). If it fails there, SongFormer is not offered on that platform (spec assumption). |
| VII. GPU-First, CPU Fallback | Pass, with a VERIFY | SongFormer runs through `run_with_cpu_fallback`. T001 proves CUDA = CPU cues; MPS is checked with the platform task. |
| VIII. English Only | Pass | All UI text, credits and code in English. |
| IX. Glassmorphism | Pass | Same tokens file and same glass, now grayscale. Contrast ≥ 4.5:1 is kept (S9). |

**Post-design re-check (after Phase 1)**: unchanged. The contracts add 5 bridge methods and
change 2, and none crosses the export boundary. The data model adds one persisted field with a
backward-compatible default.

## Project Structure

### Documentation (this feature)

```text
specs/002-model-choice-waveform-player/
├── plan.md
├── research.md          # S1–S9
├── data-model.md
├── quickstart.md
├── contracts/ui-bridge.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
src/reallyhotcues/
├── model.py              # + SectionModel, Track.section_model
├── store.py              # + settings table, setting()/set_setting(), section_model default on load
├── playback.py           # Player on OutputStream: play(path, time), stop() -> position, state()
├── models_download.py    # NEW: SongFormer download, cancel, disk check, hash verify (S2)
├── batch.py              # read active model per track, pass it to analyze_track
├── analysis/
│   ├── __init__.py       # analyze_track(..., section_model)
│   ├── sections.py       # + SECTION_MODELS registry; detect_sections dispatches on the model
│   └── labels.py         # + SongFormer strings (pre-chorus)
└── ui/
    ├── bridge.py         # contract changes (contracts/ui-bridge.md)
    └── web/
        ├── tokens.css    # monochrome palette (S9)
        ├── styles.css    # waveform, markers, player, preferences panel
        ├── index.html    # player + waveform in detail view, Preferences & credits panel
        └── app.js        # waveform canvas, fill animation, keys, preferences polling

tests/
├── unit/                 # labels (SongFormer strings), store settings + legacy rows, waveform peaks, player cursor
└── integration/
    ├── test_songformer.py   # T001 spike, marker `models`
    └── test_determinism.py  # parametrized over both models
```

**Structure Decision**: same single project as feature 001.
- `models_download.py` is the one new module. The download lifecycle (I/O, threads, cancel) is a
  concern of its own, apart from inference in `sections.py`.
- Everything else extends the module that already owns that concern.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| 6–8 new runtime dependencies (`transformers`, `muq`, `msaf`…) and `trust_remote_code` | SongFormer's model code imports them. It is the user's requested model. | Copying the model code (S1 fallback) is more code to own. It is kept as plan B if the spike fails. A Python 3.10 subprocess means two runtimes on three OSes. |
| `trust_remote_code` runs downloaded Python | That is how the HF model is defined | Pinning the commit (and hash-verifying the weights) makes it a fixed, reviewed input, not a moving one |
