# Research: Model Choice, Waveform, Player and Monochrome UI

Builds on feature 001's research (R3 section model, R5 one time base, R6 devices, R9 UI, R10
persistence). Facts below were read on 2026-12-02; items marked **VERIFY** are settled by the T001
spike, not by reading.

## S1. How SongFormer runs (FR-001, FR-008, FR-010)

- **Decision**: load SongFormer through the Hugging Face `transformers` `AutoModel` path
  (`trust_remote_code=True`), from the `ASLP-lab/SongFormer` repo **pinned to commit
  `a75880ed1b7375ac71860ec6c4fc9c899cf99515`**. Call it with our own decoded PCM, downmixed to mono
  and resampled to 24 kHz. It returns `[{"label", "start", "end"}]` in seconds.
- **Facts (HF repo files)**:
  - `SongFormerModel.forward(input)` accepts a 24 kHz numpy array.
  - The device comes from the model's parameters. There is no hardcoded `cuda`, but `forward` calls
    `torch.cuda.empty_cache()`.
  - MuQ and MusicFM are built from local configs. Their `from_pretrained` / checkpoint lines are
    commented out, so the weights come from the repo (`model.safetensors`, 2.76 GB, 0.7B params, F32).
  - `__init__` requires the env var `SONGFORMER_LOCAL_DIR` (the snapshot folder).
  - Imports: `muq`, `musicfm` (shipped in the repo), `msaf`, `x_transformers`, `ema_pytorch`,
    `loguru`, `omegaconf`, `librosa`, `scipy`.
- **Rationale**: it is the only path with no runtime downloads and no hardcoded CUDA. The GitHub
  repo's `infer.py` is a CUDA-only multiprocess CLI, pinned to Python 3.10 / torch 2.4.0 /
  numpy 1.25, which conflicts with our Python 3.12 / torch 2.15 / numpy 2.x (feature 001's
  rejection reason).
- **Security boundary**: `trust_remote_code` runs the repo's Python. The pinned commit is
  mandatory. Upgrading it is a reviewed change, never automatic.
- **VERIFY (T001 spike, gate for US1)**:
  1. Imports and runs on Python 3.12 / torch 2.15 / numpy 2.x, on CUDA and on CPU.
     `msaf==0.1.80` is the most likely breakage.
  2. CUDA and CPU give the same cues on the determinism fixtures (Constitution VII).
  3. The exact label strings it emits.
  4. Peak RAM/VRAM and time per track.
- **T001 outcome (2026-12-02, Linux x86-64, RTX 5060 Ti 16 GB, Python 3.12, torch 2.15)**: passes,
  with three deviations from the plan above.
  - **transformers pinned `<5` (4.57.6)**: the `muq` package builds its conformer from an
    `EasyDict`, which transformers 5 rejects.
  - **No `AutoModel.from_pretrained`**: transformers builds on the `meta` device, which the repo
    code does not support. `SongFormerModel(SongFormerConfig())` is built directly and loaded
    with `load_state_dict(strict=True)`; 0 missing and 0 unexpected keys, so `model.safetensors`
    holds MuQ, MusicFM and the head.
  - **`msaf` is never installed**: `model.py` imports only `msaf.eval.compute_results`, used in
    training, so a stub module stands in (and `msaf` does not support numpy 2).
  - **Patches outside the repo code**:
    - its 420 s window loop hangs when a window would start with ≤ 1024 samples left, so the
      audio is padded past that;
    - our audio is resampled with `librosa.resample` (soxr_hq), the same resampler as its
      `librosa.load`.
  - **Labels emitted** (dataset 5 allowed set): `intro, verse, chorus, bridge, inst, outro,
    silence, pre-chorus`.
  - **Speed and memory**: a 4:15 track takes 6.0 s on CUDA, with 10.4 GiB peak VRAM, and 139.5 s
    on CPU. A GPU with less memory raises OOM, and `run_with_cpu_fallback` retries on CPU.
  - **Determinism**: CUDA = CPU segments on the fixtures (tests/integration/test_songformer.py)
    and on a real track (identical segment lists).
  - **Packages added**: transformers 4.57.6, muq 0.1.0, x-transformers, ema-pytorch, loguru.
  - **Install path**: no `trust_remote_code` remains. The repo's Python is still executed, from
    the pinned and hash-verified snapshot (same security boundary).
- **If the spike fails**: try once to copy the model's inference files into
  `src/reallyhotcues/analysis/songformer/`, with the CC-BY-4.0 notice. That drops `msaf` (only its
  `eval` import is used) and `trust_remote_code`, and loads only the weights. If that also fails,
  stop and report to Sebas: per the spec assumption, SongFormer cannot be offered.
- **Alternatives rejected**:
  - A separate Python 3.10 environment run as a subprocess: two runtimes to ship on three OSes
    (against Principle I).
  - GitHub `infer.py`: CUDA-only (against Principle VII).

## S2. Download, verification, cancel (FR-003, edge cases)

- **Decision**: `huggingface_hub.snapshot_download(repo_id, revision=<pinned>,
  allow_patterns=[code files, configs, msd_stats.json, model.safetensors])` into the standard HF
  cache, run on a worker thread.
  - Progress comes from a `tqdm_class` that counts bytes. Cancel works by raising from that class.
  - Before starting, check free disk space (`shutil.disk_usage`) against the known size plus a
    10% margin.
  - After download, check `model.safetensors` against a SHA-256 pinned next to the revision. The
    model becomes active only after this check passes.
- **Rationale**: `huggingface_hub` is already in the environment. The `transformers` path uses it,
  and All-In-One downloads its weights through it. Partial files stay `.incomplete` and are
  resumed or replaced, so a crash or cancel never leaves a file that looks installed.
- **Installed?**: true when `snapshot_download(..., local_files_only=True)` succeeds and the hash
  check passes. The hash is checked once and the result kept in memory for the session.
- **T001**: `model.safetensors` is 2,755,035,132 bytes, SHA-256 `8dcabf4e…0f516ce7f7` (from the
  HF LFS metadata at the pinned commit). `allow_patterns` = `*.py`, `*.json`,
  `musicfm/LICENSE`, `model.safetensors`. The `SongFormer.pt` / `SongFormer.safetensors` heads
  and the figures are not needed.

## S3. Model registry and credits (FR-001, FR-002, FR-007, FR-008)

- **Decision**: one constant, `SECTION_MODELS`, in `analysis/sections.py`, which owns all model
  knowledge (Principle I, DRY). Each entry holds:
  - id, display name, authors, source URL;
  - the files with their licenses;
  - download size;
  - for SongFormer only: pinned revision and hash.
- **Credits**:

  | Model | Authors | License | Source |
  |---|---|---|---|
  | All-In-One | Taejun Kim, Juhan Nam | code and weights MIT | `all-in-one-infer`, `taejunkim/allinone` |
  | SongFormer | ASLP-lab, Northwestern Polytechnical University | CC BY 4.0 | `ASLP-lab/SongFormer`, arXiv 2510.02797 |
  | MuQ (inside SongFormer) | Tencent AI Lab | weights CC-BY-NC 4.0 | `OpenMuQ/MuQ-large-msd-iter` |
  | MusicFM (inside SongFormer) | Minz Won et al. | MIT | HF metadata `minzwon/MusicFM`; GitHub LICENSE not readable (404) |

- **Why MuQ and MusicFM are listed**: they are listed because the SongFormer checkpoint embeds
  their weights.
- **Non-commercial**: the app is non-commercial (spec clarification 2026-12-02). The CC-BY-NC
  terms are shown, not enforced.
- **About/credits**: a "Credits" block in the same Preferences panel. It lists the same entries
  plus `beat_this` (MIT), the one model the app always uses. FR-007's two places become one
  panel, reached from the header button "Preferences & credits".

## S4. Label mapping (FR-009)

- **Decision**: add SongFormer's strings to `analysis/labels.py`, still the only owner of the
  mapping:
  - `pre-chorus` → `Label.PRE_CHORUS`. Only `pre-chorus` is emitted (T001); `prechorus` is not,
    so it is not mapped;
  - `silence` is already in `IGNORED`;
  - `inst` already goes through the Drop/Breakdown loudness rule.
- **Effect**: Pre-Chorus cues become possible for the first time. Their place in the 8-slot
  priority is already defined in feature 001 FR-006.
- **VERIFY (T001)**: the exact strings emitted. Any unknown string makes the mapping raise, as
  today, so it is never silently dropped.

## S5. Persisting the choice and the producing model (FR-004, FR-005, FR-006)

- **Decision**:
  - A `settings(key TEXT PRIMARY KEY, value TEXT)` table in the existing SQLite file. `Store`
    gets `setting(key)` and `set_setting(key, value)`; the only key is `section_model`.
  - `Track` gains `section_model`.
  - Rows saved before this feature have no such field and load as `allinone`, the only model
    that existed then.
- **Model read per track**: `batch.run` and `reanalyze` read the active model when each track's
  analysis starts. A change mid-batch therefore applies from the next track (spec edge case), and
  a running track keeps the model it started with.
- **Rejected**: a separate JSON preferences file. It would be a second persistence owner against
  R10.

## S6. Player (FR-013, FR-015, SC-004)

- **Decision**: `Player` switches from `sounddevice.play` to its own `sounddevice.OutputStream`.
  - The stream's callback copies PCM from a sample cursor. The cursor is the single source of
    truth for the position.
  - Heard position = `cursor / rate − stream.latency`.
  - `play(path, time)` moves the cursor and starts.
  - `stop()` stops and returns the position, which pause uses. Resume is `play` at that position.
  - At the end of the track the callback stops, and the position goes back to 0.
- **Rationale**: `sounddevice.play` cannot report a position, and SC-004 needs one within 50 ms.
  A callback-driven cursor is exact by construction. It still plays the same decoded PCM as the
  analysis (R5, R9).
- **One player (FR-015)**: the cue buttons and the waveform call the same `play(fingerprint,
  time)`. The existing slot-based `play` is replaced; the UI already knows each cue's time.
- **UI sync**: the UI polls `player_state()` every 250 ms. Between polls it moves the fill with
  `requestAnimationFrame` from the last known position and `performance.now()`. Drift stays far
  under 50 ms over one poll interval.

- **Measured (T025, 2026-12-02, Linux, default output)**: over 3 s of real playback,
  `state().position` stays at a constant −93 ms ±6 ms from the wall clock since `play()`. That
  is the latency compensation plus stream start; the sound is delayed the same way, and there is
  no drift. The acoustic offset (SC-004, ≤ 50 ms) still needs the by-ear check in quickstart §3
  step 3.

## S7. Waveform (FR-011, FR-012, SC-003)

- **Decision**:
  - `waveform(fingerprint)` decodes through the player's decode cache (playback needs that decode
    anyway).
  - It takes the mono peak (max |x|) of 1000 equal time buckets, normalized to 0..1.
  - The UI draws SoundCloud-style bars on a `<canvas>`: 2 px bar, 1 px gap. Bucket peaks are
    merged into as many bars as the width fits (max of the bucket group).
  - Played bars are white, unplayed bars gray, and the hover time is shown above the pointer.
- **Rationale**: computing from the same decoded PCM keeps one time base (FR-012). 1000 points
  are enough for any panel width up to 3000 px. Nothing is persisted, so the schema does not
  change.
- **Measured (T025, 2026-12-02)**: decoding plus peaks takes 0.97 s for a 4.3-min 320 kbps MP3
  and 13.6 s for a 64-min mix. A 6-min track would miss SC-003 (1 s).
- **Change**: `analyze_track` computes the 1000 peaks (it has the decoded PCM already) and they
  are stored in `Track.peaks`, so opening a track costs nothing.
  - Tracks analyzed before this change compute peaks when opened, until they are reanalyzed.
  - Playback still decodes on the first play. That takes about 10 s for a 60-min mix, which
    exceeds feature 001's SC-007 (5 s) for very long files; this is unchanged by this feature.

## S8. Seeking by bar, cue markers (FR-017, US3)

- **Decision**:
  - `TrackDetail` gains `downbeats`.
  - Left/right arrows move to the previous/next downbeat from the current position, so tempo
    changes are followed (FR-017, SC-005a).
  - Cue markers are absolutely positioned elements over the canvas, not canvas drawings, so each
    is a focusable `<button>` with an accessible name ("Chorus 1, 1:02"). A tag in the cue color
    shows the name all the time.
- **Overlap**: markers closer than the tag width stack on two rows.

## S9. Monochrome palette (FR-019 to FR-021)

- **Decision**: only `tokens.css` changes colors.
  - Background `#0A0A0A`; the three glows become gray, low opacity.
  - Text `#F2F2F2`, `#BDBDBD`, `#9E9E9E`; accent and focus white; links white and underlined.
  - Status tokens `--ok`, `--warn`, `--danger` become gray tints. Each state also gets its text
    (already present) and an icon glyph (✓ / ! / ✕), so status reads without color.
  - Hot Cue colors keep coming from the bridge (`cue_json.color`) and are applied inline. They
    are never tokens, so the cues stay the only color in the app.
- **Contrast**: every text token is ≥ 4.5:1 on the darkest glass over `--bg` (checked in
  quickstart with the tokens' values). Cue tags use black or white text, whichever gives ≥ 4.5:1
  on the cue color.
