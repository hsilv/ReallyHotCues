# Data Model: Model Choice, Waveform, Player and Monochrome UI

Extends [feature 001's data model](../001-auto-structure-hotcues/data-model.md). Only the changes are listed here.

## SectionModel (new enum, `model.py`)

`ALL_IN_ONE = "allinone"`, `SONGFORMER = "songformer"`.

- Each value has exactly one registry entry (below). It is persisted as the string value.

## Section model registry (`SECTION_MODELS`, `analysis/sections.py`, research S3)

The single owner of everything the app knows about a model. Constant data, never persisted.

| Field | Type | Notes |
|---|---|---|
| `id` | SectionModel | |
| `name` | str | "All-In-One", "SongFormer" |
| `authors` | str | Shown in credits (FR-007) |
| `source_url` | str | |
| `components` | tuple[(name, license, url)] | The model itself and every embedded model (SongFormer: SongFormer, MuQ, MusicFM) (FR-008) |
| `download_bytes` | int \| None | None = ships with the app's dependencies (All-In-One) |
| `revision`, `sha256` | str \| None | SongFormer only: pinned HF commit and `model.safetensors` hash (S1, S2) |

## Track (changed)

| Field | Change |
|---|---|
| `section_model` | **New**. `SectionModel \| None`. The model that produced `sections`. None only while `status == pending`. A stored row without this field loads as `ALL_IN_ONE` (research S5). |

Rules:

- `status != pending` ⇒ `section_model` is set. This holds by construction, because
  `analyze_track` is the only producer of analyzed tracks. It is not re-validated in
  `__post_init__`, since export fixtures build approved tracks without analysis.
- `no_beat` tracks also record the model that was active, although no sections ran. The value
  shows which run produced them.

| `peaks` | **New** (T025). `tuple[float]` × 1000, the `Waveform.peaks` of the track, computed by `analyze_track`. Empty for rows saved before; those compute peaks when opened. |

## Settings (new table in the existing SQLite file)

`settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)`

| Key | Value | Default when missing |
|---|---|---|
| `section_model` | a SectionModel value | `allinone` (FR-002) |

The key is written only after the chosen model is installed and verified (FR-003).

## Model download (in memory, one at a time)

State transitions:

```
idle --select uninstalled model--> checking_space --ok--> downloading --done--> verifying --hash ok--> idle (setting written)
                                         |                    |   \--cancel--> idle (cancelled)
                                         \--no space--> idle (failed: needed bytes)   \--error--> idle (failed: reason)
                                                                          verifying --hash bad--> idle (failed, files discarded)
```

| Field | Type |
|---|---|
| `model` | SectionModel |
| `state` | `checking_space` \| `downloading` \| `verifying` \| `idle` |
| `done_bytes`, `total_bytes` | int |
| `outcome` | None \| `cancelled` \| `failed` |
| `error` | str \| None (English, user-facing) |

A failure or cancel never changes the `section_model` setting (SC-006).

## Waveform (computed at analysis and stored in `Track.peaks`, research S7, T025)

| Field | Type | Notes |
|---|---|---|
| `duration` | float | seconds, same time base as cues |
| `peaks` | list[float] × 1000 | mono max \|x\| per equal time bucket, normalized so max = 1. All zeros for full silence. |

## Playback state (in memory, `Player`)

| Field | Type | Notes |
|---|---|---|
| `path` | str \| None | the loaded track |
| `playing` | bool | |
| `position` | float | heard position in seconds = cursor / rate − output latency, clamped ≥ 0. Reset to 0 at the end of the track. |
