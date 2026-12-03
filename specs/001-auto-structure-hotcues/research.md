# Research: Automatic Structure-Based Hot Cues (v0)

Phase 0 output. Each item: Decision, Rationale, Alternatives considered. Items marked
**VERIFY** are decisions whose correctness must be proven by a task before v0 is done
(Constitution IV); they are not open questions.

## R1. Language and runtime

- **Decision**: Python 3.12, managed with `uv`; v0 runs from source (`uv run reallyhotcues`).
- **Rationale**: Every model and audio library needed (R2–R5) is Python/PyTorch. One language for
  analysis, export and UI bridge keeps one process and one toolchain (Constitution I).
- **Alternatives**: Rust/Tauri + Python sidecar (two languages, IPC layer); Electron (adds Node and
  a second runtime). Rejected: extra moving parts with no current requirement.
- Installers/packaging are out of v0 scope (Constitution II); planned separately when needed.

## R2. Beat and downbeat tracking (FR-002, FR-004, RF3, CL1)

- **Decision**: `beat_this` (CPJKU, MIT, PyTorch). Downbeats come straight from the model.
- **Rationale**: State-of-the-art beat + downbeat tracking with no DBN post-processing, which is
  what breaks on tempo changes; the authors target tempo changes explicitly. Plain PyTorch modules,
  so the device is ours to choose (R6).
- **Alternatives**: madmom DBN (assumes near-constant tempo — fails CL1); allin1's beat head
  (couples beats to the structure model and its NATTEN build problems, R3).
- **VERIFY**: runs on MPS (Apple Silicon); source only documents CUDA-or-CPU.
- **T004 outcome (2026-12-02, Linux x86-64, RTX 5060 Ti, torch 2.15 cu132)**: CUDA and CPU give
  identical beats and cues (test_determinism). MPS not checked yet (needs a Mac, T045).
  beat_this reports times on a 20 ms frame grid and its first beat can sit ~60 ms late, so each
  beat is moved to the strongest attack within ±80 ms (Gaussian-weighted toward the estimate,
  pre-emphasized 1 ms energy). Result on the synthetic fixtures: every downbeat within 5 ms.
  The model also extrapolates beats into leading silence; beats before the first sound are dropped.
- **Windows ARM64**: PyTorch publishes no Windows ARM64 wheel on PyPI (PyAV and sounddevice do), so
  Windows ARM64 is removed from the target platforms (plan.md).
- Sources: [beat_this on PyPI](https://pypi.org/project/beat-this/),
  [paper](https://arxiv.org/html/2407.21658v1).

## R3. Section detection and labels (FR-003)

- **Decision (after T003)**: All-In-One via `all-in-one-infer` 3.1 (MIT code; `taejunkim/allinone`
  weights MIT on Hugging Face). Runs on our own decoded PCM (written to a temporary WAV) so section
  times share the R5 time base.
- **T003 outcome (2026-12-02)**: SongFormer fails the license check. Its code is CC-BY-4.0, but
  inference needs MuQ weights, which are CC-BY-NC-4.0, and the SongFormer weights on Hugging Face
  state no license. It also pins torch 2.4 / Python 3.10. Switched to the planned fallback.
- **Consequence**: All-In-One's labels are `start, end, intro, outro, break, bridge, inst, solo,
  verse, chorus`: no pre-chorus, so v0 never produces a Pre-Chorus section (the label stays in the
  model for a later model).
- **Original decision**: SongFormer (ASLP-lab, 2025) for boundaries and functional labels.
- **Rationale**: Its label set is `intro, verse, pre-chorus, chorus, bridge, inst, silence, outro`
  — almost exactly the spec's pop/urban set, including Pre-Chorus. Trained on a multi-genre,
  multi-language dataset; state-of-the-art boundary detection on its expert benchmark. Pure PyTorch.
- **Label mapping for All-In-One** (single owner: `analysis/labels.py`): intro, verse, chorus,
  bridge, outro → same label; break → Breakdown; inst and solo → Drop/Breakdown by the loudness rule
  below; start, end → no section. The SongFormer mapping below is kept for reference.
- **Label mapping (SongFormer)**:
  - intro→Intro, verse→Verse, pre-chorus→Pre-Chorus, chorus→Chorus, bridge→Bridge, outro→Outro.
  - inst→**Drop** if its loudness is ≥ the track's median Chorus loudness, else **Breakdown**.
    Tracks without a Chorus: compare against the track's overall median loudness.
  - silence→no section (never gets a cue); "end" marker ignored.
  - Consecutive segments with the same mapped label are merged (spec: a 3-phrase breakdown is one
    section).
- **Alternatives**: allin1 (labels lack pre-chorus; official install needs NATTEN, built from
  source on Windows); MSAF (unlabeled clusters, no functional labels).
- **VERIFY**: weights license (code is CC-BY-4.0; weights terms not confirmed) and install on all
  three OS. Fallback if either fails: allin1 via the `all-in-one-infer` fork (no NATTEN needed).
- Sources: [SongFormer paper](https://arxiv.org/abs/2510.02797),
  [repo](https://github.com/ASLP-lab/SongFormer),
  [model card](https://huggingface.co/ASLP-lab/SongFormer/blob/main/README.md),
  [allin1](https://github.com/mir-aidj/all-in-one),
  [all-in-one-infer](https://pypi.org/project/all-in-one-infer/).

## R4. Quantization and tempo flags (FR-002, FR-004)

- **Decision**: Each section start snaps to the **nearest detected downbeat**. The cue time is that
  downbeat's time — never a constant-BPM grid.
- **Variable tempo flag**: local BPM over a sliding 8-beat window; flag when any window deviates
  more than 2% from the track's median BPM for at least 8 consecutive beats. Starting values,
  tuned only through a planned change.
- **No reliable beat**: beats cover < 50% of the non-silent duration, or the inter-beat-interval
  coefficient of variation exceeds 15% over most windows. Then exactly one "First Sound" cue.
- **First Sound**: first 10 ms frame above −50 dBFS RMS.
- **Rationale**: Downbeats from R2 already follow tempo changes, so snapping is the whole job.

## R5. Audio decoding and the single time base

- **Decision**: PyAV (FFmpeg libraries bundled in wheels for macOS/Windows/Linux, x86-64 and
  arm64) decodes every format to float32 PCM. All positions are seconds from the first decoded
  sample, gapless/encoder delay removed by FFmpeg.
- **PCM fingerprint**: SHA-256 of the decoded PCM. One concept, two uses: track identity for
  re-runs (FR-012; survives moves, renames and tag writes; copies of the same audio share one
  Track and all receive its cues) and "audio unchanged" proof (FR-008a).
- **Rationale**: One decoder = one time base for analysis, playback (R9) and export.
- **VERIFY**: DJ programs handle MP3 encoder delay differently, so cue offsets can differ per
  program (forum reports of ms-level shifts). Any per-program offset is measured, not guessed, and
  lives only in that program's exporter (Constitution V).
- **Observed (T004)**: M4A files written by FFmpeg's AAC encoder decode with the 1024-sample priming
  (23 ms at 44.1 kHz) still in place. The SC-004 matrix (T046) decides whether any program needs an
  offset for AAC.

## R6. GPU first, CPU fallback, ARM (Constitution VII)

- **Decision**: one function picks the PyTorch device: `cuda` (NVIDIA; also ROCm builds on Linux)
  → `mps` (Apple Silicon, unified memory) → `cpu` (ARM64 CPUs use PyTorch's NEON kernels).
  Any model step that fails on GPU is retried on CPU and logged.
- **Equivalence**: cue output is discrete (downbeat index + label), so GPU and CPU runs MUST
  produce identical cues on the test corpus; a test enforces it.
- **Determinism (FR-013)**: models in eval mode, fixed seeds, deterministic algorithms where the
  backend supports them; tested by analyzing the same file twice.

## R7. Delivery to the six programs (FR-007)

Three output formats cover all six programs. The app never opens a program's own library
(clarification 2).

| Program | Delivery path | Format owner |
|---|---|---|
| Serato DJ | Reads Serato tags in the file | `export/serato_tags.py` |
| Rekordbox | Imports `rekordbox.xml` (Import to Collection) | `export/rekordbox_xml.py` |
| Traktor | Imports `.nml` (Import Another Collection) | `export/traktor_nml.py` |
| Engine DJ | Imports Serato library/tags or rekordbox XML | (reuses the above) |
| VirtualDJ | Imports rekordbox XML cues (recent versions) | (reuses the above) |
| djay Pro | Reads rekordbox XML library | (reuses the above) |

- **Serato tags**: `Serato Markers2` (base64 binary entries: CUE with index, position in ms,
  RGB color, name), stored in ID3 GEOB (MP3, AIFF, WAV), MP4 freeform atom (M4A), Vorbis comment
  (FLAC). Written with `mutagen`.
- **rekordbox.xml**: `POSITION_MARK Type="0" Num="0..7" Name Start(seconds) Red Green Blue`.
- **Traktor NML**: `CUE_V2 NAME TYPE="0" START(ms) HOTCUE="0..7" COLOR`.
- **Existing cues (FR-008b, FR-008c)**: v0 detects existing Hot Cues from the file's Serato tags
  only. Cues a DJ set inside Rekordbox/Traktor are invisible to the app, so the report warns next
  to each import file. What each program's import does to those cues is measured first (tasks
  Phase 1) and the warning text says exactly that.
- **T005 status**: not run yet (needs Rekordbox and Traktor installs). Until then the warning says
  importing "may replace" existing cues (`export/__init__.py` IMPORT_WARNINGS).
- **VERIFY** (SC-004 matrix, quickstart §5): each of the six paths on a real install, including
  what Rekordbox/Traktor import does to a track that already has cues in their library.
- **Alternatives**: writing each program's database (rejected by clarification 2);
  rekordbox-only XML for everything (Serato does not read it).
- Sources: [Serato GEOB reversing](https://homepages.rub.de/jan.holthuis/reversing-seratos-geob-tags.html),
  [rekordcrate POSITION_MARK notes](https://github.com/Holzhaus/rekordcrate/issues/127),
  [dj-data-converter](https://github.com/digital-dj-tools/dj-data-converter),
  [Mixed In Key integration guides](https://mixedinkey.com/workflows/dj-software-integration-guides/),
  [djay XML import report](https://community.algoriddim.com/t/rekordbox-xml-import-cue-points-slightly-off-and-unexpected-markers-in-djay/39217),
  [VirtualDJ reading rekordbox cues](https://virtualdj.com/forums/244063/VirtualDJ_Technical_Support/Can_VirtualDJ_read_cue_points_from_a_Rekordbox_library_.html).

## R8. Safe in-file writes (FR-008, FR-008a)

- **Decision**: copy file → write tags to the copy in the same folder → decode the copy and compare
  its PCM fingerprint with the original's → `os.replace` (atomic on all three OS). Any mismatch or
  error: delete the copy, original untouched, failure reported. Read-only files: skip in-file
  delivery, still export import files.

## R9. Desktop UI and pre-listen (FR-009, Constitution IX)

- **Decision**: `pywebview` window with plain HTML/CSS/JS (no framework, no bundler). Glassmorphism
  via CSS `backdrop-filter`; all colors, blur, radii in one `tokens.css`.
- **Playback**: Python plays the already-decoded PCM with `sounddevice`, starting at the cue's
  sample. Same time base as analysis, so "plays exactly at the cue" (US3) holds by construction.
- **Alternatives**: Qt/QML (glass effect needs custom shaders); HTML `<audio>` (each OS webview
  decodes differently, breaking the single time base).

## R10. Persistence (FR-012)

- **Decision**: one SQLite file (stdlib `sqlite3`) in the user data dir (`platformdirs`), keyed by
  PCM fingerprint: analysis result, status, existing-cue choice.
- **Rationale**: atomic, zero extra dependency, survives moved/renamed files.

## R11. Testing without a reference set

- **Decision**: `pytest`. Objective checks need no annotations:
  - Synthetic click tracks with known downbeats, including accelerating and stepped tempo (FR-002,
    FR-004, SC-002, SC-003 flag).
  - Pure cue-building rules (priority, merging, naming, colors) as unit tests (FR-005, FR-006).
  - Round-trip tests per exporter: write → read back → same cues; PCM fingerprint unchanged
    (SC-006).
  - Determinism and GPU/CPU equivalence (FR-013, R6).
- DJ review (SC-001) and the program matrix (SC-004) are manual procedures in quickstart.md.
