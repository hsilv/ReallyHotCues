# Quickstart: validating feature 002

## Prerequisites

- Feature 001 set up: `uv sync`, app starts with `uv run reallyhotcues`.
- About 3 GB free disk and an internet connection, for the SongFormer download.
- The DJ's reference tracks from feature 001 (SC-002 needs them).

## 1. SongFormer spike (T001, gate for US1)

```bash
uv run pytest -m models tests/integration/test_songformer.py -v
```

Expected:

- The model loads at the pinned revision and analyzes the synthetic fixtures on CUDA and on CPU.
- Both devices give identical cues.
- Every emitted label maps (research S1, S4).
- The test log records the SHA-256 and size of `model.safetensors`, peak memory, and seconds per
  track.

If it fails, follow research S1 "If the spike fails" before going on.

## 2. Model choice (US1)

1. Open **Preferences & credits**. Both models are listed, All-In-One is active, and every
   component shows its license (MuQ: CC-BY-NC 4.0).
2. Select SongFormer, then cancel during the download. All-In-One is still active
   (SC-006).
3. Select SongFormer again and let it finish. It becomes active only after "verifying".
4. Restart the app. SongFormer is still active (FR-004).
5. Reanalyze a known track. Its detail shows "Sections: SongFormer", and cues still sit on
   downbeats (FR-005, FR-010).
6. Tracks analyzed earlier still show "Sections: All-In-One" and their old cues (FR-006).
7. Disconnect the network, remove the model from the HF cache, and select it. The reason is
   shown and All-In-One stays active.
8. **SC-002**: on the reference tracks, compare both models side by side and record the DJ's
   verdict per track in `specs/002-model-choice-waveform-player/verification.md`.

## 3. Waveform and player (US2, US3)

1. Open an analyzed track. The waveform shows within 1 s (SC-003). Time it for a 6-min MP3 and a
   60-min mix and record both (research S7).
2. Press Space. The fill moves with the sound.
3. **SC-004**: play a click-track fixture through the whole track. The fill passes each click
   mark as it is heard (record the worst offset; target ≤ 50 ms).
4. Click the middle of the waveform. Sound starts there (SC-005). Press → three times: playback
   lands on the next three downbeats (SC-005a).
5. Press a cue's play button while playing. The same player jumps; only one sound is heard
   (FR-015).
6. Click a cue marker. Playback jumps to the cue (US3). Every cue in the table has one marker,
   with its color and name always visible.
7. Select another track while playing. Playback stops.

## 4. Monochrome UI (FR-019 to FR-021, SC-008)

1. Screenshot every view: start, review with each notice, Preferences, report.
2. Convert the screenshots to grayscale. Every status is still identifiable.
3. In the original screenshots, nothing outside the Hot Cues has color.
4. Text contrast is ≥ 4.5:1 for every text token (S9). Check it with the tokens' values.

## 5. Automated suite

```bash
uv run pytest                 # unit + integration, includes the new store, labels, waveform and player tests
uv run pytest -m models       # real models, slow, downloads weights
uv run ruff check .
```
