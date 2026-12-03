---

description: "Task list for Model Choice, Waveform, Player and Monochrome UI"
---

# Tasks: Model Choice, Waveform, Player and Monochrome UI

**Input**: Design documents from `/specs/002-model-choice-waveform-player/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/ui-bridge.md, quickstart.md

**Tests**: Included. Constitution IV requires automated verification. Real-model tests use the
existing `models` marker.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)
- Paths are relative to the repository root (single project, see plan.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: prove SongFormer runs on our stack before building on it (research S1). This gates US1
only. US2, US3 and the palette do not wait for it.

- [X] T001 VERIFY SongFormer (research S1, S2).
  - **Dependencies**: add the packages its HF code imports with `uv add`, in pyproject.toml.
    Start from: transformers, huggingface_hub, muq, x-transformers, ema-pytorch, loguru,
    omegaconf, msaf.
  - **Test**: write tests/integration/test_songformer.py (marker `models`). It downloads
    `ASLP-lab/SongFormer` at revision `a75880ed1b7375ac71860ec6c4fc9c899cf99515` with the research
    S2 `allow_patterns`, sets `SONGFORMER_LOCAL_DIR`, and loads it with
    `AutoModel.from_pretrained(..., trust_remote_code=True)`. It then runs the model on the
    tests/conftest.py fixtures (mono, resampled to 24 kHz) on CUDA and on CPU, and asserts that
    both give identical segments.
  - **Record in research S1/S2**:
    - exact package versions;
    - the emitted label strings;
    - SHA-256 and byte size of `model.safetensors`;
    - peak RAM/VRAM and seconds per track.
  - **If it fails**: apply research S1 "If the spike fails". If the fallback fails too, stop
    and report to the user before any US1 task.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: persistence changes used by US1, and the monochrome palette that every new UI
element is styled with.

- [X] T002 Add the `SectionModel` StrEnum and the `section_model` field to `Track` in
  src/reallyhotcues/model.py. Enforce the rule for data-model.md `Track.section_model` in
  `__post_init__`; its values come from data-model.md `SectionModel`.
- [X] T003 Persistence in src/reallyhotcues/store.py (research S5):
  - add the `settings` table (data-model.md `Settings.section_model`, with its default);
  - add `Store.setting(key)` and `Store.set_setting(key, value)`;
  - persist data-model.md `Track.section_model` in `to_json`/`from_json`. A stored row without
    the field loads as `ALL_IN_ONE`.
- [X] T004 [P] Unit tests in tests/unit/test_store.py:
  - a setting survives a new `Store` on the same file;
  - a missing `section_model` setting reads as `allinone`;
  - a track JSON saved without `section_model` loads as `ALL_IN_ONE`.
- [X] T005 [P] Rewrite the colors in src/reallyhotcues/ui/web/tokens.css to the dark monochrome
  palette of research S9:
  - background, glass, text, link, focus, accent and status tokens grayscale only;
  - glows gray;
  - every text token ≥ 4.5:1 on the darkest glass over `--bg`.
- [X] T006 [P] Make status readable without color (FR-021):
  - give every status chip and notice its glyph (✓ / ! / ✕) next to its existing text, in
    src/reallyhotcues/ui/web/index.html and src/reallyhotcues/ui/web/app.js;
  - remove any hard-coded non-gray color from src/reallyhotcues/ui/web/styles.css;
  - render cue colors in the cue table only from the bridge's `color`.
- [X] T007 Unit test tests/unit/test_palette.py (SC-008, automatic part). It parses tokens.css
  and styles.css and asserts:
  - every color is gray (r = g = b);
  - every text token has contrast ≥ 4.5:1 against `--bg`;
  - styles.css contains no color literal outside tokens.

**Checkpoint**: the app runs as before, in black and white, and old stored tracks still load.

---

## Phase 3: User Story 1 - Choose the section-detection model (Priority: P1) 🎯 MVP

**Goal**: The DJ chooses All-In-One or SongFormer in Preferences. SongFormer is downloaded,
verified, credited and used for new analyses.

**Independent Test**: quickstart.md §2.

### Tests for User Story 1

- [X] T008 [P] [US1] In tests/unit/test_labels.py, test the SongFormer strings recorded by T001
  through `map_labels`:
  - `pre-chorus` maps to Pre-Chorus (`prechorus` is not emitted, research S4);
  - `silence` is ignored;
  - `inst` follows the Drop/Breakdown loudness rule;
  - an unknown string raises.
- [X] T009 [P] [US1] Test the download lifecycle in tests/unit/test_models_download.py, with
  `snapshot_download`, `shutil.disk_usage` and hashing monkeypatched. Each case must follow the
  data-model.md "Model download" transitions:
  - not enough space ends `failed` with the needed bytes;
  - cancel mid-download ends `cancelled`;
  - a bad hash ends `failed`;
  - success writes the setting.

  In every failed or cancelled case, data-model.md `Settings.section_model` stays unchanged
  (SC-006).
- [X] T010 [P] [US1] Parametrize tests/integration/test_determinism.py over both models; the
  SongFormer case is marked `models`. Both models must give identical cues on CUDA and on CPU
  (Constitution VII).

### Implementation for User Story 1

- [X] T011 [P] [US1] Add the SongFormer label strings from T001 to `DIRECT` in
  src/reallyhotcues/analysis/labels.py (research S4).
- [X] T012 [US1] Model knowledge and inference in src/reallyhotcues/analysis/sections.py:
  - Add the `SECTION_MODELS` registry. Fill every field of the data-model.md "Section model
    registry" (incl. `components`, `download_bytes`, `revision`, `sha256`) with the research S3
    credits and the T001 values.
  - Change `detect_sections(decoded, device, model)` to dispatch on the model.
  - SongFormer path: mono downmix, resampling to 24 kHz, `SONGFORMER_LOCAL_DIR`, loading from the
    local cache only. Keep the loaded model per device for the process.
  - Replace the module docstring's "SongFormer was dropped" note with the current decision.
- [X] T013 [US1] Record which model produced each track's sections:
  - In src/reallyhotcues/analysis/__init__.py, `analyze_track(..., section_model)` passes the
    model to `detect_sections` and sets data-model.md `Track.section_model`.
  - In src/reallyhotcues/batch.py, `run` and `reanalyze` read the active model from
    `Store.setting` at the start of each track (research S5).
- [X] T014 [US1] Implement src/reallyhotcues/models_download.py (research S2). Expose
  `installed(model)`, `start(model, store)`, `cancel()` and `state()`, the last returning every
  field of the data-model.md "Model download" entity.
  - Download runs on a worker thread, one at a time.
  - Check free disk space against `download_bytes` + 10% before starting.
  - Count progress bytes with a `tqdm_class`. Cancel raises from it.
  - Verify the SHA-256 after download; delete the snapshot on a mismatch.
  - Write the `section_model` setting only after the hash check passes.
- [X] T015 [US1] Bridge changes in src/reallyhotcues/ui/bridge.py, per contracts/ui-bridge.md:
  - add `preferences()`, `set_section_model(model)` and `cancel_download()`;
  - the `Preferences`, `Model`, `Download` and `Credit` shapes, with credits built from
    `SECTION_MODELS` plus beat_this;
  - `section_model` in `TrackDetail`.
- [X] T016 [US1] Add the "Preferences & credits" header button and panel in
  src/reallyhotcues/ui/web/index.html, src/reallyhotcues/ui/web/app.js and
  src/reallyhotcues/ui/web/styles.css:
  - the model list as a radio group with name, authors, source link, the license of each
    component and the size;
  - download progress (bytes), with cancel and retry;
  - the error text;
  - a Credits block;
  - poll `preferences()` every 500 ms while a download is not idle;
  - "Sections: <model name>" in the track detail meta (FR-005).
- [ ] T017 [US1] SC-002: run the reference tracks through both models, then record the DJ's
  side-by-side verdict per track in specs/002-model-choice-waveform-player/verification.md.

**Checkpoint**: quickstart.md §2 passes.

---

## Phase 4: User Story 2 - Player with a waveform (Priority: P2)

**Goal**: One player with play/pause, click-to-seek, bar seeking and a SoundCloud-style waveform
whose fill follows the audio.

**Independent Test**: quickstart.md §3 steps 1–5 and 7.

### Tests for User Story 2

- [X] T018 [P] [US2] Rewrite tests/unit/test_playback.py around a fake `sounddevice.OutputStream`
  whose callback the test drives. It checks every field of the data-model.md "Playback state"
  entity:
  - `play(path, t)` starts reading at sample round(t × rate);
  - the position advances with the frames consumed, minus latency;
  - `stop()` returns the position;
  - a second `play` stops the first, so there is one stream;
  - the end of the track sets `playing` false and the position to 0.
- [X] T019 [P] [US2] Add peak tests to tests/unit/test_audio.py:
  - `peaks(decoded)` returns 1000 values with max 1;
  - a full-silence input gives all zeros;
  - a single click at 25% of a fixture lands in bucket 250 (one time base, FR-012).

### Implementation for User Story 2

- [X] T020 [P] [US2] Add `peaks(decoded, n=1000)` to src/reallyhotcues/audio.py. It is the mono
  max |x| per equal time bucket, normalized (data-model.md `Waveform.peaks`, research S7).
- [X] T021 [US2] Rebuild `Player` in src/reallyhotcues/playback.py on `sounddevice.OutputStream`
  with a sample cursor (research S6):
  - `play(path, time)`;
  - `stop() -> float`;
  - `state()` returning the data-model.md "Playback state" fields;
  - keep the decode cache, and expose it for the waveform.
- [X] T022 [US2] Bridge changes in src/reallyhotcues/ui/bridge.py, per contracts/ui-bridge.md:
  - `play(fingerprint, time)` replaces the slot-based `play`;
  - `stop()` returns `{position}`;
  - add `player_state()`;
  - add `waveform(fingerprint)`, which returns an error for tracks that are not analyzed
    (FR-016a);
  - add `downbeats` to `TrackDetail`.
- [X] T023 [US2] Add the waveform and player to the track detail view, in
  src/reallyhotcues/ui/web/index.html, src/reallyhotcues/ui/web/app.js and
  src/reallyhotcues/ui/web/styles.css.
  - **Drawing**: a `<canvas>` with 2 px bars and 1 px gaps, merging the 1000 peaks to the
    width. Played bars white, unplayed bars gray. Redraw on resize.
  - **Player controls**: a play/pause button (it replaces "Stop playback") and the current
    time / duration.
  - **Fill**: poll `player_state()` every 250 ms and move the fill with `requestAnimationFrame`
    between polls.
  - **Seek**: click to seek; the hover time shows above the pointer.
  - **Keys**: Space plays or pauses; ←/→ move to the previous/next of `downbeats` (FR-017);
    focus is visible.
  - **Same player**: the cue table's play buttons call `play(fingerprint, cue.time)`.
  - **Track change**: playback stops when the selected track changes.

**Checkpoint**: quickstart.md §3 steps 1–5 and 7 pass.

---

## Phase 5: User Story 3 - See the cues on the waveform (Priority: P3)

**Goal**: Every Hot Cue is a marker on the waveform, in its color and with its name always
visible. Clicking it jumps playback to the cue.

**Independent Test**: quickstart.md §3 step 6.

- [X] T024 [US3] Add the cue markers over the waveform canvas, in
  src/reallyhotcues/ui/web/app.js and src/reallyhotcues/ui/web/styles.css (research S8):
  - one focusable `<button>` per cue in `cues` and `existing_cues`, with `aria-label`
    "<name>, <m:ss>";
  - a vertical line and a tag in the cue color showing the name; the tag text is black or
    white, whichever gives ≥ 4.5:1;
  - markers closer than a tag's width stack on a second row;
  - a click or Enter calls `play(fingerprint, cue.time)`.

**Checkpoint**: quickstart.md §3 step 6 passes. These are the only colored elements in the
app (SC-008).

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T025 Run quickstart.md §3 step 1 (waveform time for a 6-min MP3 and a 60-min mix) and §3
  step 3 (SC-004 worst offset), and record both in research S7 and S6.
  - Only if the waveform takes more than 1 s: store data-model.md `Waveform.peaks` in the track's
    JSON at analysis time, in src/reallyhotcues/store.py and src/reallyhotcues/analysis/__init__.py.
- [X] T026 [P] Run quickstart.md §4 (grayscale screenshots of every view), and fix any status
  that cannot be told apart, in src/reallyhotcues/ui/web/.
- [X] T027 [P] Point the `play`/`stop` rows of
  specs/001-auto-structure-hotcues/contracts/ui-bridge.md to
  specs/002-model-choice-waveform-player/contracts/ui-bridge.md, so each method has one owning
  contract.
- [ ] T028 Run quickstart.md §2–§4 on macOS (incl. MPS) and Windows, together with feature 001
  T045. If SongFormer cannot run on a platform, remove it from `SECTION_MODELS` there (spec
  assumption) and record why in research S1.
- [X] T029 Run `uv run ruff check .`, `uv run pytest` and `uv run pytest -m models`; all pass.

---

## Dependencies & Execution Order

- **T001** blocks only US1 (T008–T017). Its values (labels, hash, size, versions) feed T011,
  T012 and T014.
- **Phase 2** (T002–T007) blocks every story. T002 → T003 → T004. T005, T006 and T007 can run
  alongside T002–T004.
- **US1** (T011–T016): T011 and T012 come before T013. T014 needs T003. T015 needs T012–T014.
  T016 needs T015. T017 runs last.
- **US2** (T020–T023): T020 and T021 come before T022, which comes before T023. US2 does not
  depend on US1 and can start right after Phase 2, while T001 runs.
- **US3** (T024) needs T023.
- **Polish** comes after the stories it checks. T028 needs everything.

```text
T001 ──────────────► US1 (T008–T017) ─┐
Phase 2 (T002–T007) ─┼► US2 (T018–T023) ─► US3 (T024) ─┼► Polish (T025–T029)
                     └────────────────────────────────┘
```

## Parallel Examples

- After Phase 2: T001 (spike), T018 + T019 + T020 (US2 tests and peaks) together.
- US1: T008, T009, T010 and T011 together. They are four different files.
- Phase 2: T004 together with T005, T006 and T007 (store tests vs. UI files).

## Implementation Strategy

1. **MVP = Phase 2 + US1**: model choice with download, credits and the monochrome UI, behind
   the T001 gate.
2. **US2** next, and it can start while T001 runs. It adds the player and the waveform.
3. **US3** adds the cue markers on top of the US2 waveform.
4. If T001 fails both paths, ship Phase 2 + US2 + US3 and report US1 as blocked. The spec makes
   SongFormer conditional on running on our platforms.
