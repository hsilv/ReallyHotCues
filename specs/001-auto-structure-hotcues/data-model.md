# Data Model: Automatic Structure-Based Hot Cues (v0)

All entities are program-agnostic (Constitution V). Times are seconds from the first decoded
sample (research R5).

## Track

| Field | Type | Rule |
|---|---|---|
| fingerprint | str | SHA-256 of decoded PCM; identity (FR-012) |
| paths | list[str] | every known location of this audio (≥ 1); duplicate copies share one Track and all receive its cues; replaced by the paths found on each folder scan |
| duration | float | seconds |
| tempo_profile | `constant` \| `variable` \| `no_beat` | research R4 |
| first_sound | float \| null | start of the first audible 10 ms frame; the First Sound cue time (FR-004) |
| existing_hot_cues | list[HotCue] | read from the file's Serato tags only (R7, FR-008c) |
| existing_cue_choice | `skip` \| `fill` \| `redo` \| null | only when existing_hot_cues ≠ []; null ⇒ skip (FR-008b) |
| status | Status | see transitions |
| flags | set[Flag] | `variable_tempo`, `no_beat`, `partially_filled`, `has_existing_cues`; marks, not statuses |
| beat_map | BeatMap \| null | |
| sections | list[Section] | |
| hot_cues | list[HotCue] | ≤ 8; the new cues only (Fill keeps existing ones beside them) |
| replaced_cues | list[HotCue] | existing cues Redo will replace; empty otherwise (FR-008b) |
| delivery | list[DeliveryResult] | |

### Status transitions

```text
pending ──analyze──▶ analyzed ──approve──▶ approved ──deliver──▶ delivered
   │                    │  └──reject──▶ rejected
   └──error──▶ skipped (reason)
```

Flags are shown next to the status and never change it.
Re-running a folder re-analyzes `rejected` tracks (→ `pending`) and skips `analyzed`/`approved`/
`delivered` ones. A DJ request to re-analyze one track or the whole folder also returns tracks to `pending`.

## BeatMap

| Field | Type | Rule |
|---|---|---|
| beats | list[float] | strictly increasing |
| downbeats | list[float] | subset of beats |
| median_bpm | float | |

## Section

| Field | Type | Rule |
|---|---|---|
| label | Label | Intro, Verse, Pre-Chorus, Chorus, Drop, Breakdown, Bridge, Outro |
| start | float | a value from `downbeats` (FR-004) |
| end | float | > start |
| occurrence | int | 1-based count of this label in track order, over all sections (FR-005) |

Adjacent sections never share a label (merged, research R3). The first section starts at the
first downbeat.

## HotCue

| Field | Type | Rule |
|---|---|---|
| slot | int | 0–7, assigned in chronological order |
| label | Label \| `First Sound` \| null | the Section's label, or `First Sound` (FR-004); drives color. null for a cue read from the file (not ours) |
| time | float | a downbeat, except a single "First Sound" cue on `no_beat` tracks |
| name | str | label + `Section.occurrence` when the label repeats ("Chorus 2"), else label alone |
| color | RGB | fixed per `HotCue.label` (below) |

### Selection (FR-006)

1. The first section's cue (first downbeat).
2. Every Chorus and Drop start, in track order.
3. The Outro start.
4. Remaining section starts in track order, until 8 slots are full.
5. Sort the kept cues by time; assign slots 0..n-1.

Under `fill`, the available slots are the free ones and steps 1–4 stop when they run out; the
track is flagged "partially filled" if any section got no slot. Under `redo`, all 8 slots are
available and the replaced cues are shown before delivery.

### Label colors (single owner: `cues/colors.py`)

| Label | Color |
|---|---|
| Intro | #2E86FF blue |
| Verse | #22C55E green |
| Pre-Chorus | #EAB308 yellow |
| Chorus | #EF4444 red |
| Drop | #F97316 orange |
| Breakdown | #A855F7 purple |
| Bridge | #06B6D4 cyan |
| Outro | #64748B slate |
| First Sound | #FFFFFF white |

## DeliveryResult

| Field | Type | Rule |
|---|---|---|
| target | `serato_tags` \| `rekordbox_xml` \| `traktor_nml` | |
| path | str | the track file this result is about (one result per path and target) |
| ok | bool | |
| reason | str \| null | required when not ok (e.g. "read-only file") |

## Batch

| Field | Type | Rule |
|---|---|---|
| folder | str | scanned recursively (FR-001) |
| tracks | list[Track] | supported extensions: mp3, m4a, aac, wav, aiff, aif, flac |
| output_folder | str | where import files go; default `<folder>/ReallyHotCues export` (FR-014) |
| skipped | list[(path, reason)] | unsupported, undecodable or failed files |
| outputs | list[(path, warning)] | import files written by the last delivery, with the FR-008c warning |
| report | Report (built on demand) | counts: processed, approved, rejected, flagged, skipped (+reasons), duplicate copies; per import file, the FR-008c warning (FR-011) |
