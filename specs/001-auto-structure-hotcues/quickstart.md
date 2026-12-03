# Quickstart & Validation: Automatic Structure-Based Hot Cues (v0)

Run on each of macOS, Windows and Linux (Constitution VI). Commands are run from the repo root.

## 1. Prerequisites

- Python 3.12 and `uv`.
- Optional GPU: NVIDIA (CUDA) or AMD (ROCm, Linux) or Apple Silicon (MPS). None needed for CPU.
- For §5: installed copies of the DJ programs available on that OS.

## 2. Setup and run

```bash
uv sync
uv run reallyhotcues          # opens the app window
```

Expected: window opens; the header shows the processing device in use (CUDA / MPS / CPU).

## 3. Automated checks

```bash
uv run pytest                          # all automated checks
uv run pytest -m device_equivalence    # GPU vs CPU identical cues (needs a GPU)
```

Expected: all pass. Covers (research R11): synthetic constant/accelerating/stepped tempo tracks
(cues on true downbeats, SC-002; variable-tempo flag, SC-003), cue selection/naming/colors
(FR-005, FR-006), exporter round-trips, PCM fingerprint unchanged after in-file writes (SC-006),
determinism (FR-013).

## 4. DJ review (SC-001, SC-003)

1. Copy a real batch of ≥ 30 pop/urban tracks into a scratch folder (never your only copy).
   Include some you know have tempo changes and some that already have Serato cues.
2. Choose the folder; wait for the batch.
3. For each track: open it, play every cue (`play`), approve or reject.
   Tracks with existing cues: check Skip/Fill/Redo, and that Redo lists the cues it replaces.
4. Read the report. **Pass**: approved / (approved + rejected) ≥ 90%; your variable-tempo
   tracks are flagged.

## 5. Program matrix (SC-004)

Deliver the approved tracks to an output folder, then for each program:

| Program | Action | Pass |
|---|---|---|
| Serato DJ | Add the folder | cues at the app's positions, names, colors |
| Rekordbox | Load `rekordbox.xml` in the XML pane → Import to Collection | same |
| Traktor | File → Import Another Collection → `ReallyHotCues.nml` | same |
| Engine DJ | Import via Serato or rekordbox source | same |
| VirtualDJ | Import from rekordbox XML | same |
| djay Pro | Open rekordbox XML library | same |

Check one MP3, one M4A, one FLAC per program. Record any constant offset per program/format
(contracts/export-formats.md). Also record what Rekordbox and Traktor do with a track that
already has cues in their library (research R7).

## 6. Safety check (SC-006)

```bash
uv run pytest -m safety
```

Expected: every batch file's PCM fingerprint is identical before and after delivery; existing
Serato cues unchanged on tracks not set to Redo.
